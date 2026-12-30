import numpy as np
import pandas as pd
from scipy.spatial.transform import Rotation
from orientation_analysis import analyse, align

def build(t,a,g):
    df=pd.DataFrame(np.c_[a,g],columns=["ax","ay","az","gx","gy","gz"])
    df["pi_ns"]=np.rint(t*1e9).astype(np.int64)+123000000000
    df["sample_id"]=np.arange(len(t))
    return df

t=np.arange(0.,12.,.01)
up=np.array([0.,0.,9.80665])
# Arbitrary initial orientation, no translation, constant gyro bias.
rot=Rotation.from_euler("xyz",[25,-15,30],degrees=True)
a=np.tile(rot.inv().apply(up),(len(t),1))
g=np.tile([.001,.002,-.001],(len(t),1))
d,r=analyse(build(t,a,g))
assert r["quiet_linear_rms_after_m_s2"]<1e-8
assert d.quiet_candidate.all()
print("PASS: stationary arbitrary tilt and bias")
# Rotate by 30 degrees about X over two seconds, no translation.
theta=np.deg2rad(30)*np.clip((t-4)/2,0,1)
rot=Rotation.from_rotvec(np.c_[theta,np.zeros((len(t),2))])
a=rot.inv().apply(np.tile(up,(len(t),1)))
g=np.c_[np.gradient(theta,t),np.zeros((len(t),2))]+[.001,.002,-.001]
d,r=analyse(build(t,a,g))
assert abs(r["maximum_relative_rotation_deg"]-30)<.2
assert np.sqrt(np.mean(np.sum(d[["linear_x_m_s2","linear_y_m_s2","linear_z_m_s2"]].to_numpy()**2,axis=1)))<.03
print("PASS: controlled 30-degree rotation without translation")
# Known smooth 0.5 m translation, starts and ends at rest.
# x(s)=D*(s-sin(2*pi*s)/(2*pi)), s in [0,1].
s=(t-4)/2
ax=np.where((s>=0)&(s<=1),.5*2*np.pi/4*np.sin(2*np.pi*s),0.)
a=np.tile(up,(len(t),1)); a[:,0]+=ax
g=np.zeros((len(t),3))
d,r=analyse(build(t,a,g),windows=[(4,6)])
assert abs(r["distance_estimates"][0]["path_m"]-.5)<.005
print("PASS: ideal 0.5 m translation with explicitly known endpoints")
# Reject broken sample sequence.
bad=build(t,a,g).drop(index=500)
try:
    analyse(bad)
except ValueError:
    print("PASS: missing sample rejection")
else:
    raise AssertionError("sample gap was not rejected")
# Degenerate alignment.
assert np.allclose(align([0,0,-1],[0,0,1]).apply([0,0,-1]),[0,0,1])
print("PASS: antiparallel gravity alignment")
