"""Recompute numerical evidence without a Pi or model download. Write only to new output dir."""
from pathlib import Path
import argparse, json, sys, collections, hashlib
import numpy as np, pandas as pd
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'02_Runtime/Laptop'))
from sequence_dtw import costs,dtw,mapping,evaluate
from replay_online import run as online_replay
from online_dtw import causal_feature
from PIL import Image

def main(output):
    output.mkdir(parents=True,exist_ok=False)
    e=ROOT/'03_Evidence/Experiments'; a=ROOT/'05_Historical/Original_Archives'; j=ROOT/'03_Evidence/Journeys'
    w=next((e/'Phase_4_1_Waypoints').glob('run_*171712*'),None) or e/'Phase_4_1_Waypoints/run_20261202T161712_385135Z'
    r=next((e/'Phase_4_2_Offline_DTW').glob('run_*')); l=next((e/'Phase_4_3_Live').glob('run_*'))
    read=lambda p:json.loads(p.read_text())
    report={}
    x=np.load(w/'route_memory/centroids.npy',allow_pickle=False);y=np.load(w/'return_results/query_centroids.npy',allow_pickle=False);s=y@x.T; saved=np.array([v['visual_scores'] for v in read(w/'return_results/backtrack.json')['matches']]);err=float(np.max(np.abs(s-saved)));assert err<1e-5
    report['waypoint']={'similarity_matrix':s.tolist(),'max_abs_difference':err,'accepted_correct':read(w/'evaluation.json')['accepted_correct']}
    def arr(name):
        with np.load(r/(name+'_memory.npz'),allow_pickle=False) as z:return {'emb':z['embeddings'],'features':z['imu_features'],'valid':z['imu_window_valid'],'times':z['time_s']}
    ref,q=arr('outward'),arr('return');sim,visual,fused,gate,_=costs(q,ref);saved=np.load(r/'costs.npz',allow_pickle=False);delta=float(np.max(np.abs(sim-saved['similarity'])));assert delta<1e-5
    rn=read(w/'outward_notes.json')['stops'];qn=read(w/'return_notes.json')['stops'];report['offline']={'max_cosine_error':delta,'methods':{}}
    for name,c in [('nearest',visual),('visual_dtw',visual),('imu_dtw',fused)]:
        if name=='nearest':idx=sim.argmax(axis=1)
        else: path,_=dtw(c);idx=mapping(path,len(q['times']),c)
        m,tab=evaluate(idx,sim,q['times'],ref['times'][::-1],qn,rn,'efficientnet_b0');old=pd.read_csv(r/(name+'_matches.csv'));m['index_mapping_equal']=bool(np.array_equal(idx,old.reference_reverse_index));assert m['index_mapping_equal'];report['offline']['methods'][name]=m;tab.to_csv(output/(name+'_matches.csv'),index=False)
    report['online_archived_replay']=online_replay(a/'VisionX_DTW_results_20261202T165230_813440Z.zip',a/'VisionX_Integrated_run_20261202T161712_385135Z.zip',output/'online_replay')
    # Independent recomputation of live reference's causal IMU features from raw samples.
    ob=j/'journey_20261202T171526_386809Z'; d=pd.read_csv(ob/'imu.csv'); fr=pd.read_csv(ob/'frames.csv').set_index('frame_id');ns=d.pi_ns.to_numpy(np.int64);aa=d[['ax','ay','az']].to_numpy();gg=d[['gx','gy','gz']].to_numpy()
    with np.load(l/'reference.npz',allow_pickle=False) as z:
        fv=[causal_feature(ns,aa,gg,int(fr.loc[fid,'pi_ns'])) for fid in z['frame_id']];f=np.array([v[0] for v in fv]);v=np.array([v[1] for v in fv]); referr=float(np.max(np.abs(f-z['imu_features'])));assert referr<1e-9 and np.array_equal(v,z['imu_window_valid']);normerr=float(np.max(np.abs(np.linalg.norm(z['embeddings'],axis=1)-1)));report['live_reference']={'shape':list(z['embeddings'].shape),'valid_causal_windows':int(v.sum()),'max_imu_feature_error':referr,'max_norm_error':normerr}
    p=next(l.rglob('live_matches.jsonl'));rows=[json.loads(x) for x in p.read_text().splitlines() if x.strip()];tt=np.array([x['inference_seconds'] for x in rows])*1000
    def label(t,reverse=False):
        if t is None:return None
        for start,end,place in [(0,8,'C' if reverse else 'A'),(13,22,'B'),(27,40,'A' if reverse else 'C')]:
            if start<=t<end:return place
        return None
    result={'frames':len(rows),'inference_ms':{'mean':float(tt.mean()),'p95':float(np.percentile(tt,95)),'max':float(tt.max()),'min':float(tt.min())},'methods':{},'candidate_mapping_changes':sum(x['visual_only'].get('candidate_reverse_index')!=x['visual_imu'].get('candidate_reverse_index') for x in rows),'acceptance_decision_changes':sum((x['visual_only']['state']=='MATCHED')!=(x['visual_imu']['state']=='MATCHED') for x in rows),'limitation':'Schedule intervals use Pi frame-relative time as approximate proxy for host schedule; not physical truth. Return embedding arrays not saved in live archive; these metrics audit logged decisions, not a fresh live inference replay.'}
    for name in ['visual_only','visual_imu']:
        rr=[x[name] for x in rows]; counts=collections.Counter(v['state'] for v in rr); per={}
        for place in ['C','B','A']:
            subset=[x for x in rows if label(x['query_time_s'],True)==place];per[place]={'scheduled_frames':len(subset),'matching':sum(label(x[name].get('reference_time_s'))==place for x in subset)}
        result['methods'][name]={'states':dict(counts),'schedule_hold_frames':sum(z['scheduled_frames'] for z in per.values()),'schedule_consistent_matches':sum(z['matching'] for z in per.values()),'per_hold':per,'current_imu_weighted':sum(x.get('imu_current_weight',0)>0 for x in rr),'history_imu_weighted':sum(x.get('imu_path_cells',0)>0 for x in rr)}
    report['live']=result
    report['live']['dropped_inference_frames']=read(p.parent/'live_summary.json')['inference_dropped_frames'];report['live']['reference_sha256']=hashlib.sha256((l/'reference.npz').read_bytes()).hexdigest()
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(10,5));
    for key,color in [('visual_only','#64748b'),('visual_imu','#146c70')]:
        a1=[x['query_time_s'] for x in rows if x[key]['state']=='MATCHED'];b1=[x[key]['reference_time_s'] for x in rows if x[key]['state']=='MATCHED'];ax.plot(a1,b1,'.-',label=key,color=color,alpha=.8)
    for lo,hi in [(0,8),(13,22),(27,40)]:ax.axvspan(lo,hi,color='#d9e7e5',alpha=.45)
    ax.set(xlabel='Return frame time (s)',ylabel='Matched outward frame time (s)',title='Live candidate progression | scheduled hold regions shaded');ax.legend();fig.tight_layout();fig.savefig(output/'live_progress.png',dpi=160);plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,4));ax.plot([x['query_time_s'] for x in rows],tt,color='#146c70');ax.axhline(500,ls='--',color='#ad6333',label='Nominal 500 ms camera interval');ax.set(xlabel='Return time (s)',ylabel='Inference duration (ms)',title='Recorded inference duration (not full end-to-end latency)');ax.legend();fig.tight_layout();fig.savefig(output/'live_latency.png',dpi=160);plt.close(fig)
    (output/'metrics.json').write_text(json.dumps(report,indent=2,allow_nan=False));print(json.dumps(report['live'],indent=2));print('PASS: waypoint similarity, offline mappings, causal reference features, archived online replay, live log statistics')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);main(p.parse_args().output)
