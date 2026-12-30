"""Offline continuous route alignment. No metric pose, no live navigation.
Manual stop annotations are used ONLY for retrospective scoring.
"""
import json, zipfile, io, time, hashlib
from pathlib import Path, PurePosixPath
import numpy as np
import pandas as pd
from PIL import Image
from route_memory import Embedder, quality, dump, unit


def load_sequence(z, root, journey, embedder):
    if PurePosixPath(journey).name != journey: raise ValueError('Invalid journey name')
    base=f'{root}/raw/{journey}/'
    summary=json.loads(z.read(base+'summary.json'))
    imu=pd.read_csv(io.BytesIO(z.read(base+'imu.csv')))
    frames=pd.read_csv(io.BytesIO(z.read(base+'frames.csv')))
    if summary['screening']!='PASS' or len(imu)!=summary['imu_samples'] or len(frames)!=summary['camera_frames']: raise ValueError('Transport failed')
    ns=imu.pi_ns.to_numpy(dtype=np.int64); t=(ns-ns[0])/1e9
    if not np.all(np.diff(ns)>0) or not np.all(np.diff(imu.sample_id)==1): raise ValueError('Invalid IMU timeline')
    a=imu[['ax','ay','az']].to_numpy(); g=imu[['gx','gy','gz']].to_numpy()
    if not np.isfinite(a).all() or not np.isfinite(g).all(): raise ValueError('Invalid IMU readings')
    ft=(frames.pi_ns.to_numpy(dtype=np.int64)-ns[0])/1e9
    if not np.all(np.diff(ft)>0): raise ValueError('Nonmonotonic frames')
    rows=[]; vectors=[]; features=[]; valid=[]
    for row, ts in zip(frames.itertuples(),ft):
        with Image.open(io.BytesIO(z.read(base+row.file))) as img:
            rgb=img.convert('RGB'); qc=quality(rgb)
            if qc['pass_screen']:
                try: v=unit(embedder(rgb))
                except ValueError: qc['pass_screen']=False
        item=dict(frame_id=int(row.frame_id),time_s=float(ts),file=row.file,**qc)
        rows.append(item)
        if not qc['pass_screen']: continue
        # Centered 0.5 s window; offline and symmetric under time reversal.
        lo=np.searchsorted(t,ts-.25); hi=np.searchsorted(t,ts+.25,side='right')
        good=(hi-lo>=40 and hi-lo<=60 and np.max(np.diff(t[lo:hi]))<=.020 and t[lo]<=ts-.20 and t[hi-1]>=ts+.20)
        if hi-lo>=2:
            aa=a[lo:hi]; gg=g[lo:hi]
            f=[float(np.sqrt(np.mean(np.sum(gg**2,axis=1)))),float(np.sqrt(np.mean(np.sum((aa-aa.mean(axis=0))**2,axis=1))))]
        else: f=[0.,0.]
        vectors.append(v);features.append(f);valid.append(bool(good));item['imu_window_valid']=bool(good)
    if len(vectors)<3: raise ValueError('Too few quality-screened frames')
    table=pd.DataFrame(rows); keep=table[table.pass_screen].reset_index(drop=True)
    return dict(name=journey,table=table,keep=keep,emb=np.stack(vectors),features=np.asarray(features),valid=np.asarray(valid),summary=summary)


def costs(q,r,weight=.10):
    # Squared geometry not used: cosine dissimilarity scaled to [0,1].
    sim=np.clip(q['emb']@r['emb'][::-1].T,-1,1); visual=(1-sim)/2
    # Rotation/activity magnitudes are direction-invariant proxies, NOT speed-invariant or metric.
    # Freeze scales prior to replay; small experimental weight, no ZUPT or rest assumptions.
    a=q['features']; b=r['features'][::-1]; scale=np.array([.35,.50])
    av=np.clip(a/scale,0,1); bv=np.clip(b/scale,0,1)
    diff=np.mean(np.abs(av[:,None,:]-bv[None,:,:]),axis=2)
    activity=(np.maximum(a[:,None,0],b[None,:,0])>=.08)|(np.maximum(a[:,None,1],b[None,:,1])>=.12)
    gate=q['valid'][:,None]&r['valid'][::-1][None,:]&activity
    w=weight*gate
    return sim,visual,(1-w)*visual+w*diff,gate,diff


def dtw(cost,band=.40,penalty=.025):
    """Full-route, closed-end DTW; diagonal/horizontal/vertical, normalized progress band.
    Minimizes cumulative cost with insertion penalty. Endpoints assumed, not discovered.
    """
    c=np.asarray(cost,float)
    if c.ndim!=2 or min(c.shape)<2 or not np.isfinite(c).all() or (c<0).any(): raise ValueError('Invalid cost')
    if not 0<=band<=1 or penalty<0: raise ValueError('Invalid DTW parameters')
    n,m=c.shape; d=np.full((n,m),np.inf); parent=np.full((n,m),-1,dtype=np.int8)
    for i in range(n):
        for j in range(m):
            if abs(i/(n-1)-j/(m-1))>band: continue
            if i==j==0: d[i,j]=c[i,j];continue
            options=[d[i-1,j-1] if i and j else np.inf,d[i-1,j]+penalty if i else np.inf,d[i,j-1]+penalty if j else np.inf]
            k=int(np.argmin(options)); best=options[k]
            if np.isfinite(best): d[i,j]=best+c[i,j];parent[i,j]=k
    if not np.isfinite(d[-1,-1]): raise ValueError('No path inside DTW band')
    i,j=n-1,m-1; path=[(i,j)]
    while i or j:
        k=parent[i,j]
        if k not in (0,1,2): raise RuntimeError('Broken DTW traceback')
        if k in (0,1): i-=1
        if k in (0,2): j-=1
        path.append((i,j))
    return np.array(path[::-1],int),float(d[-1,-1])


def mapping(path,n,cost):
    # Pick minimum-cost cell within each query row (monotone across rows).
    return np.array([min(path[path[:,0]==i,1],key=lambda j:cost[i,j]) for i in range(n)],int)


def label_at(t,stops):
    return next((name for name,a,b in stops if a<=t<=b),None)


def evaluate(mapping_j, sim, qtimes, rtimes, qnotes, rnotes, backend):
    # This screen does not certify arrival. No local margin gate: adjacent frames often repeat.
    floor=.45 if backend=='efficientnet_b0' else .25
    s=sim[np.arange(len(mapping_j)),mapping_j]; accepted=s>=floor
    expected={'Q1':'C','Q2':'B','Q3':'A'}
    truth=[expected.get(label_at(t,qnotes)) for t in qtimes]
    pred=[label_at(t,rnotes) for t in rtimes[mapping_j]]
    known=np.array([v is not None for v in truth]); correct=np.array([a==b and a is not None for a,b in zip(truth,pred)])
    report=dict(query_frames=len(s),visual_floor=floor,above_visual_floor=int(accepted.sum()),annotated_query_frames=int(known.sum()),correct_annotated_frames=int((known&correct&accepted).sum()),unaccepted_annotated_frames=int((known&~accepted).sum()),unlabelled_reference_matches=int(sum(k and p is None for k,p in zip(known,pred))),mean_visual_similarity=float(s.mean()),reverse_index_violations=int(np.sum(np.diff(mapping_j)<0)))
    # Per-stop counts, not independent samples; inferred annotations not surveyed truth.
    report['per_stop']={k:dict(frames=int(sum(v==k for v in truth)),correct_and_above_floor=int(sum(v==k and p==k and ok for v,p,ok in zip(truth,pred,accepted)))) for k in ['C','B','A']}
    return report, pd.DataFrame(dict(query_time_s=qtimes,reference_time_s=rtimes[mapping_j],reference_reverse_index=mapping_j,visual_similarity=s,visual_screen=np.where(accepted,'CANDIDATE','LOW_VISUAL_SUPPORT'),expected_label=truth,reference_label=pred))


def run(archive, output, backend='efficientnet_b0'):
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        roots={n.split('/')[0] for n in z.namelist() if n.endswith('/route_memory/memory.json')}
        if len(roots)!=1: raise ValueError('Expected one integrated run archive')
        root=roots.pop(); read=lambda name:json.loads(z.read(root+'/'+name))
        mem=read('route_memory/memory.json'); prev=read('return_results/backtrack.json')
        if mem['source_journey']==prev['source_journey']: raise ValueError('Return must be separate')
        t0=time.perf_counter(); embedder=Embedder(backend)
        ref=load_sequence(z,root,mem['source_journey'],embedder); query=load_sequence(z,root,prev['source_journey'],embedder)
        extraction_s=time.perf_counter()-t0
        rnotes=read('outward_notes.json')['stops'];qnotes=read('return_notes.json')['stops']
        # Archived learned waypoint embedding baseline is independent from new frame-level replay.
        old=np.load(io.BytesIO(z.read(root+'/route_memory/centroids.npy')),allow_pickle=False)
        oldq=np.load(io.BytesIO(z.read(root+'/return_results/query_centroids.npy')),allow_pickle=False)
        oldsim=oldq@old.T
    for tag,seq in [('outward',ref),('return',query)]:
        seq['table'].to_csv(out/f'{tag}_quality.csv',index=False)
        np.savez_compressed(out/f'{tag}_memory.npz',embeddings=seq['emb'],time_s=seq['keep'].time_s.to_numpy(),frame_id=seq['keep'].frame_id.to_numpy(),imu_features=seq['features'],imu_window_valid=seq['valid'])
    sim,visual,fused,gate,diff=costs(query,ref)
    qt=query['keep'].time_s.to_numpy(); rt=ref['keep'].time_s.to_numpy()[::-1]
    results={}; maps={}; paths={}
    for name,c in [('nearest',visual),('visual_dtw',visual),('imu_dtw',fused)]:
        start=time.perf_counter()
        if name=='nearest': idx=np.argmin(c,axis=1); path=np.column_stack([np.arange(len(idx)),idx]); total=None
        else: path,total=dtw(c);idx=mapping(path,len(qt),c)
        elapsed=time.perf_counter()-start
        stats,table=evaluate(idx,sim,qt,rt,qnotes,rnotes,backend)
        stats.update(alignment_seconds=elapsed,path_cells=len(path),mean_path_cost=float(c[path[:,0],path[:,1]].mean()),penalized_total_cost=total,imu_active_path_cells=int(gate[path[:,0],path[:,1]].sum()) if name=='imu_dtw' else 0)
        table.to_csv(out/f'{name}_matches.csv',index=False)
        pd.DataFrame(path,columns=['query_index','reference_reverse_index']).to_csv(out/f'{name}_path.csv',index=False)
        results[name]=stats;maps[name]=idx;paths[name]=path
    np.savez_compressed(out/'costs.npz',similarity=sim,visual=visual,fused=fused,imu_gate=gate,imu_difference=diff)
    report=dict(backend=backend,archive=str(Path(archive).name),archive_sha256=hashlib.sha256(Path(archive).read_bytes()).hexdigest(),outward_journey=ref['name'],return_journey=query['name'],outward_frames_total=len(ref['table']),return_frames_total=len(query['table']),outward_frames_used=len(ref['emb']),return_frames_used=len(query['emb']),embedding_dim=int(ref['emb'].shape[1]),embedding_seconds=extraction_s,archived_waypoint_backend=mem['backend'],archived_waypoint_similarity=oldsim.tolist(),archived_waypoint_predictions=[mem['stops'][i]['label'] for i in oldsim.argmax(axis=1)],settings=dict(band=.40,insertion_penalty=.025,imu_weight=.10,imu_features=['gyro_vector_rms_rad_s','accel_vector_variation_rms_m_s2']),methods=results,imu_changed_frame_mappings=int(np.sum(maps['visual_dtw']!=maps['imu_dtw'])),limitations=['Retrospective full-route alignment assumes known start/end and reverse order; no online/subsequence localization.','Stop annotations only used for evaluation; approximate visual windows, not independent ground truth. Repeated frames are correlated.','IMU activity proxy is speed dependent, not displacement or pose fusion; physical rest is not assumed.','Visual floor is heuristic, not calibrated confidence; forced alignment may be wrong even above floor. Same heading only.'])
    dump(out/'report.json',report)
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(8,6));im=ax.imshow(sim,aspect='auto',origin='lower',vmin=-1,vmax=1,cmap='viridis');
    for name in ('visual_dtw','imu_dtw'):
        p=paths[name];ax.plot(p[:,1],p[:,0],label=name,linewidth=1.4)
    ax.set(xlabel='Reversed outward frame index (C toward A)',ylabel='Return frame index',title='Visual cosine similarity and DTW paths');ax.legend();fig.colorbar(im,ax=ax);fig.tight_layout();fig.savefig(out/'alignment.png',dpi=160);plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,4));
    for name,idx in maps.items(): ax.plot(qt,rt[idx],label=name,alpha=.8)
    ax.set(xlabel='Return time (s)',ylabel='Matched outward time (s)',title='Offline route progress (not metric position)');ax.legend();fig.tight_layout();fig.savefig(out/'progress.png',dpi=160);plt.close(fig)
    return report

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('archive');p.add_argument('--output',required=True);p.add_argument('--backend',choices=['baseline','efficientnet_b0'],default='efficientnet_b0');args=p.parse_args()
    print(json.dumps(run(args.archive,args.output,args.backend),indent=2))
