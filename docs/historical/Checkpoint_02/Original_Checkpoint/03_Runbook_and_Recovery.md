# 03 — Cleanup, restart and recovery runbook

## A. Clean up the existing verified Pi project

Unzip archive on Windows. In Jupyter, run `visionx.stop()` if the receiver exists. In the Pi server terminal press Ctrl+C, wait for shell prompt. Do not delete `~/VisionX` again: it is the verified working project.

In Windows PowerShell, change to the extracted checkpoint directory (adjust path to actual extraction location):

```powershell
cd "$env:USERPROFILE\Downloads\VisionX_Checkpoint_2026-11-28"
ssh ajay@pi-zero.local "mkdir -p /tmp/visionx-checkpoint-20261128"
scp .\pi\visionx_server.py .\pi\verify_visionx.py .\pi\finalize_checkpoint.sh ajay@pi-zero.local:/tmp/visionx-checkpoint-20261128/
ssh ajay@pi-zero.local
```

On Pi, place the IMU stationary on a nonconductive surface and run:

```bash
bash /tmp/visionx-checkpoint-20261128/finalize_checkpoint.sh
```

The script checks active processes, confirms exact server match, syntax and driver version, runs a 200-sample stationary burst diagnostic and nominal six-second JPEG check, installs updated verifier and removes only named obsolete test images, videos, scripts, cache directories and owned `/tmp/visionx_setup.sh`. It does not delete unknown files, `.venv`, server or OS settings. No backups of old files created. If it prints FAIL, stop; do not force deletion. A mismatch prints a diff and leaves the project unchanged. If successful expect `CHECKPOINT CLEANUP VERIFIED`, hashes and directory listing. Typical final project contents `.venv/`, `visionx_server.py`, `verify_visionx.py`; additional unknown files are deliberately preserved. After successful cleanup, optionally remove the separate staging directory:

```bash
rm -rf -- /tmp/visionx-checkpoint-20261128
```

## B. Start working server

```bash
cd ~/VisionX
.venv/bin/python visionx_server.py
```

Look for `Accelerometer range: +/-8g`, `Gyroscope range: +/-2000 deg/s`, `BMI270 hardware scaling configured correctly`, `READY: BMI270 + OV5647 ... target 2 FPS`. Keep terminal open. Reboot optional, not required for cleanup; after reboot reconnect and start manually.

## C. Final Jupyter notebook

Keep `VisionX_Final_Receiver.ipynb` and `visionx_calibration.json` together in notebook working directory. Prefer the original full-precision JSON from prior session if available; the supplied JSON contains displayed rounded values. Do not apply both calibration files. Open the final notebook, run receiver, calibration, preview and stationary test cells in order. Python packages: NumPy, Pillow, IPython (already used in session); if missing install into kernel via `%pip install numpy pillow`. The final stop cell is commented out deliberately. To stop explicitly run `visionx.stop()`; restart receiver cell when resuming. No need to reinstall Pi. If hostname doesn't resolve, use `hostname -I` on Pi and set `PI_HOST` to actual LAN IPv4. Use private Wi-Fi with client-to-client access. Never expose port 8765 externally.

Final notebook screening: 60 seconds default, or set `TEST_SECONDS=300` for longer test. At least 90% expected unique samples, FPS 1.9–2.1, no observed integrity counter increases, fresh connected data, <1% calibrated gravity error and no median deviations >0.05 rad/s. These are project screening thresholds, not certified accuracy. Test stationary only. Notebook retains only latest received packet and timing counters; it is not a recorder or navigation implementation.

## D. Repeat offline verification later

Stop notebook and Pi server first. Run `cd ~/VisionX && .venv/bin/python verify_visionx.py` while IMU still. Checks chip, range, 200 burst samples, nominal gravity, spikes, camera JPEG marker pairs. It does not verify decoded image quality or Wi-Fi delivery; use notebook for that.

## E. Recover from an empty project (only if needed)

Do not run this on the current nonempty project. Ensure OS, I²C, SSH and camera tools working. Copy `pi/` checkpoint files to a separate staging directory via SCP (include setup_fresh.sh). Run `bash /tmp/visionx-checkpoint-20261128/setup_fresh.sh` if staged there. It refuses a nonempty project; installs base packages and BMI270 0.4.3, copies server/verifier, runs offline check. Start manually as in B. No automatic reboot or service. Keep laptop calibration JSON with notebook. If the OS itself is lost, refer to the original October handover for flashing and I²C enablement, then use this checkpoint, not the obsolete ToF pipeline.

## F. Record acceptance

Save terminal cleanup output, offline verification, and final notebook test results. Mark actual cleanup and final notebook runtime verified only after these succeed on physical devices. The checkpoint artifact tests are local static/simulated checks only.
