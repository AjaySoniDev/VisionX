# VisionX — checkpoint · 2026-11-28

**Scope:** Raspberry Pi Zero 2 W, 7Semi BMI270 Nano and OV5647 CSI camera only. Camera delivery ~2 FPS over local Wi-Fi to Windows Jupyter. This checkpoint preserves the working `visionx-1` protocol and current 20 Hz target software IMU polling / one nearest sample per delivered frame. Calibration is applied on the laptop only. No ToF, ultrasonic, embeddings, navigation, 100 Hz upgrade or automatic service included.

## Files

| File | Purpose |
|---|---|
| `01_Engineering_Checkpoint.md` | Full sequence, measured results, decisions and remaining work |
| `02_Pi_Changes_and_Protocol.md` | Hardware, Pi environment, exact code changes, packet schema |
| `03_Runbook_and_Recovery.md` | Clean up, verify, restart, use Jupyter, recover |
| `VisionX_Final_Receiver.ipynb` | Final notebook, calibration, preview, end-to-end test |
| `VisionX_Final_Receiver.py` | Same notebook code with cell boundaries |
| `visionx_calibration.json` | Reconstructed calibration constants, rounded to reported precision |
| `pi/visionx_server.py` | Original server plus the two verified patches |
| `pi/verify_visionx.py` | New offline hardware verification script |
| `pi/finalize_checkpoint.sh` | Guarded cleanup of existing Pi installation |
| `pi/setup_fresh.sh` | Recovery installer for an empty project only |
| `SHA256SUMS.txt` | Integrity checksums for package contents |

## Start here

Read `03_Runbook_and_Recovery.md`. Stop the running receiver and server before cleanup. The cleanup script compares the existing server byte-for-byte with the reconstructed checkpoint and refuses to change the project if they differ. It runs a hardware test before removing named obsolete files. No backup of obsolete Pi files is made. Keep the checkpoint archive on the laptop.

## Evidence and limitations

Hardware results are user-reported from the live session, not independently measured by the author. The server is reconstructed from the uploaded original and the two subsequently executed patches. The updated verifier, cleanup script and notebook are new checkpoint deliverables; they must still pass on the actual hardware. The original full-precision calibration file, if already saved, is preferable to the included rounded reconstruction. The cleanup has not been executed remotely.
