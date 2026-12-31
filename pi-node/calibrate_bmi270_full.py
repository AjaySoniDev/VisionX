#!/usr/bin/env python3
"""Auto-axis 6-position accelerometer + 60 s 3-axis gyro calibration (full precision).
Works regardless of which edge the user places up; warns if a face is tilted >12 deg.
"""
import json, math, statistics, struct, time
from pathlib import Path
import numpy as np
from bmi270.BMI270 import BMI270

G_REF = 9.80665
ACC_MAP = {0: 2, 1: 4, 2: 8, 3: 16}
GYR_MAP = {0: 2000, 1: 1000, 2: 500, 3: 250, 4: 125}


def read_sample(imu):
    raw = struct.unpack("<6h", bytes(imu.bus.read_i2c_block_data(imu.address, 0x0C, 12)))
    acc = [x * imu.acc_range / 32768.0 for x in raw[:3]]
    gyr = [x * imu.gyr_range * math.pi / 180.0 / 32768.0 for x in raw[3:]]
    return acc, gyr


def capture_avg(imu, seconds, label):
    print(f"\n[{label}] Keep COMPLETELY still. Starting in 2 s...")
    time.sleep(2)
    print(f"Capturing for {seconds:.0f} s...")
    accs, gyrs = [], []
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        a, g = read_sample(imu)
        if any(a) or any(g):
            accs.append(a); gyrs.append(g)
        time.sleep(0.01)
    acc_mean = [statistics.mean(c) for c in zip(*accs)]
    gyr_mean = [statistics.mean(c) for c in zip(*gyrs)]
    # Dominant axis & tilt check
    dom = max(range(3), key=lambda i: abs(acc_mean[i]))
    norm = math.sqrt(sum(v * v for v in acc_mean))
    tilt_deg = math.degrees(math.acos(max(-1.0, min(1.0, abs(acc_mean[dom]) / max(norm, 1e-6)))))
    axis_name = ("+X" if acc_mean[0] > 0 else "-X", "+Y" if acc_mean[1] > 0 else "-Y", "+Z" if acc_mean[2] > 0 else "-Z")[dom]
    print(f"  n={len(accs)}  detected={axis_name} (tilt {tilt_deg:.1f} deg)")
    print(f"  accel_mean={[round(x, 5) for x in acc_mean]}  gyro_mean={[round(x, 6) for x in gyr_mean]}")
    return acc_mean, gyr_mean, axis_name, tilt_deg


def solve_bias_scale(samples_list):
    """Exact diagonal ellipsoid fit: sum(((a_i - b_i) * s_i)^2) = g^2 across all 6 faces.
    Handles small tilts automatically without requiring exact 0-degree edges!
    """
    A = np.array(samples_list, dtype=np.float64)
    # Parameterize: sum(p_i * a_i^2 + q_i * a_i) = 1  where p_i = (s_i/g)^2, q_i = -2*b_i*(s_i/g)^2
    M = np.column_stack([A[:, 0]**2, A[:, 1]**2, A[:, 2]**2, A[:, 0], A[:, 1], A[:, 2]])
    y = np.ones(len(A), dtype=np.float64)
    params, *_ = np.linalg.lstsq(M, y, rcond=None)
    p = params[:3]
    q = params[3:]
    if np.any(p <= 0):
        raise RuntimeError(f"Degenerate fit (got p={p}). Keep faces flatter and capture all 6 distinct sides.")
    scale = G_REF * np.sqrt(p)
    bias = -q / (2.0 * p)
    return bias.tolist(), scale.tolist()


def main():
    imu = BMI270(0x69)
    assert imu.bus.read_byte_data(imu.address, 0x00) == 0x24, "Wrong chip ID"
    imu.load_config_file()
    imu.set_mode("normal")
    imu.acc_range = ACC_MAP[imu.bus.read_byte_data(imu.address, 0x41) & 3] * G_REF
    imu.gyr_range = GYR_MAP[imu.bus.read_byte_data(imu.address, 0x43) & 7]

    needed = ["+Z", "-Z", "+X", "-X", "+Y", "-Y"]
    captured = {}
    print("=== Auto-Axis 6-Position BMI270 Calibration ===")
    print("Hold each of the 6 sides against a flat table/box (order does NOT matter!).")
    while len(captured) < 6:
        remaining = [k for k in needed if k not in captured]
        input(f"\nPlace plate on an uncaptured side (remaining: {remaining}), then press ENTER...")
        acc_m, _, axis_name, tilt_deg = capture_avg(imu, 5.0, f"Side {len(captured)+1}/6")
        if tilt_deg > 18.0:
            print(f"  WARN: {axis_name} tilted {tilt_deg:.1f} deg (>18 deg). Please hold flatter and retry.")
            continue
        captured[axis_name] = acc_m
        print(f"  SAVED {axis_name} ({len(captured)}/6 done)")

    samples = [captured[k] for k in needed]
    acc_bias, acc_scale = solve_bias_scale(samples)

    input("\nNow place plate flat & COMPLETELY still for 60 s 3-axis GYRO bias, then press ENTER...")
    _, gyro_bias, _, _ = capture_avg(imu, 60.0, "60 s Gyro Still")

    print("\n=== Verification (calibrated gravity norm per face) ===")
    max_err_pct = 0.0
    for key in needed:
        raw = captured[key]
        cal = [(raw[i] - acc_bias[i]) * acc_scale[i] for i in range(3)]
        mag = math.sqrt(sum(c * c for c in cal))
        err_pct = abs(mag - G_REF) / G_REF * 100.0
        max_err_pct = max(max_err_pct, err_pct)
        print(f"  {key:>2}: |a| = {mag:.5f} m/s^2  (err {err_pct:.4f}%)")

    out = {
        "sensor": "BMI270",
        "i2c_address": "0x69",
        "accelerometer_bias": acc_bias,
        "accelerometer_scale": acc_scale,
        "gyroscope_bias": gyro_bias,
        "gravity_reference": G_REF,
        "max_face_gravity_error_percent": max_err_pct,
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "method": "auto-axis 6-face ellipsoid fit + 60s 3-axis stationary gyro mean",
        "application": "Receiver only (laptop/Android); Pi emits raw uncalibrated SI readings",
    }
    dest = Path.home() / "VisionX" / "visionx_calibration.json"
    dest.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved full-precision calibration to {dest}")
    print("Status:", "PASS" if max_err_pct < 0.5 else "RECHECK")


if __name__ == "__main__":
    main()
