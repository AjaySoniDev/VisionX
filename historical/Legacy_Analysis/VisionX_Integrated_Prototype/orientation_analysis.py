"""Offline orientation, rest-candidate detection and gravity compensation.
Uses calibrated SI columns; never calibrates twice. No ground truth fitting.
World +Z is up, horizontal heading arbitrary. Offline, noncausal.
"""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.ndimage import uniform_filter1d
from scipy.spatial.transform import Rotation, Slerp
from scipy.integrate import cumulative_trapezoid, trapezoid

def runs(mask):
    edges = np.flatnonzero(np.diff(np.r_[False, mask, False]))
    return [(int(i), int(j)) for i,j in zip(edges[::2], edges[1::2])]

def align(a, b):
    """Minimum rotation mapping unit a onto unit b."""
    a = a / np.linalg.norm(a)
    b = b / np.linalg.norm(b)
    c = np.cross(a,b)
    s = np.linalg.norm(c)
    d = np.clip(np.dot(a,b), -1., 1.)
    if s < 1e-12:
        if d > 0:
            return Rotation.identity()
        axis = np.eye(3)[np.argmin(np.abs(a))]
        axis = np.cross(a, axis)
        return Rotation.from_rotvec(np.pi * axis / np.linalg.norm(axis))
    return Rotation.from_rotvec(c/s * np.arctan2(s,d))

def analyse(df, initial_seconds=3.0, windows=()):
    ns = df.pi_ns.to_numpy(dtype=np.int64)
    t = (ns-ns[0])*1e-9
    a = df[["ax","ay","az"]].to_numpy(dtype=float)
    g = df[["gx","gy","gz"]].to_numpy(dtype=float)
    if len(t)<10 or not np.all(np.isfinite(np.c_[t,a,g])) or np.any(np.diff(t)<=0):
        raise ValueError("Insufficient, nonfinite or nonmonotonic samples")
    if "sample_id" in df and np.any(np.diff(df.sample_id.to_numpy(dtype=np.int64))!=1):
        raise ValueError("Sample ID gap; split into continuous segments first")
    dt=np.diff(t)
    if dt.max()>0.05:
        raise ValueError("Timestamp gap above 50 ms; split recording before integration")
    hz=1/np.median(dt)
    if not 80<=hz<=120:
        raise ValueError("Designed for VisionX nominal 100 Hz")
    initial=t<initial_seconds
    if initial_seconds<1 or initial.sum()<50 or t[-1]<=initial_seconds+1:
        raise ValueError("Need a known initial rest period and subsequent recording")
    bias=g[initial].mean(axis=0)
    gc=g-bias
    gref=np.linalg.norm(a[initial].mean(axis=0))
    if not 9.4<=gref<=10.2 or np.sqrt(np.mean(np.sum(gc[initial]**2,axis=1)))>0.015 or np.sqrt(np.mean(np.sum((a[initial]-a[initial].mean(axis=0))**2,axis=1)))>0.04:
        raise ValueError("Initial reference does not meet rest screening")
    # Centered, offline approximately half-second statistics.
    n=max(3,int(round(hz*0.5))//2*2+1)
    avg=uniform_filter1d(a,n,axis=0,mode="nearest")
    ar=np.sqrt(np.maximum(0,uniform_filter1d(np.sum(a*a,axis=1),n,mode="nearest")-np.sum(avg*avg,axis=1)))
    gr=np.sqrt(np.maximum(0,uniform_filter1d(np.sum(gc*gc,axis=1),n,mode="nearest")))
    normerr=np.abs(np.linalg.norm(avg,axis=1)-gref)
    quiet=(ar<0.04)&(gr<0.015)&(normerr<0.1)
    rest=np.zeros(len(t),bool)
    blocks=[]
    for i,j in runs(quiet):
        if t[j-1]-t[i]>=1.0:
            rest[i:j]=True
            blocks.append((i,j))
    if not blocks or min(t[blocks[0][1]-1], initial_seconds) - t[blocks[0][0]] < 1.0:
        raise ValueError("No usable initial quiet block overlapping verified initial reference")
    # Gyro integration maps body coordinates to arbitrary world coordinates.
    ori=align(a[initial].mean(axis=0),np.array([0.,0.,1.]))
    quats=[ori.as_quat()]
    for k in range(1,len(t)):
        ori=ori*Rotation.from_rotvec((gc[k]+gc[k-1])*0.5*dt[k-1])
        quats.append(ori.as_quat())
    gyro_ori=Rotation.from_quat(quats)
    ag=gyro_ori.apply(a)
    # Infer tilt correction only from quiet candidate blocks. Yaw is not observed.
    anchors=[]; corrections=[]
    for i,j in blocks:
        anchors.append(float((t[i]+t[j-1])/2))
        corrections.append(align(ag[i:j].mean(axis=0),np.array([0.,0.,1.])).as_quat())
    if len(anchors)==1:
        corr=Rotation.from_quat(np.repeat(np.array(corrections),len(t),axis=0))
    else:
        corr=Slerp(anchors,Rotation.from_quat(corrections))(np.clip(t,anchors[0],anchors[-1]))
    fused=corr*gyro_ori
    aw=fused.apply(a)
    lin=aw-np.array([0.,0.,gref])
    lin0=ag-np.array([0.,0.,gref])
    data=pd.DataFrame({"time_s":t,"sample_id":df.sample_id if "sample_id" in df else np.arange(len(t)),
                       "quiet_candidate":rest,"gyro_rms_rad_s":gr,"accel_variation_rms_m_s2":ar,
                       "accel_norm_error_m_s2":normerr})
    for k,name in enumerate("xyz"):
        data["linear_"+name+"_m_s2"]=lin[:,k]
        data["gyro_only_linear_"+name+"_m_s2"]=lin0[:,k]
    for k,name in enumerate("xyzw"):
        data["q_"+name]=fused.as_quat()[:,k]
    result={"sample_count":len(t),"duration_s":float(t[-1]),"median_poll_hz":float(hz),
            "max_interval_ms":float(dt.max()*1000),
            "initial_reference_s":initial_seconds,"residual_gyro_bias_rad_s":bias.tolist(),
            "measured_rest_gravity_m_s2":float(gref),
            "quiet_candidate_intervals_s":[[float(t[i]),float(t[j-1])] for i,j in blocks],
            "quiet_linear_rms_before_m_s2":float(np.sqrt(np.mean(np.sum(lin0[rest]**2,axis=1)))),
            "quiet_linear_rms_after_m_s2":float(np.sqrt(np.mean(np.sum(lin[rest]**2,axis=1)))),
            "maximum_relative_rotation_deg":float(np.rad2deg((fused[0].inv()*fused).magnitude().max())),
            "distance_estimates":[],"warning":"Quiet IMU is not proof of zero velocity; yaw unobservable; rest tilt anchors are offline assumptions. No distance accuracy claim."}
    for start,end in windows:
        if not t[0]<=start<end<=t[-1]:
            raise ValueError("Distance window outside recording")
        sel=(t>=start)&(t<=end)
        tt=t[sel]; aa=lin[sel]
        if len(tt)<3: raise ValueError("Distance window too short")
        v=cumulative_trapezoid(aa,tt,axis=0,initial=0)
        frac=(tt-tt[0])/(tt[-1]-tt[0])
        corrected=v-frac[:,None]*v[-1]
        pos=cumulative_trapezoid(corrected,tt,axis=0,initial=0)
        path=float(trapezoid(np.linalg.norm(corrected,axis=1),tt))
        result["distance_estimates"].append({"window_s":[start,end],"path_m":path,
            "net_displacement_m":float(np.linalg.norm(pos[-1])),
            "uncorrected_endpoint_speed_m_s":float(np.linalg.norm(v[-1])),
            "assumption":"zero speed at both window endpoints; constant acceleration-bias correction; not automatically verified"})
    return data,result

def save(path, output, initial_seconds=3.0, windows=()):
    data,result=analyse(pd.read_csv(path),initial_seconds,windows)
    output=Path(output)
    output.mkdir(parents=True,exist_ok=True)
    data.to_csv(output/"orientation_samples.csv",index=False)
    (output/"summary.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    return data,result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("imu_csv",type=Path)
    p.add_argument("--output",type=Path,default=Path("analysis_output"))
    p.add_argument("--initial-seconds",type=float,default=3.)
    p.add_argument("--window",type=float,nargs=2,action="append",default=[])
    args=p.parse_args()
    _,r=save(args.imu_csv,args.output,args.initial_seconds,args.window)
    print(json.dumps(r,indent=2))
