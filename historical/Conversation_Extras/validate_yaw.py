"""VisionX Phase 3.3: short-duration relative yaw validation (not absolute heading)."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.spatial.transform import Rotation


def rest_metrics(a, g):
    avg = a.mean(axis=0)
    gravity = float(np.linalg.norm(avg))
    gyro_rms = float(np.sqrt(np.mean(np.sum((g-g.mean(axis=0))**2, axis=1))))
    accel_rms = float(np.sqrt(np.mean(np.sum((a-avg)**2, axis=1))))
    return {'gravity_m_s2': gravity, 'gyro_residual_rms_rad_s': gyro_rms,
            'accel_variation_rms_m_s2': accel_rms,
            'screening': 'PASS' if 9.4 <= gravity <= 10.2 and gyro_rms <= .015 and accel_rms <= .04 else 'RECHECK'}


def analyse_yaw(df, reference_deg=90., start_window=(2,7), end_window=(21,26)):
    if not np.isfinite(reference_deg) or not 0 < reference_deg <= 180:
        raise ValueError('Reference magnitude must be in (0, 180].')
    ns = df.pi_ns.to_numpy(dtype=np.int64)
    if len(ns) < 100 or np.any(np.diff(ns) <= 0):
        raise ValueError('Insufficient samples or nonmonotonic timestamps.')
    t = (ns-ns[0])*1e-9
    dt = np.diff(t)
    hz = float(1/np.median(dt))
    if not 80 <= hz <= 120 or dt.max() > .05:
        raise ValueError('Unexpected sample rate or timestamp gap.')
    if np.any(np.diff(df.sample_id.to_numpy(dtype=np.int64)) != 1):
        raise ValueError('Sample ID gap.')
    a = df[['ax','ay','az']].to_numpy(float)
    g = df[['gx','gy','gz']].to_numpy(float)
    if not np.isfinite(np.c_[a,g]).all():
        raise ValueError('Nonfinite IMU measurement.')
    a0,a1 = map(float,start_window); b0,b1 = map(float,end_window)
    if not 0 <= a0 < a1 < b0 < b1 <= t[-1] or min(a1-a0,b1-b0)<2:
        raise ValueError('Use disjoint stationary windows of at least two seconds.')
    initial=t<3.; s=(t>=a0)&(t<=a1); e=(t>=b0)&(t<=b1)
    if min(initial.sum(),s.sum(),e.sum())<100:
        raise ValueError('Insufficient rest samples.')
    rests={k:rest_metrics(a[m],g[m]) for k,m in [('initial_0_3s',initial),('start',s),('end',e)]}
    bias=g[initial].mean(axis=0)
    gc=g-bias
    ori=Rotation.identity(); qs=[ori.as_quat()]
    for i,d in enumerate(dt,1):
        ori=ori*Rotation.from_rotvec(.5*(gc[i]+gc[i-1])*d)
        qs.append(ori.as_quat())
    rotations=Rotation.from_quat(qs)
    rel=rotations[s].mean().inv()*rotations[e].mean()
    # Initial specific-force direction is upward at rest; relative rotation is in start body coordinates.
    up=a[s].mean(axis=0); up=up/np.linalg.norm(up)
    final_up=a[e].mean(axis=0); final_up=final_up/np.linalg.norm(final_up)
    tilt=float(np.degrees(np.arccos(np.clip(up@final_up,-1,1))))
    axis=np.eye(3)[np.argmin(np.abs(up))]
    u=axis-(axis@up)*up; u/=np.linalg.norm(u)
    v=rel.apply(u); v-= (v@up)*up
    if np.linalg.norm(v)<1e-8:
        raise ValueError('Heading projection degenerate; check for unintended tilt.')
    v/=np.linalg.norm(v)
    yaw=float(np.degrees(np.arctan2(up@np.cross(u,v),u@v)))
    error=abs(abs(yaw)-reference_deg)
    net=float(np.degrees(rel.magnitude()))
    axis_vec=rel.as_rotvec(); axis_alignment=float(abs(axis_vec@up)/np.linalg.norm(axis_vec)) if net>1e-8 else 0.
    relative_series=rotations[s].mean().inv()*rotations
    rotated_up=relative_series.apply(up)
    max_tilt=float(np.degrees(np.arccos(np.clip(rotated_up@up,-1,1))).max())
    rest_ok=all(x['screening']=='PASS' for x in rests.values())
    # Endpoint centered RMS alone cannot prove physical rest; also check residual endpoint angular rate.
    end_residual=float(np.sqrt(np.mean(np.sum(gc[e]**2,axis=1))))
    start_residual=float(np.sqrt(np.mean(np.sum(gc[s]**2,axis=1))))
    rest_ok=rest_ok and max(start_residual,end_residual)<=.015
    yaw_geometry_ok=tilt<=5 and axis_alignment>=.98 and max_tilt<=10
    return {'sample_count':len(df),'median_poll_hz':hz,'reference_yaw_magnitude_deg':reference_deg,
            'start_window_s':[a0,a1],'end_window_s':[b0,b1], 'rest_checks':rests,
            'start_residual_gyro_rms_rad_s':start_residual,'end_residual_gyro_rms_rad_s':end_residual,
            'residual_gyro_bias_rad_s':bias.tolist(),'signed_relative_yaw_deg':yaw,
            'estimated_yaw_magnitude_deg':abs(yaw),'nominal_absolute_error_deg':error,
            'net_quaternion_rotation_deg':net,'gravity_vector_change_deg':tilt,
            'rotation_axis_vertical_alignment':axis_alignment,'maximum_gyro_predicted_tilt_deg':max_tilt,
            'rest_screening':'PASS' if rest_ok else 'RECHECK',
            'yaw_geometry_screening':'PASS' if yaw_geometry_ok else 'RECHECK',
            'overall_screening':'PASS' if rest_ok and yaw_geometry_ok and error<=5 else 'RECHECK',
            'limitations':'Relative gyro heading only; no absolute yaw reference from gravity. Angle error assumes supplied physical reference. Rest and geometry thresholds are preliminary, not navigation accuracy. Uses calibrated SI values and software timestamps.'}


def validate_yaw(journey, reference_deg=90., start_window=(2,7), end_window=(21,26)):
    journey=Path(journey)
    summary=json.loads((journey/'summary.json').read_text(encoding='utf-8'))
    if summary.get('screening')!='PASS' or summary.get('status')!='completed':
        raise ValueError('Recording failed transport screening.')
    df=pd.read_csv(journey/'imu.csv')
    if len(df)!=summary.get('imu_samples'):
        raise ValueError('Sample count does not match summary.')
    result=analyse_yaw(df,reference_deg,start_window,end_window)
    out=journey/'yaw_results'; out.mkdir(exist_ok=True)
    (out/'yaw_validation.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('journey',type=Path); p.add_argument('--reference-deg',type=float,default=90.)
    args=p.parse_args(); print(json.dumps(validate_yaw(args.journey,args.reference_deg),indent=2))
