"""Causal, bounded-history open-start/open-end DTW, not metric localization."""
from collections import deque
import numpy as np

SCALES=np.array([.35,.50]); ACT=np.array([.08,.12])

def causal_feature(ns, a, g, stamp):
    ns=np.asarray(ns,dtype=np.int64); a=np.asarray(a); g=np.asarray(g)
    lo=np.searchsorted(ns,stamp-500_000_000); hi=np.searchsorted(ns,stamp,side='right')
    x=ns[lo:hi]; aa=a[lo:hi]; gg=g[lo:hi]
    ok=bool(40<=len(x)<=60 and np.isfinite(aa).all() and np.isfinite(gg).all() and np.all(np.diff(x)>0) and np.max(np.diff(x))<=20_000_000 and x[0]<=stamp-450_000_000 and x[-1]>=stamp-30_000_000)
    if not ok: return np.zeros(2),False
    return np.array([np.sqrt(np.mean(np.sum(gg**2,axis=1))),np.sqrt(np.mean(np.sum((aa-aa.mean(axis=0))**2,axis=1)))]),True

def norm_rows(a):
    a=np.asarray(a,dtype=np.float32); n=np.linalg.norm(a,axis=-1,keepdims=True)
    if not np.isfinite(a).all() or np.any(n<1e-8): raise ValueError('Invalid embedding')
    return a/n

class OnlineMatcher:
    def __init__(self,embeddings,times,features,valid,weight=.10,history=6,max_step=3,floor=.50):
        # Reference input is chronological outward; reverse internally.
        self.emb=norm_rows(embeddings)[::-1]; self.t=np.asarray(times,float)[::-1]
        self.f=np.asarray(features,float)[::-1]; self.valid=np.asarray(valid,bool)[::-1]
        n=len(self.emb)
        if n<3 or self.emb.ndim!=2 or self.t.shape!=(n,) or self.f.shape!=(n,2) or self.valid.shape!=(n,) or not np.isfinite(self.t).all() or not np.all(np.diff(self.t)<0) or not np.isfinite(self.f).all(): raise ValueError('Invalid reference')
        if not 0<=weight<=.25 or history<2 or max_step<1: raise ValueError('Invalid configuration')
        self.weight=weight; self.history=deque(maxlen=history); self.max_step=max_step; self.floor=floor; self.last_time=None
    def reset(self): self.history.clear(); self.last_time=None
    def update(self,embedding,feature,valid,time_s):
        if not np.isfinite(time_s) or (self.last_time is not None and time_s<=self.last_time): raise ValueError('Nonmonotonic query')
        if self.last_time is not None and time_s-self.last_time>1.5: self.history.clear()
        self.last_time=float(time_s)
        if embedding is None:
            self.history.clear(); return dict(state='UNKNOWN',reason='image_quality',reference_time_s=None)
        sim=np.clip(self.emb@norm_rows(embedding),-1,1); nearest=int(np.argmax(sim)); visual=(1-sim)/2
        f=np.asarray(feature,float); valid=bool(valid and f.shape==(2,) and np.isfinite(f).all())
        gate=(self.valid & valid & np.any(np.maximum(self.f,f)>=ACT,axis=1)) if valid else np.zeros(len(sim),bool)
        diff=np.mean(np.abs(np.clip(self.f/SCALES,0,1)-np.clip(f/SCALES,0,1)),axis=1) if valid else np.zeros(len(sim))
        w=self.weight*gate; cost=(1-w)*visual+w*diff
        if sim[nearest]<self.floor:
            self.history.clear(); return dict(state='UNKNOWN',reason='weak_global_visual',reference_time_s=None,nearest_similarity=float(sim[nearest]),nearest_reference_time_s=float(self.t[nearest]))
        self.history.append((cost,sim,gate)); rows=list(self.history); d=rows[0][0].copy(); paths=np.arange(len(d))[None,:]
        # Free initial and final reference indices. Advance 0..max_step per new frame.
        # Small skip penalty discourages unrealistic jumps; bounded history permits relocalization.
        for c,_,_ in rows[1:]:
            opts=[]
            for k in range(min(self.max_step,len(d)-1)+1):
                v=np.full_like(d,np.inf); v[k:]=d[:len(d)-k] if k else d
                opts.append(v+(.015*abs(k-1)))
            best=np.argmin(opts,axis=0); prev=np.arange(len(d))-best
            d=np.min(opts,axis=0)+c; paths=np.vstack((paths[:,prev],np.arange(len(d))))
        idx=int(d.argmin()); path=paths[:,idx]; mean_sim=float(np.mean([r[1][j] for r,j in zip(rows,path)])); alt=np.abs(self.t-self.t[idx])>=3.0
        # Contiguous similar views are one visual neighborhood, not independent locations.
        # Expose its time range instead of claiming a precise timestamp.
        local=self.emb@self.emb[idx]>=.85
        left=right=idx
        while left>0 and local[left-1]:left-=1
        while right+1<len(local) and local[right+1]:right+=1
        alt[left:right+1]=False
        margin=float((np.min(d[alt])-d[idx])/len(rows)) if alt.any() else None
        span=float(self.t[left]-self.t[right])
        # Reject unsupported temporal matches; no forced endpoint, no automatic arrival.
        if len(rows)<3: state,reason='UNCERTAIN','warming_up'
        elif sim[idx]<self.floor or sim[nearest]-sim[idx]>.15 or mean_sim<self.floor: state,reason='UNCERTAIN','weak_sequence_visual'
        elif span>15 or not alt.any(): state,reason='UNCERTAIN','broad_visual_neighborhood'
        elif margin is not None and margin<.012: state,reason='UNCERTAIN','competing_sequence'
        else: state,reason='MATCHED','candidate_only'
        return dict(state=state,reason=reason,reference_time_s=float(self.t[idx]) if state=='MATCHED' else None,candidate_reference_time_s=float(self.t[idx]),candidate_reverse_index=idx,reference_neighborhood_s=[float(self.t[right]),float(self.t[left])],nearest_reference_time_s=float(self.t[nearest]),nearest_similarity=float(sim[nearest]),similarity=float(sim[idx]),mean_path_visual=mean_sim,sequence_cost=float(d[idx]/len(rows)),distinct_time_cost_margin=margin,history_frames=len(rows),imu_current_weight=float(w[idx]),imu_path_cells=int(sum(bool(r[2][j]) for r,j in zip(rows,path))) if self.weight else 0)
