"""Replay previously exported EfficientNet arrays with past-only IMU features.
Annotations are read only after prediction; this is retrospective evaluation.
"""
import argparse,io,json,hashlib,zipfile,time
from pathlib import Path
import numpy as np
import pandas as pd
from online_dtw import OnlineMatcher,causal_feature
from route_memory import dump

def run(dtw_zip,integrated_zip,output):
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(dtw_zip) as z:
        root=next(n.rsplit('/',1)[0] for n in z.namelist() if n.endswith('/report.json'))
        report=json.loads(z.read(root+'/report.json'))
        seqs=[]
        for tag in ('outward','return'):
            with np.load(io.BytesIO(z.read(root+'/'+tag+'_memory.npz')),allow_pickle=False) as f: seqs.append({k:f[k] for k in f.files})
    if hashlib.sha256(Path(integrated_zip).read_bytes()).hexdigest()!=report['archive_sha256']:raise ValueError('Integrated archive checksum mismatch')
    with zipfile.ZipFile(integrated_zip) as z:
        root=next(n.split('/')[0] for n in z.namelist() if n.endswith('/route_memory/memory.json'))
        for tag,seq in zip(('outward','return'),seqs):
            base=root+'/raw/'+report[tag+'_journey']+'/'
            imu=pd.read_csv(io.BytesIO(z.read(base+'imu.csv')));frames=pd.read_csv(io.BytesIO(z.read(base+'frames.csv'))).set_index('frame_id');ns=imu.pi_ns.to_numpy(np.int64);a=imu[['ax','ay','az']].to_numpy();g=imu[['gx','gy','gz']].to_numpy()
            if not np.all(np.diff(ns)>0) or not np.all(np.diff(imu.sample_id)==1):raise ValueError('Invalid IMU')
            fv=[causal_feature(ns,a,g,int(frames.loc[fid,'pi_ns'])) for fid in seq['frame_id']]
            seq['imu_features']=np.stack([f for f,v in fv]);seq['imu_window_valid']=np.array([v for f,v in fv])
        rn=json.loads(z.read(root+'/outward_notes.json'))['stops'];qn=json.loads(z.read(root+'/return_notes.json'))['stops']
    ref,q=seqs;results={};table=[];preds={};elapsed={}
    for name,w in [('visual_online',0),('imu_online',.10)]:
        m=OnlineMatcher(*[ref[k] for k in ('embeddings','time_s','imu_features','imu_window_valid')],weight=w);rows=[]
        t0=time.perf_counter()
        for e,t,f,v in zip(q['embeddings'],q['time_s'],q['imu_features'],q['imu_window_valid']):rows.append(m.update(e,f,v,float(t)))
        elapsed[name]=time.perf_counter()-t0;preds[name]=rows
    def label(t,notes):return next((name for name,a,b in notes if t is not None and a<=t<=b),None)
    for name,rows in preds.items():
        annotated=correct=accepted_ann=0;counts={};imu=0
        for t,r in zip(q['time_s'],rows):
            truth={'Q1':'C','Q2':'B','Q3':'A'}.get(label(t,qn));p=label(r.get('reference_time_s'),rn);counts[r['state']]=counts.get(r['state'],0)+1
            if truth is not None:annotated+=1;accepted_ann+=r['state']=='MATCHED';correct+=p==truth
            imu+=r.get('imu_current_weight',0)>0
            table.append(dict(method=name,query_time_s=t,expected_label=truth,predicted_label=p,**r))
        results[name]=dict(states=counts,annotated_frames=annotated,accepted_annotated_frames=accepted_ann,correct_annotated_frames=correct,imu_weighted_current_candidates=imu,matcher_seconds=elapsed[name])
    pd.DataFrame(table).to_csv(out/'online_matches.csv',index=False)
    result=dict(backend=report['backend'],frames=len(q['time_s']),reference_frames=len(ref['time_s']),valid_causal_windows=[int(s['imu_window_valid'].sum()) for s in seqs],methods=results,limitations=['Replay uses archived learned embeddings; no future query frames used by matcher.','No independent ground truth, no forced end, abstentions counted separately.','Activity features are speed dependent; not metric pose.','Thresholds are preliminary and require fresh tests.'])
    dump(out/'report.json',result)
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('dtw_zip');p.add_argument('integrated_zip');p.add_argument('--output',default='replay_online');a=p.parse_args();print(json.dumps(run(a.dtw_zip,a.integrated_zip,a.output),indent=2))
