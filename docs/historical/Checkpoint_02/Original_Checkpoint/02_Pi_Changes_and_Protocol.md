# 02 — Raspberry Pi implementation and protocol

## Hardware and wiring

Pi Zero 2 W, Raspberry Pi OS Lite 64-bit / Debian Trixie, hostname `pi-zero.local`, user `ajay`, project `/home/ajay/VisionX`. Latest terminal kernel `6.18.50+rpt-rpi-v8`; architecture aarch64. Camera OV5647 5 MP via dedicated CSI connector. BMI270 Nano on I²C bus 1 at 0x69 (chip ID 0x24). No ToF or HC-SR04 used.

| BMI270 pad | Pi physical pin | Signal |
|---|---:|---|
| 3V3 | 1 | 3.3 V |
| SDA | 3 | GPIO2 / SDA1 |
| SCL | 5 | GPIO3 / SCL1 |
| GND | 6 | Ground |

Power off before wiring; never use 5 V pins 2 or 4 for the BMI270. Preserve `dtparam=i2c_arm=on`, existing OS, SSH, Wi-Fi and camera tools. SSH `ssh ajay@pi-zero.local`; fallback to current IP from `hostname -I` (DHCP changes).

## Runtime files and changes

- `~/VisionX/.venv`: `python3 -m venv --system-site-packages`, bmi270 0.4.3 (smbus2 0.4.3 observed). Python 3.13.5 package reported; NumPy 2.2.4 system package reported.
- `visionx_server.py`: complete reconstruction of original uploaded file plus range patch and burst patch executed in session; no new functional server changes. A byte comparison with actual Pi is mandatory before cleanup.
- `verify_visionx.py`: new checkpoint offline verifier replaces the earlier separate-byte verifier only after server match and hardware checks succeed.
- No ToF dependency in new virtual environment installer. System packages outside the project have not been audited or removed.

## Acquisition details

Normal mode initialized by `imu.load_config_file()` and `imu.set_mode("normal")`; read range registers after init. Acc range map `{0:2,1:4,2:8,3:16}` times 9.80665; gyro range map `{0:2000,1:1000,2:500,3:250,4:125}` deg/s. Burst: `read_i2c_block_data(address, 0x0C, 12)` then `struct.unpack("<6h", bytes(data))`; first three signed values are acceleration, last three gyro. Scale by full-scale / 32768; gyro converted degrees to radians. No hardware range register writes in patch. All-zero reading ignored. Pi metadata says calibrated false.

Camera process `rpicam-vid --nopreview --width 640 --height 480 --framerate 5 --codec mjpeg --quality 45 --timeout 0 --output -`. Parse JPEG SOI and EOI; keep latest complete frame. IMU worker target period 0.05 s, bounded deque 100 samples; nearest timestamp selected at send. The software poll rate is not proof of sensor ODR or unique conversion count. Sender target period 0.5 s using monotonic deadlines. Duplicate frames skipped, stale frames >800 ms skipped, IMU-frame separation >500 ms skipped. Camera continues while waiting for clients. One client at a time, port 8765 bound to 0.0.0.0. No permanent image storage on Pi, no SSH tunnel.

## Protocol visionx-1

TCP stream: 8-byte big-endian unsigned length header (`!II`), then UTF-8 JSON metadata, then JPEG bytes. Receiver reads exact lengths and imposes limits (64 KiB JSON, 2,000,000 JPEG bytes). Sequence starts at 0 per client; camera ID increments on extracted frames, so camera-ID jumps are expected; packet sequence gaps do not measure skipped scheduler ticks. Camera dimensions 640x480; decoded RGB on laptop.

| Metadata key | Semantics |
|---|---|
| `protocol` | `visionx-1` |
| `sequence` | per-connection packet index |
| `clock` | `pi_monotonic_ns` |
| `pi_sent_ns` | Pi timestamp before serialization/transmit |
| `camera.frame_id` | extraction counter |
| `camera.frame_extracted_ns` | completed JPEG extraction, not exposure |
| `camera.age_at_send_ms` | extraction-to-send age estimate, not network latency |
| `camera.width`, `height`, `format` | 640, 480, jpeg |
| `imu.sample_ns` | timestamp after burst acquisition |
| `imu.acceleration` | three SI values, m/s², not calibrated |
| `imu.gyroscope` | three SI values, rad/s, not calibrated |
| `imu.units` | `acceleration_m_s2, gyroscope_rad_s` |
| `imu.calibrated` | false; correction applied on laptop |
| `imu.offset_from_frame_ms` | signed sample timestamp minus extraction timestamp |

Known limitations: one nearest sample per delivered frame; camera and IMU timestamps are software association; no clock synchronization across hosts, no exposure timestamp, no transport security. Original server can stall on IMU failure or exit on camera error; restart manually and investigate. No claim of unattended operation.
