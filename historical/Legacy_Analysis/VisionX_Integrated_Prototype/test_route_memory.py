import tempfile
from pathlib import Path
import numpy as np
import pandas as pd
from PIL import Image
from route_memory import Embedder,build_memory,backtrack,score_report,rank,quality,dump

T=np.arange(0,40,.01)
STOPS=[('A',.5,7.8),('B',10.2,21.8),('C',24.2,39.)]
RNG=np.random.default_rng(5)
# Distinct spatial patterns, not real photos or evidence of real-world accuracy.
patterns=[np.asarray(Image.fromarray(RNG.integers(30,225,(12,16,3),dtype=np.uint8)).resize((640,480))) for _ in range(3)]
def mock(root,name,order,distances):
    j=root/name; (j/'images').mkdir(parents=True)
    ax=np.zeros(len(T))
    for start,d in zip((8.,22.),distances):
        s=(T-start)/2.;ax+=np.where((s>=0)&(s<=1),d*2*np.pi/4*np.sin(2*np.pi*s),0.)
    pd.DataFrame(dict(pi_ns=np.rint(T*1e9).astype('int64'),sample_id=np.arange(len(T)),ax=ax,ay=0.,az=9.80665,gx=.001,gy=.002,gz=-.001)).to_csv(j/'imu.csv',index=False)
    rows=[]
    for i,t in enumerate(np.arange(.25,39.75,.5)):
        k=0 if t<10 else 1 if t<24 else 2
        x=patterns[order[k]].astype(float)+RNG.normal(0,2,patterns[0].shape)
        f=f'images/{i:05d}.jpg';Image.fromarray(np.clip(x,0,255).astype('uint8')).save(j/f)
        rows.append(dict(frame_id=i,pi_ns=int(t*1e9),file=f))
    pd.DataFrame(rows).to_csv(j/'frames.csv',index=False)
    dump(j/'summary.json',dict(screening='PASS',imu_samples=len(T),camera_frames=len(rows)))
    return j
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp);out=mock(p,'out',[0,1,2],[.3,.5]);ret=mock(p,'ret',[2,1,0],[-.5,-.3]);e=Embedder()
    mem=build_memory(out,STOPS,p/'memory',e,physical_rest_confirmed=True)
    assert len(mem['stops'])==3 and all(x['distance_m'] is not None for x in mem['edges']),mem['edges']; print('PASS: route memory, keyframes, embeddings and two conditional IMU edges')
    r=backtrack(p/'memory',ret,[('Q'+str(i+1),a,b) for i,(_,a,b) in enumerate(STOPS)],p/'return',e,physical_rest_confirmed=True)
    ev=score_report(r,['C','B','A']);assert ev['accepted_correct']==3 and r['imu_prior_uses']==2, r;print('PASS: separate synthetic return C -> B -> A, two IMU prior uses')
    assert r['matches'][0]['next_waypoint']=='B' and r['matches'][1]['next_waypoint']=='A' and r['matches'][2]['route_start_candidate'];print('PASS: ordered backtracking suggestions')
    vec=np.load(p/'memory'/'centroids.npy'); rr=rank(vec[0],vec,[{'distance_m':None},{'distance_m':None}],1,.3);assert not rr['imu_prior_used'];print('PASS: missing IMU distances cause explicit visual-only fallback')
    rr=rank(np.array([1.,0.]),np.array([[1.,0.],[1.,0.]]),[{'distance_m':.3}]);assert rr['accepted_index'] is None;print('PASS: ambiguous visual evidence rejected')
    assert not quality(Image.new('RGB',(640,480),(2,2,2)))['pass_screen'];print('PASS: dark images rejected')
    try: backtrack(p/'memory',out,STOPS,p/'same',e)
    except ValueError:print('PASS: same journey cannot be used as independent return')
    else: raise AssertionError('Same journey accepted')
