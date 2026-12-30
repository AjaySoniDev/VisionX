#!/usr/bin/env bash
# Run only after stopping the Jupyter receiver and Pi streaming server.
set -Eeuo pipefail
P="$HOME/VisionX"
S="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
[[ -d "$P" && ! -L "$P" && -x "$P/.venv/bin/python" && -f "$P/visionx_server.py" ]] || { echo 'FAIL: working project not found'; exit 1; }
[[ "$S" != "$P" ]] || { echo 'Run from separate staging directory'; exit 1; }
if pgrep -af '[p]ython[^ ]* .*visionx_server\.py' || pgrep -x rpicam-vid; then
  echo 'FAIL: stop VisionX and camera processes before cleanup'; exit 1
fi
if ! cmp -s "$P/visionx_server.py" "$S/visionx_server.py"; then
  echo 'FAIL: live Pi server differs from reconstructed checkpoint. No project files changed.'
  diff -u "$P/visionx_server.py" "$S/visionx_server.py" || true
  exit 1
fi
echo 'PASS: live server matches checkpoint byte-for-byte'
"$P/.venv/bin/python" -c 'import ast,sys; from pathlib import Path; [ast.parse(Path(x).read_text()) for x in sys.argv[1:]]' "$P/visionx_server.py" "$S/verify_visionx.py"
"$P/.venv/bin/python" -c 'from importlib.metadata import version; assert version("bmi270")=="0.4.3"; print("PASS: bmi270 0.4.3")'
echo 'Keep the IMU stationary for offline verification.'
"$P/.venv/bin/python" "$S/verify_visionx.py"
# Replace obsolete verifier only; never replace the tested server or venv.
install -m 644 "$S/verify_visionx.py" "$P/verify_visionx.py"
# Explicit allowlist; no wildcard deletion, no unknown files removed.
for name in camera_test.jpg camera_verification.jpg camera_test.mjpeg camera_optimized.mjpeg camera_concurrent.mjpeg camera_concurrent.log test_bmi270.py test_sensor_sync.py test_tof_live.py check_imu.py visionx_camera_imu_server.py visionx_cleanup.sh; do
  if [[ -f "$P/$name" || -L "$P/$name" ]]; then rm -f -- "$P/$name"; echo "Removed: $name"; fi
done
for name in camera_fps_test __pycache__; do
  if [[ -d "$P/$name" && ! -L "$P/$name" ]]; then rm -rf -- "$P/$name"; echo "Removed: $name/"; fi
done
if [[ -f /tmp/visionx_setup.sh && -O /tmp/visionx_setup.sh ]]; then rm -f -- /tmp/visionx_setup.sh; echo 'Removed obsolete /tmp/visionx_setup.sh'; fi
cmp "$P/visionx_server.py" "$S/visionx_server.py"
cmp "$P/verify_visionx.py" "$S/verify_visionx.py"
echo '=== CHECKPOINT CLEANUP VERIFIED ==='
sha256sum "$P/visionx_server.py" "$P/verify_visionx.py"
ls -lah "$P"
echo 'Unknown files, if any, preserved. No OS changes or backup created.'
echo 'Restart: cd ~/VisionX && .venv/bin/python visionx_server.py'
