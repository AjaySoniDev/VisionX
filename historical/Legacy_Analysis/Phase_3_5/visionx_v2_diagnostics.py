#!/usr/bin/env python3
"""Non-invasive VisionX-2 stationary diagnostic. Run beside visionx_v2_test.py."""
import argparse
import csv
import json
import math
import socket
import statistics as st
import time
from datetime import datetime
from pathlib import Path
from visionx_v2_test import packet


def diagnose(host, port, seconds, folder):
    folder.mkdir(parents=True, exist_ok=False)
    rows = []
    frames = missing = 0
    last_frame = None
    end = None
    failure = None
    with (folder / 'imu_raw.csv').open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['sample_id', 'pi_monotonic_ns', 'ax_m_s2', 'ay_m_s2', 'az_m_s2', 'gx_rad_s', 'gy_rad_s', 'gz_rad_s', 'batch_sequence'])
        try:
            with socket.create_connection((host, port), timeout=5) as sock:
                sock.settimeout(5)
                initial, _ = packet(sock)
                last_seq = initial['sequence']
                last_end = initial['imu_next_id']
                last_id = last_stamp = None
                start = time.monotonic()
                while time.monotonic() - start < seconds:
                    m, jpg = packet(sock)
                    if m['session'] != initial['session'] or m['sequence'] != last_seq + 1 or m['imu_first_expected_id'] != last_end:
                        raise RuntimeError('Transport discontinuity')
                    if m['camera_error']:
                        raise RuntimeError(m['camera_error'])
                    for r in m['imu']:
                        if last_id is not None and (r[0] <= last_id or r[1] <= last_stamp):
                            raise RuntimeError('Repeated/out-of-order IMU')
                        last_id, last_stamp = r[:2]
                        row = [*r, m['sequence']]
                        rows.append(row)
                        writer.writerow(row)
                    f.flush()
                    if jpg:
                        frame = m['camera']['frame_id']
                        if last_frame is not None and frame <= last_frame:
                            raise RuntimeError('Repeated/out-of-order camera frame')
                        last_frame = frame
                        frames += 1
                    last_seq, last_end = m['sequence'], m['imu_next_id']
                    missing += m['imu_missing']
                    end = m
        except (Exception, KeyboardInterrupt) as exc:
            failure = f'{type(exc).__name__}: {exc}'
    if len(rows) < 2 or end is None:
        print('Insufficient data:', failure, '| Partial raw data:', folder)
        return 1
    elapsed = (end['pi_sent_ns'] - initial['pi_sent_ns']) / 1e9
    dt = [None] + [(b[1]-a[1])/1e6 for a,b in zip(rows,rows[1:])]
    gyros = list(zip(*(r[5:8] for r in rows)))
    med = [st.median(a) for a in gyros]
    spikes = [[axis for axis in range(3) if abs(r[5+axis]-med[axis]) > .05] for r in rows]
    gap_indices = [i for i in range(1,len(rows)) if dt[i] > 20]
    spike_indices = [i for i,axes in enumerate(spikes) if axes]
    norms = [math.sqrt(sum(x*x for x in r[2:5])) for r in rows]
    baseline_norm = st.median(norms)
    hz, fps = len(rows)/elapsed, frames/elapsed
    errors = end['imu_read_errors'] - initial['imu_read_errors']
    transport = not failure and 95 <= hz <= 105 and 1.9 <= fps <= 2.1 and missing == 0 and errors == 0 and max(dt[1:]) <= 25
    stationary = not failure and not spike_indices
    summary = {
        'pi_elapsed_s': elapsed, 'imu_samples': len(rows), 'imu_hz': hz, 'camera_fps': fps,
        'missing_ids': missing, 'read_errors': errors, 'failure': failure,
        'interval_mean_ms': st.mean(dt[1:]), 'interval_max_ms': max(dt[1:]), 'interval_std_ms': st.pstdev(dt[1:]),
        'intervals_above_20_ms': len(gap_indices), 'raw_gyro_median': med,
        'raw_gyro_std': [st.pstdev(a) for a in gyros],
        'spikes_per_axis': [sum(a in axes for axes in spikes) for a in range(3)],
        'raw_accel_norm_median_m_s2': baseline_norm,
        'transport_and_timing': 'PASS' if transport else 'RECHECK',
        'stationary_gyro_threshold': 'PASS' if stationary else 'RECHECK'
    }
    (folder/'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    event_lines = []
    with (folder/'event_context.csv').open('w',newline='',encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['event_sample_id','event_type','relative_sample','sample_id','elapsed_s','interval_ms','ax','ay','az','gx','gy','gz','accel_norm','gyro_spike_axes'])
        for i in sorted(set(gap_indices + spike_indices)):
            kinds = ('gyro_spike ' if spikes[i] else '') + ('timing_gap' if i in gap_indices else '')
            kinds = kinds.strip()
            event_lines.append(f"ID {rows[i][0]} at {(rows[i][1]-rows[0][1])/1e9:.3f}s: {kinds}; axes={''.join('XYZ'[a] for a in spikes[i]) or '-'}; gyro={tuple(round(v,5) for v in rows[i][5:8])}; accel norm={norms[i]:.4f}; interval={dt[i]}")
            for j in range(max(0,i-5),min(len(rows),i+6)):
                r = rows[j]
                writer.writerow([rows[i][0],kinds,j-i,r[0],(r[1]-rows[0][1])/1e9,dt[j],*r[2:8],norms[j],''.join('XYZ'[a] for a in spikes[j])])
    print(json.dumps(summary,indent=2))
    print('\nEvent details:')
    print('\n'.join(event_lines[:30]) or 'None')
    if len(event_lines)>30: print('Additional events saved in event_context.csv')
    print('\nSaved:',folder.resolve())
    print('Host timestamps and successful poll IDs only; no hardware freshness or navigation accuracy claim.')
    return 0 if transport and stationary else 1


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--host', default='pi-zero.local')
    p.add_argument('--port', type=int, default=8766)
    p.add_argument('--seconds', type=float, default=300)
    p.add_argument('--out', type=Path, default=Path('visionx_diagnostic_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')))
    a = p.parse_args()
    if not math.isfinite(a.seconds) or a.seconds < 1:
        p.error('--seconds must be finite and >= 1')
    raise SystemExit(diagnose(a.host,a.port,a.seconds,a.out))
