#!/usr/bin/env bash
# Run as ubuntu on a new 64-bit Ubuntu Server 26.04 x86_64 instance.
set -Eeuo pipefail
umask 022
cd "$(dirname "$0")"
if [[ ! -f backend/requirements.txt && -f andaaz-ec2/backend/requirements.txt ]]; then
  cd andaaz-ec2
fi
source /etc/os-release
if [[ "$ID" != ubuntu || "$VERSION_ID" != 26.04 || $(uname -m) != x86_64 || $(id -un) != ubuntu ]]; then
  echo "Use the ubuntu login on Ubuntu Server 26.04 LTS x86_64." >&2
  exit 1
fi
base=/opt/andaaz-se
unit=/etc/systemd/system/andaaz-se.service
if [[ -e "$base" && ! -f "$base/.private-install" ]] || [[ -e "$unit" && ! -f "$base/.private-install" ]]; then
  echo "An unrelated installation already exists. Use a fresh instance." >&2
  exit 1
fi
for f in backend/requirements.txt backend/model_setup.py backend/app/main.py backend/demo_fixtures/sample_cooking_story.mp4 frontend/dist/index.html andaaz-se.service; do
  test -f "$f" || { echo "Missing $f. Upload the complete EC2 ZIP."; exit 1; }
done
echo '1/4  Preparing the server'
sudo -n true || { echo "The stock Ubuntu EC2 login needs passwordless sudo."; exit 1; }
sudo env DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=300 update
sudo env DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=300 install -y --no-install-recommends python3-venv ffmpeg libgl1 libglib2.0-0t64 ca-certificates curl
sudo install -d -m 0755 -o ubuntu -g ubuntu "$base"
touch "$base/.private-install"
mkdir -p "$base/backend" "$base/frontend"
echo '2/4  Installing the Python environment and model files'
# Keep the system Python intact. The service has ProtectHome enabled.
export UV_PYTHON_INSTALL_DIR="$base/python"
export UV_SYSTEM_CERTS=true
python3 -m venv "$base/bootstrap"
"$base/bootstrap/bin/python" -m pip install --disable-pip-version-check --no-cache-dir uv==0.14.0
uv="$base/bootstrap/bin/uv"
"$uv" python install --no-bin 3.12
runtime=$("$uv" python find --managed-python 3.12)
case "$(readlink -f "$runtime")" in
  "$base"/python/*) ;;
  *) echo "Unexpected runtime path. Stopping before service changes." >&2; exit 1 ;;
esac
"$runtime" -m venv "$base/venv"
py="$base/venv/bin/python"
"$py" -c 'import sys; print("Andaaz Python:", sys.version); assert sys.version_info[:2]==(3,12)' 
"$py" -m pip install --disable-pip-version-check --no-cache-dir -r backend/requirements.txt
cp backend/model_setup.py "$base/backend/"
"$py" "$base/backend/model_setup.py"
echo '3/4  Installing the API and prebuilt interface'
cp -R backend/app backend/demo_fixtures "$base/backend/"
cp -R frontend/dist "$base/frontend/"
chmod -R a+rX "$base/python" "$base/backend" "$base/frontend" "$base/venv"
(cd "$base/backend" && AWS_EC2_METADATA_DISABLED=true HF_HUB_OFFLINE=1 "$py" -c 'from app.agents.local_media import weights_ready; import cv2, strands, av, faster_whisper, onnxruntime; assert weights_ready(); print("Model and package checks passed")')
sudo install -m 0644 andaaz-se.service "$unit"
sudo systemctl daemon-reload
sudo systemctl enable andaaz-se.service
sudo systemctl restart andaaz-se.service
echo '4/4  Verifying service, studio, CPU models and FFmpeg'
for attempt in $(seq 1 60); do
  if curl --max-time 3 -fs http://127.0.0.1:8000/api/health | python3 -c 'import json,sys; d=json.load(sys.stdin); sys.exit(0 if d["status"]=="healthy" and d["ec2_hosted"] and d["local_models"] and d["ffmpeg_available"] else 1)' 2>/dev/null &&
     curl --max-time 3 -fs http://127.0.0.1:8000/studio | grep -q 'id="root"'; then
    echo 'READY - Start the SSH tunnel on your computer and open http://127.0.0.1:8080/studio'
    exit 0
  fi
  sleep 2
done
echo 'The health check failed. Check the service log below.' >&2
sudo journalctl -u andaaz-se.service -n 35 --no-pager
exit 1
