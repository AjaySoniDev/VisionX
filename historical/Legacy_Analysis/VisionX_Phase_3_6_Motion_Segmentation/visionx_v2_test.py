#!/usr/bin/env python3
"""Single-connection transport benchmark; no automatic reconnection or calibration."""
import argparse, json, math, socket, statistics, struct, time


def exact(sock,n):
    buf=bytearray()
    while len(buf)<n:
        part=sock.recv(n-len(buf))
        if not part: raise ConnectionError('Server disconnected')
        buf.extend(part)
    return bytes(buf)


def packet(sock):
    a,b=struct.unpack('!II',exact(sock,8))
    if not 0<a<=2_000_000 or not 0<=b<=2_000_000: raise ValueError('Invalid packet size')
    m=json.loads(exact(sock,a)); jpg=exact(sock,b)
    if m['protocol']!='visionx-2' or m['calibrated'] is not False or m['clock']!='pi_monotonic_ns': raise ValueError('Protocol mismatch')
    if bool(jpg)!=bool(m['camera']) or (jpg and not (jpg.startswith(b'\xff\xd8') and jpg.endswith(b'\xff\xd9'))): raise ValueError('Invalid JPEG')
    for r in m['imu']:
        if len(r)!=8 or not all(type(x) is int for x in r[:2]) or not all(isinstance(x,(int,float)) and math.isfinite(x) for x in r[2:]): raise ValueError('Invalid IMU row')
    ids=[r[0] for r in m['imu']]
    expected=m['imu_first_expected_id']+m['imu_missing']
    if m['imu_missing']<0 or ids!=list(range(expected,m['imu_next_id'])): raise ValueError('Inconsistent IMU IDs')
    return m,jpg


def run(host='pi-zero.local',seconds=60,port=8766):
    stamps=[]; gyros=[]; frames=missing=0; last_frame=None; last_id=None; last_seq=None; last_end=None; session=None
    with socket.create_connection((host,port),timeout=5) as sock:
        sock.settimeout(5)
        initial,_=packet(sock)
        start=time.monotonic(); last_seq=initial['sequence']; last_end=initial['imu_next_id']; session=initial['session']; initial_errors=initial['imu_read_errors']
        pi_start=initial['pi_sent_ns']
        while time.monotonic()-start<seconds:
            m,jpg=packet(sock)
            if m['session']!=session or m['sequence']!=last_seq+1 or m['imu_first_expected_id']!=last_end: raise RuntimeError('Transport discontinuity')
            if m['camera_error']: raise RuntimeError(m['camera_error'])
            last_seq=m['sequence']; last_end=m['imu_next_id']; missing+=m['imu_missing']
            for r in m['imu']:
                if (last_id is not None and r[0]<=last_id) or (stamps and r[1]<=stamps[-1]): raise RuntimeError('Repeated/out-of-order IMU')
                last_id=r[0]; stamps.append(r[1]); gyros.append(r[5:8])
            if jpg:
                frame=m['camera']['frame_id']
                if last_frame is not None and frame<=last_frame: raise RuntimeError('Repeated/out-of-order camera frame')
                last_frame=frame; frames+=1
        elapsed=time.monotonic()-start
    pi_elapsed=(m['pi_sent_ns']-pi_start)/1e9
    if len(stamps)<2 or pi_elapsed<=0: raise RuntimeError('Insufficient IMU data')
    dt=[(b-a)/1e6 for a,b in zip(stamps,stamps[1:])]
    axes=list(zip(*gyros)); med=[statistics.median(a) for a in axes]
    spikes=[sum(abs(v-b)>.05 for v in a) for a,b in zip(axes,med)]
    errors=m['imu_read_errors']-initial_errors
    hz=len(stamps)/pi_elapsed; fps=frames/pi_elapsed
    print('Laptop elapsed seconds:',round(elapsed,3),'Pi interval seconds:',round(pi_elapsed,3))
    print('IMU samples:',len(stamps),'Delivered IMU Hz:',round(hz,3),'Delivered camera FPS:',round(fps,3))
    print('Missing IMU IDs:',missing,'IMU read errors:',errors)
    print('IMU interval mean/max/std ms:',round(statistics.mean(dt),3),round(max(dt),3),round(statistics.pstdev(dt),3))
    print('Intervals above 20 ms:',sum(d>20 for d in dt))
    print('Raw gyro mean:',[statistics.mean(a) for a in axes])
    print('Raw gyro std:',[statistics.pstdev(a) for a in axes],'Spikes per axis:',spikes)
    passed=95<=hz<=105 and 1.9<=fps<=2.1 and missing==0 and errors==0 and max(dt)<=25 and not any(spikes)
    print('Transport screening:', 'PASS' if passed else 'RECHECK')
    print('Host polling only; does not prove fresh hardware samples or navigation accuracy.')
    return passed

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--host',default='pi-zero.local'); p.add_argument('--seconds',type=float,default=60); p.add_argument('--port',type=int,default=8766); a=p.parse_args()
    if a.seconds<1: p.error('--seconds must be at least 1')
    raise SystemExit(0 if run(a.host,a.seconds,a.port) else 1)
