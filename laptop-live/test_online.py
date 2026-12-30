import numpy as np
from online_dtw import OnlineMatcher,causal_feature
from live_dashboard import phase_at

def m(w=.1):return OnlineMatcher(np.eye(12),np.arange(12)*.5,np.zeros((12,2)),np.ones(12,bool),weight=w)
def run():
    x=m();r=None
    for i,j in enumerate([8,7,6]):r=x.update(np.eye(12)[j],[0,0],True,i*.5)
    assert r['state']=='MATCHED' and r['reference_time_s']==3
    print('PASS: open-start middle-route recognition, no forced endpoint')
    r=x.update(np.zeros(12)+1,[0,0],True,1.5);assert r['state']=='UNKNOWN' and r['reference_time_s'] is None
    print('PASS: unrelated visual evidence rejected')
    assert x.update(None,[0,0],False,2)['state']=='UNKNOWN'
    print('PASS: invalid image rejected')
    x=m();y=m(0)
    for i,j in enumerate([10,9,8]):
        a=x.update(np.eye(12)[j],[1,1],False,i*.5);b=y.update(np.eye(12)[j],[1,1],False,i*.5)
        assert a==b
    print('PASS: invalid IMU exact visual-only fallback')
    x=m();r=x.update(np.eye(12)[11],[.3,.4],True,0);assert r['imu_current_weight']==.1
    print('PASS: bounded active IMU contribution')
    x=m();x.update(np.eye(12)[11],[0,0],True,0);x.update(np.eye(12)[10],[0,0],True,.5);r=x.update(np.eye(12)[9],[0,0],True,3);assert r['history_frames']==1
    print('PASS: gap resets sequence context')
    ns=np.arange(100,dtype=np.int64)*10_000_000;a=np.zeros((100,3));g=a.copy();g[61:]=100
    f,v=causal_feature(ns,a,g,600_000_000);assert v and np.all(f==0)
    print('PASS: causal IMU window ignores future samples')
    assert phase_at('OUTBOUND',8)[2]=='MOVE' and 'C to B' in phase_at('RETURN',8)[3] and phase_at('RETURN',40)[2]=='FINISH'
    print('PASS: guided schedule boundaries and reverse instructions')
    x=OnlineMatcher(np.ones((12,2)),np.arange(12),np.zeros((12,2)),np.zeros(12,bool));
    for i in range(3):r=x.update(np.ones(2),[0,0],False,i*.5)
    assert r['state']=='UNCERTAIN'
    print('PASS: repeated indistinguishable route rejected as ambiguous')
if __name__=='__main__':run()
