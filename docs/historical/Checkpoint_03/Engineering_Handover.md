# Engineering handover — Checkpoint 03

## 1. Project objective and status
VisionX / VXN RAMNet is a solo-built experimental GPS-independent visual-inertial navigation and route-memory system. Target: capture camera + IMU on low-power hardware, process offline on a laptop, build visual route memory and eventually backtrack. The current deliverable is acquisition, orientation and short-distance inertial feasibility. Visual embedding extraction, route memory, loop closure and navigation are not implemented. The name is not evidence of research novelty.

## 2. Hardware and acquisition
- Raspberry Pi Zero 2 W, Raspberry Pi OS Lite 64-bit, OV5647 5 MP CSI camera, Seven Semi BMI270 Nano IMU at I2C address 0x69; laptop receives data over Wi-Fi. ToF and ultrasonic sensors are available but not part of this pipeline.
- V1 TCP 8765, one IMU row/frame; V2 TCP 8766, nominal 100 Hz software polling, 50 readings per half-second batch, camera capture 5 FPS target, delivery 2 FPS, JPEG 640×480. Server V2 imports V1; keep both files together. Private LAN only (TCP unauthenticated/unencrypted).
- Data framing: two big-endian uint32 lengths followed by JSON and JPEG bytes. IMU rows [id, monotonic_ns, ax, ay, az, gx, gy, gz]. Host read-completion and JPEG extraction timestamps are not hardware sample or exposure timestamps. IMU IDs track successful reads, not necessarily unique hardware samples. Register configuration ACC_CONF 0xa8, GYR_CONF 0xa9. No Pi-side change since V2.
- Calibration retained: acceleration (a-bias)*scale, bias [0.03471592,-0.03866636,0.06733692] m/s², scale [0.99805068,0.99908531,0.99909140]; subtract gyro bias [0.00213053,0,0] rad/s on laptop. Values are rounded from reported calibration. Do not calibrate the already-calibrated CSV columns again. Original uncalibrated SI values retained in recordings. Independent gravity check 9.8295 vs 9.80665 m/s², ~0.233% reported error.
- Historical V1 300-second pass: 601 samples at 2 FPS, zero reported spikes; V2 300-second repeat: 30,000 samples, 100 Hz, 2 FPS, zero reported gaps/read errors/spikes, maximum interval 13.897 ms. Earlier V2 run retained as RECHECK (four Z gyro threshold violations). Full history in Checkpoint 02 engineering handover, original logs and prior packages.

## 3. Implementation chronology
| Phase | Change | State |
|---|---|---|
| Checkpoint 01 | Sensor initialization, camera and laptop connection, six-position calibration | Historical backup |
| Checkpoint 02 | V2 100 Hz streaming; synchronized recorder and evidence | Acquisition screening passed |
| 3.1 | Offline quaternion integration, gravity anchors, quiet detection, timestamp-based integration | Prototype |
| 3.2 | Tilt validation, independent gyro and gravity comparisons, rest screening | Preliminary tests |
| 3.3 | Fix initial quiet-block assumption: accept sustained quiet interval overlapping initial verified reference rather than require index zero | Replayed two-stage dataset |
| 3.4 | Dedicated relative yaw validator, geometry/rest screening | 90-degree reported PASS; pure 180 RECHECK |
| 3.5 | Fixed-window endpoint-corrected velocity/displacement, three windows, stationary control | Implementation complete, dynamic screening RECHECK |
| Checkpoint 03 | Preserve all available evidence and retrospective replay; add 4 yaw synthetic smoke checks and reproducibility tool | Packaged |
| 3.6 | Robust segmentation, confidence-aware endpoint confirmation and adaptive updates | Next; not implemented |

## 4. Orientation evidence
Offline orientation uses calibrated accelerometer/gyro, initial stationary gravity, residual gyro bias, quaternion integration and noncausal gravity anchors. Absolute yaw is unobservable from gravity alone. Quiet periods are candidates, not proof of zero speed. Agreement of gravity and fused tilt is not independent evidence, since fused estimates use gravity anchors.

| Trial | Nominal angle | Estimated angle | Evidence / screening |
|---|---:|---:|---|
| Blind tilt | ~75° | 76.722° fused | Executed notebook, physical reference approximately 75° disclosed later; originally nominal 90° RECHECK |
| Two-stage tilt first | ~90° | 87.294° fused | Raw replay, PASS all methods (gyro 85.020°) |
| Two-stage tilt second | ~90° | 90.112° fused | Raw replay, PASS all methods |
| Two-stage net tilt | ~180° | 176.941° fused | Fused PASS; gyro 174.528° means overall RECHECK |
| Horizontal yaw | ~90° | 90.049° magnitude | User-reported PASS; initial/final gravity angle 1.304° |
| Horizontal yaw original | ~180° | 165.083° | User-reported RECHECK; invalid start reference |
| Horizontal yaw corrected | ~180° | 175.987° | User-reported rest PASS, geometry RECHECK (6.394° gravity change; predicted tilt 7.681°) |

The last test had an imperfectly stable surface per user; preserve as mixed yaw/tilt rather than mark pure yaw passed. All reference angles are nominal, not metrologically calibrated. No absolute angular accuracy claim. Reported yaw sign can wrap near ±180°; do not infer direction changes from the sign alone.

## 5. Linear motion and gravity compensation
Original approximately 51 cm movement: multiple integration windows produced path estimates 54.866–121.284 cm and net estimates 53.810–119.212 cm. Earlier 48.2 cm reported estimate was not reproducible from saved calculation. This motivated controlled rest-to-rest tests.

Three new 30-second captures: 0, 30, 50 cm. Phase 3.5 integrates calibrated world-frame linear acceleration using actual timestamps; constant acceleration-bias correction constrains initial/final velocity to zero on the selected interval. Ground truth used only for error reporting. Original windows 9–14 s, 9.5–13.5 s, 8.5–14.5 s. Start/end rest screening separate; physical rest assumption supplied by user, not independently verified. Original primary 0 cm control 2.996 cm PASS endpoint screening (not a displacement accuracy pass); 30 cm 1.849 cm and 50 cm 30.123 cm both RECHECK. Motion began earlier than planned. Do not relabel these primary results as valid.

Retrospective replay selects the longest interior gap between quiet candidates; pads both ends by 0.5 s and compares 0.25/1 s. This is exploratory post-hoc reanalysis and does not implement a generally robust detector. The 30 cm trial also had brief activity at ~2.46–2.97 s excluded from main-motion analysis. The reference distance is not used in selection or integration. Physical endpoints remain unverified.

| Reference | Activity s | Exploratory net | Path | Nominal net error | Net spread (three paddings) |
|---|---|---:|---:|---:|---:|
| 30 cm | 6.270–8.350 | 29.008 cm | 30.491 cm | 0.992 cm (3.31%) | 0.831 cm |
| 50 cm | 6.505–10.120 | 48.053 cm | 50.675 cm | 1.947 cm (3.89%) | 2.898 cm |

Stationary gravity residual RMS before/after offline tilt correction: 0 cm 0.08085/0.05811; 30 cm 0.03970/0.01818; 50 cm 0.02945/0.02553 m/s². Improvement is evaluated on quiet candidates, not dynamic ground-truth acceleration. Centered window stationary drift replay at 2/3/4/5/6 s: 0.323/0.889/1.540/2.996/4.966 cm; differs from earlier chat's other unspecified window placement. This archive uses explicitly reproducible windows centered at 11.5 s. Drift grows with interval; zero final velocity is imposed, not independently measured.

## 6. Acquisition evidence and limitations
Five unique raw archives (15,000 IMU samples, 300 JPEGs) were replayed, with contiguous IDs, strictly increasing timestamps, no NaN cells, image counts and full image decoding verified. Saved transport summaries all PASS. Mean software alignment ranges 0.861–3.704 ms across these five; max individual sampling intervals 10.338–15.421 ms. Those are software association metrics, not exposure synchronization or sensor fidelity. No fresh live hardware access was performed. The median image brightness for 0/30/50 cm is 6.14/1.91/71.01 out of 255; lighting must improve for visual descriptors.

## 7. Evidence inventory and known gaps
- Raw available: original 51 cm dynamic, two-stage tilt, 0 cm, 30 cm, 50 cm. Original ZIPs preserved and extracted without changing raw files. Replay outputs separate.
- Executed recorder notebooks include initial 60-second stationary recorder, blind tilt, two-stage tilt, yaw recorder. The last contains old tilt-validator error, not a full yaw-validator execution. Full user-reported yaw output JSONs preserved separately. Raw 75°/90° yaw/180° yaw and full initial stationary archives unavailable here. Earlier failed tilt raw and executed notebook not located. Executed 51 cm and Phase 3.5 notebooks not supplied; Phase 3.5 archives contain saved reports, CSVs and images. Exact start/end reference and precision measurement uncertainty missing. Original device environment snapshot and exact current hashes unverified. Previous Checkpoint 02 has its own historical limitations.
- All old phase ZIPs and final Checkpoint 02 remain unchanged. Current sources are consolidated copies. New files: `test_yaw.py`, `replay_checkpoint.py`, checkpoint docs, verification, regenerated reports and figures. No algorithm thresholds relaxed, no production detector added, no Pi deployment attempted.

## 8. Recommended next phase
Phase 3.6: develop offline candidate segmentation with hysteresis, minimum rest duration, gap handling and multi-segment support; identify true rest by external evidence/known stop constraints, not quiet IMU alone. Reject ambiguous or truncated motion; retain rotation-only and stationary controls. Validate drift and displacement with held-out trials at varying movement times, durations and distances, plus constant-velocity, mixed tilt and repeated stops. Predeclare thresholds and endpoint policy, measure error distributions across repeats, avoid tuning on the same trial. Only then consider online ZUPT/filtering. Improve lighting, establish rigid camera/IMU extrinsic transform and timing; benchmark embeddings and sequential route memory later. Keep GPS-independent goal but do not equate relative heading/displacement to reliable navigation.
