import numpy as np
import pandas as pd
from adaptive_motion import evaluate

t=np.arange(0,30,.01)
def build(events):
    ax=np.zeros(len(t))
    for start,duration,distance in events:
        s=(t-start)/duration;ax+=np.where((s>=0)&(s<=1),distance*2*np.pi/duration**2*np.sin(2*np.pi*s),0)
    return pd.DataFrame(dict(pi_ns=np.rint(t*1e9).astype('int64'),sample_id=np.arange(len(t)),ax=ax,ay=0.,az=9.80665,gx=.001,gy=.002,gz=-.001))
_,_,r=evaluate(build([]),stationary_control=True);assert r['segment_count']==0 and r['conditional_net_cm'] is None;print('PASS: stationary control, no fabricated zero-distance estimate')
for start,d in [(6,.3),(16,.5)]:
    _,_,r=evaluate(build([(start,2,d)]),[(0,start-.1),(start+2+.1,29)],d*100)
    assert r['segment_count']==1 and r['status']=='PRELIMINARY_COMPARISON' and abs(r['conditional_net_cm']-d*100)<.1, r
    print(f'PASS: {d*100:g} cm at {start}s, no fixed movement window')
_,_,r=evaluate(build([(6,2,.3)]));assert r['status']=='CONDITIONAL_UNCONFIRMED_REST' and r['nominal_absolute_error_cm'] is None;print('PASS: quiet endpoints alone are insufficient')
_,_,r=evaluate(build([(6,2,.3),(15,2,-.3)]));assert r['segment_count']==2 and r['status']=='RECHECK_MULTIPLE_EVENTS' and abs(r['conditional_net_cm'])<.1 and r['conditional_path_cm']>59;print('PASS: multiple events retained, net vs path separated')
_,_,r=evaluate(build([(28,3,.3)]));assert r['status']=='RECHECK_UNBRACKETED' and r['conditional_net_cm'] is None;print('PASS: unbracketed motion not integrated as complete journey')
try: evaluate(build([(6,2,.3)]).drop(index=500))
except ValueError: print('PASS: missing IMU sample rejected')
else: raise AssertionError('Gap accepted')
_,_,a=evaluate(build([(6,2,.3)]),reference_cm=30);_,_,b=evaluate(build([(6,2,.3)]),reference_cm=100);assert a['segments']==b['segments'];print('PASS: reference distance does not influence segmentation or integration')
