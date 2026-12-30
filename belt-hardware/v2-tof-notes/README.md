# Version 2 — Time-of-Flight (VL53L0X) Upgrade Notes

The **v1 belt** (`Camera V1.3 + BMI270 Nano + IP5310 + 18650 + AD2212`) is complete for core vision + IMU capture.

**Version 2** adds a **VL53L0X Time-of-Flight (ToF) distance sensor** to capture forward proximity/distance alongside camera frames and IMU data.

## Planned Integration
- **Bus sharing:** Same 3.3 V I²C bus on the Raspberry Pi Zero 2 W (`P1 3V3`, `P39 GND`, `P3 SDA`, `P5 SCL`).
- **I²C address check:**
  - `BMI270 Nano`: **`0x69`**
  - `VL53L0X`: **`0x29`** (default — no address collision)
- **Protocol upgrade (`visionx-2` → `visionx-3` or additive field):**
  - Append optional distance reading (`mm`), range status/validity flag, and `pi_monotonic_ns` timestamp in the JSON packet metadata.
- **Policy boundary:** Distance readings provide *limited local proximity evidence*, **never** proof of complete path clearance. Keep proximity warnings independent of route-recognition confidence.
