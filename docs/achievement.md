# Achievements and measured results
**Checkpoint 04 · 02 December 2026**

## 1. Evidence grading
**Recomputed:** calculated directly from archived raw CSVs, images, embeddings or logs during this checkpoint. **Recorded:** saved experiment output; no independent physical ground-truth measurement. **Reported:** user or notebook result without full raw input. **Synthetic:** controlled software test only. Nominal reference angles and distances were not precision-calibrated. Report acceptance, schedule agreement and measured inference time separately; none is a universal navigation accuracy score.

## 2. Foundation and hardware
| Achievement | Quantitative evidence | Evidence type |
|---|---|---|
| Pi Zero 2 W + BMI270 (I2C 0x69) + 5 MP CSI camera | V2 100 Hz host polling, 2 FPS delivered JPEG 640×480, nominal 50 IMU rows/packet | Source + raw |
| Six-position calibration | Independent reported gravity 9.8295 vs 9.80665 m/s²; 0.233% deviation | Reported, original calibration preserved |
| Earlier 300 s V2 stationary run | 30,000 readings, 100 Hz, 2 FPS, no reported missing IDs/errors/spikes; max interval 13.897 ms | Historical Checkpoint 02 output; not part of raw journey totals |
| Recovered stationary 60 s recording | 6,000 readings, 120 frames, 100.0002 Hz, mean association 2.289 ms, max interval 13.415 ms | Recomputed |
| Data integrity across all distinct attempts | 47,723 rows, 957/957 JPEGs decoded, no nonfinite numeric IMU values, strictly increasing IMU timestamps and contiguous sample IDs in nonempty captures | Recomputed |

Clock caveat: camera timestamp is JPEG extraction and IMU timestamp host-read completion, not exposure/hardware sample time. Contiguous software IDs are not proof of independent hardware conversions.

## 3. Orientation and inertial processing
| Trial | Nominal reference | Estimate | Status/evidence |
|---|---:|---:|---|
| Blind tilt | ~75° | 76.722° fused | Exploratory, notebook |
| Two-stage tilt first | ~90° | 87.294° fused | Raw reanalysis, preliminary PASS |
| Two-stage tilt second | ~90° | 90.112° fused | Raw reanalysis, preliminary PASS |
| Net tilt | ~180° | 176.941° fused | Fused PASS; gyro-only 174.528° RECHECK |
| Horizontal yaw | ~90° | 90.049° | Reported PASS; 0.049° nominal error |
| Horizontal yaw original | ~180° | 165.083° | Reported RECHECK, invalid start |
| Mixed yaw + tilt reanalysis | ~180° | 175.987° | Rest PASS; geometry RECHECK; 6.394° gravity-vector change |

Orientation math, bias estimation and noncausal gravity anchors are operational. Absolute heading is unobservable from gravity. The quiet-block bug (requiring first sample quiet) was corrected without weakening original thresholds. The earlier 51 cm translation produced inconsistent path estimates of 54.866–121.284 cm across windows; an earlier 48.2 cm result was not reproducible. Preserve these results instead of deleting failed evidence.

## 4. Translation and segmentation
| Trial | Original fixed window | Retrospective candidate estimate | Conditional error |
|---|---:|---:|---:|
| 0 cm | 2.996 cm false drift | no sustained activity detected in adaptive replay | Not proof of zero motion |
| 30 cm | 1.849 cm, RECHECK | 29.008 cm (adaptive 29.035 cm) | 0.992 cm / 3.31% for 3.5 reanalysis |
| 50 cm | 30.123 cm, RECHECK | 48.053 cm | 1.947 cm / 3.89% |

Original windows missed early activity; retrospective estimates use selected main activity and endpoint constraints, not independently verified rest. The early disturbance in the 30 cm run is retained separately. Window-padding spread: 0.831 cm (30 cm) and 2.898 cm (50 cm). Stationary centered 2/3/4/5/6 s windows produce 0.323/0.889/1.540/2.996/4.966 cm drift in Checkpoint 03 replay. Zero final velocity is imposed, not a measured proof. No independent held-out distance accuracy claim.

## 5. First physical waypoint recognition (Phase 4.1)
80 outward + 80 return frames, 8,000 IMU rows; EfficientNet-B0 1,280-D unit-normalized descriptors. Three stored waypoint centroids, up to five screened keyframes each. The actual three return query centroids match C, B, A. Recomputed score matrix:

| Query | A | B | C | Recognized |
|---|---:|---:|---:|---|
| Q1 | 0.438858 | 0.498871 | 0.917847 | C |
| Q2 | 0.484319 | 0.810590 | 0.543987 | B |
| Q3 | 0.568257 | 0.301222 | 0.378096 | A |

3/3 correct for this controlled trial; 0/3 IMU distance priors used because physical rest was not confirmed. Independent cosine reconstruction max difference 1.19e-7. IMU distances remained conditional. Same camera heading required. Similarity is not a probability.

## 6. Continuous offline DTW (Phase 4.2)
| Method | Correct annotated frames | Reverse index violations | Above visual floor | Original alignment duration |
|---|---:|---:|---:|---:|
| Independent cosine | 39/40 | 12 | 80/80 | 0.155 ms |
| Visual DTW | 31/40 | 0 | 77/80 | 53.804 ms |
| Visual + IMU DTW | 31/40 | 0 | 77/80 | 40.050 ms |

All 160 frames processed, 79/80 valid centered IMU windows each leg, 14.059 s total feature extraction (~11.38 effective FPS), 800 KiB total float32 visual matrices. All three mappings recomputed exactly from saved embeddings/features, max cosine discrepancy 1.55e-6. Full-route DTW assumes endpoints and reverse order, so zero violations are by design. Nine DTW annotated frames mapped outside labelled reference windows, not necessarily to wrong known places. IMU gated 27/90 path cells and changed one mapping, with no gain in annotated count. Lightweight baseline (different descriptor) achieved 0/40 nearest, 22/40 both DTW; keep separate. Earlier causal online replay on same archive: visual 51/80 accepted, 15/40 correct annotated; fused 52/80 accepted, 16/40. These are retrospective tuning data, not independent experiments.

## 7. Live physical prototype (Phase 4.3)
Selected outward `journey_20261202T171526_386809Z` and return `journey_20261202T171628_257081Z`. Actual 80 frames per leg, 4,000 IMU readings per leg, 100 Hz, 2 FPS. Both acquisitions PASS. No inference drops. Reference has 80 × 1,280 float32 embeddings; causal IMU feature values recomputed directly from the raw IMU/frame timestamps. Return processing was concurrent; logged decisions show approximate progression from C through B to A with free end.

| Metric | Visual-only | Visual+IMU |
|---|---:|---:|
| Accepted live candidates | 74/80 (92.5%) | 74/80 (92.5%) |
| Uncertain | 6 | 6 |
| Unknown | 0 | 0 |
| Scheduled C hold agreement | 14/16 | 13/16 |
| Scheduled B hold agreement | 18/18 | 18/18 |
| Scheduled A hold agreement | 26/26 | 26/26 |
| Total approximate hold agreement | 58/60 (96.67%) | 57/60 (95.0%) |
| Current IMU-weighted candidates | 0 | 15 |
| Decisions with IMU-weighted history | 0 | 30 |

IMU changed 10 candidate index mappings and 4 acceptance decisions. It did not improve the guided hold score. The 60 hold frames are evaluated using planned time windows on the Pi-relative timeline, not independently measured position or synchronized ground-truth timing. The result demonstrates real live integration, not general localization accuracy. Inference duration 94.244 ms mean / 112.163 p95 / 139.975 max, 500 ms nominal frame interval; mean headroom ~5.31×, not end-to-end latency. Two failed network attempts are retained. Return embedding arrays were not persisted; logged decisions can be audited and raw images can be re-encoded, but exact live replay without model inference is not possible.

![Live progress](../04_Verification/reproduced/live_progress.png)

![Inference duration](../04_Verification/reproduced/live_latency.png)

## 8. Software verification
33 checks in current runtime (8 adaptive, 7 route-memory, 8 offline DTW, 9 online, 1 simulated transport) and 19 historical checks (5 orientation, 4 tilt, 4 yaw, 6 linear motion) re-run successfully. No Pi connection or model inference was required for the packaging tests. All 20 notebook schemas parsed, all 32 distinct Python variants parsed, and archived array/image/JSON/CSV structures read. Historical errors and unsuccessful recordings remain preserved.

The original Checkpoint 03 replay was executed again during Checkpoint 04: 5 datasets, 15,000 IMU rows, 300 images and all three fixed-window displacement reports reproduced. Fresh numerical reports are in `../04_Verification/reproduced_phase3`, with execution log `../04_Verification/phase3_replay_execution.txt`.

Machine-readable audit: `../04_Verification/audit_totals.json`, `journey_audit.csv`, `test_execution.json`, `reproduced/metrics.json`. Original scores are in `../03_Evidence/Experiments`. Phase 3 replay evidence in `../05_Historical/Legacy_Analysis/Checkpoint_03_Replay`.
