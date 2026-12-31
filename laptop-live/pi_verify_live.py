#!/usr/bin/env python3
"""End-to-end live verification of VisionX Pi Zero 2 W belt node over its own AP.

Connect laptop Wi-Fi to VisionX-Belt (192.168.4.1), then run:
    python pi_verify_live.py --host 192.168.4.1 --seconds 15
"""
import argparse
import json
import math
import statistics
import time
from pathlib import Path

from visionx_v2_test import packet
import socket


def load_cal(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def apply_cal(row: list, cal: dict) -> tuple[list[float], list[float]]:
    ab = cal["accelerometer_bias"]
    asc = cal["accelerometer_scale"]
    gb = cal["gyroscope_bias"]
    acc = [(row[2 + i] - ab[i]) * asc[i] for i in range(3)]
    gyr = [row[5 + i] - gb[i] for i in range(3)]
    return acc, gyr


def run(host: str = "192.168.4.1", port: int = 8766, seconds: float = 15.0, cal_path: str = "visionx_calibration.json", save_jpg: str | None = None) -> bool:
    cal = load_cal(Path(cal_path))
    g_ref = float(cal.get("gravity_reference", 9.80665))
    stamps = []
    acc_norms = []
    gyr_cal = []
    frames = 0
    missing = 0
    last_frame = None
    last_id = None
    last_seq = None
    last_end = None
    session = None
    sample_jpg = None

    with socket.create_connection((host, port), timeout=6) as sock:
        sock.settimeout(6)
        init_m, init_jpg = packet(sock)
        if init_jpg:
            sample_jpg = init_jpg
        session = init_m["session"]
        last_seq = init_m["sequence"]
        last_end = init_m["imu_next_id"]
        init_errs = init_m["imu_read_errors"]
        pi_start = init_m["pi_sent_ns"]
        t0 = time.monotonic()

        while time.monotonic() - t0 < seconds:
            m, jpg = packet(sock)
            if m["session"] != session or m["sequence"] != last_seq + 1 or m["imu_first_expected_id"] != last_end:
                raise RuntimeError("Transport discontinuity detected")
            if m["camera_error"]:
                raise RuntimeError(f"Camera error from Pi: {m['camera_error']}")
            last_seq = m["sequence"]
            last_end = m["imu_next_id"]
            missing += m["imu_missing"]
            for r in m["imu"]:
                if (last_id is not None and r[0] <= last_id) or (stamps and r[1] <= stamps[-1]):
                    raise RuntimeError("Repeated or out-of-order IMU reading")
                last_id = r[0]
                stamps.append(r[1])
                a, g = apply_cal(r, cal)
                acc_norms.append(math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2]))
                gyr_cal.append(g)
            if jpg:
                fid = m["camera"]["frame_id"]
                if last_frame is not None and fid <= last_frame:
                    raise RuntimeError("Repeated or out-of-order camera frame")
                last_frame = fid
                frames += 1
                sample_jpg = jpg

    pi_elapsed = (m["pi_sent_ns"] - pi_start) / 1e9
    dt = [(b - a) / 1e6 for a, b in zip(stamps, stamps[1:])]
    hz = len(stamps) / pi_elapsed
    fps = frames / pi_elapsed
    errs = m["imu_read_errors"] - init_errs
    g_mean = statistics.mean(acc_norms)
    g_err_pct = abs(g_mean - g_ref) / g_ref * 100.0
    g_axes = list(zip(*gyr_cal))
    g_bias_res = [statistics.mean(a) for a in g_axes]
    g_std = [statistics.pstdev(a) for a in g_axes]

    if save_jpg and sample_jpg:
        Path(save_jpg).write_bytes(sample_jpg)
        print(f"Saved live snapshot: {save_jpg} ({len(sample_jpg)} bytes)")

    print(f"Host: {host}:{port} | Duration (Pi): {pi_elapsed:.2f} s")
    print(f"IMU samples: {len(stamps)} ({hz:.3f} Hz) | Camera frames: {frames} ({fps:.3f} FPS)")
    print(f"Missing IMU IDs: {missing} | Read errors: {errs} | Intervals > 20 ms: {sum(d > 20 for d in dt)} | Max dt: {max(dt):.3f} ms")
    print(f"Calibrated gravity mean: {g_mean:.5f} m/s^2 (err {g_err_pct:.3f}%)")
    print(f"Calibrated gyro mean (rad/s): {[round(x, 6) for x in g_bias_res]}")
    print(f"Calibrated gyro std  (rad/s): {[round(x, 6) for x in g_std]}")

    transport_ok = 95 <= hz <= 105 and 1.8 <= fps <= 2.2 and missing == 0 and errs == 0 and max(dt) <= 25
    cal_ok = g_err_pct < 1.5
    passed = transport_ok and cal_ok and sample_jpg is not None
    print(f"Transport check: {'PASS' if transport_ok else 'RECHECK'}")
    print(f"Calibration check: {'PASS' if cal_ok else 'RECHECK'} (stationary expected for tightest error)")
    print(f"OVERALL PI AP VERIFY: {'PASS' if passed else 'RECHECK'}")
    return passed


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="192.168.4.1")
    p.add_argument("--port", type=int, default=8766)
    p.add_argument("--seconds", type=float, default=15.0)
    p.add_argument("--cal", default="visionx_calibration.json")
    p.add_argument("--save-jpg", default=None)
    args = p.parse_args()
    raise SystemExit(0 if run(args.host, args.port, args.seconds, args.cal, args.save_jpg) else 1)
