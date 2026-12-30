<<<<<<< HEAD
<h1 align="center">VisionX</h1>

<p align="center">
  <strong>Modular Wearable Route-Memory Belt &amp; Live Causal Tracking System</strong><br>
  A low-power Raspberry Pi Zero 2 W wearable sensor node (camera + IMU, v2 + ToF) paired with live visual-inertial route-memory tracking — engineered as the private hardware &amp; runtime counterpart to <code>VXN-RAMNet</code>.
</p>

<p align="center">
  <img alt="Visibility" src="https://img.shields.io/badge/visibility-private%20monorepo-red">
  <img alt="Status" src="https://img.shields.io/badge/status-research%20prototype-blue">
  <img alt="Hardware" src="https://img.shields.io/badge/hardware-Pi%20Zero%202%20W%20%2B%20OV5647%20%2B%20BMI270-orange">
  <img alt="Protocol" src="https://img.shields.io/badge/protocol-visionx--2%20TCP%208766-purple">
  <img alt="Tests" src="https://img.shields.io/badge/runtime%20tests-33%2F33%20passing-success">
  <img alt="Core AI" src="https://img.shields.io/badge/core%20AI-VXN--RAMNet%20v0.4.0-lightgrey">
</p>

<p align="center">
  <a href="#overview">Overview</a> ·
  <a href="#what-this-repo-contains">Contents</a> ·
  <a href="#hardware-versions">Hardware</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#current-scope-vs-boundaries">Boundaries</a> ·
  <a href="#structure">Structure</a> ·
  <a href="#quick-start">Quick Start</a>
</p>

---

## Overview

**VisionX** is a wearable, belt-mounted, GPS-free assistive route-memory and backtracking prototype designed for blind and low-vision travelers. It requires no GPS and no installed beacons or markers, offloading heavy AI inference off the belt to a companion device.

- **This repository (`VisionX`, Private):** Complete wearable **Belt Hardware (v1 & v2)**, **Pi Zero 2 W streaming node**, **live laptop causal tracking runtime**, documentation, experiments, and verification records.
- **Core AI repository ([`AjaySoniDev/VXN-RAMNet`](https://github.com/AjaySoniDev/VXN-RAMNet), Public):** Standalone offline Python route-memory package (`v0.4.0`) with five-component memory, abstention rules, and 11-method evaluation harness.

```text
Belt Node (Pi Zero 2 W + OV5647 + BMI270):
  100 Hz IMU polling + 2 FPS 640×480 MJPEG → visionx-2 TCP 8766 (private LAN)

Companion Runtime (Windows Laptop → target Android Phone):
  Calibrate IMU → EfficientNet-B0 1,280-D embeddings + 0.5 s causal IMU window
    → Bounded online subsequence DTW → Known / Uncertain / Unknown + guided logs
```

> **Boundary:** VisionX is an experimental route-memory research prototype — **not** a certified medical device, obstacle-avoidance system, or replacement for a primary mobility aid.

---

## What This Repo Contains

| Area | What is included |
|---|---|
| Belt Hardware (`belt-hardware/`) | Final v1 belt wiring diagram (`belt_layout_v1.jpg`), full BOM, pinouts, architecture diagrams, component photo, and v2 VL53L0X ToF upgrade spec. |
| Pi Node (`pi-node/`) | `visionx_server.py` (V1), `visionx_server_v2.py` (V2, TCP `8766`), `verify_visionx.py`, setup/checkpoint scripts, and `requirements.txt`. |
| Laptop Live (`laptop-live/`) | Phase 4.3 causal tracking & guided dashboard (`live_dashboard.py`, `online_dtw.py`, `sequence_dtw.py`, `route_memory.py`, `journey_recorder.py`, `adaptive_motion.py`, `orientation_analysis.py`, `visionx_calibration.json`, `VisionX_Live.ipynb`), plus 5 runnable test suites (`33/33` passing). |
| Android App (`android-app/`) | Integration contract and placeholder for the Java/XML Android companion app. |
| Documentation (`docs/`) | Engineering handover, achievements, experiment register, limitations/roadmap, runbook, Dec 30 verification update, `vxn-ramnet-boundary.md`, and CP02/CP03 historical docs. |
| Experiments (`experiments/`) | Phase 4.1 / 4.2 / 4.3 outputs, replay runs, 20 distinct notebook snapshots, reported-only logs, and all 16 raw journey directories. |
| Verification (`verification/`) | `verify_checkpoint.py`, `SHA256SUMS.txt`, independent numerical replay scripts, and machine-readable audit JSON/CSVs. |
| Historical (`historical/`) | Kept lightweight (`~10.6 MB`): `Legacy_Analysis/` and `Conversation_Extras/`. Bulky nested ZIPs (`Original_Archives/`, `128.66 MB`) are excluded and tracked by hash in `verification/archive_provenance.json`. |

---

## Hardware Versions

| Version | Status | Hardware on Belt | Role |
|---|---|---|---|
| **v1 (Current Belt)** | Complete layout / Pi verified | Raspberry Pi Zero 2 W · OV5647 Camera V1.3 (`22 ↔ 15 pin` CSI) · BMI270 Nano (`I2C 0x69`) · `18650 1200 mAh` cell · `IP5310` USB-C/5 V boost · `AD2212` latching switch · Hook & Loop strap | Synchronized vision + IMU capture and streaming over Wi-Fi |
| **v2 (Planned Upgrade)** | Spec documented | v1 + **VL53L0X Time-of-Flight (ToF)** sensor (`I2C 0x29`) | Adds distance / proximity capture alongside vision & motion |

See [`belt-hardware/README.md`](belt-hardware/README.md) for the exact wiring map, dimensions, and engineering risk notes (hard power-cut risk, `32 mm` switch depth, battery endurance, rigid camera-IMU mount).

---

## Architecture

```mermaid
flowchart LR
  subgraph Belt["Wearable Belt Node (Pi Zero 2 W)"]
    CAM["OV5647 Camera V1.3<br/>640x480 @ 2 FPS"]
    IMU["BMI270 Nano (0x69)<br/>100 Hz host poll"]
    TOF["VL53L0X ToF (0x29)<br/>v2 Planned"]
    SRV["visionx_server_v2.py<br/>TCP 8766 (private LAN)"]
    CAM --> SRV
    IMU --> SRV
    TOF -.-> SRV
  end

  subgraph Host["Companion Host (Laptop / Target Android)"]
    REC["Journey Recorder<br/>Raw + Calibrated SI"]
    EMB["EfficientNet-B0<br/>1280-D Embeddings"]
    WIN["Causal IMU Window<br/>0.5 s past-only"]
    DTW["Online Subsequence DTW<br/>6-frame bounded history"]
    OUT["Known / Uncertain / Unknown<br/>+ Logs & Dashboard"]
    REC --> EMB --> DTW
    REC --> WIN --> DTW
    DTW --> OUT
  end

  SRV -->|"visionx-2 packets"| REC
```

---

## Current Scope vs. Boundaries

| Layer | Status | Boundary |
|---|---|---|
| Pi Zero 2 W + OV5647 + BMI270 capture | Verified (Dec 30, 2026) | `99.994 Hz` poll, `2.0 FPS`, zero missing IDs/errors; software polling, not hardware exposure sync |
| Live causal backtracking (`laptop-live/`) | Implemented & tested | Controlled same-heading tabletop run (`74/80` accepted, `58/60` visual-only vs `57/60` fused, `94.2 ms` mean inference) |
| Offline 5-component route memory | Separate public repo | Lives in [`VXN-RAMNet`](https://github.com/AjaySoniDev/VXN-RAMNet) (`v0.4.0`, Keras/TF EfficientNetB0) |
| v1 Wearable Belt (`belt-hardware/`) | Layout finalized | Rigid mount, battery runtime & safe shutdown still require physical validation |
| v2 ToF distance capture (`VL53L0X`) | Planned | Shared I²C (`0x29`); proximity evidence never proves full path clearance |
| Opposite-heading (180° turn) & Android port | Missing / target | Current live matcher assumes same camera heading; mobile parity & TTS policies pending |
| Certified assistive navigation | Not claimed | Requires independent safety, accessibility, and field validation |

---

## Structure

```text
VisionX/
├── README.md                         # Project documentation
├── android-app/                      # Planned Java/XML Android companion app contract
├── belt-hardware/                    # v1 belt layout, BOM, wiring, diagrams & v2 ToF notes
├── docs/                             # Engineering handover, achievements, runbook & roadmap
├── experiments/                      # Phase 4.1–4.3 results, notebooks, reported-only & journeys
├── historical/                       # Lightweight legacy analysis & conversation extras
├── laptop-live/                      # Working Phase 4.3 live runtime, calibration & 5 test suites
├── pi-node/                          # Raspberry Pi Zero 2 W V1/V2 servers & verification scripts
└── verification/                     # Checksum manifest, audits & independent replay scripts
```

---

## Quick Start

### 1. Run Laptop Runtime Tests (No Pi Needed)
```powershell
cd laptop-live
python -m pip install -r requirements.txt
python test_adaptive_motion.py
python test_route_memory.py
python test_sequence_dtw.py
python test_online.py
python test_recorder_hooks.py
```

### 2. Start the Belt Node (On Raspberry Pi Zero 2 W)
```bash
cd ~/VisionX
.venv/bin/python visionx_server_v2.py
```
Streams `visionx-2` binary packets over TCP port `8766` (unencrypted — private LAN only).

### 3. Verify Checksums & Offline Replay
```powershell
python verification\verify_checkpoint.py
python verification\reproduce_results.py --output ..\VisionX_Replay
```

---

## Important Notes

- Keep `visionx_server.py` and `visionx_server_v2.py` together inside `pi-node/` (V2 imports V1 helpers).
- **Do not mix embedding memories** across `VXN-RAMNet` (Keras/TF EfficientNetB0) and `laptop-live` (PyTorch EfficientNet-B0).
- Raw experiment evidence (`experiments/journeys/`) is included in full; bulky nested ZIP backups stay only in your cold backup archive.
- See [`docs/Engineering_Handover.md`](docs/Engineering_Handover.md), [`docs/achievement.md`](docs/achievement.md), [`docs/Runbook.md`](docs/Runbook.md), and [`docs/Limitations_and_Roadmap.md`](docs/Limitations_and_Roadmap.md) for full details.
=======
# VisionX
>>>>>>> 6eded10b815ddfdb7edef7b1912e817384e00f45
