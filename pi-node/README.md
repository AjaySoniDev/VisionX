# Pi Node — Raspberry Pi Zero 2 W Runtime (V1 Verified)

Complete, verified runtime for the **VisionX V1** wearable belt node (`Raspberry Pi Zero 2 W Rev 1.0` + `OV5647` Camera V1.3 + `BMI270 Nano` at `I2C 0x69`).

> **Important:** `visionx_server_v2.py` imports helpers from `visionx_server.py`. Always keep both files together in the same directory.

## Verified Production Status (31 Dec 2026)
- **Hotspot (`VisionX-AP`):** Auto-starts **`VisionX-Belt`** WPA2 AP on **`192.168.4.1/24`** (no router or internet needed).
- **Auto-start (`visionx.service`):** `enabled` & `active` via `systemd`, clean `SIGTERM` stop verified.
- **Hardware IMU (`BMI270`):** `ACC_CONF 0xA8` (`100 Hz`, `±8g`), `GYR_CONF 0xA9` (`200 Hz`, `±2000 deg/s`), `0` zeros / `0` duplicate reads.
- **Full 3-axis calibration:** Saved to `../laptop-live/visionx_calibration.json` (`9.81831 m/s²`, **`0.119%` error** live; 3-axis residual gyro mean `[-0.001614, +0.000294, -0.000264] rad/s`).
- **Live AP Stream (`192.168.4.1:8766`):** `100.000 Hz` IMU, `2.000 FPS` `640×480` JPEG, `0` missing IDs, `0` read errors, `max dt 14.523 ms` → **`PASS`**.

## Files
- `visionx_server.py` — V1 protocol (`TCP 8765`), BMI270 init & `rpicam-vid` camera worker
- `visionx_server_v2.py` — **Hardened V2 server (`TCP 8766`)** with `SIGTERM`/`SIGINT` & clean accept-loop shutdown
- `check_imu_freshness.py` — Confirms `BMI270` hardware ODR registers & fresh consecutive reads
- `calibrate_bmi270_full.py` — Auto-axis 6-position accelerometer ellipsoid solver + 60 s 3-axis gyro calibration
- `verify_visionx.py` — Offline hardware sanity check
- `setup_fresh.sh` / `finalize_checkpoint.sh` — Recovery & cleanup scripts
- `Pi_Zero_2W_Setup_and_Verification_Guide.md` — Complete copy-paste setup, AP, `systemd`, OverlayFS & verification guide
- `requirements.txt` — Pi Python dependencies
