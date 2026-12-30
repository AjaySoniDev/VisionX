"""VisionX integrated offline waypoint backtracking prototype.
Visual descriptors, persistent ordered memory, conditional scalar IMU distance prior.
No GPS, no metric visual odometry, no online pose fusion or autonomous steering.
"""
from pathlib import Path
import json, shutil
import numpy as np
import pandas as pd
from PIL import Image
from adaptive_motion import validate


def dump(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, allow_nan=False)+'\n', encoding='utf-8')


def unit(x):
    x=np.asarray(x,dtype=np.float32); n=np.linalg.norm(x)
    if not np.isfinite(n) or n<1e-9: raise ValueError('Degenerate embedding')
    return x/n


class Embedder:
    def __init__(self, backend='baseline'):
        self.backend=backend
        if backend=='efficientnet_b0':
            import torch
            from torchvision.models import efficientnet_b0, EfficientNet_B0_Weights
            self.torch=torch
            weights=EfficientNet_B0_Weights.IMAGENET1K_V1
            self.transform=weights.transforms()
            self.model=efficientnet_b0(weights=weights).eval().cpu()
            self.model.classifier=torch.nn.Identity()
        elif backend!='baseline': raise ValueError('Unknown embedding backend')

    def __call__(self,image):
        if self.backend=='efficientnet_b0':
            with self.torch.inference_mode():
                return unit(self.model(self.transform(image).unsqueeze(0))[0].numpy())
        # Spatial colour, intensity and gradients; deterministic, not a trained model.
        a=np.asarray(image.resize((32,24),Image.Resampling.BILINEAR),dtype=np.float32)/255.
        y=a.mean(axis=2); z=(y-y.mean())/max(float(y.std()),.03)
        # Weight spatial intensity/colour and signed derivatives separately.
        parts=[unit((a-a.mean(axis=(0,1),keepdims=True)).ravel()) if np.linalg.norm(a-a.mean(axis=(0,1),keepdims=True))>1e-9 else np.zeros(a.size,dtype=np.float32),unit(z.ravel()),unit(np.r_[np.diff(z,axis=0).ravel(),np.diff(z,axis=1).ravel()])]
        return unit(np.concatenate(parts))


def quality(image):
    a=np.asarray(image.convert('L').resize((160,120)),dtype=float)
    mean=float(a.mean()); contrast=float(a.std()); gradient=float((np.abs(np.diff(a,axis=0)).mean()+np.abs(np.diff(a,axis=1)).mean())/2)
    return dict(brightness=mean,contrast=contrast,gradient=gradient,pass_screen=bool(20<=mean<=235 and contrast>=12 and gradient>=2))


def stops_check(stops,tmax):
    if len(stops)<2: raise ValueError('Need at least two observed rest intervals')
    clean=[]; end=-1.; names=set()
    for name,a,b in stops:
        name=str(name); a=float(a); b=float(b)
        if name in names or not np.isfinite([a,b]).all() or a<0 or b>tmax+.01 or b-a<2 or a<=end:
            raise ValueError('Stop intervals must be unique, ordered, nonoverlapping, within recording, >=2s')
        clean.append((name,a,b)); names.add(name); end=b
    return clean


def get_inputs(journey,stops):
    j=Path(journey); summary=json.loads((j/'summary.json').read_text())
    imu=pd.read_csv(j/'imu.csv'); frames=pd.read_csv(j/'frames.csv')
    if summary.get('screening')!='PASS' or len(imu)!=summary.get('imu_samples') or len(frames)!=summary.get('camera_frames'):
        raise ValueError('Transport screening or sample count failed')
    if len(imu)<2 or len(frames)<2: raise ValueError('Empty journey')
    origin=int(imu.pi_ns.iloc[0]); tmax=(int(imu.pi_ns.iloc[-1])-origin)/1e9
    frames['time_s']=(frames.pi_ns.astype('int64')-origin)/1e9
    return j, frames, stops_check(stops,tmax)


def extract_stops(j,frames,stops,embedder,out):
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    keys=[]; vectors=[]; qc=[]
    for i,(name,a,b) in enumerate(stops):
        # Avoid edges of the observed stationary window.
        rows=frames[(frames.time_s>=a+.25)&(frames.time_s<=b-.25)]
        valid=[]
        for row in rows.itertuples():
            with Image.open(j/row.file) as img: q=quality(img)
            qc.append(dict(stop=name,frame_id=int(row.frame_id),time_s=float(row.time_s),**q))
            if q['pass_screen']: valid.append(row)
        if len(valid)<2:
            pd.DataFrame(qc).to_csv(out/'frame_quality.csv',index=False)
            raise ValueError(f'{name}: only {len(valid)} usable frames; see frame_quality.csv; improve lighting/view or check interval')
        selected=[valid[k] for k in np.unique(np.linspace(0,len(valid)-1,min(5,len(valid))).round().astype(int))]
        em=[]; items=[]
        for k,row in enumerate(selected):
            with Image.open(j/row.file) as img: em.append(embedder(img.convert('RGB')))
            file=f'stop_{i:02d}_key_{k:02d}.jpg'; shutil.copyfile(j/row.file,out/file)
            items.append(dict(file=file,source_file=row.file,frame_id=int(row.frame_id),time_s=float(row.time_s)))
        # Save individual embeddings and normalized centroid.
        centroid=unit(np.mean(em,axis=0)); vectors.append(centroid)
        np.save(out/f'stop_{i:02d}_embeddings.npy',np.stack(em),allow_pickle=False)
        keys.append(dict(label=name,rest_s=[a,b],keyframes=items))
    pd.DataFrame(qc).to_csv(out/'frame_quality.csv',index=False)
    return keys,np.stack(vectors)


def imu_edges(j,stops,out,physical_rest_confirmed=False):
    # Only independently observed rest windows are supplied to endpoint screening.
    edges=[]
    try: report=validate(j,[(a,b) for _,a,b in stops] if physical_rest_confirmed else [],output=Path(out)/'imu_analysis')
    except Exception as exc:
        report={'error':repr(exc)}; dump(Path(out)/'imu_error.json',report)
    segments=report.get('segments',[])
    for (n,a,b),(m,c,d) in zip(stops,stops[1:]):
        low=(a+b)/2; high=(c+d)/2
        candidates=[s for s in segments if s['activity_s'][0]<high and s['activity_s'][1]>low]
        edge=dict(start=n,end=m,distance_m=None,status='UNAVAILABLE',candidate_count=len(candidates))
        if len(candidates)==1:
            s=candidates[0]; p=s['primary']; spread=s['padding_spread_cm']; lo,hi=p['window_s']
            if 'net_cm' in p:
                edge.update(conditional_distance_m=p['net_cm']/100,padding_spread_cm=spread,window_s=[lo,hi])
                # Reject uncertain, multiple or unconfirmed legs. Frozen heuristic gate, not a calibrated error bound.
                if p.get('physical_endpoints_confirmed') and low<=lo<hi<=high and spread is not None and spread<=max(5.,.25*p['net_cm']) and p['net_cm']>=5.:
                    edge.update(distance_m=p['net_cm']/100,status='CONDITIONAL_REST_TO_REST')
        edges.append(edge)
    return edges


def build_memory(journey,stops,output,embedder,physical_rest_confirmed=False):
    j,frames,stops=get_inputs(journey,stops); out=Path(output); out.mkdir(parents=True,exist_ok=True)
    keys,vec=extract_stops(j,frames,stops,embedder,out/'keyframes')
    edges=imu_edges(j,stops,out,physical_rest_confirmed)
    memory=dict(version=1,backend=embedder.backend,source_journey=j.name,stops=keys,edges=edges,embedding_dim=int(vec.shape[1]),limitation='Ordered observed waypoints, not a dense metric map; IMU lengths are conditional offline net displacements for short straight legs.')
    np.save(out/'centroids.npy',vec,allow_pickle=False); dump(out/'memory.json',memory)
    return memory


def route_distance(edges,a,b):
    if a==b: return 0.
    subset=edges[min(a,b):max(a,b)]
    if any(e['distance_m'] is None for e in subset): return None
    return float(sum(e['distance_m'] for e in subset))


def rank(query,vec,edges,prev=None,travel=None,backend='baseline'):
    visual=np.clip(vec@query,-1.,1.); fused=visual.copy(); used=False; distances=[]
    # A scalar distance prior, only if every candidate has a usable map distance.
    # Never force reverse order, never use the evaluation labels.
    if prev is not None and travel is not None:
        distances=[route_distance(edges,prev,k) for k in range(len(vec))]
        if all(d is not None for d in distances):
            sigma=max(.12,.35*travel)
            fused-=.15*np.minimum(np.abs(np.asarray(distances)-travel)/sigma,2.)
            used=True
    order=np.argsort(-fused); vorder=np.argsort(-visual)
    best=int(order[0]); vbest=int(vorder[0]); margin=float(fused[best]-fused[order[1]])
    # Prototype gates; not trained confidence/probability.
    floor=.25 if backend=='baseline' else .45
    accept=bool(visual[best]>=floor and margin>=.035)
    return dict(visual_scores=visual.tolist(),fused_scores=fused.tolist(),visual_best_index=vbest,fused_best_index=best,accepted_index=best if accept else None,margin=margin,imu_prior_used=used,return_leg_distance_m=travel,map_candidate_distances_m=distances,screening='MATCH' if accept else 'AMBIGUOUS')


def backtrack(memory_dir,journey,stops,output,embedder,physical_rest_confirmed=False):
    memdir=Path(memory_dir); out=Path(output); out.mkdir(parents=True,exist_ok=True)
    memory=json.loads((memdir/'memory.json').read_text()); vec=np.load(memdir/'centroids.npy',allow_pickle=False)
    if memory['backend']!=embedder.backend or len(vec)!=len(memory['stops']): raise ValueError('Memory backend or shape mismatch')
    j,frames,stops=get_inputs(journey,stops)
    if j.name==memory['source_journey']: raise ValueError('Use a separately recorded return journey')
    keys,qvec=extract_stops(j,frames,stops,embedder,out/'keyframes'); edges=imu_edges(j,stops,out,physical_rest_confirmed)
    labels=[x['label'] for x in memory['stops']]; matches=[]; previous=None
    for i,key in enumerate(keys):
        travel=edges[i-1]['distance_m'] if i>0 and previous is not None else None
        r=rank(qvec[i],vec,memory['edges'],previous,travel,embedder.backend)
        accepted=r['accepted_index']; r.update(query=key['label'],visual_best=labels[r['visual_best_index']],fused_best=labels[r['fused_best_index']],accepted=labels[accepted] if accepted is not None else None,next_waypoint=labels[accepted-1] if accepted is not None and accepted>0 else None,route_start_candidate=accepted==0)
        r['instruction']='STOP_AND_REVIEW' if accepted is None else 'START_CANDIDATE_VERIFY_PHYSICALLY' if accepted==0 else 'NEXT_STORED_WAYPOINT'
        matches.append(r); previous=accepted
    report=dict(backend=embedder.backend,source_journey=j.name,route_labels=labels,return_edges=edges,matches=matches,imu_prior_uses=sum(x['imu_prior_used'] for x in matches),limitations='Offline waypoint retrieval and conditional scalar IMU prior, not metric pose fusion or live turn-by-turn steering. Return images require similar viewpoint. Match gates are preliminary; no absolute position or safety guarantee.')
    dump(out/'backtrack.json',report); np.save(out/'query_centroids.npy',qvec,allow_pickle=False)
    pd.DataFrame([dict(query=x['query'],waypoint=label,visual_score=x['visual_scores'][k],fused_score=x['fused_scores'][k],imu_prior_used=x['imu_prior_used']) for x in matches for k,label in enumerate(labels)]).to_csv(out/'scores.csv',index=False)
    return report


def score_report(report,expected):
    if len(expected)!=len(report['matches']): raise ValueError('Expected labels must correspond to query stops')
    rows=[]
    for r,truth in zip(report['matches'],expected):
        rows.append(dict(query=r['query'],observed_waypoint=truth,visual_best=r['visual_best'],fused_best=r['fused_best'],accepted=r['accepted'],visual_correct=r['visual_best']==truth,fused_correct=r['fused_best']==truth,accepted_correct=r['accepted']==truth,imu_prior_used=r['imu_prior_used']))
    return dict(rows=rows,visual_top1_correct=sum(r['visual_correct'] for r in rows),fused_top1_correct=sum(r['fused_correct'] for r in rows),accepted_correct=sum(r['accepted_correct'] for r in rows),query_count=len(rows),imu_prior_uses=report['imu_prior_uses'],limitation='Tiny controlled demonstration, not general accuracy validation.')
