# Engineering handover — Checkpoint 02

## Objective
VisionX / VXN RAMNet aims at GPS-independent route memory and backtracking using a Raspberry Pi Zero 2 W, OV5647 camera and BMI270 IMU, with laptop-side processing. No route-memory, visual embeddings, fusion or navigation algorithm is implemented yet.

## Architecture
V1: 640×480 JPEG capture at 5 FPS target, 2 FPS delivery, 20 Hz software IMU polling, one associated IMU row per packet; TCP 8765. V2: reuses V1 camera worker and sensor initialization, 100 Hz deadline-based host polling, bounded 3000-reading deque, 0.5-second batches, optional JPEG, TCP 8766, single client. Network framing: two big-endian uint32 lengths for UTF-8 JSON and JPEG, then respective payloads. JSON contains session, sequence, clock, camera metadata, sample-ID bounds, missing/error counters, units and IMU rows [id, monotonic_ns, ax, ay, az, gx, gy, gz]. IMU timestamps mark read completion; image timestamps mark JPEG extraction. Readings are scaled SI, not raw ADC counts; calibration is laptop-only. Register range mapping in code retained. ACC_CONF 0xa8 / GYR_CONF 0xa9 were printed during the benchmark. Host polling is not proof of unique hardware samples. IDs count successful reads, not scheduled slots.

## Test history (reported by user in conversation)
- V1 60 s initial: 1.999 FPS, 121 readings, gravity error 0.325%, spikes [2,1,1], static RECHECK. Repeat stationary: 2 FPS, 121 readings, gravity error 0.225%, spikes [0,0,0], PASS. Final 300 s: 2 FPS, 601 readings, gravity error 0.395%, gyro std [0.00139721,0.00139473,0.00157198] rad/s, zero spikes, alignment 15.795 ms, PASS.
- Concurrent Pi polling 15 s at 20/50/100 Hz: 299/745/1481 samples; 19.93/49.66/98.73 Hz; 5 FPS camera in each; zero reported read/camera errors and spikes. Max intervals 50.479/20.627/11.205 ms.
- V2 60 s: 6050 readings in 60.5 Pi seconds; 100 Hz, 2 FPS, zero missing IDs/read errors/spikes, max interval 13.289 ms, jitter 0.1 ms, PASS.
- V2 first 300 s: 29995 readings, 99.983 Hz, 2 FPS, zero missing IDs/read errors, max interval 20.904 ms, jitter 1.036 ms, four Z-axis threshold violations, RECHECK. Repeat on stable surface: 30000, 100 Hz, 2 FPS, zero missing IDs/read errors/spikes, max interval 13.897 ms, jitter 0.423 ms, PASS. Physical vibration is plausible but not proven as the cause.
- Stationary recorder (executed notebook preserved): 6000 rows, 120 images, 100.0002 Hz, 1.997 FPS, 2.289 ms mean and 4.939 ms max software alignment, no unbracketed frames, PASS. Full raw stationary directory unavailable.
- Dynamic recorder: 30.157 host seconds, 3000 IMU readings, 60 JPEGs, 100.00036 Hz, 2.00687 FPS, 10.337556 ms max IMU interval, 2.499357 ms mean and 4.54321 ms max alignment; 0 missing IDs, read errors, unbracketed frames. PASS. Independent verification in Dynamic_analysis.json. Motion concentrated around 9–16 s relative to first IMU timestamp. Smaller late disturbances. Initial/end gravity directions close (~0.14°), but dynamic rotations occurred. Scene is dark and reflective. User subsequently reported a measured distance of approximately 51 cm. Earlier preliminary IMU-only estimate: 48.2 cm (2.8 cm difference, 5.49% relative difference); exact prior calculation not saved. A separate reproducible check differs materially; see Distance_Experiment_01.md and IMU_distance_sensitivity.json. No distance-accuracy validation.

## Next steps
1. Preserve this checkpoint and add the missing local stationary data, dynamic executed notebook and ground-truth measurement details if available.
2. Repeat a short measured movement with a rigid camera/IMU mount, well-lit textured scene, explicit start/end annotations. Establish sensor/camera axes and mounting transform.
3. Implement offline orientation estimation (gyro integration with gravity correction), static detection and gravity compensation. Validate with known tilt/rotation; no double integration claims without ground truth.
4. Evaluate visual descriptors/embeddings and sequential route memory on replay. Use actual frame timestamps; 0.4/0.6 s intervals occur with the 5 FPS capture and 2 FPS delivery.
5. Investigate hardware data-ready/FIFO and camera exposure timestamps, then sensor fusion, route retrieval and backtracking. No current evidence of navigation accuracy.

## Constraints
Private LAN only: TCP is unauthenticated and unencrypted. No silent reconnect for recorder. Bounded Pi queue can overrun during prolonged stalls; recorder retains timestamp lists in memory. Calibration JSON retains rounded checkpoint constants. Do not suppress real motion using stationary spike criteria. No device-side changes were made during packaging.
