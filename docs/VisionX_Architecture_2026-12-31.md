# VisionX & VXN-RAMNet — Complete System Architecture Specification (Version 1)

**Document name:** `VisionX_Architecture_2026-12-31.md`  
**Date:** 31 December 2026  
**Scope:** Complete, implementation-ready architecture of **VisionX (Version 1)** and its core engine **VXN-RAMNet** — written strictly in clear, practical engineering terms (no mathematical formulas) so it can be implemented directly on your **Raspberry Pi Zero 2 W belt**, **Android phone**, and **bone-conduction earphones**, while keeping **VXN-RAMNet** clean and independent as a standalone research prototype.

> **Safety & Status Boundary:** VisionX is an experimental assistive route-memory prototype designed to work **alongside** a user's primary mobility aid (such as a white cane or sighted guide). It is **not** a certified medical device, collision-avoidance system, or replacement for orientation and mobility skills.

---

## Table of Contents

1. [Project Identity & Two-Repo Architecture](#1-project-identity--two-repo-architecture)
2. [End-to-End VisionX V1 Flow](#2-end-to-end-visionx-v1-flow)
3. [Hardware Architecture — VisionX Belt V1 (and V2 Slot)](#3-hardware-architecture--visionx-belt-v1-and-v2-slot)
4. [Raspberry Pi Zero 2 W Software & Hotspot Architecture](#4-raspberry-pi-zero-2-w-software--hotspot-architecture)
5. [Wireless Link & Packet Protocol Specification (`visionx-2`)](#5-wireless-link--packet-protocol-specification-visionx-2)
6. [IMU Calibration & Timestamping Contract](#6-imu-calibration--timestamping-contract)
7. [Android Companion App Architecture](#7-android-companion-app-architecture)
8. [VXN-RAMNet — Deep Architecture (Embedded Core & Independent Research Prototype)](#8-vxn-ramnet--deep-architecture-embedded-core--independent-research-prototype)
9. [Public Contract: Packet In → User Action Out](#9-public-contract-packet-in--user-action-out)
10. [Detailed Module-by-Module Implementation Spec for VXN-RAMNet](#10-detailed-module-by-module-implementation-spec-for-vxn-ramnet)
11. [Three-Channel Audio & Bone-Conduction Output Policy](#11-three-channel-audio--bone-conduction-output-policy)
12. [Failure Modes, Watchdogs & Safe Recovery](#12-failure-modes-watchdogs--safe-recovery)
13. [Local Storage, Route Memory Format & Session Logging](#13-local-storage-route-memory-format--session-logging)
14. [VXN-RAMNet as an Independent Research Prototype](#14-vxn-ramnet-as-an-independent-research-prototype)
15. [Recommended Code Folder Structure (Android + Python)](#15-recommended-code-folder-structure-android--python)
16. [Current Baseline Reality vs. V1 Build Checklist](#16-current-baseline-reality-vs-v1-build-checklist)
17. [VisionX V2 Extension Path (VL53L0X ToF Distance Sensor)](#17-visionx-v2-extension-path-vl53l0x-tof-distance-sensor)

---

## 1. Project Identity & Two-Repo Architecture

VisionX and VXN-RAMNet have two distinct jobs and must stay cleanly decoupled:

| Layer | Name | Visibility | Purpose |
|---|---|---|---|
| **The Product** | **VisionX** | Private | The complete wearable product: hook-and-loop belt, Pi Zero 2 W hotspot node, Android companion app, bone-conduction audio, field tests, battery/thermal logs, and V2 obstacle sensor upgrade. |
| **The Core Brain & Research Project** | **VXN-RAMNet** (*VisionX Routine Adaptive Memory Network*) | Public | A standalone, hardware-agnostic, streaming route-memory engine. It knows nothing about Bluetooth, Wi-Fi sockets, Android buttons, or belt straps. It takes **one combined Camera + IMU packet** and outputs **one clear User Action**. |

### Why This Separation Matters
- **You can develop and test VXN-RAMNet on a laptop** using recorded walks without even turning on the belt or phone.
- **You can plug the exact same VXN-RAMNet engine into the Android app** via one simple boundary (`Packet in → Action out`).
- **You can upgrade VisionX hardware from V1 to V2** (adding the VL53L0X Time-of-Flight distance sensor) without rewriting the route-memory core.
- **You can publish VXN-RAMNet as an independent research project** with clean, repeatable experiments and no tangled mobile app code.

---

## 2. End-to-End VisionX V1 Flow

```mermaid
flowchart LR
  subgraph Belt["1. Wearable Belt (Pi Zero 2 W)"]
    CAM["Camera OV5647 V1.3<br/>Forward photo, 2 per sec"]
    IMU["Motion Sensor BMI270<br/>Walking &amp; turning, 100 per sec"]
    TOF["ToF Sensor VL53L0X<br/>(V2 Planned)"]
    PKT["Packet Builder<br/>1 photo + 0.5 s motion + time"]
    AP["Pi Wi-Fi Hotspot<br/>Offline private LAN"]
    CAM --> PKT
    IMU --> PKT
    TOF -.-> PKT
    PKT --> AP
  end

  subgraph Phone["2. Android Companion App"]
    RX["Packet Receiver &amp; Freshness Check<br/>Drops delayed packets"]
    CAL["IMU Calibration<br/>Applied once on phone"]
    CORE["VXN-RAMNet Core<br/>Learning Mode / Assist Mode"]
    STORE[("Saved Routes &amp; Test Logs<br/>Stored offline on phone")]
    ARB["3-Channel Speech Priority<br/>Fault &gt; Obstacle (V2) &gt; Route"]
    TTS["Offline Android Speech (TTS)<br/>Cancels outdated cues"]
    RX --> CAL --> CORE --> ARB --> TTS
    RX -->|"Link lost / stale"| ARB
    RX -.->|"V2 distance"| ARB
    CORE <--> STORE
  end

  subgraph User["3. User"]
    BC["Bone-Conduction Earphones<br/>Keeps ears open"]
  end

  AP -->|"Direct Wi-Fi, 2 FPS"| RX
  TTS --> BC
```

### The Story in One Walk
1. User wears the **VisionX V1 belt** around the waist (camera facing straight forward) and turns the **power switch ON**.
2. The **Pi Zero 2 W** boots automatically, starts its **own Wi-Fi hotspot**, initializes the **camera** and **motion sensor**, and starts listening on TCP port `8766`.
3. User's **Android phone** connects directly to the Pi's hotspot (no internet, no cellular data, no GPS required) and connects **bone-conduction earphones** via Bluetooth or cable.
4. Every **half-second (`2 FPS`)**, the Pi sends **one combined packet** containing:
   - The latest forward camera photo (`640 × 480` JPEG)
   - All recent motion readings (~`50` samples from the last `0.5 s` at `100 Hz`)
   - Exact Pi monotonic timestamps and stream-health counters
5. The Android app validates the packet is fresh, applies IMU calibration once, and passes it into **VXN-RAMNet**:
   - **In Learning Mode (Teach Once):** User walks a route once; VXN-RAMNet saves only the important visual landmarks and turns into a compact offline route map.
   - **In Assist Mode (Guide Live):** User walks the route again; VXN-RAMNet compares live photo + motion with the saved route map, stays synced using DTW even if walking faster or slower, and returns one clear action.
6. The app passes that action (plus connection-health status, and V2 obstacle distance later) into the **3-channel speech priority manager**, cancels any outdated queued cue immediately, and speaks short, calm directions through the **bone-conduction earphones**.

---

## 3. Hardware Architecture — VisionX Belt V1 (and V2 Slot)

### 3.1 Complete V1 Bill of Materials

| Component | Exact Spec / Dimensions | Role on Belt |
|---|---|---|
| **Hook & Loop Waist Strap** | Adjustable Velcro wings | Holds central electronics pouch securely against the body |
| **Raspberry Pi Zero 2 W** | `65 × 30 mm` (`RP3A0` SoC), Raspberry Pi OS Lite 64-bit | Sensor capture, packet framing, local Wi-Fi hotspot & TCP server |
| **Camera V1.3 (`OV5647`)** | `24 × 25 mm`, `22 ↔ 15 pin` CSI flex ribbon | Forward-facing camera (`640 × 480` MJPEG, `2 FPS` delivered) |
| **`BMI270 Nano` (6-Axis IMU)** | `7 × 14 mm`, Qwiic breakout, I²C address `0x69` | Accelerometer + gyroscope (`100 Hz` polling) |
| **`18650` Li-ion Cell** | `65 × 18 mm`, `1200 mAh` | Portable rechargeable battery |
| **`IP5310` Power Module** | `18.8 × 26 mm`, USB-C input / rear USB-A output | Battery charging and regulated `5 V` boost supply |
| **`AD2212` Latching Push Switch** | `Ø26 mm` face, `Ø22 mm` cutout, `32 mm` depth | Tactile main power ON/OFF switch |
| **Companion Phone (External)** | Android smartphone | Runs the VisionX app, VXN-RAMNet, storage, and offline TTS |
| **Audio Output (External)** | Bone-conduction earphones | Open-ear spoken directions (keeps traffic & environmental sounds audible) |

### 3.2 Exact Electrical Wiring Map (V1)

| From | To | Signal / Purpose |
|---|---|---|
| `IP5310 B+` | `18650 Cell +` | Battery positive |
| `IP5310 B−` | `18650 Cell −` | Battery negative |
| `IP5310 USB-A pin 1 (VBUS)` | `AD2212 IN` | Regulated `5 V` entering switch |
| `AD2212 OUT` | `Pi Zero 2 W PWR IN pin 1 (VBUS)` | Switched `5 V` powering Pi |
| `IP5310 USB-A pin 4 (GND)` | `Pi Zero 2 W PWR IN pin 5 (GND)` | Direct ground return |
| `Pi Header Pin 39 (GND)` | `BMI270 Nano Pin 1 (GND)` | Sensor ground |
| `Pi Header Pin 1 (3V3)` | `BMI270 Nano Pin 2 (3V3)` | `3.3 V` sensor power |
| `Pi Header Pin 3 (SDA)` | `BMI270 Nano Pin 3 (SDA)` | I²C data line |
| `Pi Header Pin 5 (SCL)` | `BMI270 Nano Pin 4 (SCL)` | I²C clock line |
| `Pi CSI Port (22-pin)` | `Camera V1.3 Port (15-pin)` | Camera video via flex ribbon |

> **V2 Hardware Slot (Reserved — Not Installed in V1):**  
> Connect the **`VL53L0X` Time-of-Flight distance sensor** to the **same** `3.3 V` I²C pins (`P1 3V3`, `P39 GND`, `P3 SDA`, `P5 SCL`). Its default address is **`0x29`**, so it does **not** conflict with the `BMI270` at **`0x69`**.

### 3.3 Physical Mounting & Safety Rules
1. **Single rigid mounting plate:** Fasten the `OV5647` camera and `BMI270 Nano` onto the **same rigid inner plate** inside the central pouch. If the camera flexes relative to the IMU, turn detection and visual alignment drift apart.
2. **Forward-level camera orientation:** Align the lens straight ahead at a consistent slight upward/level angle; leave a clean cutout unobstructed by clothing, cables, or hands.
3. **Cable strain relief:** Secure the `22 ↔ 15 pin` CSI flex ribbon and Qwiic I²C wires with tape or clips so walking vibration never pulls a connector loose.
4. **SD-card corruption protection:** The `AD2212` latching switch cuts `5 V` power immediately without running OS shutdown. Enable a **read-only root filesystem overlay** (`overlayfs`) on the Pi (keeping a small writable area only if needed) *or* add a tactile GPIO shutdown button before regular field use.
5. **Battery endurance & `IP5310` auto-sleep check:** Run a continuous stationary streaming test on the `1200 mAh` cell from full charge until shutoff to measure actual operating minutes, and confirm the `IP5310` does **not** enter auto-standby while the Pi is running.
6. **Switch depth clearance:** The `AD2212` body is `32 mm` deep (deeper than the `18650` cell and Pi). Position it cleanly in the right belt wing with foam padding behind it so it does not press uncomfortably against the wearer.
7. **Thermal & vent clearance:** Leave subtle airflow clearance inside the pouch and monitor Pi throttling (`vcgencmd get_throttled`) during a 30–60 minute continuous stream test.

---

## 4. Raspberry Pi Zero 2 W Software & Hotspot Architecture

### 4.1 Role Boundaries on the Pi
The Pi Zero 2 W is strictly a **lightweight, deterministic sensor-capture and wireless-streaming node**.
- **Does:** Boot → start Wi-Fi AP → initialize camera & IMU → burst-read IMU at `100 Hz` → extract JPEGs from `rpicam-vid` → package both with monotonic timestamps → serve one TCP client on port `8766`.
- **Does NOT:** Run EfficientNet-B0, run DTW, store user routes, apply IMU calibration, speak audio, or connect to the internet.

### 4.2 Boot & Service Lifecycle
1. **Wi-Fi Hotspot (AP Mode):** Configure `NetworkManager` / `hostapd` + `dnsmasq` so the Pi automatically broadcasts a private local Wi-Fi hotspot on every boot (fixed gateway IP, e.g., `192.168.4.1`, WPA2 passphrase stored privately on device).
2. **Capture Daemon (`visionx_server_v2.py`):**
   - Managed as a `systemd` service with auto-restart on unexpected crash (and clean stop on `SIGINT` / `SIGTERM`).
   - Always keep **`visionx_server.py` alongside `visionx_server_v2.py`** because V2 imports shared helpers and camera worker logic from V1.
3. **Sensor Initialization Checks (Fail Fast):**
   - Confirm `BMI270` responds at I²C `0x69` with chip ID `0x24`.
   - Load BMI270 configuration, enter normal mode, read active accelerometer range register (`0x41`) and gyroscope range register (`0x43`) dynamically so scaling always matches hardware state.
   - Start `rpicam-vid` in MJPEG mode (`640 × 480`, `5 FPS` internal capture, quality `45`, continuous stdout pipe, no preview).
   - Reject startup if neither a valid camera frame nor a nonzero IMU reading arrives within `20 seconds`.

### 4.3 Internal Threads on the Pi
| Thread | Frequency / Trigger | Responsibility |
|---|---|---|
| **IMU Thread** | Every `10 ms` (`100 Hz` target) | Reads 12 contiguous bytes from BMI270 register `0x0C`, converts raw integers to uncalibrated SI units (`m/s²` and `rad/s`), stamps `pi_monotonic_ns`, increments contiguous `sample_id`, counts any read error, stores in bounded ring buffer (`3,000` rows). Rejects known all-zero startup glitches. |
| **Camera Thread** | Continuous (`5 FPS` capture) | Reads stdout stream from `rpicam-vid`, locates JPEG start/end markers, discards oversized frames (`> 2 MB`), stores latest complete JPEG with `frame_extracted_ns` and incremented `frame_id`. |
| **TCP Stream Thread** | Every `500 ms` (`2 FPS` delivery) | Grabs all unread IMU rows since previous cursor + latest unique JPEG (only if `frame_id` is new and age `≤ 800 ms`), builds JSON header, sends binary-framed packet over TCP `8766`. Never sends a duplicate JPEG marked as a new frame. |

### 4.4 Disconnection & Reconnect Rules
- Only **one active client** is served at a time on TCP `8766`.
- On client disconnect, broken pipe, or socket timeout (`5 s`), close the client socket cleanly, keep sensor workers alive (or pause streaming safely), reset the cursor when a new client connects, and wait for reconnect.
- On the phone side, a reconnect always starts a fresh packet alignment check and **never** reuses queued pre-disconnect directions.

### 4.5 Verified Baseline (Dec 30, 2026)
Already confirmed working on your real hardware:
- `Pi Zero 2 W Rev 1.0` booted cleanly, `throttled=0x0`, NTP synced, `12 GB` free storage (`18%` used).
- `OV5647` enumerated and decoded test frames cleanly.
- `BMI270` at `0x69` returned chip ID `0x24`, stationary check passed (uncalibrated gravity `9.8918 m/s²`, no gyro spikes).
- `visionx_server_v2.py` streamed `1,550` IMU rows in `15.501 s` (`99.994 Hz`), `2.0 FPS`, zero missing IDs, zero read errors, zero intervals `> 20 ms`.

> **Key Next Pi Step:** Move from shared-router LAN testing to **auto-starting standalone Wi-Fi AP mode on boot**, and enable **SD-card shutdown protection**.

---

## 5. Wireless Link & Packet Protocol Specification (`visionx-2`)

### 5.1 Transport Details
- **Network:** Private Wi-Fi hotspot hosted by Pi Zero 2 W (no internet required).
- **Protocol:** Plain TCP socket on port `8766`.
- **Security note:** Current `visionx-2` is unencrypted and unauthenticated — rely on a **strong WPA2 hotspot password** on the Pi AP and never expose port `8766` on a public Wi-Fi network.
- **Framing (exact byte layout):**
  1. `4 bytes` — Big-endian unsigned integer: length of JSON metadata in bytes
  2. `4 bytes` — Big-endian unsigned integer: length of JPEG bytes (`0` if no new frame on that tick)
  3. `N bytes` — UTF-8 JSON metadata (strictly valid JSON, no `NaN`/`Infinity`)
  4. `M bytes` — Raw JPEG image bytes

### 5.2 JSON Metadata Fields (`visionx-2`)

| Field | Type | Meaning |
|---|---|---|
| `protocol` | string | `"visionx-2"` (in V2 with ToF, either keep `"visionx-2"` with optional `tof` object or bump to `"visionx-3"`) |
| `session` | string | Unique UUID generated each time the Pi server starts |
| `sequence` | integer | Strictly increasing packet counter per client connection |
| `clock` | string | `"pi_monotonic_ns"` (shared clock domain for both camera and IMU on the Pi) |
| `pi_sent_ns` | integer | Monotonic timestamp right when packet is assembled |
| `camera` | object or `null` | `null` if no fresh unique JPEG; otherwise `{ frame_id, frame_extracted_ns, width: 640, height: 480 }` |
| `camera_error` | string or `null` | Non-null immediately if `rpicam-vid` crashed or stopped |
| `imu_first_expected_id` | integer | First IMU row ID the receiver should expect in this packet |
| `imu_next_id` | integer | Next ID after the latest IMU row stored |
| `imu_missing` | integer | Count of dropped IMU rows between previous cursor and first included row |
| `imu_read_errors` | integer | Cumulative I²C read errors since client connected |
| `imu_units` | string | `"m/s^2,rad/s"` |
| `calibrated` | boolean | Always `false` (calibration is applied once on the phone) |
| `imu` | array of arrays | Each row: `[sample_id, pi_monotonic_ns, ax, ay, az, gx, gy, gz]` (~`50` rows per packet) |
| `tof` *(V2 optional)* | object or `null` | `null` in V1; in V2: `{ distance_mm, status, sample_ns }` |

### 5.3 Timing & Clock Rules
- **Single source of truth for ordering:** Always use `pi_monotonic_ns` for relative timing between camera frames and IMU samples — **never** mix phone wall-clock time with Pi monotonic time when checking intervals or matching IMU rows to a frame.
- **How phone measures packet freshness:** On receiving each packet, record the phone's own monotonic receive time. Track the rolling gap since the last valid packet arrived. If no valid packet arrives for `> 1.0 s`, immediately raise a **System Fault** alert.
- **Clock honesty note:** `frame_extracted_ns` is when the JPEG finished leaving `rpicam-vid`, and `imu` timestamps are when host I²C reads completed. That is accurate enough for `0.5 s` turn/motion windows, though not sub-millisecond hardware shutter sync.

---

## 6. IMU Calibration & Timestamping Contract

### 6.1 Golden Rule: Calibrate Once on the Receiver
- The Pi always sends **uncalibrated SI readings** (`calibrated: false`).
- The Android phone (or laptop) loads `visionx_calibration.json` and applies calibration **exactly once** before feeding IMU data into VXN-RAMNet.
- **Never** calibrate on both Pi and phone.
- **Always** preserve both raw and calibrated values in session logs so future recalibration can replay old walks cleanly.

### 6.2 Existing Calibrated Constants (`visionx_calibration.json`)
- **Accelerometer bias (`m/s²`):** `X: 0.03471592`, `Y: -0.03866636`, `Z: 0.06733692`
- **Accelerometer scale:** `X: 0.99805068`, `Y: 0.99908531`, `Z: 0.99909140`
- **Gyroscope bias (`rad/s`):** `X: 0.00213053`, `Y: 0.0`, `Z: 0.0` *(plus a short stationary bias refresh during the first `1–2 s` of stillness when starting a walk)*
- **Reference gravity:** `9.80665 m/s²` (reported stationary check error `0.233%`)
- **Correction rule:** Subtract accelerometer bias and multiply by accelerometer scale per axis; subtract gyroscope bias per axis.
- **Re-calibration trigger:** Re-run the 6-position calibration whenever you replace the BMI270 breakout, change the mounting orientation, or notice stationary gravity drifting more than `±0.25 m/s²` away from `9.81 m/s²`.

### 6.3 Coordinate Frame Alignment (Do Once After Final Belt Assembly)
Record the exact physical orientation of the BMI270 Nano inside the final belt pouch:
- Which sensor axis points **Forward** (same direction the camera looks)?
- Which axis points **Left** or **Right**?
- Which axis points **Up** (toward the wearer's head)?

Write this mapping explicitly into your app/engine config. That guarantees a physical left turn is always reported as **LEFT**, never inverted as **RIGHT**.

---

## 7. Android Companion App Architecture

Your Android app is the **runtime host** that connects the belt, VXN-RAMNet, storage, and earphones.

### 7.1 Major Components Inside the Android App

| Component | Responsibility |
|---|---|
| **1. Belt Connection Manager** | Connects to the Pi's Wi-Fi hotspot (shows clear spoken status: `"Connecting to belt"`, `"Belt connected"`, `"Belt disconnected"`). Manages TCP `8766` socket on a dedicated background thread with clean shutdown and auto-retry option. |
| **2. Packet Reader & Watchdog** | Decodes the 8-byte binary header, JSON, and JPEG safely (enforces max JPEG size limit of `2 MB` and rejects malformed JSON). Monitors packet arrival gap, `imu_missing`, `imu_read_errors`, and `camera_error`. Drops stale packets waiting behind slower inference so the engine **always** runs on the newest view. |
| **3. Calibration & Packet Adapter** | Applies `visionx_calibration.json` once, verifies strictly increasing timestamps and finite values, and packages the result into a clean `SensorPacket` object for VXN-RAMNet. |
| **4. VXN-RAMNet Engine Host** | Runs `learn(packet)` or `assist(packet)` on a dedicated worker thread (never blocks UI or socket reading!). Holds the **single frozen `EfficientNet-B0` model** (LiteRT / ONNX FP16 with hardware acceleration if verified, CPU fallback otherwise). |
| **5. Route & Log Store** | Saves taught route memories locally (versioned folder per route, with encoder hash checked before loading) and writes full session logs for debugging and research replay. |
| **6. 3-Channel Speech Priority Manager** | Receives `UserAction` from VXN-RAMNet, fault signals from Watchdog, and (in V2) obstacle distance from ToF. Decides what gets spoken, flushes lower-priority speech immediately, and applies cooldowns so speech never spams. |
| **7. Offline TTS & Audio Router** | Uses Android `TextToSpeech` with an **offline-installed local voice** (verified `isNetworkConnectionRequired == false`). Checks whether bone-conduction earphones are connected (warns visibly/audibly if disconnected). |
| **8. Accessible Control UI** | Large, high-contrast, screen-reader (TalkBack) friendly buttons: **Connect Belt**, **Teach New Route (Learning Mode)**, **Select Route & Start Guiding (Assist Mode)**, **Repeat Status**, and a giant **STOP** button reachable without looking. |

### 7.2 Threading & Bounded Queue Design (Prevents Lag)
Never let slow image decoding or model inference back up old frames:
- **Thread 1 (Network I/O):** Reads packets continuously from TCP `8766`, checks watchdog, writes raw packet to disk log (if recording). Pushes into a **1-slot or 2-slot "latest packet" buffer** — if a newer packet arrives before inference finishes, **drop the older frame** and increment `dropped_stale_frames`.
- **Thread 2 (VXN-RAMNet Worker):** Pulls the latest `SensorPacket`, runs quality check → EfficientNet-B0 → IMU engine → Learning/Assist logic, emits `UserAction`. Target total time per packet: **well under `500 ms`** (ideally `< 180 ms` on a modern Android phone so there is generous headroom!).
- **Thread 3 (Speech Arbiter & TTS):** Independent of inference; can interrupt speech instantly if the user hits **STOP**, the belt disconnects, or V2 ToF detects a close obstacle.
- **Thread 4 (Main UI):** Renders simple large buttons and current status text; never performs I/O or ML work.

> **Important Rule on IMU Continuity:** Even if a **camera frame** is dropped because inference is busy, **still feed its IMU rows** into the IMU kinematic buffer so turn angles are never missed!

---

## 8. VXN-RAMNet — Deep Architecture (Embedded Core & Independent Research Prototype)

VXN-RAMNet is a **streaming, causal, visual-inertial route-memory engine**. It operates in **real time**, strictly using **past and current packets only** (never peeking into future frames of a finished video).

### 8.1 High-Level Flow

```mermaid
flowchart TB
  PKT["SensorPacket (every 0.5 s)<br/>Forward Photo + Recent Motion + Time + Optional V2 Distance"]
  GATE["Stage 1: Packet Quality &amp; Freshness Check<br/>Fresh? Clear photo? Valid motion?"]
  PKT --> GATE

  subgraph ENC["Stage 2: Dual Feature Readers (Single Unified Stack)"]
    VIS["Vision Reader (EfficientNet-B0 FP16)<br/>Turns photo into compact visual fingerprint"]
    MOT["Motion Reader (IMU Kinematic Engine)<br/>Walking/Stopped · Turn Left/Right/180° · Steady"]
  end

  GATE --> VIS
  GATE --> MOT

  subgraph MODES["Stage 3: Two Operating Modes"]
    LEARN["Mode A — Learning Mode<br/>Adaptive Keyframe Saver<br/>Builds Route Memory Graph"]
    ASSIST["Mode B — Assist Mode<br/>Live DTW Sync + Turn Double-Check<br/>Tracks route, progress &amp; next turn"]
    MAP[("Saved Route Map<br/>Forward &amp; Reverse Edges<br/>Tiny offline memory")]
    LEARN --> MAP
    MAP --> ASSIST
  end

  VIS --> LEARN
  MOT --> LEARN
  VIS --> ASSIST
  MOT --> ASSIST

  DEC["Stage 4: Honest Decision &amp; Abstention Policy<br/>Fault &gt; Obstacle (V2) &gt; Off Route &gt; Uncertain &gt; On Route Action"]
  OUT["UserAction Output<br/>Clear action + spoken phrase + priority + reason"]

  ASSIST --> DEC --> OUT
```

### 8.2 Key Architectural Upgrades Over the Old Offline `v0.4.0` Baseline
| Old `VXN-RAMNet v0.4.0` (Offline Research) | New `VXN-RAMNet v1.0` (Streaming Core & Research Prototype) |
|---|---|
| Required a **completed video file** before deciding | Processes **one live packet every `0.5 s`** strictly causally |
| Hardcoded to **1 junction and 2 branches** (`BRANCH_A`/`BRANCH_B`) | **General Route Graph** — any length, any number of turns or branches |
| **No IMU code** inside `src/vxn_ramnet/` | Built-in **IMU Kinematic Engine** (walking/stopped, turns, 180° turnaround, blur gate) |
| **Split stacks** (Keras/TF in `VXN-RAMNet` vs PyTorch in `laptop-live`) | **One single frozen `EfficientNet-B0` model** exported to LiteRT / ONNX FP16 with verified parity |
| Output was only `BRANCH_A` / `BRANCH_B` / `UNCERTAIN` / `UNKNOWN` | Output is **speakable `UserAction`** (`GO_STRAIGHT`, `PREPARE_LEFT`, `TURN_LEFT`, `TURN_AROUND`, `ARRIVED`, etc.) |
| Relied on horizontal flip for return | Supports **explicit reverse-heading edges** for true 180° walking returns |
| DTW existed only as an offline comparison baseline | **Online Causal Subsequence DTW** is the heart of Assist Mode |
| Live query embeddings were not saved (CP05 gap) | **Saves both enrollment AND query embeddings** on every single run |

---

## 9. Public Contract: Packet In → User Action Out

This is the **entire public interface** that VisionX (or any test script or benchmark) ever needs to touch.

### 9.1 Input: `SensorPacket`
| Field | Description |
|---|---|
| `session_id` | Identifies the current belt server session |
| `sequence` | Increasing packet number |
| `pi_timestamp_ns` | Pi monotonic timestamp for this packet |
| `phone_received_ns` | Phone monotonic timestamp when packet arrived |
| `camera_frame` | Optional decoded RGB image (`640 × 480`) + `frame_id` + `frame_extracted_ns` |
| `imu_samples` | List of calibrated `[sample_id, pi_ns, ax, ay, az, gx, gy, gz]` rows |
| `stream_health` | `imu_missing`, `imu_read_errors`, `camera_error` |
| `tof_distance_mm` | Optional (`null` in V1; populated in V2) + validity status |

### 9.2 Output: `UserAction`
| Field | Type | Description |
|---|---|---|
| `action` | enum | Exact machine action (table below) |
| `spoken` | string | Short, calm phrase ready for TTS (e.g., `"Left turn ahead"`) |
| `priority` | enum | `FAULT` (highest) · `SAFETY` (V2) · `ROUTE` (normal) |
| `status` | enum | `LEARNING` · `ON_ROUTE` · `UNCERTAIN` · `OFF_ROUTE` · `FAULT` |
| `route_id` | string | Active taught route ID |
| `matched_edge_id` | string or `null` | Which route segment the user is on |
| `matched_node_id` | integer or `null` | Closest matched landmark keyframe |
| `progress_percent` | integer (`0–100`) | Approximate progress along the current route |
| `confidence_label` | enum | `HIGH` · `MEDIUM` · `LOW` · `NONE` (honest heuristic label, never claimed as exact probability) |
| `timestamp_ns` | integer | Source packet timestamp |
| `reason` | string | Human-readable explanation for logs & research debugging |

### 9.3 Complete `UserAction` Vocabulary

| `action` | `priority` | Default Spoken Cue | Trigger Condition |
|---|---|---|---|
| `CONTINUE_STRAIGHT` | `ROUTE` | `"Go straight"` *(rate-limited)* | Clearly on route, heading matches, no turn close ahead |
| `PREPARE_LEFT` | `ROUTE` | `"Left turn ahead"` | Approaching a left-turn keyframe (2–4 landmarks ahead) |
| `PREPARE_RIGHT` | `ROUTE` | `"Right turn ahead"` | Approaching a right-turn keyframe (2–4 landmarks ahead) |
| `TURN_LEFT` | `ROUTE` | `"Turn left"` | Reached a left-turn junction landmark |
| `TURN_RIGHT` | `ROUTE` | `"Turn right"` | Reached a right-turn junction landmark |
| `TURN_AROUND` | `ROUTE` | `"Turn around"` | Heading is reversed relative to the intended route direction |
| `ARRIVED` | `ROUTE` | `"You have arrived"` | Reached the final landmark of the active route |
| `SLOW_DOWN_UNCERTAIN` | `ROUTE` | `"Uncertain, walk slowly"` | Two places look too similar, image briefly poor, or match still warming up |
| `STOP_OFF_ROUTE` | `ROUTE` | `"Off route, please pause"` | Live view stays unfamiliar across several consecutive frames |
| `STOP_OBSTACLE` *(V2)* | `SAFETY` | `"Stop, obstacle ahead"` | V2 ToF distance is valid and closer than stop threshold |
| `STOP_SENSOR_FAULT` | `FAULT` | `"Sensor disconnected, pause"` | No fresh packet for `> 1.0 s`, camera stopped, or IMU broken |

### 9.4 Exact Engine Lifecycle Methods
- `start_learning(route_id, direction_label)` — resets buffers, starts short stationary gyro bias check, prepares empty route map.
- `learn(packet)` — processes one incoming packet, decides whether to add a landmark keyframe, tags turns and stops, returns live feedback (e.g., `"Saved 12 landmarks"`).
- `finish_learning()` — validates minimum landmarks, links consecutive landmarks and edges, saves route map + encoder fingerprint to disk.
- `start_assist(route_id, mode)` — loads saved route map, verifies encoder fingerprint matches the active model (refuses incompatible routes!), resets sliding DTW window to global warmup.
- `assist(packet)` — processes one incoming packet and immediately returns **one `UserAction`**.
- `stop()` — cleanly flushes logs and cancels pending state.

---

## 10. Detailed Module-by-Module Implementation Spec for VXN-RAMNet

### 10.1 Stage 1 — Quality, Freshness & Sync Gate
Runs **first** on every packet, before touching the neural network:
1. **Sensor fault check:** If `camera_error` is non-null, packet age exceeds `1.0 s`, or IMU read errors surge → emit `STOP_SENSOR_FAULT` immediately.
2. **Timestamp sanity:** Confirm IMU timestamps strictly increase and all values are finite numbers. Skip bad rows and record them in stats.
3. **Visual quality check:**
   - Resize/inspect brightness and contrast to reject completely dark, covered-lens, blank, or blown-out white frames.
   - Check image sharpness (blur detection) and flag frames captured during a sudden sharp rotation spike from the gyroscope.
4. **Behavior on bad frame:** Do **not** save bad frames in Learning Mode. In Assist Mode, do **not** falsely scream `"Off route"` on a single blurry frame — hold brief context and emit `SLOW_DOWN_UNCERTAIN` only if poor frames persist.

### 10.2 Stage 2A — Vision Reader (`EfficientNet-B0`, Single Unified Stack)
- **Model:** Frozen pretrained `EfficientNet-B0` (no custom training required for V1), outputting one compact **1,280-number visual fingerprint** per photo, scaled to unit length so any two photos can be compared fairly.
- **Input preprocessing:** Exact fixed resize to `224 × 224` RGB using the **exact same color order and normalization** on laptop and Android.
- **Export format:** Export **one single canonical model file** (recommended: **LiteRT / TFLite FP16** for Android, *or* **ONNX FP16** if you prefer ONNX Runtime on both). Do **not** mix Keras-extracted memories with PyTorch-extracted queries.
- **Parity gate (mandatory before field walks):** Run 20 test photos through both the Python reference model and the Android runtime. Confirm the similarity scores match virtually identically (tiny floating-point difference only) before trusting saved routes.
- **Record the model fingerprint:** Store the exact SHA-256 hash of the exported model file inside every saved route memory and reject loading if they ever mismatch.

### 10.3 Stage 2B — Motion Reader (Practical Waist-Belt IMU Engine)
**What we intentionally DO NOT do:** We do **not** try to calculate centimeter-accurate walking distance by double-integrating accelerometer data. On a waist belt during real walking, that always drifts badly.

**What we DO extract reliably from each `0.5 s` causal rolling window (~`50` IMU rows):**
1. **Motion State (`WALKING` or `STOPPED`):** Detected from combined acceleration variation and gyroscope activity, with hysteresis so standing still doesn't flicker between states.
2. **Gravity Direction (Tilt-Tolerant Up Reference):** Tracked gently during steady moments so turning angle measures **horizontal body rotation** even if the belt sits slightly tilted on the wearer's waist.
3. **Recent Turn Angle & Discrete Turn Event:** Accumulates horizontal turn angle smoothly while turning and labels clear events:
   - **`NONE`** — walking essentially straight or paused
   - **`LEFT`** — clear sustained left turn
   - **`RIGHT`** — clear sustained right turn
   - **`TURNAROUND`** — sustained roughly half-circle (`~180°`) reversal
   *(Tiny brief body sways or bumps are ignored via minimum angle and minimum duration rules.)*
4. **Steadiness Flag:** Marks whether the wearer was stable enough during the camera frame to trust visual matching fully.

### 10.4 Stage 3A — Learning Mode: Adaptive Route Memory Graph
Instead of saving every redundant photo (which bloats storage and slows matching) and instead of hardcoding "1 junction, 2 branches":

- **When to save a new landmark node:** Save a new node **only** when at least one of these happens:
  1. The current view looks noticeably different from the last saved landmark (visual similarity drops below the keyframe threshold), **OR**
  2. The user has turned significantly since the last saved landmark, **OR**
  3. A discrete turn event (`LEFT` / `RIGHT` / `TURNAROUND`) or a `STOPPED → WALKING` transition occurred.
- **What each saved landmark node stores:**
  - Unique `node_id` and `edge_id` (segment identifier)
  - Visual fingerprint (`1,280` numbers stored compactly in half-precision to cut memory in half)
  - Gravity direction reference
  - Accumulated turn angle since previous node & discrete `turn_tag` (`NONE`, `LEFT`, `RIGHT`, `TURNAROUND`)
  - Motion state (`WALKING` / `STOPPED`)
  - Relative elapsed time and original frame index
- **Why it works for any route:** Supports straight corridors, L-turns, U-turns, T-junctions, and multi-room campus routes of any length — a typical 5-minute walk shrinks from ~`600` frames down to ~`80–150` crisp landmarks (well under `0.5 MB` on the phone!).
- **Solving the 180° Return Problem Properly:** A forward-facing belt camera sees a **completely different view** when walking back home. Never rely on horizontally flipping forward images to fake a return trip. Instead, **offer a clean two-part teach flow**:
  - **Outbound Edge (`forward`):** Walk Start → Destination.
  - **Return Edge (`reverse`, optional):** Turn around, tap **"Teach Return"**, and walk Destination → Start.  
  That gives rock-solid same-direction visual landmarks in both directions!

### 10.5 Stage 3B — Assist Mode: Live DTW Syncing & Turn Double-Checking
Runs on a strictly **bounded recent window** of the user's last few frames (so compute stays fast and constant even for long routes):

1. **Startup / Warmup (first ~3 frames):** Compare incoming frames broadly across the selected route map to discover where the user actually started (works even if starting partway down a corridor!).
2. **Ongoing Live Tracking (Causal Subsequence DTW):**
   - Compares the short recent sequence of live photos against a local neighborhood around the current route landmark.
   - Allows the user to **walk faster, walk slower, or pause** without losing alignment (staying on the same landmark or advancing a few landmarks at a time).
   - **Never** forces the user to be at the start or end of the map.
3. **Turn-Gated IMU Double-Check (Crucial Design):**
   - **When walking straight:** Rely on the **camera alone**. Do **not** penalize visual matching for minor belt bounce, sway, or pace differences (this prevents the fusion drop seen in Checkpoint 05!).
   - **When a clear turn happens:** Cross-check the live IMU turn direction against the expected turn on the route map. If the map expects **LEFT** and the user actually turned **RIGHT**, flag a mismatch immediately rather than silently continuing!
4. **Lost-Match & Relocalization:**
   - If visual similarity drops below the familiar threshold or there is a packet gap `> 1.5 s`, widen the search back across the whole route map for a short warmup period before trusting a new match location.
5. **Upcoming Turn Lookahead:**
   - Once cleanly locked onto a landmark, look **2 to 4 landmarks ahead** on the active edge:
     - Approaching a turn → prepare `PREPARE_LEFT` / `PREPARE_RIGHT`
     - At the turn landmark → issue `TURN_LEFT` / `TURN_RIGHT`
     - At the final landmark → issue `ARRIVED`

### 10.6 Stage 4 — Honest Decision & Abstention Policy (Ordered Rules)
Every `0.5 s` tick walks through these checks **strictly in order** — the first matching rule wins:

1. **Sensor / Link Fault?** (`age > 1.0 s`, camera dead, or IMU invalid) → **`STOP_SENSOR_FAULT`**
2. **Obstacle Too Close? (V2 ToF only)** (valid `tof_distance_mm` below stop threshold) → **`STOP_OBSTACLE`** *(works even if route state is uncertain or off-route!)*
3. **Clearly Unfamiliar?** (best similarity stays below unknown floor for several consecutive frames) → **`STOP_OFF_ROUTE`**
4. **Ambiguous / Not Enough Margin?** (two different parts of the route look too similar, still warming up, or image quality is poor) → **`SLOW_DOWN_UNCERTAIN`** *(abstains honestly instead of guessing!)*
5. **Confidently On Route?** → Emit **`TURN_AROUND`**, **`TURN_LEFT`**, **`TURN_RIGHT`**, **`PREPARE_LEFT`**, **`PREPARE_RIGHT`**, **`ARRIVED`**, or **`CONTINUE_STRAIGHT`**.

**Anti-Chatter Hysteresis Rules:**
- Require a short streak of consistent readings (e.g., `2–3` frames) before flipping into `OFF_ROUTE` or switching turns — except **`STOP_SENSOR_FAULT`** and V2 **`STOP_OBSTACLE`**, which fire **immediately** on the first valid trigger!
- Do **not** repeat `"Go straight"` every `0.5 s`. Speak it calmly only when entering straight mode or on a gentle reminder interval (e.g., every `8–12 s`, configurable).

---

## 11. Three-Channel Audio & Bone-Conduction Output Policy

Never blend obstacle warnings, connection faults, and route guesses into one single gate. Keep **three strictly independent channels**:

| Priority | Channel | Source | Can Interrupt? | Example Spoken Phrase |
|---|---|---|---|---|
| **P1 (Highest)** | **Fault Channel** | Phone Watchdog & hardware checks | Interrupts everything immediately | `"Sensor disconnected, please pause"` |
| **P2 (V2 Safety)** | **Obstacle Channel** | `VL53L0X` ToF distance sensor | Interrupts Route speech immediately | `"Stop, obstacle ahead"` |
| **P3 (Normal)** | **Route Channel** | VXN-RAMNet `UserAction` | Flushes older queued Route speech when state changes | `"Left turn ahead"`, `"Turn left"`, `"Off route, pause"` |

### Audio UX Rules for Bone-Conduction Earphones
- **Short and crisp:** Keep every cue to `2–5 words` so it never masks ambient street or corridor sounds.
- **Cancel stale cues immediately:** If the user already passed a turn or tapped **STOP**, flush the TTS queue instantly — never speak yesterday's instruction.
- **Offline voice verified:** Provision and test a local Android TTS voice in Airplane Mode before any field test.
- **No false "safe" phrasing:** Never say `"Path is clear"` or `"Safe to cross"` — VisionX only reports **route recognition** (and local forward proximity in V2).

---

## 12. Failure Modes, Watchdogs & Safe Recovery

| Failure Scenario | What Happens Automatically | User Experience / Recovery |
|---|---|---|
| **Belt Wi-Fi drops / Pi loses power** | Watchdog hits `1.0 s` timeout → flushes TTS → triggers `STOP_SENSOR_FAULT` | Hears `"Sensor disconnected, please pause"`; stops silently resuming stale cues |
| **Camera ribbon comes loose / crashes** | Pi sets `camera_error` in next packet → Android triggers `STOP_SENSOR_FAULT` | Immediate spoken warning; instructs user to pause |
| **Camera blocked / very dark hallway** | Quality gate flags consecutive bad frames; does **not** confuse with wrong route | Hears `"Uncertain, walk slowly"` (never forces a wrong turn) |
| **User walks into an unknown corridor** | Visual similarity stays low for consecutive ticks → `STOP_OFF_ROUTE` | Hears `"Off route, please pause"`; relocalization keeps watching quietly |
| **Two identical-looking corridors** | Top-2 candidate margin is too narrow → `SLOW_DOWN_UNCERTAIN` | Hears `"Uncertain, walk slowly"` until a distinctive landmark or turn resolves it |
| **User pauses mid-route or ties a shoe** | Motion Reader sees `STOPPED`; DTW allows staying on current node | No false `"Off route"`, no spamming turns |
| **Phone slows down temporarily** | Bounded 1–2 slot queue drops old frames; IMU rows still kept | Always matches the **current** view, never lags 5 seconds behind |
| **Mismatched route model version** | App checks saved route's model SHA-256 before starting Assist Mode | Refuses to load incompatible route cleanly with a clear message |
| **User presses manual STOP** | Cancels all queued speech, halts Assist/Learning, saves partial log | Immediate silence and clean return to idle screen |

---

## 13. Local Storage, Route Memory Format & Session Logging

Every taught route and every test run lives cleanly on the phone in self-contained folders (no cloud dependency):

### 13.1 Taught Route Folder (`routes/<route_id>/`)
- `manifest.json` — route ID, creation date, direction (`forward` / `reverse`), landmark count, encoder model name & SHA-256 hash, calibration version, schema version.
- `nodes.json` — ordered metadata for every landmark (`node_id`, `edge_id`, `turn_tag`, `motion_state`, `accum_yaw_deg`, `gravity_dir`, `timestamp_ns`).
- `embeddings.bin` (or `.npz`) — half-precision visual fingerprints aligned 1-to-1 with `nodes.json`.
- `keyframes/` *(optional, debug only)* — thumbnail images so you can visually inspect which landmarks were saved during research.

### 13.2 Session Test Log (`sessions/<session_id>/`)
Fixes the exact logging gap from Checkpoint 05 (where live query embeddings were missing!):
- `session_meta.json` — device model, OS, belt firmware/script version, active route ID, model SHA-256, calibration file used.
- `imu_raw_and_cal.csv` — every IMU row (raw + calibrated) with `pi_monotonic_ns`.
- `frames_index.csv` — `frame_id`, `pi_monotonic_ns`, `phone_received_ns`, `dropped_flag`, `quality_flag`.
- `frames/` *(optional for field privacy; enabled for research)* — captured JPEGs.
- `embeddings_query.bin` (or `.npz`) — **every live query visual fingerprint**, enabling 100% exact offline replay!
- `actions.jsonl` — every emitted `UserAction`, inference time (`ms`), packet age (`ms`), matched node, top similarity, margin, and reason string.

---

## 14. VXN-RAMNet as an Independent Research Prototype

Because VXN-RAMNet's contract is purely **`SensorPacket → UserAction`**, it can be evaluated, ablated, and published as a standalone research contribution independent of the belt hardware:

### 14.1 Clean, Publishable Research Comparisons (Ablations)
| Study | What It Compares | Main Metrics Reported |
|---|---|---|
| **A1 · Adaptive Keyframes** | Saving every frame vs. adaptive landmarks (visual change or turn) | Route memory size (`KB`), processing speed (`ms`), accuracy |
| **A2 · Turn-Gated IMU** | Camera-only vs. always-on IMU vs. **turn-gated IMU** | Wrong-turn rate, visual-confusion rejection, overall consistency |
| **A3 · Honest Abstention** | Forced-choice guessing vs. `ON_ROUTE / UNCERTAIN / OFF_ROUTE` | Accepted-error rate, coverage (how often it answers), unknown false-accept rate |
| **A4 · Real-World Conditions** | Same-day walk vs. new day, different lighting, faster/slower pace, crowds, intentional off-route detours | Reacquisition speed, off-route detection rate, turn timing accuracy |
| **A5 · Desktop ↔ Phone Parity** | Python reference engine vs. Android runtime (LiteRT/ONNX FP16) | Similarity score agreement, `p95` packet-to-speech latency (`< 500 ms` target), RAM, battery drain/hr |

### 14.2 Scientific Honesty Rules
- Keep **development**, **threshold calibration**, and **final held-out test walks** strictly separate.
- Never tune thresholds on the final test walks.
- Preserve failed runs, disconnects, and negative results alongside successful ones.
- Always report **how often the system abstained (`UNCERTAIN`)** next to how accurate accepted decisions were — high accuracy from answering only easy frames is misleading without coverage.

---

## 15. Recommended Code Folder Structure (Android + Python)

### 15.1 Public `VXN-RAMNet` Research Repo (v1.0 Streaming Core)
```text
VXN-RAMNet/
├── src/vxn_ramnet/
│   ├── contracts.py           # SensorPacket, UserAction, RouteMemory schemas
│   ├── quality_gate.py        # Freshness, brightness, blur & timestamp checks
│   ├── encoder.py             # Single EfficientNet-B0 wrapper (ONNX / LiteRT)
│   ├── imu_kinematics.py      # 0.5 s causal motion state, tilt-tolerant yaw & turns
│   ├── memory_graph.py        # Adaptive keyframe insertion & directed graph store
│   ├── online_dtw.py          # Bounded causal subsequence DTW + turn-gated cost
│   ├── decision_policy.py     # Ordered rules, hysteresis & UserAction builder
│   ├── logger.py              # Full replayable session logger (incl. embeddings!)
│   └── engine.py              # Public VXNRamNet class: learn() / assist()
├── legacy_v04/                # Frozen v0.4.0 offline baseline (kept intact)
├── tests/                     # Unit, replay, parity & off-route tests
└── docs/
```

### 15.2 Private `VisionX` Product Repo
```text
VisionX/
├── belt-hardware/             # v1 belt layout, wiring, CAD, v2 VL53L0X notes
├── pi-node/                   # visionx_server.py, visionx_server_v2.py, AP setup
├── android-app/               # Android companion app:
│   ├── network/               #   Pi AP helper, TCP 8766 reader, watchdog
│   ├── calibration/           #   visionx_calibration.json loader & applicator
│   ├── engine/                #   VXN-RAMNet port + exported EfficientNet-B0 FP16
│   ├── storage/               #   Local route maps & session logger
│   ├── audio/                 #   3-channel arbiter, stale-cue cancel, offline TTS
│   └── ui/                    #   Accessible Learn / Assist / Stop screens
├── laptop-live/               # Existing CP05 live test & debug harness
├── docs/                      # This architecture spec, handovers & runbooks
├── experiments/               # Field-walk logs & summary reports
└── verification/              # Checksums & replay scripts
```

---

## 16. Current Baseline Reality vs. V1 Build Checklist

| Step | Milestone | Current Status | Done When |
|---|---|---|---|
| **1** | Belt V1 wiring & Pi sensor verification | **Done (Dec 30, 2026)** | Camera + BMI270 + V2 TCP `8766` verified |
| **2** | Pi auto-start **Wi-Fi AP mode** + **SD-card protection** | **Next** | Turn switch ON → Pi hotspot appears automatically; hard power-off does not corrupt SD |
| **3** | Rigid belt assembly + battery endurance test | **Next** | Measured minutes on `1200 mAh` cell; no `IP5310` auto-sleep; no Pi throttling |
| **4** | Unified **`vxn_ramnet v1.0`** streaming core (Python) | **To Build** | `learn()` / `assist()` works end-to-end; saves **all** query embeddings |
| **5** | **Export single `EfficientNet-B0` FP16 model** | **To Build** | Verified score parity between Python and Android runtime |
| **6** | **Real worn-belt walking data** (turns + return walks) | **To Collect** | At least 1 multi-turn indoor route taught & walked repeatedly (forward + reverse) |
| **7** | **Android App V1 + Bone-Conduction TTS** | **To Build** | Pi AP → `2 FPS` → VXN-RAMNet → spoken cues under `500 ms` `p95`, clean disconnect alerts |
| **8** | **Field validation (V1 Complete)** | **Final V1 Gate** | Controlled campus walks with turns, pauses, lighting shifts & off-route checks |

---

## 17. VisionX V2 Extension Path (VL53L0X ToF Distance Sensor)

Because **V1 already reserves the exact hooks**, upgrading to **VisionX V2** requires **zero architectural rewrite**:
1. **Hardware:** Wire `VL53L0X` to the same 4 I²C pins on the Pi (`0x29`, no conflict with `BMI270` `0x69`).
2. **Pi node:** Read distance + valid-range status and attach the optional `tof` object to each `visionx-2` packet.
3. **Android receiver:** Pass `tof_distance_mm` into both `SensorPacket` and the **P2 Obstacle Channel**.
4. **Safety behavior:** Trigger `"Stop, obstacle ahead"` immediately whenever distance is valid and below the stop threshold — **completely independent** of whether VXN-RAMNet says `ON_ROUTE`, `UNCERTAIN`, or `OFF_ROUTE`.
5. **Known limit (keep honest):** A single forward waist-height ToF beam detects walls, doors, and torso-height obstacles straight ahead — it does **not** detect stairs down, curbs, low floor clutter, or overhead branches.

---

*End of `VisionX_Architecture_2026-12-31.md` — VisionX V1 & VXN-RAMNet Master Implementation Specification.*
