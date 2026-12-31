# VisionX V1 — Complete Raspberry Pi Zero 2 W Setup, Calibration, Sync & Verification Guide

**Document:** `Pi_Zero_2W_Setup_and_Verification_Guide.md`  
**Date:** 31 December 2026  
**Goal:** Finish and lock the **entire Raspberry Pi Zero 2 W belt node** (`OV5647` Camera V1.3 + `BMI270 Nano` IMU + `18650`/`IP5310`/`AD2212` power) so that flipping the belt ON automatically starts its **Wi-Fi hotspot** and **2 FPS synced streaming server** — verified end-to-end from your **Windows laptop + Jupyter Notebook** before moving to the Android app.

> **Order rule:** Follow Steps **1 → 10** strictly in order. Do **not** enable Read-Only OverlayFS (Step 9) until Steps 1–8 are completely tested and passing!

---

## Table of Contents

1. [Exact Hardware Baseline & Pre-Flight Checklist](#1-exact-hardware-baseline--pre-flight-checklist)
2. [Step 1 — Flat-Surface Rigid Mount & Axis Map](#2-step-1--flat-surface-rigid-mount--axis-map)
3. [Step 2 — Pre-Flight Pi Check (Stop Old Server)](#3-step-2--pre-flight-pi-check-stop-old-server)
4. [Step 3 — Verify Genuine Fresh `100 Hz` IMU Readings](#4-step-3--verify-genuine-fresh-100-hz-imu-readings)
5. [Step 4 — Full-Precision 3-Axis `BMI270` Calibration](#5-step-4--full-precision-3-axis-bmi270-calibration)
6. [Step 5 — Configure & Verify `OV5647` Camera Quality (`640×480`)](#6-step-5--configure--verify-ov5647-camera-quality-640480)
7. [Step 6 — Measure True Camera ↔ IMU Lag & Roll-Tilt Sign](#7-step-6--measure-true-camera--imu-lag--roll-tilt-sign)
8. [Step 7 — Harden `visionx_server_v2.py` (Clean `SIGTERM` & Shutdown)](#8-step-7--harden-visionx_server_v2py-clean-sigterm--shutdown)
9. [Step 8 — Auto-Start Standalone Wi-Fi Hotspot (AP Mode)](#9-step-8--auto-start-standalone-wi-fi-hotspot-ap-mode)
10. [Step 9 — Auto-Start Streaming Server (`systemd`) & SD-Card Protection](#10-step-9--auto-start-streaming-server-systemd--sd-card-protection)
11. [Step 10 — Final Laptop + Jupyter Verification Over Pi Hotspot](#11-step-10--final-laptop--jupyter-verification-over-pi-hotspot)
12. [Pi Sign-Off Checklist (Ready for Android)](#12-pi-sign-off-checklist-ready-for-android)
13. [Quick Troubleshooting Table](#13-quick-troubleshooting-table)

---

## 1. Exact Hardware Baseline & Pre-Flight Checklist

| Item | Spec / Connection |
|---|---|
| **Board** | Raspberry Pi Zero 2 W (`Rev 1.0`), Raspberry Pi OS Lite 64-bit, project path `~/VisionX`, Python venv `~/VisionX/.venv` |
| **Camera** | `OV5647` Camera V1.3 (`24 × 25 mm`), `22 ↔ 15 pin` CSI flex ribbon |
| **IMU** | `BMI270 Nano` (`7 × 14 mm`, Qwiic, I²C address `0x69`, chip ID `0x24`) |
| **IMU Wiring** | `Pi P39 → GND`, `Pi P1 → 3V3`, `Pi P3 → SDA`, `Pi P5 → SCL` |
| **Power** | `18650 (1200 mAh) → IP5310 (USB-C in / USB-A 5 V out) → AD2212 Switch (high-side VBUS) → Pi PWR IN` (direct `GND` return) |
| **Stream Protocol** | `visionx-2`, TCP port `8766`, `100 Hz` IMU + `2 FPS` `640×480` MJPEG, uncalibrated SI from Pi |
| **Current Verified Baseline** | Dec 30, 2026: Pi booted, `throttled=0x0`, `BMI270` `0x24` ok, `OV5647` enumerated, `99.994 Hz` / `2.0 FPS` / `0` drops over shared LAN |
| **V2 Future Slot (Leave Empty Now)** | `VL53L0X` ToF sensor shares `P1/P39/P3/P5` at address `0x29` (no conflict with `0x69`) |

---

## 2. Step 1 — Flat-Surface Rigid Mount & Axis Map

Do this **before** running any calibration.

1. Place the **camera (`OV5647`) and IMU (`BMI270 Nano`) rigidly together** on a flat, sturdy surface with **zero wobble or flex** between them (tape, screws, or rigid plate).
2. Point the camera lens straight ahead toward a well-lit room or wall (with clear edges/doorframe visible for later sync testing).
3. Secure the CSI ribbon and Qwiic I²C wires so pulling slightly on a wire does **not** shift either board.
4. **Write down your exact axis map** (which printed `BMI270` axis points each way when facing the same direction as the camera lens):

```json
{
  "mount": "VisionX Belt V1 Rigid Plate",
  "forward_axis": "+X (update to match your board)",
  "right_axis": "+Y (update to match your board)",
  "up_axis": "+Z (update to match your board)",
  "note": "Do not move or flex BMI270 relative to OV5647 after calibration."
}
```

Save this mapping as `~/VisionX/axis_map.json` (and copy it into your repo later).

> **Why this handles imperfect wearing later:** Once this rigid plate is calibrated, the phone/laptop uses **gravity** to automatically find "True Up" even if a visually impaired wearer puts the belt on slightly higher, lower, or crooked!

---

## 3. Step 2 — Pre-Flight Pi Check (Stop Old Server)

SSH into your Pi from Windows PowerShell:

```powershell
ssh ajay@pi-zero.local
```

Inside the Pi terminal:

```bash
# 1. Stop any running streaming server or camera process first
pkill -f visionx_server || true
pkill -x rpicam-vid || true

# 2. Check no listener remains on port 8765 / 8766
ss -ltn | grep -E '8765|8766' || echo "OK: ports clear"

# 3. Check power health, storage, and I2C device
vcgencmd get_throttled          # Expect: throttled=0x0
df -h /                         # Confirm plenty of free space
i2cdetect -y 1                  # Expect: 69 visible

# 4. Run existing offline verifier (keep IMU completely still!)
cd ~/VisionX
.venv/bin/python verify_visionx.py
```

**Pass criteria:** `throttled=0x0`, `0x69` detected, `verify_visionx.py` prints `PASS` for chip ID `0x24`, stationary check, and camera JPEG marker pairs.

---

## 4. Step 3 — Verify Genuine Fresh `100 Hz` IMU Readings

Your Dec 30 verification noted: *"Host polling does not prove fresh samples."*  
This step confirms the `BMI270` hardware is actually generating new readings at `≥ 100 Hz`.

Create and run `~/VisionX/check_imu_freshness.py`:

```bash
cat <<'EOF' > ~/VisionX/check_imu_freshness.py
#!/usr/bin/env python3
import struct, time
from bmi270.BMI270 import BMI270

imu = BMI270(0x69)
chip_id = imu.bus.read_byte_data(imu.address, 0x00)
imu.load_config_file()
imu.set_mode("normal")

acc_conf = imu.bus.read_byte_data(imu.address, 0x40)
acc_range = imu.bus.read_byte_data(imu.address, 0x41)
gyr_conf = imu.bus.read_byte_data(imu.address, 0x42)
gyr_range = imu.bus.read_byte_data(imu.address, 0x43)

print(f"Chip ID:   0x{chip_id:02X} (expect 0x24)")
print(f"ACC_CONF:  0x{acc_conf:02X}  ACC_RANGE: 0x{acc_range:02X}")
print(f"GYR_CONF:  0x{gyr_conf:02X}  GYR_RANGE: 0x{gyr_range:02X}")
print("Gently tilt/move the belt plate for 10 seconds...")
time.sleep(1)

prev = None
dups = 0
total = 0
zeros = 0
t0 = time.monotonic()
deadline = t0
while time.monotonic() - t0 < 10.0:
    raw = struct.unpack("<6h", bytes(imu.bus.read_i2c_block_data(imu.address, 0x0C, 12)))
    total += 1
    if not any(raw):
        zeros += 1
    elif prev is not None and raw == prev:
        dups += 1
    prev = raw
    deadline += 0.01
    sleep_s = deadline - time.monotonic()
    if sleep_s > 0:
        time.sleep(sleep_s)

elapsed = time.monotonic() - t0
print(f"Samples: {total} in {elapsed:.2f}s ({total/elapsed:.2f} Hz)")
print(f"Zero reads: {zeros} | Exact duplicate consecutive reads: {dups} ({100*dups/max(1,total):.2f}%)")
if zeros == 0 and dups < max(5, total * 0.02):
    print("PASS: BMI270 delivers genuinely fresh ~100 Hz readings.")
else:
    print("RECHECK: inspect ACC_CONF/GYR_CONF ODR settings or I2C bus.")
EOF
.venv/bin/python ~/VisionX/check_imu_freshness.py
```

**Pass criteria:** `Chip ID 0x24`, `Zero reads: 0`, duplicate consecutive reads `< 2%` while gently moving.

---

## 5. Step 4 — Full-Precision 3-Axis `BMI270` Calibration

Your old `visionx_calibration.json` has two flaws:
1. Numbers were rounded from Nov 28.
2. `gyroscope_bias` had `Y = 0.0` and `Z = 0.0` (missing two axes!).

Run a clean **6-position accelerometer + 60-second 3-axis gyroscope calibration** on the flat surface:

```bash
cat <<'EOF' > ~/VisionX/calibrate_bmi270_full.py
#!/usr/bin/env python3
"""Guided 6-position accelerometer + 60 s 3-axis gyro calibration (full precision)."""
import json, math, statistics, struct, time
from pathlib import Path
from bmi270.BMI270 import BMI270

G_REF = 9.80665
ACC_MAP = {0: 2, 1: 4, 2: 8, 3: 16}
GYR_MAP = {0: 2000, 1: 1000, 2: 500, 3: 250, 4: 125}

def read_sample(imu):
    raw = struct.unpack("<6h", bytes(imu.bus.read_i2c_block_data(imu.address, 0x0C, 12)))
    acc = [x * imu.acc_range / 32768.0 for x in raw[:3]]
    gyr = [x * imu.gyr_range * math.pi / 180.0 / 32768.0 for x in raw[3:]]
    return acc, gyr

def capture_avg(imu, seconds, label):
    print(f"\n[{label}] Keep COMPLETELY still. Starting in 2 s...")
    time.sleep(2)
    print(f"Capturing for {seconds:.0f} s...")
    accs, gyrs = [], []
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        a, g = read_sample(imu)
        if any(a) or any(g):
            accs.append(a); gyrs.append(g)
        time.sleep(0.01)
    acc_mean = [statistics.mean(c) for c in zip(*accs)]
    gyr_mean = [statistics.mean(c) for c in zip(*gyrs)]
    print(f"  n={len(accs)}  accel_mean={[round(x, 5) for x in acc_mean]}  gyro_mean={[round(x, 6) for x in gyr_mean]}")
    return acc_mean, gyr_mean

def main():
    imu = BMI270(0x69)
    assert imu.bus.read_byte_data(imu.address, 0x00) == 0x24, "Wrong chip ID"
    imu.load_config_file()
    imu.set_mode("normal")
    imu.acc_range = ACC_MAP[imu.bus.read_byte_data(imu.address, 0x41) & 3] * G_REF
    imu.gyr_range = GYR_MAP[imu.bus.read_byte_data(imu.address, 0x43) & 7]

    faces = [
        ("1/6  +Z up (flat normal)", "+Z"),
        ("2/6  -Z up (upside down)", "-Z"),
        ("3/6  +X up (vertical edge 1)", "+X"),
        ("4/6  -X up (vertical edge 2)", "-X"),
        ("5/6  +Y up (side edge 1)", "+Y"),
        ("6/6  -Y up (side edge 2)", "-Y"),
    ]
    readings = {}
    for title, key in faces:
        input(f"\nPlace plate so {title}, then press ENTER...")
        acc_m, _ = capture_avg(imu, 6.0, title)
        readings[key] = acc_m

    # Compute per-axis bias & scale from opposite face pairs
    axes = [("X", "+X", "-X", 0), ("Y", "+Y", "-Y", 1), ("Z", "+Z", "-Z", 2)]
    acc_bias, acc_scale = [], []
    for name, pos, neg, i in axes:
        p, n = readings[pos][i], readings[neg][i]
        # Ensure orientation sign doesn't break if user flipped order
        hi, lo = max(p, n), min(p, n)
        b = 0.5 * (hi + lo)
        half = 0.5 * (hi - lo)
        if half < 7.0:
            raise RuntimeError(f"Axis {name} did not see +/-1g properly (got {hi:.2f}, {lo:.2f}). Repeat face.")
        s = G_REF / half
        acc_bias.append(b)
        acc_scale.append(s)

    # 60-second stationary 3-axis gyro bias
    input("\nPlace plate flat & completely still for 60 s GYRO bias capture, then press ENTER...")
    _, gyro_bias = capture_avg(imu, 60.0, "60 s Gyro Still")

    # Verify gravity norm on all 6 faces
    print("\n=== Verification (calibrated gravity norm per face) ===")
    max_err_pct = 0.0
    for key, raw in readings.items():
        cal = [(raw[i] - acc_bias[i]) * acc_scale[i] for i in range(3)]
        mag = math.sqrt(sum(c * c for c in cal))
        err_pct = abs(mag - G_REF) / G_REF * 100.0
        max_err_pct = max(max_err_pct, err_pct)
        print(f"  {key:>2}: |a| = {mag:.5f} m/s^2  (err {err_pct:.3f}%)")

    out = {
        "sensor": "BMI270",
        "i2c_address": "0x69",
        "accelerometer_bias": acc_bias,
        "accelerometer_scale": acc_scale,
        "gyroscope_bias": gyro_bias,
        "gravity_reference": G_REF,
        "max_face_gravity_error_percent": max_err_pct,
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "application": "Receiver only (laptop/Android); Pi emits raw uncalibrated SI readings",
    }
    dest = Path.home() / "VisionX" / "visionx_calibration.json"
    dest.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved full-precision calibration to {dest}")
    print("Status:", "PASS" if max_err_pct < 0.5 else "RECHECK")

if __name__ == "__main__":
    main()
EOF
.venv/bin/python ~/VisionX/calibrate_bmi270_full.py
```

**Pass criteria:**
- Every face `|a|` within `9.80665 ± 0.05 m/s²` (`err < 0.5%`).
- `gyroscope_bias` has **3 real nonzero measured values** (`X`, `Y`, `Z`), not `0.0` placeholders.
- Copy the new `visionx_calibration.json` to your laptop (`laptop-live/visionx_calibration.json`) and later into the Android app.

---

## 6. Step 5 — Configure & Verify `OV5647` Camera Quality (`640×480`)

Capture real test frames at the **exact streaming resolution** (`640×480`, not `2592×1944`):

```bash
mkdir -p ~/VisionX/cam_checks

# Test 1: Current default (quality 45)
rpicam-still --nopreview --width 640 --height 480 --quality 45 \
  -o ~/VisionX/cam_checks/test_q45.jpg

# Test 2: Higher quality (quality 65) for comparison
rpicam-still --nopreview --width 640 --height 480 --quality 65 \
  -o ~/VisionX/cam_checks/test_q65.jpg

# Test 3: 5-second video stream check matching visionx_server_v2.py
rpicam-vid --nopreview --width 640 --height 480 --framerate 5 \
  --codec mjpeg --quality 45 --timeout 5000 -o ~/VisionX/cam_checks/stream_q45.mjpeg

ls -lh ~/VisionX/cam_checks/
```

Copy them to Windows PowerShell to inspect visually:

```powershell
scp ajay@pi-zero.local:~/VisionX/cam_checks/*.jpg "$env:USERPROFILE\Downloads\"
```

**What to inspect in all 3 lighting levels (bright, normal indoor, dim hallway):**
- Is the lens sharply focused (no blurry smudged edges — check protective lens film is removed)?
- Are doorways, walls, and edges clearly visible (not crushed black or washed white)?
- Is there any strange green/purple tint or corruption?
- Compare `test_q45.jpg` vs `test_q65.jpg`: if `q=45` looks blocky, change `"--quality", "45"` to `"--quality", "65"` inside `visionx_server.py`. *(Bandwidth at 2 FPS stays tiny either way.)*

---

## 7. Step 6 — Measure True Camera ↔ IMU Lag & Roll-Tilt Sign

Right now, `frame_extracted_ns` records **when the JPEG finished leaving `rpicam-vid`**, not the exact shutter exposure moment. There is always a real delay (typically tens to a couple hundred milliseconds).

**15-second physical test (using your laptop + `visionx_server_v2.py`):**
1. Point the belt at a well-lit doorframe or edge with strong contrast.
2. Start streaming (`visionx_server_v2.py`) and record `15 s` with `journey_recorder.py` on your laptop:
   - `0–3 s`: hold completely still
   - `~3 s`: make **1 crisp quick left–right snap**
   - `3–6 s`: hold still
   - `~6 s`: make **1 crisp quick left–right snap**
   - `6–9 s`: hold still
   - `~9 s`: make **1 crisp quick left–right snap**
   - `9–15 s`: hold still
3. Inspect the recorded `imu.csv` + `images/*.jpg`:
   - Find the exact `pi_ns` of each **gyro peak**.
   - Find the exact `pi_ns` of the **first shifted or motion-blurred JPEG frame** right after that peak.
   - Subtract: `camera_lag_ms = (frame_extracted_ns - gyro_peak_ns) / 1,000,000`.
4. **Roll-tilt sign check:** Slowly tilt the rigid plate **15° to the left** (wait 3 s), then **15° to the right** (wait 3 s).
   - Confirm in `imu.csv` which sign the gravity tilt angle takes, and verify that rotating the JPEG image in the **opposite** direction brings the doorframe **back to vertical**.
   - Save both `camera_imu_offset_ms` and `roll_sign` (`+1` or `-1`) into `axis_map.json`.

---

## 8. Step 7 — Harden `visionx_server_v2.py` (Clean `SIGTERM` & Shutdown)

Currently in the repo, `visionx_server.py` handles `SIGTERM`, **but `visionx_server_v2.py` does NOT** — and its `server.accept()` loop hangs on shutdown.

Replace the `main()` section of `~/VisionX/visionx_server_v2.py` with this clean signal-safe version (keep `visionx_server.py` right next to it):

```python
import signal

def main():
    state = State()

    def stopping(_signum, _frame):
        state.stop.set()

    signal.signal(signal.SIGTERM, stopping)
    signal.signal(signal.SIGINT, stopping)

    imu = base.BMI270(0x69)
    imu.load_config_file()
    imu.set_mode('normal')
    imu.acc_range = {0: 2, 1: 4, 2: 8, 3: 16}[imu.bus.read_byte_data(imu.address, 0x41) & 3] * 9.80665
    imu.gyr_range = {0: 2000, 1: 1000, 2: 500, 3: 250, 4: 125}[imu.bus.read_byte_data(imu.address, 0x43) & 7]
    threads = [
        threading.Thread(target=acquire, args=(state, imu), daemon=True),
        threading.Thread(target=base.camera_worker, args=(state,), daemon=True),
    ]
    for t in threads:
        t.start()
    try:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and not state.stop.is_set():
            with state.lock:
                if state.camera_error:
                    raise RuntimeError(state.camera_error)
                if state.jpeg is not None and state.imu_samples:
                    break
            state.stop.wait(0.1)
        else:
            if not state.stop.is_set():
                raise RuntimeError('Camera/IMU not ready')
        with socket.socket() as server:
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.bind(('0.0.0.0', PORT))
            server.listen(1)
            server.settimeout(1.0)
            print(f'VisionX-2 READY on TCP {PORT}; private LAN only', flush=True)
            while not state.stop.is_set():
                try:
                    client, addr = server.accept()
                except socket.timeout:
                    continue
                print('Connected:', addr, flush=True)
                with client:
                    try:
                        stream(client, state)
                    except OSError as exc:
                        print('Disconnected:', exc, flush=True)
    finally:
        state.stop.set()
        with state.lock:
            proc = state.camera_process
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except Exception:
                proc.kill()
        for t in threads:
            t.join(5)
        print('VisionX-2 stopped cleanly.', flush=True)
```

Verify syntax and clean stop:

```bash
.venv/bin/python -m py_compile ~/VisionX/visionx_server_v2.py
```

---

## 9. Step 8 — Auto-Start Standalone Wi-Fi Hotspot (AP Mode)

> **Safety Warning:** Switching `wlan0` into AP mode disconnects the Pi from your home router! Keep a backup keyboard/HDMI or note the exact rollback command below. Once AP mode is active, **your laptop simply connects to the `VisionX-Belt` Wi-Fi network and SSHes to `ssh ajay@192.168.4.1`**.

On Raspberry Pi OS Bookworm (uses `NetworkManager`):

```bash
# 1. Inspect existing Wi-Fi connection name (write it down for rollback!)
nmcli connection show

# 2. Create an auto-starting private WPA2 hotspot on 192.168.4.1
# Replace YOUR_STRONG_PASSWORD with at least 8 characters
sudo nmcli connection add type wifi ifname wlan0 con-name VisionX-AP autoconnect yes ssid VisionX-Belt
sudo nmcli connection modify VisionX-AP 802-11-wireless.mode ap 802-11-wireless.band bg
sudo nmcli connection modify VisionX-AP ipv4.method shared ipv4.addresses 192.168.4.1/24
sudo nmcli connection modify VisionX-AP wifi-sec.key-mgmt wpa-psk wifi-sec.psk "YOUR_STRONG_PASSWORD"
sudo nmcli connection modify VisionX-AP connection.autoconnect-priority 100

# 3. Activate hotspot (SSH will drop — reconnect laptop Wi-Fi to "VisionX-Belt")
sudo nmcli connection up VisionX-AP
```

Now on **Windows laptop**:
1. Connect Wi-Fi to **`VisionX-Belt`** with your password.
2. Verify SSH still works:
   ```powershell
   ssh ajay@192.168.4.1
   ```
3. **Rollback command** (if you ever want the Pi back on your home router):
   ```bash
   sudo nmcli connection modify VisionX-AP autoconnect no
   sudo nmcli connection down VisionX-AP
   sudo nmcli connection up "<your-home-wifi-connection-name>"
   ```

---

## 10. Step 9 — Auto-Start Streaming Server (`systemd`) & SD-Card Protection

### 9.1 Create & Enable `visionx.service`

```bash
sudo tee /etc/systemd/system/visionx.service >/dev/null <<'EOF'
[Unit]
Description=VisionX-2 Camera & IMU Streaming Server
After=network-online.target NetworkManager.service
Wants=network-online.target

[Service]
Type=simple
User=ajay
WorkingDirectory=/home/ajay/VisionX
ExecStart=/home/ajay/VisionX/.venv/bin/python /home/ajay/VisionX/visionx_server_v2.py
Restart=on-failure
RestartSec=3
KillSignal=SIGTERM
TimeoutStopSec=10

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable visionx.service
sudo systemctl start visionx.service
sudo systemctl status visionx.service --no-pager
```

Confirm automatic restart works after reboot:

```bash
sudo reboot
```

Wait ~`40 s`, connect your laptop to **`VisionX-Belt`**, and verify port `8766` is already open:

```powershell
Test-NetConnection 192.168.4.1 -Port 8766
```

### 9.2 Enable Read-Only OverlayFS (Protects SD Card From Hard Power-Off!)

**Only run this AFTER Steps 1–9.1 and Step 10 pass completely**, because it prevents accidental writes from persisting across reboots!

```bash
sudo raspi-config
```
Navigate to: **Performance Options → Overlay File System → Enable overlay file system → Yes → OK → Reboot**.

- **Why:** Flipping the `AD2212` latching switch cuts `5 V` instantly. With OverlayFS enabled, hard power-off will **not** corrupt the Pi's SD card.
- **If you ever need to update code later:** Disable OverlayFS in `raspi-config`, reboot, edit files, then re-enable it.

---

## 11. Step 10 — Final Laptop + Jupyter Verification Over Pi Hotspot

Connect your Windows laptop Wi-Fi directly to **`VisionX-Belt`** (`192.168.4.1`).

### 11.1 Automated 10-Minute Transport Test

```powershell
cd C:\Users\progr\.gemini\antigravity\scratch\VisionX\laptop-live
python visionx_v2_test.py --host 192.168.4.1 --seconds 600
```

**Expected output:**
- `Delivered IMU Hz:` **`95 – 105`**
- `Delivered camera FPS:` **`1.9 – 2.1`**
- `Missing IMU IDs:` **`0`**
- `IMU read errors:` **`0`**
- `Max interval:` **`≤ 25 ms`**
- `Transport screening:` **`PASS`**

### 11.2 Quick Live Check in Jupyter Notebook
Run a cell connecting to `192.168.4.1:8766` using `visionx_v2_test.packet()` and verify:
1. Live `640×480` JPEG displays crisply and updates at `2 FPS`.
2. Applying your **new `visionx_calibration.json`** yields gravity norm `~9.81 m/s²` at rest and gyro near `0.000 rad/s` on all 3 axes.
3. Tilting the plate `15°` left and right matches the recorded `roll_sign` cleanly.
4. **Disconnect & reconnect test:** Close the notebook receiver, wait `5 s`, reconnect — stream resumes cleanly with zero Pi reboot!

### 11.3 Real Battery & Thermal Check (On `18650 1200 mAh` + `IP5310` + `AD2212`)
1. Fully charge the `18650` via `IP5310` USB-C.
2. Disconnect USB-C charging, flip `AD2212` **ON**, connect laptop to `VisionX-Belt`, and stream continuously.
3. Record:
   - Exact runtime (minutes) until battery cut-off.
   - Did `IP5310` ever auto-sleep under load?
   - `vcgencmd get_throttled` after 30 minutes (must remain `0x0`).

---

## 12. Pi Sign-Off Checklist (Ready for Android)

Check every box before starting the Android app:

- [ ] **Step 1:** `OV5647` + `BMI270` rigidly mounted together (zero wobble); `axis_map.json` saved.
- [ ] **Step 2:** `throttled=0x0`, `I2C 0x69` (`0x24`), `verify_visionx.py` passed.
- [ ] **Step 3:** Fresh hardware `100 Hz` IMU confirmed (`< 2%` duplicate reads, `0` zeros).
- [ ] **Step 4:** Full-precision 6-position accel + 60 s 3-axis gyro `visionx_calibration.json` saved (`< 0.5%` gravity error; real `X`, `Y`, `Z` gyro biases).
- [ ] **Step 5:** `640×480` frames visually inspected in bright, normal & dim light; final JPEG quality chosen.
- [ ] **Step 6:** Measured `camera_imu_offset_ms` and gravity-to-image `roll_sign` recorded.
- [ ] **Step 7:** `visionx_server_v2.py` updated with `SIGTERM` + `accept()` timeout + clean stop.
- [ ] **Step 8:** Pi automatically broadcasts **`VisionX-Belt`** hotspot on **`192.168.4.1`** with zero router.
- [ ] **Step 9:** `visionx.service` auto-starts on boot; Read-Only OverlayFS enabled and reboot-tested.
- [ ] **Step 10:** `10-minute` test from laptop over `192.168.4.1:8766` returned **`PASS`**; reconnect test passed; battery runtime measured.

> **Once all 10 boxes are checked, the Raspberry Pi Zero 2 W part of VisionX V1 is COMPLETE and FROZEN.** Do not touch it again until VisionX V2 (adding `VL53L0X` ToF at `I2C 0x29`).

---

## 13. Quick Troubleshooting Table

| Problem | Likely Cause | Fix |
|---|---|---|
| `i2cdetect` doesn't show `0x69` | Loose Qwiic wire or I²C disabled | Check `P1 3V3`, `P39 GND`, `P3 SDA`, `P5 SCL`; run `sudo raspi-config` → Interface Options → I2C |
| `rpicam-vid` fails to start | CSI ribbon upside down or loose, or another process holds camera | Power off, reseat `22 ↔ 15 pin` flex carefully; run `pkill -x rpicam-vid` |
| `throttled` is non-zero (`0x50000` etc.) | Low voltage / weak cable / low `18650` cell | Charge `18650`, check `IP5310` output voltage, shorten/thicken `5 V` & `GND` wires |
| Cannot reach `192.168.4.1:8766` | Laptop not on `VisionX-Belt` AP or service failed | Check Windows Wi-Fi, then SSH `ajay@192.168.4.1` and run `sudo journalctl -u visionx.service -n 50` |
| High IMU duplicate reads | Slow/stuck ODR config | Re-run Step 3 and verify `ACC_CONF` / `GYR_CONF` |
| Service hangs on `systemctl stop` | Old `visionx_server_v2.py` missing `SIGTERM` | Apply Step 7 update |
| `IP5310` shuts off mid-run | Auto-standby or low battery | Verify cell voltage; test load draw with USB power meter |

---

*End of `Pi_Zero_2W_Setup_and_Verification_Guide.md`.*
