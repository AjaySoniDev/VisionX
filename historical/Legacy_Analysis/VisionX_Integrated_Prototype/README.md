# VisionX / VXN RAMNet — integrated offline MVP

Based on Checkpoint 03 and Phase 3.6. Do not modify the immutable checkpoint. This package is a runnable controlled demonstration, not a validated RAMNet model or a production navigation system. No Pi changes. It uses the existing `visionx_server_v2.py`, TCP 8766, BMI270 calibrated on the laptop, nominal 100 Hz IMU and 2 FPS delivered camera JPEGs. The recorder and adaptive-motion module are copied from Phase 3.6 without modification.

## Setup (Windows PowerShell)

Extract the ZIP to Downloads. Open PowerShell in the extracted directory containing `VisionX_Integrated.ipynb`:

```powershell
cd "$env:USERPROFILE\Downloads\VisionX_Integrated_Prototype"
python -m pip install -r requirements.txt
python test_adaptive_motion.py
python test_route_memory.py
python -m notebook
```

The default `baseline` backend runs without downloading a pretrained model, using a normalized spatial intensity/color/gradient descriptor. For a learned embedding, optionally install compatible CPU PyTorch and TorchVision using the official selector: https://pytorch.org/get-started/locally/ . Try `python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu` and `python -c "import torch, torchvision; print(torch.__version__, torchvision.__version__)"`. On Windows ARM64 compatible wheels depend on Python architecture/version; if installation fails use the baseline and do not reinstall or change the Pi. Set `BACKEND = "efficientnet_b0"` in the first notebook cell before running it. The pretrained ImageNet-1K V1 weights download on first initialization; CPU inference uses 1280-dimensional pre-classifier vectors with official preprocessing. This optional path is implemented but not executed in the packaging environment. No model weights included. Do not mix backends between memory and query. If a backend fails, rebuild memory from the saved recordings with another backend.

## Start existing Pi server

In a separate PowerShell window: `ssh ajay@pi-zero.local`. At the Pi shell: `cd ~/VisionX` then `.venv/bin/python visionx_server_v2.py`. Keep that window open. If already serving, do not start a duplicate. On Windows: `Test-NetConnection pi-zero.local -Port 8766`. Run `python visionx_v2_test.py --seconds 15` only if transport needs checking; do not record in two clients simultaneously.

## One integrated experiment, two 40-second recordings

Place a rigid assembly on a table with a ruler and mark three reachable points A/B/C (e.g. 0/25/50 cm, use actual distances and cable slack). Camera fixed to the IMU platform; maintain heading. Aim at a well-lit textured scene whose view changes along the route. Do not obstruct the lens or place a camera against a blank wall. Use the return route by sliding the assembly in reverse on a table, **not walking backward** and not rotating the camera. Do not place near edges, strain cables or move powered wiring. Avoid moving furniture or changing lighting. Ground truth for this demo is physical waypoint observation; tape distances are not fed to matching.

Open `VisionX_Integrated.ipynb`, run each cell separately. Do not Run All. The first cell checks embedding dimensions. Run the outbound capture; the live text gives approximate elapsed seconds from sample count. Start a stopwatch or record a phone video at recording start, and note the actual stationary intervals with conservative boundaries. Suggested schedule (both directions): 0–8 s rest, 8–13 move, 13–22 rest, 22–27 move, 27–40 rest. At least 3 seconds initial rest is necessary, and 2 seconds per keyframe interval. The live clock is not hardware exposure time. Actual intervals, not the schedule, are used for analysis. The captured raw ZIP is saved immediately to Downloads. View the contact sheet; correct lighting before any necessary new capture.

Fill OUT_STOPS with three actual observed intervals (A/B/C). Set OUT_PHYSICAL_REST_CONFIRMED=True ONLY if each interval was independently observed at rest; otherwise False. Memory saves up to 5 quality-screened keyframes per waypoint, per-frame normalized embeddings, centroids, and conditional rest-to-rest IMU edges. At each leg only one detected candidate is allowed, both endpoints must be independently observed, and sensitivity must meet a heuristic gate. If gates fail no usable IMU distance is provided; the rest data is preserved. No nominal distance is used in estimation. Visual screening requires reasonable brightness/contrast/texture; these are heuristics, not robust blur or place recognition guarantees.

Return C→B→A with camera heading unchanged. Run the separate return recording cell. Enter Q1/Q2/Q3 observed intervals, set confirmation honestly, then run matching. Visual-only cosine similarity is compared with a score penalized by disagreement with conditional IMU leg lengths. Every waypoint remains a candidate; there is no forced reverse order. A prior is used only following an accepted match and only if all necessary map lengths and return lengths exist. Distance is scalar net displacement for short straight legs, not a global pose, orientation or visual odometry. If no prior available, explicit visual-only fallback. Low visual score or small margin produces AMBIGUOUS. The instruction is a suggested previous waypoint from ordered memory, not an autonomous steering command. At A, verify arrival physically.

Evaluate against actual observed return order AFTER matching. Aim for 3/3 accepted correct and at least one `imu_prior_used=true`, preferably two; if zero prior uses, only visual memory/backtracking is exercised. If ambiguous, do not force or tune gates to obtain a pass. Two recordings are an engineering demo, not an accuracy benchmark. Real-world reverse-facing views, repeated scenes, turns, dynamic illumination, continuous motion, metric fusion, route learning and real-time inference remain pending. Optional EfficientNet is generic ImageNet classification representation, not trained specifically on route recognition.

Run final evidence export even on error. Upload `VisionX_Integrated_run_*.zip` and the executed notebook saved with Ctrl+S. Two separate raw backups are also in Downloads. Archive contains raw camera/IMU, keyframes, embeddings, memory JSON, inertial analysis, similarity matrix, match decisions, observed truth, evaluation and source. If analysis failed, outputs may be partial.

## Verification

The included test script creates three distinct synthetic landmark patterns and synthetic IMU motions, checks both travel legs and three reverse matches, verifies fallback, ambiguity and dark-image rejection. Synthetic success does not establish physical hardware or visual navigation accuracy. The eight previous adaptive tests also pass. No network or Raspberry Pi was accessed from the packaging environment. Python notebook schema and syntax verified. Optional neural backend has not been exercised. All computation in this version is offline on the laptop. No GPS or cloud service required for baseline.
