# 01 — Engineering checkpoint and test record

Date: 28 November 2026. Project: VisionX / VXN RAMNet acquisition foundation. Status: verified short-duration camera + IMU streaming and initial static calibration; checkpoint packaging ready for user-side verification.

## 1. History and scope

The October 19 handover `VisionX_Complete_Pi_Setup(5).md` described OV5647 + BMI270 + VL53L0X streaming, with 1.67 FPS delivery, unverified units and gyro spikes. It is historical, not the current runtime. The new build intentionally uses only the camera and IMU. User requested complete removal of the earlier `~/VisionX` without backups, keeping OS, SSH, I²C and camera tools. The reset was reported successful, followed by reboot and hardware checks. An installer initially was missing from `/tmp`, then refused a nonempty project; after removing the project and rerunning the installer the fresh installation succeeded.

## 2. Chronological implementation and checks

1. Hardware I²C scan returned `0x69`; chip ID `0x24`; OV5647 detected at CSI index 0. ToF `0x29` absent. Initial 10-sample BMI270 test returned one all-zero startup sample then motion-dependent acceleration and gyro. Real camera JPEG capture was confirmed by user.
2. Old project removed; reboot checks reported `aarch64`, 11 GB free on 15 GB root filesystem, device detection still working.
3. Fresh virtual environment with `--system-site-packages`; `bmi270==0.4.3`. APT packages already installed: python3-venv, python3-numpy, python3-smbus, i2c-tools. Installer reported 9 nonzero readings and 23 JPEG marker pairs in nominal 6 seconds. Server started on TCP 8765.
4. Jupyter received 30 complete packets in 15.3 s (1.97 FPS), no invalid packets, duplicate camera IDs or sequence gaps. Image decoded as `(480,640,3)` RGB. One packet reported camera age 156.76 ms, IMU offset −19.51 ms (software timestamps, not exposure or network latency).
5. Scaling diagnosis: register `0x41=0x02` means ±8g; `0x43=0x00` means ±2000 deg/s. Driver defaults assumed ±2g and ±1000 deg/s. Read actual range after normal mode and configure conversion attributes, preserving registers. Accel scale nominally ×4, gyro ×2; SI units metadata. Subsequent live check reported 2.01 FPS and gravity 9.904605 m/s². A stopped Jupyter receiver caused stale data and WinError 10053; kernel restart then running a diagnostic before receiver initialization caused NameError. Restarting the main receiver cell restored connection.
6. Stationary 60-sample test: gravity 9.915784; gyro mean `[0.00173993,0.00951636,0.00014204]`; std `[0.00281148,0.0485348,0.04961452]` rad/s. Four axis-level spikes on Y/Z; ±0.272 rad/s near a 256-count byte error. The driver read separate bytes; burst-read hypothesis tested, not inferred solely from pattern.
7. 1000-sample A/B stationary diagnostic: old method 121 affected samples, 0 for burst method using 12 bytes starting at 0x0C and little-endian signed 16-bit decode. Strong evidence of read inconsistency; not a guarantee of hardware health. Integrated burst read into Pi server without protocol change.
8. Live test 120/120 samples: 1.994 FPS, connected, gravity 9.91321, zero detected spikes, mean absolute camera extraction/IMU timestamp offset 18.252 ms. Streaming, gravity, gyro checks all passed.
9. Median gyro bias `[0.00213053,0,0]` rad/s. Six-position accel calibration completed manually by holding board, so alignment uncertainty remains. Per-axis bias and sensitivity correction fitted. Independent 40-sample stationary test passed (0.233236% gravity error). Calibration persisted only if the user ran the previously supplied JSON save cell; no execution confirmation. This package includes a rounded reconstruction.

## 3. Key quantitative results

| Test | Observed |
|---|---|
| Original Oct streaming | 1.67 FPS |
| Fresh initial stream | 1.97 FPS, 30 packets, 0 invalid / duplicate / sequence gaps |
| Corrected live stream | 1.994 FPS, 120 unique IMU samples |
| Old gyro A/B noise X,Y,Z rad/s | 0.03096330, 0.06363736, 0.06244273 |
| Burst A/B noise X,Y,Z rad/s | 0.00181119, 0.00192434, 0.00177431 |
| Old/Burst affected samples | 121/1000 vs 0/1000 |
| Final live gyro noise rad/s | 0.00149759, 0.00171031, 0.00185767 |
| Final live accel noise m/s² | 0.01802992, 0.01266891, 0.01430577 |
| Final live gyro spikes | 0/120 |
| Mean absolute software association offset | 18.252 ms |

## 4. Calibration

`acc_corrected = (acc_si - acc_bias) * acc_scale`; `gyro_corrected = gyro_si - gyro_bias`. No gravity subtraction or frame rotation performed; accelerometer is specific force, not world-frame linear acceleration. Do not multiply by range factors again on laptop.

| Axis | Acc bias m/s² | Acc scale | Gyro bias rad/s |
|---|---:|---:|---:|
| X | 0.03471592 | 0.99805068 | 0.00213053 |
| Y | -0.03866636 | 0.99908531 | 0 |
| Z | 0.06733692 | 0.99909140 | 0 |

Six fitted orientation magnitudes m/s²: +Z 9.80693, -Z 9.80897, +X 9.80928, -X 9.81913, -Y 9.81066, +Y 9.80853. These are fitting data, not independent validation. -X cross-axis Y was -0.48343 m/s², consistent with possible imperfect alignment. Manual orientation data do not establish cross-axis or temperature calibration.

Independent test (40 samples): raw gravity 9.900024008196732; corrected gravity 9.829522650632125; reference 9.80665; std 0.009517042319938943; absolute error 0.022872650632125513; relative error 0.23323612683358247%. Pass threshold was <1% (project screening criterion, not certified sensor accuracy).

## 5. Deferred work

- Validate checkpoint on the Pi and laptop after cleanup; run longer static and dynamic trials.
- Improve IMU to measured 50–100 Hz with timestamped history batches while retaining 2 FPS camera; this checkpoint does NOT implement it. Present software worker period 50 ms, only nearest one per delivered camera frame transmitted.
- Improve exposure timing, hardware clock/ODR verification, camera–IMU extrinsics and mounting, gyro bias repeatability, temperature and dynamic calibration. Prior accidental 5 V application to BMI270 makes independent hardware validation important.
- Add visual embeddings and route memory/backtracking on laptop. No navigation or dead-reckoning accuracy demonstrated. Do not infer trustworthy displacement from a 2 Hz delivered IMU stream.
- Private network only; no encryption/authentication, no internet port forwarding. Consider stronger transport before broader use.

## 6. Acceptance boundary

The user-reported short tests pass. The new cleanup, verifier and notebook are checkpoint packaging, not a new hardware test. Cleanup must be performed by user over SSH. Exact on-device source equality must be confirmed before any obsolete files are removed. No automatic Pi service or new OS configuration is assumed.
