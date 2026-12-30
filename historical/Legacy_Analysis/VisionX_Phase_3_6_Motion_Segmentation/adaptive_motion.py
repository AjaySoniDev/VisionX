"""Offline candidate activity segmentation and conditional rest-to-rest integration.
Uses frozen Phase 3.5 orientation/quiet thresholds. Reference distance never enters detector.
Quiet IMU can be constant-velocity motion; do not infer physical rest from quiet alone.
"""
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.integrate import cumulative_trapezoid, trapezoid
from orientation_analysis import analyse, runs

PADDINGS = (0.25, 0.5, 0.75)
PRIMARY_PADDING = 0.5
ENDPOINT_HALF_WINDOW = 0.2

def integrate(t, lin, lo, hi):
    ts=np.r_[lo,t[(t>lo)&(t<hi)],hi]
    aa=np.column_stack([np.interp(ts,t,lin[:,k]) for k in range(3)])
    v=cumulative_trapezoid(aa,ts,axis=0,initial=0)
    vc=v-(ts-lo)[:,None]*v[-1]/(hi-lo)
    p=cumulative_trapezoid(vc,ts,axis=0,initial=0)
    result=dict(window_s=[float(lo),float(hi)],net_cm=float(np.linalg.norm(p[-1])*100),
                vector_cm=(p[-1]*100).tolist(),path_cm=float(trapezoid(np.linalg.norm(vc,axis=1),ts)*100),
                peak_speed_m_s=float(np.linalg.norm(vc,axis=1).max()),
                uncorrected_endpoint_speed_m_s=float(np.linalg.norm(v[-1])))
    trajectory=pd.DataFrame(np.c_[ts,aa,v,vc,p],columns=['time_s']+[f'{prefix}_{axis}' for prefix in ['linear_accel','uncorrected_velocity','corrected_velocity','position'] for axis in 'xyz'])
    return result,trajectory

def endpoint_ok(t, quiet, at):
    lo,hi=at-ENDPOINT_HALF_WINDOW,at+ENDPOINT_HALF_WINDOW
    if lo<t[0] or hi>t[-1]: return False
    m=(t>=lo)&(t<=hi)
    return bool(m.sum()>=20 and quiet[m].all())

def evaluate(df, physical_rest_intervals=(), reference_cm=None, stationary_control=False):
    """Rest intervals are independently observed, in Pi elapsed seconds; not detector inputs."""
    data, orientation=analyse(df)
    t=data.time_s.to_numpy(); q=data.quiet_candidate.to_numpy(bool)
    lin=data[[f'linear_{k}_m_s2' for k in 'xyz']].to_numpy()
    intervals=[(float(a),float(b)) for a,b in physical_rest_intervals]
    if any(not np.isfinite([a,b]).all() or a>=b or a<0 or b>t[-1]+0.05 for a,b in intervals):
        raise ValueError('Invalid observed rest interval: use elapsed seconds within recording')
    if reference_cm is not None and (not np.isfinite(reference_cm) or reference_cm<0):
        raise ValueError('Reference distance must be finite and nonnegative')
    def physical(at):
        return any(a<=at-ENDPOINT_HALF_WINDOW and b>=at+ENDPOINT_HALF_WINDOW for a,b in intervals)
    segments=[]; tracks=[]
    for i,j in runs(~q):
        start,end=float(t[i]),float(t[j-1]); candidate={'activity_s':[start,end],'duration_s':end-start,'estimates':[]}
        for pad in PADDINGS:
            lo,hi=start-pad,end+pad
            item={'padding_s':pad,'window_s':[lo,hi],'endpoint_candidates_pass':endpoint_ok(t,q,lo) and endpoint_ok(t,q,hi)}
            if item['endpoint_candidates_pass']:
                values,track=integrate(t,lin,lo,hi); item.update(values)
                item['physical_endpoints_confirmed']=physical(lo) and physical(hi)
                if pad==PRIMARY_PADDING:
                    track.insert(0,'segment',len(segments)+1);tracks.append(track)
            candidate['estimates'].append(item)
        primary=candidate['estimates'][PADDINGS.index(PRIMARY_PADDING)]
        candidate['primary']=primary
        values=[x['net_cm'] for x in candidate['estimates'] if 'net_cm' in x]
        candidate['padding_spread_cm']=max(values)-min(values) if len(values)>=2 else None
        candidate['screening']='CONDITIONAL_ESTIMATE' if 'net_cm' in primary else 'RECHECK_UNBRACKETED'
        segments.append(candidate)
    # Include every event. Never select the largest event as the total journey.
    primary=[s['primary'] for s in segments]
    all_estimated=bool(segments) and all('net_cm' in x for x in primary)
    total_vector=np.sum([x['vector_cm'] for x in primary],axis=0) if all_estimated else None
    total_net=float(np.linalg.norm(total_vector)) if all_estimated else None
    physical_ok=all_estimated and all(x['physical_endpoints_confirmed'] for x in primary)
    status='NO_ACTIVITY_DETECTED' if not segments else 'RECHECK_UNBRACKETED' if not all_estimated else 'RECHECK_MULTIPLE_EVENTS' if len(segments)>1 else 'PRELIMINARY_COMPARISON' if physical_ok else 'CONDITIONAL_UNCONFIRMED_REST'
    if stationary_control and segments: status='RECHECK_ACTIVITY_IN_CONTROL'
    report=dict(status=status,orientation=orientation,physical_rest_intervals_s=intervals,stationary_control=bool(stationary_control),segments=segments,segment_count=len(segments),conditional_net_cm=total_net,conditional_vector_cm=total_vector.tolist() if all_estimated else None,conditional_path_cm=float(sum(x['path_cm'] for x in primary)) if all_estimated else None,all_candidate_endpoints_physically_confirmed=bool(physical_ok),reference_cm=reference_cm,nominal_absolute_error_cm=abs(total_net-reference_cm) if status=='PRELIMINARY_COMPARISON' and reference_cm is not None else None,
        limitations='Offline noncausal orientation and rest-to-rest endpoint correction. Quiet can be constant velocity; no-activity is not a measured zero distance. Multiple events remain separate; total is conditional and may be invalid. No distance tuning or real-time ZUPT. Reference is for comparison only.')
    if not segments:
        # Noise floor diagnostic is not a measured displacement of a stationary control.
        lo,hi=9.,14.
        if t[-1]>=hi: report['legacy_5s_noise_diagnostic']=integrate(t,lin,lo,hi)[0]
    return data,pd.concat(tracks,ignore_index=True) if tracks else pd.DataFrame(),report

def validate(journey, physical_rest_intervals=(), reference_cm=None, stationary_control=False, output=None):
    j=Path(journey); summary=json.loads((j/'summary.json').read_text());df=pd.read_csv(j/'imu.csv')
    if summary.get('screening')!='PASS' or summary.get('imu_samples')!=len(df): raise ValueError('Transport screening or sample count failed')
    data,track,report=evaluate(df,physical_rest_intervals,reference_cm,stationary_control)
    out=Path(output) if output else j/'adaptive_results';out.mkdir(parents=True,exist_ok=True)
    data.to_csv(out/'orientation_samples.csv',index=False);track.to_csv(out/'candidate_trajectories.csv',index=False)
    (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('journey',type=Path);p.add_argument('--output',type=Path);p.add_argument('--rest',nargs=2,action='append',type=float,default=[]);p.add_argument('--reference-cm',type=float);p.add_argument('--stationary-control',action='store_true');a=p.parse_args();print(json.dumps(validate(a.journey,a.rest,a.reference_cm,a.stationary_control,a.output),indent=2))
