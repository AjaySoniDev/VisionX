# Android Companion App (Planned Integration)

This folder is reserved for the **Java/XML VisionX Android companion app** described in the SIH26215 presentation and `VXN-RAMNet` architecture docs.

## Planned Responsibilities
1. Scan, connect, and verify state with the **Pi Zero 2 W** local Wi-Fi AP/hotspot.
2. Receive `visionx-2` TCP packets (`640×480` JPEG + `100 Hz` IMU + future `v2` `VL53L0X` ToF distance).
3. Run on-device **VXN-RAMNet** route-memory inference (e.g., LiteRT/TFLite export with verified descriptor/ranking parity against Python).
4. Separate **three independent output channels** to offline TTS / headphones:
   - **Route guidance** (fresh supported evidence only; cancel stale speech immediately)
   - **Proximity warning** (from `v2` ToF sensor; independent of route confidence)
   - **System fault / guidance unavailable** (lost link, stale frame, sensor error, manual stop)

No Android source code was included in `VisionX_Checkpoint_05.zip` or `VXN-RAMNet-main.zip`.
