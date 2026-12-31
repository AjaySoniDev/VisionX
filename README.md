<h1 align="center">VisionX</h1>

<p align="center">
  <strong>Modular Wearable Route-Memory Belt &amp; Live Causal Tracking System</strong><br>
  A self-contained Raspberry Pi Zero 2 W belt node (own Wi-Fi AP, 2 FPS camera + 100 Hz IMU; V2 + VL53L0X ToF) paired with <code>VXN-RAMNet</code> for GPS-free assistive route navigation via bone-conduction earphones.
</p>

<p align="center">
  <img alt="Status" src="https://img.shields.io/badge/status-V1%20end--to--end%20verified-brightgreen">
  <img alt="Hardware" src="https://img.shields.io/badge/hardware-Pi%20Zero%202%20W%20%2B%20OV5647%20%2B%20BMI270-orange">
  <img alt="AP" src="https://img.shields.io/badge/AP-VisionX--Belt%20192.168.4.1%3A8766-purple">
  <img alt="App" src="https://img.shields.io/badge/app-React%20Native%20%2B%20LiteRT%20FP16-blue">
  <img alt="Core AI" src="https://img.shields.io/badge/core%20AI-VXN--RAMNet%20v2-lightgrey">
</p>

<p align="center">
  <a href="#overview">Overview</a> ·
  <a href="#verified-v1-pi-belt-status">Verified Status</a> ·
  <a href="#what-this-repo-contains">Contents</a> ·
  <a href="#hardware-versions">Hardware</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#structure">Structure</a> ·
  <a href="#quick-start">Quick Start</a>
</p>

---

## Overview

**VisionX** is a wearable, belt-mounted, GPS-free assistive route-memory and backtracking system designed for blind and low-vision users. It requires no GPS, no internet, and no installed markers — all heavy AI runs off the belt on the companion phone.

- **This repository (`VisionX`):** Complete wearable **Belt Hardware (V1 & V2)**, verified **Pi Zero 2 W AP & streaming node**, **live laptop verification/tracking runtime**, architecture specs, and field data.
- **Core AI & Research repo ([`AjaySoniDev/VXN-RAMNet`](https://github.com/AjaySoniDev/VXN-RAMNet)):** Standalone, hardware-agnostic route-memory engine (`SensorPacket → UserAction`) and research benchmark suite.

```text
Belt Node (Pi Zero 2 W · Own Wi-Fi AP "VisionX-Belt" · 192.168.4.1:8766):
  OV5647 640×480 @ 2 FPS + BMI270 100 Hz fresh IMU → visionx-2 packets

Companion Host (Laptop Verify → Target Android App):
  Apply 3-axis calibration → VXN-RAMNet (Learning / Assist Mode)
    → 3-Channel Speech Priority (Fault > Obstacle V2 > Route) → Bone-Conduction Earphones
```

> **Boundary:** VisionX is an experimental assistive research prototype — **not** a certified medical device or replacement for a primary mobility aid (such as a white cane or sighted guide).

---

## Verified V1 Pi Belt Status (31 Dec 2026)

| Check | Verified Result |
|---|---|
| **Wi-Fi Hotspot (`VisionX-AP`)** | Auto-starts **`VisionX-Belt`** on **`192.168.4.1/24`** (`autoconnect: yes`, priority `100`) |
| **Auto-start (`visionx.service`)** | `enabled` & `active` via `systemd`; clean `SIGTERM` stop verified |
| **Power health** | `throttled=0x0` |
| **Hardware `100 Hz` IMU** | `ACC_CONF 0xA8` (`100 Hz`, `±8g`), `GYR_CONF 0xA9` (`200 Hz`, `±2000 deg/s`), **`0` dups / `0` zeros** |
| **Full 3-axis calibration** | Auto-axis 6-face ellipsoid + 60 s gyro bias; live gravity **`9.81831 m/s²` (`0.119%` error)**; residual gyro **`[-0.0016, +0.0003, -0.0003] rad/s`** |
| **Live AP Stream (`192.168.4.1:8766`)** | **`100.000 Hz`** IMU · **`2.000 FPS`** `640×480` JPEG · **`0`** missing IDs · **`0`** read errors · max dt **`14.523 ms`** → **`PASS`** |
| **Android App (`android-app/`)** | Verified live on Android (`V2648`) with `5G+` ON via native `WifiBinderModule`; live `OV5647` preview, `|a| ≈ 9.8 m/s²`, tilt-proof IMU `LEFT`/`RIGHT`/`180°`, LiteRT FP16 landmark capture & save |

---

## What This Repo Contains

| Area | What is included |
|---|---|
| Belt Hardware (`belt-hardware/`) | Final `belt_layout_v1.jpg`, simplified monochrome architecture SVGs/4K PNGs, BOM, exact wiring map, component photo, Phase 4.3 charts, and V2 `VL53L0X` ToF spec. |
| Pi Node (`pi-node/`) | Hardened `visionx_server_v2.py` (`SIGTERM` + clean shutdown), `visionx_server.py`, `check_imu_freshness.py`, `calibrate_bmi270_full.py`, `verify_visionx.py`, `setup_fresh.sh`, and [`Pi_Zero_2W_Setup_and_Verification_Guide.md`](pi-node/Pi_Zero_2W_Setup_and_Verification_Guide.md). |
| Laptop Live & Verify (`laptop-live/`) | Live AP verifier (`pi_verify_live.py`, `VisionX_Pi_Verify.ipynb`), updated full-precision `visionx_calibration.json`, Phase 4.3 runtime (`live_dashboard.py`, `online_dtw.py`, `sequence_dtw.py`, `route_memory.py`, `journey_recorder.py`, `adaptive_motion.py`, `orientation_analysis.py`), and 5 passing test suites. |
| Android App (`android-app/`) | Complete **React Native** companion app (`VX` monogram logo, 3 zero-scroll screens, `WifiBinderModule`, amplitude-graded `HapticsModule`, live camera preview, offline TTS, and embedded **`VXN-RAMNet v2`** LiteRT FP16 engine). |
| Documentation (`docs/`) | Complete zero-formula specification [`VisionX_Architecture_2026-12-31.md`](docs/VisionX_Architecture_2026-12-31.md), handover, runbook, limitations/roadmap, and `VXN-RAMNet` boundary. |
| Experiments (`experiments/`) | Measured Phase 4.1 / 4.2 / 4.3 results and 16 raw journey recordings for offline replay. |
| Verification (`verification/`) | Checksum manifest, audits & independent replay scripts. |

---

## Hardware Versions

| Version | Status | Hardware on Belt | Role |
|---|---|---|---|
| **V1 (Current)** | **Pi node verified & live** | Raspberry Pi Zero 2 W · OV5647 Camera V1.3 (`22 ↔ 15 pin` CSI) · BMI270 Nano (`I2C 0x69`) · `18650 1200 mAh` · `IP5310` USB-C/5 V boost · `AD2212` latching switch · Hook & Loop strap | Synchronized `2 FPS` camera + `100 Hz` IMU streaming over own Wi-Fi AP |
| **V2 (Planned)** | Spec documented | V1 + **`VL53L0X` ToF sensor** (`I2C 0x29`) | Adds forward obstacle / proximity safety channel |

---

## Architecture

![VisionX V1 Simple Architecture](belt-hardware/diagrams/VisionX_V1_Simple_Architecture_DarkMono.png)

See [`docs/VisionX_Architecture_2026-12-31.md`](docs/VisionX_Architecture_2026-12-31.md) for the complete zero-formula implementation spec covering both **VisionX V1** and **VXN-RAMNet**.

---

## Structure

```text
VisionX/
├── README.md                         # Project documentation
├── android-app/                      # React Native V1 app (VXN-RAMNet v2 + LiteRT FP16)
├── belt-hardware/                    # V1 belt layout, simplified diagrams & V2 ToF notes
├── docs/                             # VisionX_Architecture_2026-12-31.md & core docs
├── experiments/                      # Phase 4.1–4.3 results & 16 raw journey recordings
├── laptop-live/                      # AP verifier, notebook, calibration & live runtime
├── pi-node/                          # Verified Pi Zero 2 W V2 server, calibrator & guide
└── verification/                     # Checksum manifest, audits & replay scripts
```

---

## Quick Start

### 1. Verify the Live Pi Belt Over **`VisionX-Belt`** Hotspot
Connect your laptop Wi-Fi to **`VisionX-Belt`** (`192.168.4.1`), then run:
```powershell
cd laptop-live
python pi_verify_live.py --host 192.168.4.1 --seconds 15 --save-jpg pi_snapshot.jpg
```
Or open **`laptop-live/VisionX_Pi_Verify.ipynb`** in Jupyter for live image preview and the camera↔IMU shake-sync check.

### 2. Run Offline Unit Tests (No Pi Needed)
```powershell
cd laptop-live
python test_adaptive_motion.py
python test_route_memory.py
python test_sequence_dtw.py
python test_online.py
python test_recorder_hooks.py
```

### 3. Android App V1 (APK via GitHub Releases)
Download the latest prebuilt **`app-debug.apk`** from **GitHub Releases** on this repository (or build it from [`android-app/README.md`](android-app/README.md)), install it on your Android phone, connect phone Wi-Fi to **`VisionX-Belt`**, open **VisionX**, and tap **Connect** → **Teach Route** / **Start Guiding**.
