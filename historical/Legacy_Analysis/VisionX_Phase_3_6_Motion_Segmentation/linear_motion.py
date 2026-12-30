"""Offline fixed-window motion estimation for controlled rest-to-rest trials.
No automatic zero-velocity detection or distance-based tuning. SI calibrated columns.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.integrate import cumulative_trapezoid, trapezoid
from scipy.spatial.transform import Rotation
from orientation_analysis import analyse

WINDOWS=((9.,14.),(9.5,13.5),(8.5,14.5))
REST=((7.,9.6),(13.4,17.))

def rms(v):
    return float(np.sqrt(np.mean(np.sum(v*v,axis=1))))

def estimate(df, confirmed_rest=False, reference_cm=None):
    data, orientation=analyse(df)
    t=data.time_s.to_numpy(); a=df[['ax','ay','az']].to_numpy(); g=df[['gx','gy','gz']].to_numpy()
    lin=data[[f'linear_{k}_m_s2' for k in 'xyz']].to_numpy()
    bias=np.array(orientation['residual_gyro_bias_rad_s'])
    if t[-1]<17: raise ValueError('Recording too short for prescribed windows')
    checks=[]
    for lo,hi in REST:
        m=(t>=lo)&(t<=hi); ar=rms(a[m]-a[m].mean(axis=0)); gr=rms(g[m]-bias); grav=float(np.linalg.norm(a[m].mean(axis=0)))
        checks.append(dict(window_s=[lo,hi],samples=int(m.sum()),gyro_rms_rad_s=gr,accel_variation_rms_m_s2=ar,gravity_m_s2=grav,linear_residual_rms_m_s2=rms(lin[m]),screening='PASS' if gr<=.015 and ar<=.04 and 9.4<=grav<=10.2 else 'RECHECK'))
    rest_ok=all(x['screening']=='PASS' for x in checks)
    results=[]; primary=None
    for lo,hi in WINDOWS:
        # Interpolate exact time boundaries using the original timestamp series.
        ts=np.r_[lo,t[(t>lo)&(t<hi)],hi]
        aa=np.column_stack([np.interp(ts,t,lin[:,k]) for k in range(3)])
        v=cumulative_trapezoid(aa,ts,axis=0,initial=0)
        drift=v[-1]/(hi-lo); vc=v-(ts-lo)[:,None]*drift
        p=cumulative_trapezoid(vc,ts,axis=0,initial=0)
        item=dict(window_s=[lo,hi],net_displacement_cm=float(np.linalg.norm(p[-1])*100),horizontal_displacement_cm=float(np.linalg.norm(p[-1,:2])*100),vertical_displacement_cm=float(p[-1,2]*100),path_cm=float(trapezoid(np.linalg.norm(vc,axis=1),ts)*100),uncorrected_endpoint_speed_m_s=float(np.linalg.norm(v[-1])),applied_constant_bias_m_s2=drift.tolist(),peak_corrected_speed_m_s=float(np.linalg.norm(vc,axis=1).max()))
        results.append(item)
        if primary is None:
            primary=pd.DataFrame(np.c_[ts,aa,v,vc,p],columns=['time_s']+[f'{prefix}_{axis}' for prefix in ['linear_accel','uncorrected_velocity','corrected_velocity','position'] for axis in 'xyz'])
    vals=[x['net_displacement_cm'] for x in results]
    q=Rotation.from_quat(data[['q_x','q_y','q_z','q_w']].to_numpy())
    m=(t>=8.5)&(t<=14.5)
    report=dict(orientation=orientation,endpoint_rest_checks=checks,physical_rest_confirmed=bool(confirmed_rest),endpoint_screening='PASS' if rest_ok else 'RECHECK',estimates_usable_for_preliminary_comparison=bool(rest_ok and confirmed_rest),primary=results[0],window_sensitivity=results[1:],net_estimate_range_cm=[min(vals),max(vals)],net_estimate_spread_cm=max(vals)-min(vals),max_relative_rotation_during_trial_deg=float(np.degrees((q[m][0].inv()*q[m]).magnitude().max())),reference_cm=reference_cm,limitations='Offline gravity anchors; quiet does not establish zero velocity; physical timing must confirm rest. Fixed windows, no automatic motion segmentation. Endpoint correction forces zero final velocity, not proof of accuracy. Estimates are not navigation accuracy.')
    if reference_cm is not None:
        ref=float(reference_cm)
        if not np.isfinite(ref) or ref<0: raise ValueError('Reference must be nonnegative')
        report['nominal_net_absolute_error_cm']=abs(vals[0]-ref)
        report['nominal_net_percentage_error']=abs(vals[0]-ref)/ref*100 if ref else None
    return data,primary,report

def validate(journey,confirmed_rest=False,reference_cm=None):
    journey=Path(journey); summary=json.loads((journey/'summary.json').read_text()); df=pd.read_csv(journey/'imu.csv')
    if summary.get('screening')!='PASS' or summary.get('imu_samples')!=len(df): raise ValueError('Transport screening or sample count failed; preserve this trial')
    data,primary,result=estimate(df,confirmed_rest,reference_cm)
    out=journey/'linear_results'; out.mkdir(exist_ok=True)
    data.to_csv(out/'orientation_samples.csv',index=False); primary.to_csv(out/'trajectory.csv',index=False)
    (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    return result
