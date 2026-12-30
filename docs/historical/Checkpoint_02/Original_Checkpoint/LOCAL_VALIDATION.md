# Local artifact checks

- Notebook validated against nbformat v4 schema; all code cells and Pi Python files parsed/compiled.
- Shell scripts checked with `bash -n`.
- Reconstructed server `stream_client` and final notebook receiver exercised together over local TCP with synthetic 640×480 JPEG and SI sensor readings; valid packet reception and calibration function passed. No physical IMU, CSI camera or Pi was used in this check.
- Actual Pi cleanup, offline verifier and final notebook runtime remain to be verified by user. No remote access was used.
