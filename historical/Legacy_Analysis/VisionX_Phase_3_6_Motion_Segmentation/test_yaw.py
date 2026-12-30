"""Checkpoint-added synthetic yaw smoke tests (not hardware validation)."""
import numpy as np,pandas as pd
from scipy.spatial.transform import Rotation
from validate_yaw import analyse_yaw

def synth(angle,axis):
 t=np.arange(0,30,.01); theta=np.deg2rad(angle)*np.clip((t-10)/5,0,1); axis=np.asarray(axis); rot=Rotation.from_rotvec(theta[:,None]*axis); a=rot.inv().apply(np.tile([0,0,9.80665],(len(t),1))); g=np.gradient(theta,t)[:,None]*axis+[.001,.002,-.001]; d=pd.DataFrame(np.c_[a,g],columns=['ax','ay','az','gx','gy','gz']);d['pi_ns']=np.rint(t*1e9).astype(np.int64);d['sample_id']=np.arange(len(t));return d
for angle in (90,-90,180):
 r=analyse_yaw(synth(angle,[0,0,1]),abs(angle),(2,7),(21,26));assert r['overall_screening']=='PASS' and r['nominal_absolute_error_deg']<.2;print(f'PASS: synthetic yaw {angle} degrees')
r=analyse_yaw(synth(90,[1,0,0]),90,(2,7),(21,26));assert r['yaw_geometry_screening']=='RECHECK';print('PASS: vertical tilt rejected as pure yaw')
