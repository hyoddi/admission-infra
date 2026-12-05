#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
[[ $(id -un) == ubuntu ]] || { echo 'Run as ubuntu, without sudo.' >&2; exit 1; }
[[ ! -e "$HOME/project/app.py" ]] || { echo 'App already exists; no files were replaced.' >&2; exit 1; }
sudo apt update
sudo apt install -y python3-venv python3-pip prometheus-node-exporter
mkdir -p "$HOME/project/static"
cp app/app.py app/requirements.txt "$HOME/project/"
cp app/static/index.html "$HOME/project/static/"
python3 -m venv "$HOME/project/.venv"
"$HOME/project/.venv/bin/python" -m pip install -r "$HOME/project/requirements.txt"
python3 scripts/app-secrets.py
"$HOME/project/.venv/bin/python" -m py_compile "$HOME/project/app.py"
sudo install -m 644 config/systemd/admission-app.service /etc/systemd/system/admission-app.service
sudo install -d /etc/systemd/system/admission-app.service.d
sudo install -m 644 config/systemd/cache.conf /etc/systemd/system/admission-app.service.d/cache.conf
sudo systemctl daemon-reload
sudo systemctl enable --now admission-app prometheus-node-exporter
curl --fail --retry 5 --retry-connrefused --retry-delay 1 --max-time 5 http://127.0.0.1:8000/readyz
