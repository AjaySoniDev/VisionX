"""VisionX-2 laptop recorder. One connection per journey, no silent reconnect."""
import bisect, csv, json, math, socket, time, statistics, shutil
from pathlib import Path
from datetime import datetime, timezone
from visionx_v2_test import packet


def record(seconds=60, host='pi-zero.local', port=8766, root='journeys', calibration='visionx_calibration.json', preview=None, on_start=None, on_packet=None, stop_event=None, verbose=True):
    if not math.isfinite(seconds) or seconds < 1: raise ValueError('seconds must be >= 1')
    cal = json.loads(Path(calibration).read_text())
    bias, scale, gyro_bias = (cal[k] for k in ('accelerometer_bias','accelerometer_scale','gyroscope_bias'))
    if not all(len(v)==3 and all(math.isfinite(x) for x in v) for v in (bias,scale,gyro_bias)) or min(scale)<=0: raise ValueError('Invalid calibration')
    out = Path(root)/datetime.now(timezone.utc).strftime('journey_%Y%m%dT%H%M%S_%fZ')
    (out/'images').mkdir(parents=True)
    shutil.copyfile(calibration,out/'calibration.json')
    info={'protocol':'visionx-2','host':host,'port':port,'requested_seconds':seconds,'clock':'pi_monotonic_ns','camera_timestamp':'JPEG extraction, not exposure','imu_timestamp':'host read completion, not hardware sample time','status':'recording','units':'m/s^2, rad/s','calibration':'(acc-bias)*scale; gyro-bias; raw SI preserved','started_utc':datetime.now(timezone.utc).isoformat()}
    def save():
        temp=out/'summary.tmp'; temp.write_text(json.dumps(info,indent=2)); temp.replace(out/'summary.json')
    save(); stamps=[]; ids=[]; frames=[]; missing=0; errors=0; last_seq=last_end=last_frame=last_frame_ns=None; first_sent=last_sent=None; session=None; reason=None; start=time.monotonic(); packet_count=0; preview_errors=0
    try:
        with (out/'imu.csv').open('w',newline='') as fi, (out/'frames.csv').open('w',newline='') as ff, (out/'packets.jsonl').open('w') as fp, socket.create_connection((host,port),timeout=5) as sock:
            iw=csv.writer(fi); fw=csv.writer(ff)
            iw.writerow(['sample_id','pi_ns','ax_raw','ay_raw','az_raw','gx_raw','gy_raw','gz_raw','ax','ay','az','gx','gy','gz'])
            fw.writerow(['frame_id','pi_ns','file','packet_sequence'])
            sock.settimeout(5); start=time.monotonic()
            if on_start is not None: on_start(start)
            while time.monotonic()-start<seconds and not (stop_event is not None and stop_event.is_set()):
                m,jpg=packet(sock); received=time.monotonic()
                if m['imu_units']!='m/s^2,rad/s': raise ValueError('Unexpected units')
                if session is None:
                    session=m['session']; first_sent=m['pi_sent_ns']; info['session']=session
                elif m['session']!=session or m['sequence']!=last_seq+1 or m['imu_first_expected_id']!=last_end or m['pi_sent_ns']<=last_sent: raise RuntimeError('Transport discontinuity')
                if m['camera_error']: raise RuntimeError(m['camera_error'])
                if m['imu_read_errors']<errors: raise RuntimeError('Read error counter reset')
                # Validate complete packet before writing it.
                prev_id=ids[-1] if ids else -1; prev_ns=stamps[-1] if stamps else -1
                for r in m['imu']:
                    if r[0]<=prev_id or not prev_ns<r[1]<=m['pi_sent_ns']: raise RuntimeError('Out-of-order IMU')
                    prev_id,prev_ns=r[:2]
                if jpg:
                    c=m['camera']; fid=c['frame_id']; ts=c['frame_extracted_ns']
                    if (last_frame is not None and (fid<=last_frame or ts<=last_frame_ns)) or ts>m['pi_sent_ns']: raise RuntimeError('Out-of-order frame')
                    if (c['width'],c['height'])!=(640,480): raise RuntimeError('Unexpected image dimensions')
                for r in m['imu']:
                    i,t,*v=r; iw.writerow([i,t,*v,*[(v[j]-bias[j])*scale[j] for j in range(3)],*[v[j+3]-gyro_bias[j] for j in range(3)]])
                    ids.append(i); stamps.append(t)
                if jpg:
                    path=f'images/{fid:09d}.jpg'; (out/path).write_bytes(jpg)
                    fw.writerow([fid,ts,path,m['sequence']]); frames.append((fid,ts,path)); last_frame,last_frame_ns=fid,ts
                fp.write(json.dumps({k:v for k,v in m.items() if k!='imu'})+'\n'); fi.flush(); ff.flush(); fp.flush()
                missing+=m['imu_missing']; errors=m['imu_read_errors']; last_seq=m['sequence']; last_end=m['imu_next_id']; last_sent=m['pi_sent_ns']; packet_count+=1
                if on_packet is not None: on_packet(m,jpg,received,len(stamps),len(frames))
                if jpg and preview is not None:
                    try: preview(jpg,len(stamps),len(frames))
                    except Exception: preview_errors+=1
        info['status']='interrupted' if stop_event is not None and stop_event.is_set() else 'completed'
        if info['status']=='interrupted': reason='User requested stop; partial data retained'
    except KeyboardInterrupt:
        info['status']='interrupted'; reason='User stopped recording; partial data retained'
    except Exception as exc:
        info['status']='failed'; reason=repr(exc)
    finally:
        dt=[(b-a)/1e6 for a,b in zip(stamps,stamps[1:])]
        span=(stamps[-1]-stamps[0])/1e9 if len(stamps)>1 else 0
        offsets=[]; unbracketed=0
        with (out/'alignment.csv').open('w',newline='') as f:
            w=csv.writer(f); w.writerow(['frame_id','frame_pi_ns','nearest_imu_id','nearest_imu_pi_ns','imu_minus_frame_ms','bracketed'])
            for fid,t,_ in frames:
                j=bisect.bisect_left(stamps,t); choices=[k for k in (j-1,j) if 0<=k<len(stamps)]
                if not choices: w.writerow([fid,t,'','','',False]); unbracketed+=1; continue
                k=min(choices,key=lambda k:abs(stamps[k]-t)); offset=(stamps[k]-t)/1e6; offsets.append(abs(offset)); bracketed=bool(stamps[0]<=t<=stamps[-1]); unbracketed+=not bracketed
                w.writerow([fid,t,ids[k],stamps[k],offset,bracketed])
        hz=(len(stamps)-1)/span if span else None
        fps=(len(frames)-1)*1e9/(frames[-1][1]-frames[0][1]) if len(frames)>1 else None
        info.update(reason=reason,imu_samples=len(stamps),camera_frames=len(frames),packets=packet_count,missing_imu_ids=missing,imu_read_errors=errors,imu_hz=hz,camera_fps=fps,imu_max_interval_ms=max(dt,default=None),imu_mean_interval_ms=statistics.mean(dt) if dt else None,intervals_above_20ms=sum(d>20 for d in dt),mean_abs_alignment_ms=statistics.mean(offsets) if offsets else None,max_abs_alignment_ms=max(offsets,default=None),unbracketed_frames=unbracketed,preview_errors=preview_errors,host_elapsed_s=time.monotonic()-start)
        info['screening']='PASS' if info['status']=='completed' and hz is not None and 95<=hz<=105 and fps is not None and 1.9<=fps<=2.1 and not missing and not errors and dt and max(dt)<=25 else 'RECHECK'
        save()
    if verbose: print(json.dumps(info,indent=2)); print('Saved:',out.resolve())
    return out
