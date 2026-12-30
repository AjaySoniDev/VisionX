#!/usr/bin/env bash
# Recovery only: requires existing working Pi OS, I2C, camera tools and Wi-Fi.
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
install -m 644 "$S/visionx_server.py" "$S/verify_visionx.py" "$P/"
echo 'Keep IMU stationary.'
"$P/.venv/bin/python" "$P/verify_visionx.py"
echo 'PASS: recovery installation; start manually: cd ~/VisionX && .venv/bin/python visionx_server.py'
