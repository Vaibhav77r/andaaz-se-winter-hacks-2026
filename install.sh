#!/usr/bin/env bash
# Run as ubuntu on a new 64-bit Ubuntu Server 24.04 x86_64 instance.
set -Eeuo pipefail
umask 022
cd "$(dirname "$0")"
source /etc/os-release
if [[ "$ID" != ubuntu || "$VERSION_ID" != 24.04 || $(uname -m) != x86_64 || $(id -un) != ubuntu ]]; then
  echo "Use the ubuntu login on Ubuntu Server 24.04 LTS x86_64." >&2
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
sudo env DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=300 install -y --no-install-recommends python3.12-venv ffmpeg libgl1 libglib2.0-0t64 ca-certificates curl
sudo install -d -m 0755 -o ubuntu -g ubuntu "$base"
touch "$base/.private-install"
mkdir -p "$base/backend" "$base/frontend"
echo '2/4  Installing the Python environment and model files'
python3.12 -m venv "$base/venv"
py="$base/venv/bin/python"
"$py" -m pip install --disable-pip-version-check --no-cache-dir -r backend/requirements.txt
cp backend/model_setup.py "$base/backend/"
"$py" "$base/backend/model_setup.py"
echo '3/4  Installing the API and prebuilt interface'
cp -R backend/app backend/demo_fixtures "$base/backend/"
cp -R frontend/dist "$base/frontend/"
chmod -R a+rX "$base/backend" "$base/frontend" "$base/venv"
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
