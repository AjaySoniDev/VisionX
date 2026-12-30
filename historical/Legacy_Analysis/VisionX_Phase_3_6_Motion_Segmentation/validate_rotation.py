"""Validate a known physical tilt, with gyro-only, gravity-angle and offline fused results."""
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.spatial.transform import Rotation
from orientation_analysis import save


def validate(journey, reference_deg=90., start_window=(2,7), end_window=(21,26)):
    journey=Path(journey)
    if not np.isfinite(reference_deg) or not 0 < reference_deg <= 180:
        raise ValueError('Reference must be a known physical angle in (0,180].')
    transport=json.loads((journey/'summary.json').read_text())
    if transport.get('screening')!='PASS' or transport.get('status')!='completed':
        raise ValueError('Recording did not pass transport screening. Preserve it and investigate.')
    df=pd.read_csv(journey/'imu.csv')
    if len(df)!=transport.get('imu_samples'):
        raise ValueError('IMU sample count differs from recording summary')
    out=journey/'orientation_results'
    data, summary=save(journey/'imu.csv',out,3.,())
    t=data.time_s.to_numpy()
    a0,a1=map(float,start_window); b0,b1=map(float,end_window)
    if not 0<=a0<a1<b0<b1<=t[-1] or min(a1-a0,b1-b0)<2:
        raise ValueError('Use disjoint rest windows of at least 2 seconds inside the recording.')
    s=(t>=a0)&(t<=a1); e=(t>=b0)&(t<=b1)
    quiet=data.quiet_candidate.to_numpy(bool)
    fractions=[float(quiet[w].mean()) for w in (s,e)]
    if min(s.sum(),e.sum())<100 or min(fractions)<.9:
        raise ValueError('Endpoint windows are not sufficiently quiet; inspect actual timing and repeat if necessary.')
    def relative(r):
        return r[s].mean().inv()*r[e].mean()
    fused=relative(Rotation.from_quat(data[['q_x','q_y','q_z','q_w']].to_numpy()))
    g=df[['gx','gy','gz']].to_numpy()-np.array(summary['residual_gyro_bias_rad_s'])
    acc=df[['ax','ay','az']].to_numpy()
    ori=Rotation.identity(); qs=[ori.as_quat()]
    for i,dt in enumerate(np.diff(t),1):
        ori=ori*Rotation.from_rotvec((g[i]+g[i-1])*.5*dt)
        qs.append(ori.as_quat())
    gyro=relative(Rotation.from_quat(qs))
    av,bv=acc[s].mean(axis=0),acc[e].mean(axis=0)
    tilt=float(np.degrees(np.arccos(np.clip(np.dot(av,bv)/np.linalg.norm(av)/np.linalg.norm(bv),-1,1))))
    angles={'gyro_only':float(np.degrees(gyro.magnitude())), 'gravity_vector_tilt':tilt, 'offline_fused':float(np.degrees(fused.magnitude()))}
    errors={k:abs(v-reference_deg) for k,v in angles.items()}
    axis=gyro.as_rotvec(); axis=axis/np.linalg.norm(axis) if np.linalg.norm(axis)>1e-10 else np.zeros(3)
    result={'reference_deg_nominal_or_measured':reference_deg,'start_window_s':[a0,a1],'end_window_s':[b0,b1],'quiet_fractions':fractions,'estimated_angles_deg':angles,'absolute_errors_deg':errors,'gyro_rotation_axis_in_initial_sensor_coordinates':axis.tolist(),'dominant_sensor_axis_unsigned':'XYZ'[int(np.argmax(np.abs(axis)))], 'offline_fused_screening':'PASS' if errors['offline_fused']<=5 else 'RECHECK','gyro_only_screening':'PASS' if errors['gyro_only']<=5 else 'RECHECK','gravity_tilt_screening':'PASS' if errors['gravity_vector_tilt']<=5 else 'RECHECK','overall_screening':'PASS' if max(errors.values())<=5 else 'RECHECK','limitations':'Nominal or measured physical reference; quiet is not proof of no motion. Offline fused estimate uses endpoint gravity anchors, so agreement with gravity tilt is not independent. No absolute heading or navigation accuracy claim. Threshold 5 degrees is preliminary.'}
    (out/'rotation_validation.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('journey',type=Path); p.add_argument('--reference-deg',type=float,default=90); p.add_argument('--start-window',nargs=2,type=float,default=(2,7)); p.add_argument('--end-window',nargs=2,type=float,default=(21,26)); args=p.parse_args()
    r=validate(args.journey,args.reference_deg,args.start_window,args.end_window); print(json.dumps(r,indent=2)); raise SystemExit(0 if r['overall_screening']=='PASS' else 1)
