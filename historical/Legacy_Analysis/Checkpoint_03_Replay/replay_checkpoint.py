"""Read-only replay of available raw evidence. Outputs go to a separate folder.
Retrospective largest quiet-gap selection is exploratory, not a production motion detector.
"""
import argparse, sys, json, shutil
from pathlib import Path
import numpy as np, pandas as pd
from scipy.integrate import cumulative_trapezoid, trapezoid
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'03_Laptop_Current'))
from linear_motion import estimate
from orientation_analysis import analyse
from validate_rotation import validate

def dump(p,d):p.write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8')
def integrate(data,lo,hi):
 t=data.time_s.to_numpy(); a=data[['linear_'+k+'_m_s2' for k in 'xyz']].to_numpy(); ts=np.r_[lo,t[(t>lo)&(t<hi)],hi]; aa=np.column_stack([np.interp(ts,t,a[:,k]) for k in range(3)]); v=cumulative_trapezoid(aa,ts,axis=0,initial=0); vc=v-(ts-lo)[:,None]*v[-1]/(hi-lo); p=cumulative_trapezoid(vc,ts,axis=0,initial=0)
 return dict(window_s=[lo,hi],net_cm=float(np.linalg.norm(p[-1])*100),path_cm=float(trapezoid(np.linalg.norm(vc,axis=1),ts)*100),vertical_cm=float(p[-1,2]*100),peak_speed_m_s=float(np.linalg.norm(vc,axis=1).max()),raw_end_speed_m_s=float(np.linalg.norm(v[-1])))

def main(out):
 out.mkdir(parents=True,exist_ok=True); base=ROOT/'04_Experimental_Evidence/Extracted'; inventory=[]; results=[]
 for j in sorted(base.iterdir()):
  s=json.loads((j/'summary.json').read_text()); df=pd.read_csv(j/'imu.csv'); ns=df.pi_ns.to_numpy(dtype=np.int64); ids=df.sample_id.to_numpy(); files=sorted((j/'images').glob('*')); brightness=[]; resolutions=set()
  for f in files:
   with Image.open(f) as im:
    im.load(); brightness.append(float(np.asarray(im.convert('L')).mean())); resolutions.add(im.size)
  assert len(df)==s['imu_samples'] and len(files)==s['camera_frames'] and np.all(np.diff(ids)==1) and np.all(np.diff(ns)>0) and not df.isna().any().any()
  inventory.append(dict(journey=j.name,samples=len(df),frames=len(files),max_interval_ms=float(np.diff(ns).max()/1e6),reported_transport=s['screening'],median_brightness=float(np.median(brightness)),resolutions=[list(x) for x in sorted(resolutions)],mean_abs_alignment_ms=s['mean_abs_alignment_ms']))
  if (j/'linear_results/summary.json').exists():
   saved=json.loads((j/'linear_results/summary.json').read_text()); ref=saved['reference_cm']; data,trajectory,report=estimate(df,saved['physical_rest_confirmed'],ref); delta=abs(report['primary']['net_displacement_cm']-saved['primary']['net_displacement_cm']); assert delta<1e-6
   trial=out/f'linear_{int(ref)}cm';trial.mkdir(exist_ok=True);dump(trial/'fixed_window_replay.json',report); data.to_csv(trial/'orientation_samples.csv',index=False); trajectory.to_csv(trial/'trajectory.csv',index=False)
   r={'reference_cm':ref,'journey':j.name,'fixed_cm':report['primary']['net_displacement_cm'],'fixed_replay_difference_cm':delta,'fixed_screening':report['endpoint_screening'],'quiet_intervals':report['orientation']['quiet_candidate_intervals_s'],'gravity_residual_before':report['orientation']['quiet_linear_rms_before_m_s2'],'gravity_residual_after':report['orientation']['quiet_linear_rms_after_m_s2']}
   if ref==0:
    r['stationary_duration_sensitivity']=[dict(duration_s=k,**integrate(data,11.5-k/2,11.5+k/2)) for k in range(2,7)]
   else:
    q=data.quiet_candidate.to_numpy(bool); t=data.time_s.to_numpy(); edges=np.flatnonzero(np.diff(np.r_[False,~q,False])); gaps=[(int(a),int(b)) for a,b in zip(edges[::2],edges[1::2]) if a>0 and b<len(t)]; a,b=max(gaps,key=lambda g:t[g[1]-1]-t[g[0]]); lo,hi=t[a],t[b-1]; r['candidate_activity_s']=[float(lo),float(hi)];r['exploratory_padding']=[dict(padding_s=pad,**integrate(data,lo-pad,hi+pad)) for pad in (.25,.5,1.)];r['warning']='Retrospective largest interior nonquiet gap; not verified zero velocity, not suitable for unseen data without validation. Reference not used in selection or integration. Exact sample boundaries can differ slightly from prior rounded-window estimates.'
   dump(trial/'exploratory_report.json',r);results.append(r)
  elif '091134' in j.name:
   dst=out/'two_stage_tilt';dst.mkdir(exist_ok=True)
   for name in ['imu.csv','summary.json']:shutil.copy2(j/name,dst/name)
   vals=[validate(dst,ref,start,end) for ref,start,end in [(90,(2,7),(15,19)),(90,(15,19),(23,27)),(180,(2,7),(23,27))]];dump(dst/'all_rotations.json',vals)
   (dst/'imu.csv').unlink();(dst/'summary.json').unlink()
  else:
   data,report=analyse(df,windows=((9,16),(9,18),(9,15)));d=out/'original_51cm';d.mkdir(exist_ok=True);dump(d/'orientation_report.json',report);data.to_csv(d/'orientation_samples.csv',index=False)
 dump(out/'raw_inventory.json',inventory);dump(out/'linear_comparison.json',sorted(results,key=lambda r:r['reference_cm']));print(f'PASS: {len(inventory)} raw datasets, {sum(x["samples"] for x in inventory)} samples, {sum(x["frames"] for x in inventory)} decoded images; three fixed-window reports reproduced.')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=ROOT/'05_Reproducible_Analysis/replay_outputs');main(p.parse_args().output)
