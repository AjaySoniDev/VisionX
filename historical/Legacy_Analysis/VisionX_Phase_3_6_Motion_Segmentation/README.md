# VisionX Phase 3.6 — offline motion segmentation prototype

Based on Checkpoint 03. Keep the checkpoint unchanged. No Raspberry Pi server, calibration or original orientation algorithm changes. This package is a new laptop-side working copy.

## Windows
Extract this folder. In PowerShell, enter the folder containing this README:

    python -m pip install -r requirements.txt
    python test_adaptive_motion.py
    python -m notebook

Open VisionX_Adaptive_Motion.ipynb. Keep the existing V2 server running (ssh ajay@pi-zero.local; cd ~/VisionX; .venv/bin/python visionx_server_v2.py).

Record a fresh 30-second stationary control, then a separate fresh 30 cm trial and 50 cm trial. For each moving trial use a measured straight-line distance, stable platform and cable slack, at least five seconds rest at start and end. Move once, smoothly, between seconds 5 and 23. Record conservative physical rest intervals independently using a stopwatch or video; do not derive these from the computed angle or displacement. Enter reference_cm, stationary_control and observed rest intervals in the notebook. Leave intervals empty if uncertain. Run analysis and final ZIP cell; save notebook separately. Do not repeatedly tune thresholds or timing to the reference. The reference is used only for comparison.

## Offline reuse
    python adaptive_motion.py path/to/extracted/journey --output path/to/new/results --reference-cm 30

Use --rest START END (repeatable) only when independently observed. Without confirmation, estimates are conditional. Keep original data unchanged by using --output. Reports in replay_reports are exploratory, same-data regressions, not holdout accuracy. The 30 cm recording has two events, both retained; the main event estimates 29.008 cm and the early disturbance 0.140 cm. The conditional net across both is 29.035 cm. The 50 cm trial estimates 48.053 cm. The stationary trial has no detected activity, not a measured zero-distance output; the legacy 5 s drift diagnostic is retained.

## Algorithm and limitations
The existing orientation analysis provides sustained quiet candidates. Every complementary activity run is retained; fixed padding of 0.5 s (sensitivity 0.25 and 0.75 s) is used on both sides. Each endpoint must lie in a quiet candidate for +/-0.2 s. Integrate on actual sample times and apply constant acceleration bias correction to force the final velocity to zero, conditional on physical rest. Multiple or unbracketed events are flagged rather than silently dropped. The vector sum across segments is conditional. Quiet IMU cannot distinguish constant-velocity motion from rest; internal quiet periods may split a real motion. The detector is offline, uses future quiet anchors, and does not implement real-time ZUPT or a confidence model. No formal navigation accuracy or hardware testing of this new package is claimed.

27 synthetic checks passed (19 inherited + 8 new). Notebook schema and code compilation verified. Three archived trials replayed; physical validation on fresh recordings pending.
