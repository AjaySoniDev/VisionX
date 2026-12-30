# Belt Hardware — VisionX Wearable Node

![VisionX Belt Layout v1](diagrams/belt_layout_v1.jpg)

## Version 1 — Complete Current Belt

A rigid central electronics pouch mounted on a hook-and-loop (Velcro) waist belt, keeping the camera and IMU mechanically rigid while exposing the charging port (left) and power switch (right) for easy tactile access.

### Bill of Materials (v1)

| Component | Dimensions / Spec | Role |
|---|---|---|
| **Hook & Loop Strap** | Waist belt wings | Wearable mounting & fast adjust |
| **Raspberry Pi Zero 2 W** | `65 × 30 mm` (`RP3A0`) | Capture + local Wi-Fi AP/TCP server |
| **Camera V1.3 (OV5647)** | `24 × 25 mm`, `22 ↔ 15 pin` CSI flex | `640×480` MJPEG capture (`2 FPS` delivered) |
| **BMI270 Nano** | `7 × 14 mm`, Qwiic (`I2C 0x69`) | 6-axis IMU (`100 Hz` host polling) |
| **18650 Li-ion Cell** | `65 × 18 mm`, `1200 mAh` | Portable power source |
| **IP5310 Module** | `18.8 × 26 mm`, USB-C in / rear USB-A out | Charging + 5 V boost rail |
| **AD2212 Latching Switch** | `Ø26 mm`, `Ø22 mm` cutout, `32 mm` depth | Main high-side power control |

### Exact Wiring Map

| Source | Destination | Purpose |
|---|---|---|
| `IP5310 B+` | `18650 Cell +` | Battery positive |
| `IP5310 B−` | `18650 Cell −` | Battery negative |
| `IP5310 USB-A pin 1 VBUS` | `AD2212 IN` | Switched 5 V input |
| `AD2212 OUT` | `Pi Zero 2 W PWR IN 1 VBUS` | Switched 5 V power to Pi |
| `IP5310 USB-A pin 4 GND` | `Pi Zero 2 W PWR IN 5 GND` | Direct ground return |
| `Pi P39` | `BMI270 Nano 1 GND` | I²C ground |
| `Pi P1` | `BMI270 Nano 2 3V3` | 3.3 V IMU supply |
| `Pi P3` | `BMI270 Nano 3 SDA` | I²C data |
| `Pi P5` | `BMI270 Nano 4 SCL` | I²C clock |
| `Pi CSI (22-pin)` | `Camera V1.3 (15-pin)` | Camera data via flex ribbon |

### Engineering Notes & Risks to Track
1. **Hard power cut:** The latching `AD2212` cuts `VBUS` directly with no OS shutdown. Consider a read-only rootfs overlay or a clean-shutdown GPIO button to prevent SD-card corruption.
2. **Switch depth:** `AD2212` is `32 mm` deep—thicker than the `18650` (`18 mm`) and `Pi Zero 2 W`—so it dictates side enclosure thickness.
3. **Battery endurance:** Measure real continuous Wi-Fi + camera + IMU draw on the `1200 mAh` cell and verify IP5310 low-load auto-standby behavior.
4. **Rigid camera-to-IMU mount:** Keep Camera V1.3 and BMI270 Nano rigidly coupled inside the central housing so belt flex does not corrupt IMU orientation or gravity anchors.

---

## Diagrams & Reference Photos (`diagrams/`)
- `VisionX_V1_Deep_Architecture_DarkMono.svg` / `.png` — Complete monochrome VisionX V1 end-to-end architecture (Belt + Pi AP + Android + VXN-RAMNet + Bone-Conduction Audio + V2 ToF slot)
- `VXN-RAMNet_Research_Architecture_DarkMono.svg` / `.png` — Standalone monochrome VXN-RAMNet research prototype & `SensorPacket → UserAction` core architecture
- `belt_layout_v1.jpg` — Final v1 belt wiring & mechanical layout
- `architecture.png/.svg/.dot` — Checkpoint 04/05 Pi ↔ Laptop pipeline
- `evidence_flow.png/.svg/.dot` — Evidence provenance flow
- `live_latency.png`, `live_progress.png` — Phase 4.3 live run charts
- `All_Electronic_Components.jpeg` — Loose component inventory photo
- `visionx-target-system-architecture.jpeg` — Earlier conceptual spectacles target diagram
- `vxn-ramnet-route-learning-and-recognition.jpeg` — VXN-RAMNet route-learning conceptual diagram
