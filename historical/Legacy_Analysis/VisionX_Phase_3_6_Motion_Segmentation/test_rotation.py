import tempfile, json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.spatial.transform import Rotation
from validate_rotation import validate

def synthetic(path,angle):
    t=np.arange(0,30,.01)
    theta=np.deg2rad(angle)*np.clip((t-10)/5,0,1)
    rot=Rotation.from_rotvec(np.c_[theta,np.zeros((len(t),2))])
    a=rot.inv().apply(np.tile([0,0,9.80665],(len(t),1)))
    g=np.c_[np.gradient(theta,t),np.zeros((len(t),2))]+[.001,.002,-.001]
    d=pd.DataFrame(np.c_[a,g],columns=['ax','ay','az','gx','gy','gz']); d['pi_ns']=np.rint(t*1e9).astype(np.int64)+123000000000; d['sample_id']=np.arange(len(t)); d.to_csv(path/'imu.csv',index=False)
    (path/'summary.json').write_text(json.dumps({'screening':'PASS','status':'completed','imu_samples':len(t)}))

with tempfile.TemporaryDirectory() as td:
    p=Path(td)
    synthetic(p,90); r=validate(p); assert r['overall_screening']=='PASS' and max(r['absolute_errors_deg'].values())<.2; print('PASS: known 90-degree synthetic tilt')
    synthetic(p,75); r=validate(p); assert r['overall_screening']=='RECHECK'; print('PASS: incorrect angle flagged')
    try: validate(p,start_window=(10,13))
    except ValueError: print('PASS: nonquiet endpoint rejected')
    else: raise AssertionError('Moving endpoint accepted')
    (p/'summary.json').write_text(json.dumps({'screening':'RECHECK','status':'failed'}))
    try: validate(p)
    except ValueError: print('PASS: failed transport rejected')
    else: raise AssertionError('Failed transport accepted')
