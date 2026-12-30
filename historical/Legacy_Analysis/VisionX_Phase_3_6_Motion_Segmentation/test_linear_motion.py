import numpy as np
import pandas as pd
from linear_motion import estimate

t=np.arange(0,30,.01)
def build(distance):
    s=(t-10)/2; ax=np.where((s>=0)&(s<=1),distance*2*np.pi/4*np.sin(2*np.pi*s),0)
    return pd.DataFrame(dict(pi_ns=np.rint(t*1e9).astype('int64'),sample_id=np.arange(len(t)),ax=ax,ay=0.,az=9.80665,gx=.001,gy=.002,gz=-.001))
for distance in [0.,.3,.5]:
    _,p,r=estimate(build(distance),True,distance*100)
    assert r['endpoint_screening']=='PASS' and r['estimates_usable_for_preliminary_comparison']
    assert abs(r['primary']['net_displacement_cm']-distance*100)<.05
    assert np.linalg.norm(p[['corrected_velocity_x','corrected_velocity_y','corrected_velocity_z']].iloc[-1])<1e-10
    print(f'PASS: ideal {distance*100:g} cm rest-to-rest experiment')
d=build(.3); d.loc[(t>=7)&(t<8),'gx']=.2
_,_,r=estimate(d,True,30)
assert r['endpoint_screening']=='RECHECK' and not r['estimates_usable_for_preliminary_comparison']
print('PASS: moving endpoint rejected for comparison')
_,_,r=estimate(build(.3),False,30)
assert not r['estimates_usable_for_preliminary_comparison']
print('PASS: physical rest confirmation required')
try: estimate(build(.3).drop(index=500),True,30)
except ValueError: print('PASS: sample gap rejected')
else: raise AssertionError('Gap accepted')
