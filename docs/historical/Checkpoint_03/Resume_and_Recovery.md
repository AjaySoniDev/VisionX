# Restart, replay and recovery

## A. Preserve the checkpoint
Extract the ZIP, open its top-level folder, and run `python verify_checkpoint.py`. Use a working copy for development. Do not edit the evidence or overwrite original outputs. Keep a separate backup of any newer local files. The snapshot is not a Pi disk image or live-device backup.

## B. Offline reproduction (no Pi required)
In Windows PowerShell, from the extracted checkpoint root:
```powershell
python -m pip install -r .\03_Laptop_Current\requirements.txt
python .\verify_checkpoint.py
Push-Location .\03_Laptop_Current
python test_orientation.py
python test_rotation.py
python test_linear_motion.py
python test_yaw.py
Pop-Location
python .\05_Reproducible_Analysis\replay_checkpoint.py --output ..\VisionX_Replay_03
```
The script verifies five raw datasets and replays original calculations, outputs to the requested separate location. It has no network access requirement. See `06_Validation/Replay_environment.json` for environment used in packaging. Dependency ranges are not a fully pinned lockfile; use the recorded versions if reproducing the exact environment. Float rounding across systems is possible. Test commands must return zero; scripts assert pass conditions. Replay is offline, not a live receiver.

## C. Resume live experiments (existing Pi install)
1. From a separate PowerShell terminal, `ssh ajay@pi-zero.local`.
2. Inside the Pi shell, run `cd ~/VisionX` then `.venv/bin/python visionx_server_v2.py`. If already running, do not launch a duplicate. Expected TCP port 8766. Leave shell open.
3. On laptop, from a working copy of `03_Laptop_Current`, install requirements if needed. `python visionx_v2_test.py --seconds 15` is optional transport test; close it before recording. Run `python -m notebook`.
4. For recorder/rotation, open `VisionX_Journey_Recorder.ipynb`; for linear experiments use `VisionX_Linear_Motion.ipynb`. Set host and physical experiment details accurately. Restart kernel after module changes. Preserve outputs and save notebooks separately for each trial.
5. Do not execute old tilt validator for yaw; use `validate_yaw.validate_yaw(journey, reference_deg=90.0, start_window=(2,7), end_window=(21,26))` only when those endpoints actually correspond to rest. For yaw 180, geometry is still unvalidated. Do not select windows by closeness to nominal reference. Record actual movement time and reference measurement.

## D. Restore Pi only if needed
Current server uses V2 unchanged and imports V1. The backup scripts in `02_Raspberry_Pi` are historical file copies, not verified against the currently running Pi. Do not run setup_fresh.sh on a healthy install or overwrite local changes. Back up `~/VisionX`, capture the live environment and hashes, then compare preserved source and follow historical recovery guide under `08_Previous_Checkpoint/VisionX_Checkpoint_02_Final/06_Recovery_and_Restoration/Runbook.md` before replacing anything. Use private network only. Pi OS, I2C camera interface, dependencies and calibration must be verified on physical device after any restoration.

## E. Where to continue
Use `01_Documentation/Engineering_Handover.md` as the project state. Keep the current fixed-window estimator as an unchanged baseline. Develop Phase 3.6 in a separate module/folder with tests, and validate on fresh data. Do not spend more time repeating nominal angles immediately. Pending: robust motion segmentation, physically justified endpoint constraints, confidence estimates, held-out movement validation, then visual embedding and route memory.
