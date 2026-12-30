# Start, verify, replay, and recover

## 1. Protect the checkpoint
Extract the final ZIP once. In PowerShell enter the extracted `VisionX_Checkpoint_04_Final` directory. `python verify_checkpoint.py` checks hashes. Keep the extracted baseline immutable; copy `02_Runtime` to a separate work folder before executing live experiments. Running verification code can generate Python caches; the checker reports modified/missing listed files and can report extra files separately.

## 2. Raspberry Pi (existing server)
In Windows PowerShell:
```powershell
ssh ajay@pi-zero.local
```
In Pi terminal:
```bash
cd ~/VisionX
.venv/bin/python visionx_server_v2.py
```
Keep the terminal running. Port 8766; do not launch two servers. If Pi is already running this version, skip startup. Do not reinstall the OS or recalibrate just to use the checkpoint. `02_Runtime/Pi` contains the previous known source, not a live environment export. For clean recovery, consult the original November/Checkpoint 02 setup notes and review scripts before running them; V2 imports V1. Use private Wi-Fi. If error 10051 occurs, check both devices on same LAN, hostname resolution and `Test-NetConnection pi-zero.local -Port 8766` (Windows); on Pi check `hostname -I` and `ss -ltn | grep 8766`. Do not overwrite working device files without comparing hashes and making backup.

## 3. Windows laptop
From checkpoint root:
```powershell
Copy-Item -Recurse .\02_Runtime\Laptop "$env:USERPROFILE\Downloads\VisionX_CP04_Work" # choose a NEW directory
cd "$env:USERPROFILE\Downloads\VisionX_CP04_Work"
python -m pip install -r requirements.txt
python -c "import torch, torchvision, ipywidgets; print(torch.__version__,torchvision.__version__,ipywidgets.__version__)"
python test_adaptive_motion.py
python test_route_memory.py
python test_sequence_dtw.py
python test_online.py
python test_recorder_hooks.py
```
Use the Python environment that worked for the live run. The earlier recorded environment used Python 3.10.11 AMD64 on Windows, numpy 2.2.6, pandas 2.3.3, scipy 1.15.3, Pillow 10.4.0, torch 2.14.0, torchvision 0.27.0+cpu, notebook 7.5.3; this is an archived observed environment, not a verified cross-platform lockfile. PyTorch/TorchVision are optional for baseline but required for EfficientNet. Preserve cached pretrained weights; model weights themselves are not included. No need to reinstall a working environment. If model dependency fails, `baseline` is supported but not equivalent to the measured EfficientNet results. Do not mix memories across backends.

Optional short transport check (only with Pi on):
```powershell
python visionx_v2_test.py --seconds 15
python -m notebook
```
Open `VisionX_Live.ipynb`. Run configuration cell (HOST pi-zero.local, BACKEND efficientnet_b0), then `controller.dashboard()` only. Leave kernel idle while UI is recording. If widgets fail to display, verify ipywidgets and restart kernel before recording. Don't use Run All.

## 4. Guided live recording
Use A/B/C on a safe flat surface with distinguishable objects, good illumination, rigid camera/IMU and enough cable slack. Maintain heading during outward and return. Place device at A, click **Record outward**, follow automatic 5 s preparation and actual dashboard:
| Recording time | Action outward | Action return |
|---|---|---|
| 0–8 s | HOLD A | HOLD C |
| 8–13 s | MOVE A→B | MOVE C→B |
| 13–22 s | HOLD B | HOLD B |
| 22–27 s | MOVE B→C | MOVE B→A |
| 27–40 s | HOLD C | HOLD A |
When memory saved, click **Record return** while at C. Follow scheduled actions, not candidate localization as autonomous instructions. Press **Stop & save** if necessary; wait for cooperative stop/worker completion (socket timeout may delay it). Export ZIP after saving even if failed. Ctrl+S notebook. Save actual distance, independently observed arrival times, environmental notes and separate ground truth for future validation. Never assume scheduled holds prove rest. Output is stored in `live_runs/run_*` and exported to Downloads.

## 5. Offline replay without hardware
From checkpoint root with required numpy/pandas/scipy/matplotlib/Pillow installed:
```powershell
python .\04_Verification\reproduce_results.py --output ..\VisionX_CP04_Replay
```
This independently reconstructs waypoint cosine scores and all offline DTW paths/mappings from saved arrays, reruns causal online matcher on Phase 4.2 raw/embeddings, reconstructs live reference IMU features, and computes live log metrics. It does not rerun EfficientNet or recreate original live return decisions from unlogged embeddings. Use a new output directory. To regenerate EfficientNet embeddings from the original integrated run, from `02_Runtime/Laptop` (work copy) run `python sequence_dtw.py "<absolute path to archived VisionX_Integrated_run_20261202T161712_385135Z.zip>" --output <new folder> --backend efficientnet_b0`. Requires compatible torch and weights.

For prior numerical analyses, extract the exact `05_Historical/Original_Archives/VisionX_Checkpoint_03_2026-12-02.zip` into a separate directory. From its root run `python verify_checkpoint.py`, install its `03_Laptop_Current/requirements.txt` and `python 05_Reproducible_Analysis/replay_checkpoint.py --output <new folder>`. The curated copy of this legacy replay script is reference-only because it expects the original CP03 layout. Phase 3.6 / 4.1 / 4.2 original packages have their own README and notebook. Do not use older versions as current runtime.

## 6. Shutdown and next session
After live export, confirm archive exists and copy to an external backup. On Pi terminal stop server with Ctrl+C then `sudo shutdown -h now` if done. Remove power only after shutdown finishes. Keep Checkpoint 04 unchanged and start future development in a separate working copy. Read `Limitations_and_Roadmap.md` before changing matching thresholds.
