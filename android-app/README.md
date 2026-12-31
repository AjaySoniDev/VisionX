# VisionX V1 — React Native Android App

Complete **React Native `0.76.5`** (Expo `~52`) companion app embedding **`VXN-RAMNet v2`** (`EfficientNet-B0` LiteRT FP16, **zero YOLO / object detection**), connecting directly to your **`VisionX-Belt` Pi Zero 2 W AP (`192.168.4.1:8766`)**, with **earphone-free amplitude-graded haptics** and **3-channel offline speech**.

> **Prebuilt APK:** Download the latest `app-debug.apk` from this repository's **GitHub Releases** page (not committed directly to git).

## Key Features
- **Custom interlocking `VX` monogram logo (`assets/visionx_logo.svg` / `.png`):** Used in the header, compact centered splash screen (`40%`), and all Android launcher icon densities (`mipmap-mdpi` → `xxxhdpi`).
- **3 Zero-Scroll Dark Monochrome Screens:**
  - **Home (`src/screens/HomeScreen.tsx`):** `VX` logo, single status pill (`OFFLINE` / `CONNECTED`), IP + Connect/Disconnect row, live `PKT` / `|a|` / `HDG`, single stored route memory bar (+ `Delete` with confirmation), and two large entry buttons (**Teach Route** and **Start Guiding** — prompts to teach first if no route exists).
  - **Teach Route (`src/screens/TeachScreen.tsx`):** Live `OV5647` camera preview + `Light X/255`, `LANDMARKS` counter, final turn pill (`STRAIGHT` / `LEFT` / `RIGHT` / `180°` — never `"TURNING"`), `HDG` / `|a|` / `MOTION`, last 2 saved nodes, pinned `Start Teaching` / `Finish & Save` / `Cancel`.
  - **Start Guiding (`src/screens/GuideScreen.tsx`):** `Forward` / `Return (180°)` (auto-mirrors Forward if no separate Reverse pass exists), giant directional glyph + spoken instruction, progress bar, `SIM` / `DTW` / `ERR` / `TURN`, pinned `Begin Guidance` / `STOP`.
- **Two Custom Native Android (Kotlin) Modules:**
  - `android/app/src/main/java/com/visionx/assistive/WifiBinderModule.kt` — Automatically binds sockets to `TRANSPORT_WIFI` (`ConnectivityManager.bindProcessToNetwork`) so `192.168.4.1:8766` works even when **5G/4G mobile data is left ON**.
  - `android/app/src/main/java/com/visionx/assistive/HapticsModule.kt` — Amplitude-graded Android `VibrationEffect` waveforms (`0–255`) from micro/light UI taps and straight heartbeats up to firm `LEFT`/`RIGHT` signatures, escalating `180°` bursts, and max-intensity obstacle/fault alarms.
- **Bundled Model & Calibration (`assets/`):**
  - `efficientnet_b0_embed_fp16.tflite` (`8.12 MB`, embedding-only)
  - `model_manifest.json` (`SHA-256` pinned)
  - `visionx_calibration.json` (verified full-precision `BMI270` 3-axis calibration)
- **Upgraded `VXN-RAMNet v2` Core (`src/vxn/`):**
  - `contracts.ts` — Hardware-agnostic `SensorPacket → UserAction` contract + `RouteMemory` (`schemaVersion: '2.0.0'`).
  - `calibration.ts` — Applies 3-axis calibration once (no double calibration).
  - `imuKinematics.ts` — Tilt-proof gravity `"True Up"`, 3D gyro perpendicularity check (`yawDominance >= 0.55`) rejecting pitch/roll tilts & small wobbles, stationary online gyro-bias adaptation, snappy `0.35 s` settle, `130°` `TURNAROUND` safety lock (never splits a `180°` reverse into `LEFT`/`RIGHT`).
  - `qualityGate.ts` — Freshness, motion-blur, low-light (`>= 8/255`), and automatic gravity roll-leveling (`224×224` RGB tensor).
  - `encoder.ts` — Native `EfficientNet-B0` LiteRT FP16 inference + L2 normalization.
  - `memoryGraph.ts` — Adaptive keyframe graph builder with automatic `junctions` detection (`cos >= 0.84`, diverging headings `>= 40°`) and `buildAutoReverseNodes()`.
  - `onlineDtw.ts` — 10-frame causal DP matcher fusing visual similarity + circular IMU heading alignment + confirmed turns + motion consistency, with adaptive heading lock and 2-frame turn consensus.
  - `decisionPolicy.ts` — Priority order: `STOP_SENSOR_FAULT` > `STOP_OBSTACLE` (V2 ToF) > `TURN_AROUND` (180° reversal / conflict) > `STOP_OFF_ROUTE` > `SLOW_DOWN_UNCERTAIN` > `ARRIVED` > turn/lookahead cues > `CONTINUE_STRAIGHT`.
  - `engine.ts` — Unified `init()`, `startLearning()`, `learn()`, `finishLearning()`, `startAssist()`, `assist()`, `stop()`.
- **Transport, Speech, Storage:** `src/network/visionxClient.ts` (`visionx-2` binary framing with safe `Uint8Array` decoding), `src/audio/speechArbiter.ts`, `src/haptics/haptics.ts`, `src/storage/routeStore.ts`.

## Build From Source (Windows / PowerShell)

Requirements: **Node.js LTS**, **OpenJDK 17**, **Android SDK** (`ANDROID_HOME` set).

```powershell
cd android-app
$env:JAVA_HOME = "C:\Program Files\Microsoft\jdk-17.0.21.103-hotspot"
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

npm install --legacy-peer-deps
npx tsc --noEmit
npx expo export:embed --platform android --dev false --entry-file index.js `
  --bundle-output android/app/src/main/assets/index.android.bundle `
  --assets-dest android/app/src/main/res

cd android
.\gradlew.bat assembleDebug --no-daemon
```

Output APK:
```text
android-app\android\app\build\outputs\apk\debug\app-debug.apk
```

### Install Directly via USB (`adb`)
```powershell
& "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" install -r "android-app\android\app\build\outputs\apk\debug\app-debug.apk"
```

## Live Test Checklist
1. Power on **VisionX-Belt** (`AD2212`), wait ~`35 s`.
2. Connect phone Wi-Fi to **`VisionX-Belt`** (5G/4G can stay ON).
3. Open **VisionX** → tap **Connect** → confirm `CONNECTED`, `PKT` counting, and `|a| ≈ 9.8`.
4. Tap **Teach Route** → verify live camera preview & `Light X/255` → **Start Teaching** → walk with turns (`LEFT`, `RIGHT`, `180°`) → **Finish & Save**.
5. Return Home → tap **Start Guiding** → test **Forward** and **Return (180°)** with voice and haptics.

*(Note: Build outputs such as `node_modules/`, `android/**/build/`, `.gradle/`, `index.android.bundle`, and `app-debug.apk` are intentionally excluded from git commits.)*
