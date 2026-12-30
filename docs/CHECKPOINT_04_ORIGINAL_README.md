# VisionX / VXN RAMNet — Checkpoint 04 FINAL
**Release date:** 2026-12-02 · **Baseline:** Phase 4.3, guided live camera/IMU route recognition

This is a cumulative engineering and research handover, not a production or safety-certified navigation release. It combines the complete supplied `All(1).zip`, Checkpoints 02 and 03, and available earlier conversation artifacts. The original archives are kept byte-for-byte, and the extracted evidence is organized by unique journey ID. Do not modify this checkpoint in place; create a separate development copy.

## Start here
1. [achievement.md](01_Documentation/achievement.md) — verified milestone scores and quantitative evidence, including negative results.
2. [Engineering_Handover.md](01_Documentation/Engineering_Handover.md) — complete architecture, code contracts and development chronology.
3. [Experiment_Register.md](01_Documentation/Experiment_Register.md) — every distinct journey, notebook review, experiment context and evidence paths.
4. [Runbook.md](01_Documentation/Runbook.md) — exact Windows / Raspberry Pi / Jupyter startup, verification, replay and recovery.
5. [Limitations_and_Roadmap.md](01_Documentation/Limitations_and_Roadmap.md) — current risks and focused next work.
6. [Provenance_and_Archive_Policy.md](01_Documentation/Provenance_and_Archive_Policy.md) — source provenance, duplicate handling and audit scope.

## Directory map
| Folder | What it contains |
|---|---|
| `01_Documentation` | Handover, achievements, architecture, experiments, code review and roadmap |
| `02_Runtime/Pi` | Existing V1 and V2 Pi sources, setup/recovery scripts |
| `02_Runtime/Laptop` | Clean Phase 4.3 notebook, tested Python modules and calibration |
| `03_Evidence/Journeys` | 16 distinct raw attempts, immutable data, saved linear results |
| `03_Evidence/Experiments` | Waypoint, offline DTW and live run outputs, graphs, memories, matching logs and replay outputs |
| `03_Evidence/Notebooks` | Distinct notebook snapshots and extracted text outputs |
| `03_Evidence/Reported_Only` | Historical evidence without complete raw recordings |
| `04_Verification` | Source inventory, checks, independent numerical replay, tests and machine-readable audits |
| `05_Historical` | Exact original archives, legacy runnable phase snapshots and prior replay evidence |
| `06_Diagrams` | Architecture, timing, evidence and actual result graphics |

## Quick verification (no Pi needed)
From the extracted checkpoint root, run `python verify_checkpoint.py`. It validates the complete SHA-256 manifest. For computation replay, see the Runbook. Fresh model inference is not performed by the checksum verifier.

## Evidence headline
- 16 raw recording attempts: 12 completed, 2 interrupted, 2 failed before data collection; all failures retained.
- 47,723 IMU rows and 957 captured images across distinct attempts; 957/957 images decoded. Completed acquisitions passed their original transport screening.
- 20 distinct notebook snapshots (11 executed), 32 unique Python source variants parsed, 52 software checks re-run across nine suites (33 current + 19 historical); no failing suites.
- Physical live backtracking: 74/80 candidate acceptance, 57/60 approximate schedule-hold agreement for visual+IMU (visual-only 58/60). This is not a certified accuracy metric; fusion benefit is not demonstrated.
- 94.244 ms average logged inference time, 112.163 ms p95, 139.975 ms max; 0 inference drops in this run.

**Important:** The reference and query are same-heading, controlled tabletop sequences; the return embeddings were not logged as arrays in Phase 4.3. Raw images and decision logs are included, so future re-inference is possible with the same backend/weights but is not guaranteed bit-exact. Historical 75-degree and pure yaw raw archives, the current Pi environment and model weights are not supplied. Read the limitations before citing results.
