# Pi Node — Raspberry Pi Zero 2 W Runtime

Contains the working V1 and V2 streaming server scripts, offline hardware verifier, and setup/recovery scripts recovered from `VisionX_Checkpoint_05`.

> **Important:** `visionx_server_v2.py` imports helpers from `visionx_server.py`. Always keep both files together in the same directory.

## Files
- `visionx_server.py` — V1 protocol (`TCP 8765`), BMI270 initialization, `rpicam-vid` camera worker
- `visionx_server_v2.py` — V2 protocol (`TCP 8766`): `100 Hz` host-polled IMU rows (50 rows/packet) + `2 FPS` `640×480` MJPEG JPEG
- `verify_visionx.py` — Offline hardware sanity check (stops streaming server first; checks BMI270 chip ID `0x24`, stationary gravity, camera JPEG markers)
- `setup_fresh.sh` / `finalize_checkpoint.sh` — Setup and checkpoint scripts
- `requirements.txt` — Pi Python dependencies

## Running on Pi Zero 2 W
```bash
cd ~/VisionX
.venv/bin/python visionx_server_v2.py
```

TCP transport is **unencrypted and unauthenticated** — use only on a trusted private Wi-Fi LAN / hotspot.
