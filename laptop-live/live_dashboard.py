"""Notebook dashboard. Acquisition and model processing run in separate threads.
The schedule is an instruction log, not proof of rest. No autonomous control.
"""
import asyncio, csv, io, json, math, queue, shutil, threading, time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
from PIL import Image
from route_memory import quality, dump
from online_dtw import OnlineMatcher, causal_feature
from journey_recorder import record


def uid(): return datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')

def schedule(direction):
    a,b,c=('A','B','C') if direction=='OUTBOUND' else ('C','B','A')
    return [(0,8,'HOLD',f'Remain still at {a}'),(8,13,'MOVE',f'Slide {a} to {b}'),(13,22,'HOLD',f'Remain still at {b}'),(22,27,'MOVE',f'Slide {b} to {c}'),(27,40,'HOLD',f'Remain still at {c}')]

def phase_at(direction,elapsed):
    return next((p for p in schedule(direction) if p[0]<=elapsed<p[1]),(40,40,'FINISH','Keep still until saving finishes'))

def build_reference(journey,embedder,path):
    j=Path(journey); s=json.loads((j/'summary.json').read_text()); imu=pd.read_csv(j/'imu.csv'); frames=pd.read_csv(j/'frames.csv')
    if s['screening']!='PASS' or len(imu)!=s['imu_samples'] or len(frames)!=s['camera_frames']: raise ValueError('Outward acquisition not valid for reference')
    ns=imu.pi_ns.to_numpy(np.int64); a=imu[['ax','ay','az']].to_numpy(); g=imu[['gx','gy','gz']].to_numpy()
    if not np.all(np.diff(ns)>0) or not np.all(np.diff(imu.sample_id)==1): raise ValueError('Reference timeline invalid')
    E=[]; T=[]; F=[]; V=[]; ids=[]; qc=[]
    for r in frames.itertuples():
        with Image.open(j/r.file) as img: rgb=img.convert('RGB'); q=quality(rgb)
        qc.append(dict(frame_id=int(r.frame_id),**q))
        if not q['pass_screen']: continue
        E.append(embedder(rgb)); T.append((int(r.pi_ns)-int(ns[0]))/1e9); f,v=causal_feature(ns,a,g,int(r.pi_ns));F.append(f);V.append(v);ids.append(r.frame_id)
    if len(E)<3: raise ValueError('Too few usable outward images')
    np.savez_compressed(path,embeddings=np.stack(E),time_s=T,imu_features=F,imu_window_valid=V,frame_id=ids,backend=embedder.backend)
    pd.DataFrame(qc).to_csv(Path(path).with_suffix('.quality.csv'),index=False)
    return len(E)

class GuidedRun:
    def __init__(self,root,embedder,host='pi-zero.local'):
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=False);self.embedder=embedder;self.host=host
        self.reference=self.root/'reference.npz'; self.outward=None; self.return_journey=None; self.task=None;self.stop=threading.Event()
        self.state={};self.lock=threading.Lock();self.ui=None; self.last_error=None
        for f in Path(__file__).parent.glob('*.py'):
            (self.root/'source').mkdir(exist_ok=True);shutil.copy2(f,self.root/'source'/f.name)
        for name in ('visionx_calibration.json','requirements.txt','README.md','VisionX_Live.ipynb'):
            f=Path(__file__).parent/name
            if f.exists():shutil.copy2(f,self.root/'source'/name)
    def update(self,**kw):
        with self.lock: self.state.update(kw)
    def snapshot(self):
        with self.lock: return dict(self.state)
    def dashboard(self):
        import ipywidgets as w
        from IPython.display import display
        self.out_btn=w.Button(description='1. Record outward',button_style='primary');self.ret_btn=w.Button(description='2. Record return',button_style='success',disabled=True);self.stop_btn=w.Button(description='Stop & save',button_style='danger',disabled=True)
        self.export_btn=w.Button(description='Export ZIP',disabled=True);self.head=w.HTML();self.preview=w.Image(format='jpeg',layout=w.Layout(width='480px',max_width='100%'));self.stats=w.HTML();self.nav=w.HTML();self.bar=w.FloatProgress(min=0,max=40,description='Recording',layout=w.Layout(width='95%'));self.log=w.HTML()
        self.out_btn.on_click(lambda _:self.start('OUTBOUND'));self.ret_btn.on_click(lambda _:self.start('RETURN'));self.stop_btn.on_click(lambda _:self.stop.set());self.export_btn.on_click(lambda _:self.export())
        display(w.VBox([w.HTML('<h2>VXN RAMNet • Guided live backtracking</h2><p>Keep camera direction unchanged. Instructions are scheduled, not automatic localization guidance.</p>'),w.HBox([self.out_btn,self.ret_btn,self.stop_btn,self.export_btn],layout=w.Layout(flex_flow='row wrap')),self.head,self.bar,w.HBox([self.preview,w.VBox([self.stats,self.nav])],layout=w.Layout(flex_flow='row wrap')),self.log]))
        self.head.value='<h3>Ready — place assembly at A, then press Record outward</h3>';self.ui=True
    def start(self,direction):
        if self.task and not self.task.done():return
        if direction=='RETURN' and not self.reference.exists():return
        self.stop.clear(); self.state={};self.last_error=None;self.task=asyncio.get_running_loop().create_task(self._run(direction))
    async def _run(self,direction):
        import html
        self.out_btn.disabled=self.ret_btn.disabled=self.export_btn.disabled=True;self.stop_btn.disabled=False;self.bar.value=0;self.shown=-1;self.preview.value=b'';self.nav.value='';self.stats.value='';self.log.value=''
        try:
            for i in range(5,0,-1):
                if self.stop.is_set(): return
                self.head.value=f'<div style="padding:16px;background:#394452;color:white"><h1>GET READY · {i}s</h1>Place device at {"A" if direction=="OUTBOUND" else "C"}. Keep still.</div>';await asyncio.sleep(1)
            self.update(stage='connecting'); worker=asyncio.create_task(asyncio.to_thread(self.acquire,direction));last_phase=None
            while not worker.done():
                s=self.snapshot();start=s.get('start');elapsed=max(0,time.monotonic()-start) if start else 0
                stage=s.get('stage');p=phase_at(direction,elapsed)
                label=p[2] if stage=='recording' else str(stage or 'connecting').upper();remaining=max(0,math.ceil(p[1]-elapsed)) if stage=='recording' else 0
                color='#166534' if label=='MOVE' else '#92400e' if label=='HOLD' else '#394452'
                self.head.value=f'<div style="padding:16px;background:{color};color:white"><h1 style="margin:0">{label} {remaining if stage=="recording" else ""}{"s" if stage=="recording" else ""}</h1><p style="font-size:20px;margin:8px 0">{html.escape(p[3] if stage=="recording" else "Keep still; processing or saving")}</p></div>'
                self.bar.value=min(40,elapsed)
                if stage=='recording' and p[2:]==last_phase:pass
                elif stage=='recording':
                    last_phase=p[2:]; self._event(direction,p,elapsed)
                    try:
                        import winsound
                        threading.Thread(target=lambda:winsound.Beep(850 if p[2]=='MOVE' else 550,180),daemon=True).start()
                    except ImportError:pass
                if s.get('jpg') and s.get('frame_count',0)!=getattr(self,'shown',-1):self.preview.value=s['jpg'];self.shown=s['frame_count']
                self.stats.value=f'<h3>Acquisition</h3>IMU: {s.get("imu_count",0)} samples · {s.get("hz",0):.1f} Hz<br>Camera: {s.get("frame_count",0)} frames · {s.get("fps",0):.2f} FPS<br>Inference skipped: {s.get("dropped",0)}'
                m=s.get('match'); age=time.monotonic()-s.get('match_received',0)
                if m and age<=1.5:
                    t=m.get('reference_time_s');self.nav.value=f'<h3>Live route match: {m["state"]}</h3>Stored outward time: {f"{t:.2f} s" if t is not None else "—"}<br>Candidate visual neighborhood: {html.escape(str(m.get("reference_neighborhood_s", "—")))} s<br>Visual similarity: {m.get("similarity",m.get("nearest_similarity",0)):.3f}<br>IMU weight: {m.get("imu_current_weight",0):.2f}<br>Not a metric position or arrival confirmation.'
                elif direction=='RETURN':self.nav.value='<h3>Live route match: WAIT / STALE</h3>Awaiting current evidence.'
                if self.stop.is_set():self.head.value='<h2>STOPPING — preserving recorded data</h2>'
                await asyncio.sleep(.15)
            result=await worker;self.head.value=f'<h2>{html.escape(result)}</h2>';self.log.value=f'<p>Saved under {html.escape(str(self.root))}</p>'
        except Exception as exc:
            self.last_error=repr(exc);self.head.value='<h2>RECHECK — '+html.escape(repr(exc))+'</h2>';self.log.value='Available raw data retained. Export before retry.'
        finally:
            self.stop_btn.disabled=True;self.out_btn.disabled=self.reference.exists();self.ret_btn.disabled=not self.reference.exists();self.export_btn.disabled=False
    def _event(self,direction,p,elapsed):
        with (self.root/f'{direction.lower()}_instructions.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(dict(host_monotonic_s=time.monotonic(),elapsed_host_s=elapsed,planned_start=p[0],planned_end=p[1],instruction=p[2],detail=p[3]))+'\n')
    def acquire(self,direction):
        attempt=self.root/f'{direction.lower()}_{uid()}';attempt.mkdir(); self.update(stage='connecting',dropped=0)
        ref=None
        if direction=='RETURN':
            with np.load(self.reference,allow_pickle=False) as z:
                if str(z['backend'])!=self.embedder.backend:raise ValueError('Reference backend mismatch')
                args=[z[k] for k in ('embeddings','time_s','imu_features','imu_window_valid')]
            ref=OnlineMatcher(*args);visual=OnlineMatcher(*args,weight=0)
        q=queue.Queue(maxsize=3); done=threading.Event();buf=deque(maxlen=300); cal=json.loads(Path(__file__).with_name('visionx_calibration.json').read_text());bias=np.asarray(cal['accelerometer_bias']);scale=np.asarray(cal['accelerometer_scale']);gb=np.asarray(cal['gyroscope_bias']);origin=None;first_frame=None;dropped=0
        def infer():
            if ref is None:return
            with (attempt/'live_matches.jsonl').open('w',encoding='utf-8') as log:
                while not(done.is_set() and q.empty()):
                    try:item=q.get(timeout=.1)
                    except queue.Empty:continue
                    stamp,jpg,f,v,received,fid=item;t0=time.perf_counter()
                    try:
                        with Image.open(io.BytesIO(jpg)) as im: rgb=im.convert('RGB');e=self.embedder(rgb) if quality(rgb)['pass_screen'] else None
                        m=ref.update(e,f,v,stamp);vm=visual.update(e,f,v,stamp)
                    except Exception as exc:
                        ref.reset();visual.reset();m=dict(state='UNKNOWN',reason=repr(exc),reference_time_s=None);vm=dict(m)
                    row=dict(frame_id=fid,query_time_s=stamp,host_received_s=received,inference_seconds=time.perf_counter()-t0,visual_only=vm,visual_imu=m)
                    log.write(json.dumps(row,allow_nan=False)+'\n');log.flush();self.update(match=m,match_received=received)
        thread=threading.Thread(target=infer,daemon=True);thread.start()
        def started(t): self.update(start=t,stage='recording')
        try:
            with (attempt/'packet_clock.jsonl').open('w',encoding='utf-8') as clocks:
                def observe(m,jpg,received,count,nframes):
                    nonlocal origin,first_frame,dropped
                    for row in m['imu']:
                        if origin is None:origin=row[1]
                        buf.append(row)
                    clocks.write(json.dumps(dict(sequence=m['sequence'],host_received_s=received,pi_sent_ns=m['pi_sent_ns'],frame_pi_ns=m['camera']['frame_extracted_ns'] if jpg else None))+'\n');clocks.flush()
                    if not buf:return
                    t=max(.001,(buf[-1][1]-origin)/1e9);data=dict(imu_count=count,frame_count=nframes,hz=(count-1)/t)
                    if jpg:
                        stamp=m['camera']['frame_extracted_ns'];fid=m['camera']['frame_id'];first_frame=stamp if first_frame is None else first_frame;data.update(jpg=jpg,fps=(nframes-1)*1e9/max(1,stamp-first_frame))
                        if ref is not None:
                            b=list(buf);ns=np.array([r[1] for r in b],np.int64);raw=np.asarray([r[2:] for r in b]);f,v=causal_feature(ns,(raw[:,:3]-bias)*scale,raw[:,3:]-gb,stamp)
                            if m['imu_missing'] or m['imu_read_errors']:v=False
                            item=((stamp-origin)/1e9,jpg,f,v,received,fid)
                            try:q.put_nowait(item)
                            except queue.Full:
                                try:q.get_nowait();dropped+=1
                                except queue.Empty:pass
                                try:q.put_nowait(item)
                                except queue.Full:dropped+=1
                    self.update(**data,dropped=dropped)
                j=record(seconds=40,host=self.host,root=attempt,calibration=Path(__file__).with_name('visionx_calibration.json'),on_start=started,on_packet=observe,stop_event=self.stop,verbose=False)
        finally:
            self.update(stage='saving');done.set();thread.join()
        summary=json.loads((j/'summary.json').read_text());dump(attempt/'live_summary.json',dict(journey=j.name,direction=direction,summary=summary,inference_dropped_frames=dropped,schedule=schedule(direction),limitations='Scheduled holds are not physical rest proof; host receive timestamps differ from Pi extraction timestamps.'))
        if direction=='OUTBOUND':
            self.outward=j
            if summary['screening']=='PASS' and not self.stop.is_set():
                self.update(stage='building visual memory'); n=build_reference(j,self.embedder,self.reference);return f'OUTWARD SAVED — {n} visual frames. Move device to C only if not already there; press Record return.'
        else:self.return_journey=j
        return f'{direction} SAVED — transport {summary["screening"]}; export evidence.'
    def export(self):
        p=shutil.make_archive(str(Path.home()/'Downloads'/f'VisionX_Live_{self.root.name}_{uid()}'),'zip',root_dir=self.root.parent,base_dir=self.root.name);self.log.value=f'<p>ZIP saved: {p}</p>';return p
