# Engineering handover — VisionX / VXN RAMNet

## Objective and scope
Solo experimental GPS-independent route memory and reverse-route retrieval using a low-power acquisition node and a more capable laptop. Final checkpoint freezes the first operational same-heading guided live prototype. It is not metric visual-inertial odometry, SLAM, absolute localization, obstacle avoidance, or autonomous control. The VXN RAMNet name denotes the project; no novelty or patent claim is established.

![Architecture](../06_Diagrams/architecture.png)

## Hardware and protocol
Raspberry Pi Zero 2 W, Raspberry Pi OS Lite 64-bit; OV5647 5 MP CSI camera; Seven Semi BMI270 Nano at I2C 0x69; laptop Windows PowerShell and Jupyter (Snapdragon X Plus). ToF and ultrasonic available historically but not used in this checkpoint. Use 3.3 V-compatible I2C and stable supply; preserve the existing rigid camera/IMU assembly. See original Checkpoint 02/03 for setup and hardware wiring. V1 TCP 8765 (one sample/frame); V2 TCP 8766 with 50 host-polled IMU rows per nominal half-second packet and JPEG delivery at 2 FPS (camera acquisition target 5 FPS). `visionx_server_v2.py` imports V1, so keep both together. Two big-endian uint32 lengths followed by JSON then JPEG. IMU row `[sample_id,pi_monotonic_ns,ax,ay,az,gx,gy,gz]` in m/s², rad/s; packet metadata tracks expected IDs, gaps, read errors, camera metadata and session. TCP is unencrypted and unauthenticated; private LAN only. Pi emits scaled uncalibrated SI readings; laptop applies calibration once. No Pi changes made in Checkpoint 04.

## Calibration and timestamps
Acceleration `(raw-bias)*scale`, bias [0.03471592,-0.03866636,0.06733692], scale [0.99805068,0.99908531,0.99909140]; gyro subtract [0.00213053,0,0] rad/s. Constants rounded to historical reported precision. Both raw and calibrated axes are preserved, and recalculation across nonempty journeys agrees to floating-point precision. ACC_CONF 0xa8 / GYR_CONF 0xa9 (historical configured 100 Hz accel / 200 Hz gyro); 100 Hz is software polling, not hardware sample timestamps. Host read completion and JPEG extraction share Pi monotonic clock; host receive and dashboard schedule are a separate clock. Nearest IMU association is not hardware synchronization.

## Development history
| Stage | Implemented | Key evidence |
|---|---|---|
| Checkpoint 01 | V1 initialization, camera, BMI270 calibration | Original November 28 checkpoint |
| Checkpoint 02 | V2 high-rate poll, 300 s checks, raw recorder | CP02 final archive, 60 s + 30 s journeys |
| Phase 3.1–3.4 | Quaternion integration, gravity anchors, tilt and yaw validation, quiet-block correction | CP03 archives and notebook errors; raw two-stage tilt; reported yaw |
| Phase 3.5 | Fixed-window gravity compensation/endpoint-corrected velocity/displacement | Raw 0,30,50 cm trials; timing failure and reanalysis |
| Phase 3.6 | Adaptive quiet-candidate segmentation, separate events, conditional integration | Original phase package and replay |
| Phase 4.1 | Pretrained EfficientNet-B0 keyframes/centroids, waypoint memory, conditional scalar-distance prior | Separate outward/return, 3/3 matches, visual fallback |
| Phase 4.2 | Continuous frame embeddings, centered IMU activity features, closed-end DTW comparison | 80×80 similarity, three reproducible alignments |
| Phase 4.3 | Guided dashboard, acquisition/inference separation, causal features, bounded-history open-ended matcher | Live run with 74/80 accepted candidates, 0 dropped inference frames |
| Checkpoint 04 | Consolidation, source inventory, independent computations and tests | This archive |

## Code map and interfaces
| Module | Responsibility / inputs / outputs |
|---|---|
| Pi `visionx_server.py` | BMI270 and camera initialization, older V1 receiver protocol, helper methods imported by V2 |
| Pi `visionx_server_v2.py` | Host-poll sensor loop + camera JPEG capture, batch stream, TCP 8766 |
| `visionx_v2_test.py` | `exact`, `packet`, `run`; validates binary framing, lengths and metadata, short live transport check |
| `journey_recorder.py` | `record(seconds,host,port,root,calibration,preview,on_start,on_packet,stop_event,verbose)`; records raw/calibrated rows, JPEG, packet metadata, summary, alignment. Single connection, no silent reconnect. Stops/errors preserve partial data. |
| `orientation_analysis.py` | `analyse(df,initial_seconds,windows)` and `save`; initial gravity and residual gyro bias, quaternion propagation, quiet anchors, world acceleration, diagnostic integration. Offline/future anchors; not causal. |
| `adaptive_motion.py` | `evaluate`, `validate`, `integrate`; gap-based candidate segmentation, pad/sensitivity, physical endpoint gates, velocity endpoint correction; unknown/rest/ambiguous outcomes retained. |
| `route_memory.py` | `Embedder`, `quality`, `build_memory`, `backtrack`, `score_report`; EfficientNet ImageNet weights pooled features 1280-D normalized, baseline descriptor fallback, quality screen, waypoint memory and conditional edge distance. |
| `sequence_dtw.py` | `costs`, `dtw`, `mapping`, `evaluate`, `run`; centered IMU windows, closed-end DTW, report and plots. |
| `online_dtw.py` | `causal_feature`, `OnlineMatcher.update`; past-only window, free start/end bounded history, visual neighborhoods, MATCHED/UNCERTAIN/UNKNOWN. |
| `live_dashboard.py` | `GuidedRun.dashboard`, `start`, `_run`, `acquire`, `export`; ipywidgets, countdown, background acquisition, bounded queue, parallel visual/fused candidate logs, cooperative stop/export. |
| `replay_online.py` | Reuses archived EfficientNet arrays, validates input archive hash, rebuilds causal features and replays prior data. |

Legacy validators (`validate_rotation.py`, `validate_yaw.py`, `linear_motion.py`) are deliberately isolated in `05_Historical/Legacy_Analysis/Phase_3_5` with their version-specific source. Do not copy incompatible historical modules over live code.

## Data and mathematics
- Journey: `imu.csv` columns `sample_id,pi_ns,ax_raw,ay_raw,az_raw,gx_raw,gy_raw,gz_raw,ax,ay,az,gx,gy,gz`; `frames.csv`: `frame_id,pi_ns,file,packet_sequence`; `alignment.csv` nearest timestamp and bracket; `packets.jsonl` metadata; `calibration.json`; `summary.json` PASS/RECHECK and failure reason; `images/*.jpg`.
- Orientation: integrate gyro with actual dt into relative quaternions; estimate bias from initial rest. Gravity anchors correct tilt only; absolute yaw not observable. Rotate calibrated acceleration into world frame and remove gravity. Offline linear rest-to-rest correction integrates acceleration and subtracts linearly accumulating end velocity, then integrates position. Quiet IMU cannot prove zero velocity. No camera-to-IMU extrinsic calibration yet.
- Waypoints: mean normalized visual centroid from up to five screened frames. Conditional IMU prior only when physical rest and one candidate segment are confirmed. This is not metric pose fusion.
- Offline DTW: reverse the outward frame order; cosine cost `(1-cos)/2`; 0.40 normalized band and 0.025 insertion penalty. IMU proxies: gyro vector RMS and centered acceleration-vector variation RMS; normalize by [0.35,0.50], clip; gate when valid and activity ≥ [0.08,0.12] in either member; maximum nominal weight 0.10. Mixed cost `(1-w)visual + w*mean(abs(normalized feature difference))`. No ground-truth labels enter alignment; labels used only for evaluation. Forced closed endpoints are not discovered positions.
- Online: 0.5 s past-only windows, 40–60 rows, monotone timestamps, gaps ≤20 ms, first within window coverage, last within 30 ms. Six-frame history, transitions stay or advance 1–3 reversed reference indices, 0.015 skip/stay penalty. Free start/end, global visual floor 0.50, warmup 3 frames, visual support and alternative margin gates; contiguous reference similarity ≥0.85 groups neighboring observations; span >15 s or competing margin <0.012 yields uncertain. History resets on poor image or >1.5 s gap. Independent visual-only and bounded IMU modes are logged side-by-side. Timestamp neighborhood is a candidate range, not metric position. Global monotonicity is not guaranteed across windows.
- Live recording: 5 s preparation outside 40 s capture, then HOLD/MOVE/HOLD/MOVE/HOLD. Pi raw I/O and inference workers separated, 3-item queue discards stale inference work if full (counted); raw data written first. `packet_clock.jsonl` maps packet timestamps and host receive; instruction transition logs are host-monotonic. Stale UI results suppressed beyond 1.5 s. Forward memory `reference.npz` records embeddings, times, frame IDs, IMU features, validity, backend. `live_matches.jsonl` stores query time/frame ID, host receipt, inference duration and both decision objects. **Live return embedding vectors are not currently saved.** Offline DTW archives do save both sequences.

## Code-review findings and future changes (not modified)
- Verify server/device environment separately. Protocol timing is software-level; camera exposure and IMU FIFO synchronization would require new hardware/driver work.
- The current online activity features are speed-dependent; an active gate can weight one active and one quiet window. Fusion does not yet demonstrate benefit. Improve feature reliability and evaluate ablations on held-out data, not same data tuning.
- Sliding local history is bounded, but route memory grows with journey duration; candidate search and DP cost grow with reference length. Implement indexed retrieval and keyframe compression for longer routes.
- Dashboard assumes an attended experiment; stop is cooperative, socket timeout can delay shutdown. Candidate labels are not safe instructions. Log return embeddings, feature validity, full model/weight hashes, actual physical labels and synchronized timing markers in next revision.
- No metric orientation/translation calibration between camera and IMU, no visual scale recovery, no opposite-view recognition, no independent localization error distribution. User-guided tabletop experiment is not wearable walking validation.

## Frozen baseline
`02_Runtime/Laptop` is byte-identical executable source from the successful live run where available, with the clean release notebook rather than an executed widget-state snapshot. `runtime_provenance.json` records exact hashes. This consolidation adds documents, audit and replay scripts only; no matching weights or thresholds changed. Existing Pi code restored from CP03. Original archive snapshots include previous docs, checksums, source code and failure evidence.
