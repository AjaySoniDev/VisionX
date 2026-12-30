import numpy as np
from sequence_dtw import dtw,mapping,costs,evaluate

def seq(x,f=None,valid=None):
    n=len(x);return dict(emb=np.asarray(x,float),features=np.zeros((n,2)) if f is None else np.asarray(f,float),valid=np.ones(n,bool) if valid is None else np.asarray(valid,bool))

# A B C and C C B B A: correct direction, unequal sequence lengths.
r=seq(np.eye(3));q=seq(np.eye(3)[[2,2,1,1,0]])
s,v,f,g,d=costs(q,r); p,total=dtw(v); idx=mapping(p,5,v)
assert np.array_equal(idx,[0,0,1,1,2]);print('PASS: unequal-length reverse route with repeated observations')
assert np.all(np.diff(idx)>=0) and np.array_equal(p[0],[0,0]) and np.array_equal(p[-1],[4,2]);print('PASS: monotone path and closed endpoint constraints')
assert np.allclose(v,f) and not g.any();print('PASS: quiet activity windows do not add IMU cost')
q=seq(np.eye(3)[::-1],[[.2,.3],[0,0],[.4,.5]],[False,False,False]);s,v,f,g,d=costs(q,r);assert np.array_equal(v,f) and not g.any();print('PASS: invalid IMU windows give exact visual-only fallback')
q=seq(np.eye(3)[::-1],[[.2,.3],[0,0],[.4,.5]]);s,v,f,g,d=costs(q,r);assert g.any() and np.any(f!=v) and np.all((f>=0)&(f<=1));print('PASS: valid activity contributes bounded matching cost')
try:dtw(np.ones((3,5)),band=0)
except ValueError:print('PASS: impossible alignment band rejected')
else:raise AssertionError('Expected no feasible path')
try:dtw(np.array([[0,np.nan],[1,2]]))
except ValueError:print('PASS: nonfinite cost rejected')
else:raise AssertionError('Expected invalid cost')
s=np.full((3,3),-0.5); p,_=dtw((1-s)/2);stats,table=evaluate(mapping(p,3,(1-s)/2),s,np.arange(3),np.arange(3)[::-1],[('Q1',0,0),('Q2',1,1),('Q3',2,2)],[('A',0,0),('B',1,1),('C',2,2)],'efficientnet_b0');assert stats['above_visual_floor']==0;print('PASS: forced path with low visual support is flagged')
