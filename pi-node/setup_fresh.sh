#!/usr/bin/env bash
# Fresh recovery setup for VisionX V1 Pi Zero 2 W node (visionx-2).
set -Eeuo pipefail
P="$HOME/VisionX"
S="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

if [[ -L "$P" || ( -e "$P" && ! -d "$P" ) ]]; then echo 'Unsafe project path'; exit 1; fi
if [[ -d "$P" && -n "$(ls -A "$P")" ]]; then echo 'Refusing to overwrite nonempty project'; exit 1; fi
command -v rpicam-vid >/dev/null

sudo apt-get update
sudo apt-get install -y python3-venv python3-numpy python3-smbus i2c-tools
mkdir -p "$P"
python3 -m venv --system-site-packages "$P/.venv"
"$P/.venv/bin/python" -m pip install 'bmi270==0.4.3'

install -m 644 "$S/visionx_server.py" "$S/visionx_server_v2.py" "$S/verify_visionx.py" "$P/"
install -m 755 "$S/check_imu_freshness.py" "$S/calibrate_bmi270_full.py" "$P/"

echo 'Keep IMU stationary for verification.'
"$P/.venv/bin/python" "$P/verify_visionx.py"
"$P/.venv/bin/python" "$P/check_imu_freshness.py"
echo 'PASS: VisionX V2 Pi recovery complete.'
echo 'Next: run calibrate_bmi270_full.py, then enable VisionX-AP and visionx.service (see Pi_Zero_2W_Setup_and_Verification_Guide.md).'
