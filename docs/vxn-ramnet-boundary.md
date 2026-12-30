# Boundary Between `VisionX` (Private) and `VXN-RAMNet` (Public)

| Area | `VXN-RAMNet` (Public) | `VisionX` (Private — This Repo) |
|---|---|---|
| URL / Origin | `https://github.com/AjaySoniDev/VXN-RAMNet` (`v0.4.0`) | Private system monorepo |
| Primary focus | Offline camera route-memory Python package & research core | Complete wearable belt hardware, Pi streaming node, live laptop runtime & experiments |
| Encoder | Frozen Keras/TensorFlow EfficientNetB0 (`tf.keras`) | Frozen PyTorch EfficientNet-B0 (`torchvision`) |
| Input mode | Completed learning & query videos / cached `.npz` | Live TCP streaming (`visionx-2`) + raw `imu.csv` / `frames.csv` / JPEG |
| Matching | 5-component memory (`common_path`, `junction`, `branch_a`, `backtrack`, `branch_b`), multi-window scoring | Waypoint centroids, closed-end offline DTW, and live causal online subsequence DTW |
| Hardware | None (hardware-agnostic Python package) | Belt v1 (`Pi Zero 2 W`, `OV5647`, `BMI270 Nano`, `18650`, `IP5310`, `AD2212`) + planned v2 (`VL53L0X` ToF) |

> **Do not mix embedding memories across backends** (Keras/TensorFlow EfficientNetB0 vs. PyTorch EfficientNet-B0). Always keep backend/weight provenance attached to every saved route memory.
