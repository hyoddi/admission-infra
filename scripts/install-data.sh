#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
ip -4 -o addr show dev ens3 | awk '{print $4}' | cut -d/ -f1 | grep -Fxq 192.168.50.30 || { echo 'Wrong DATA VM.' >&2; exit 1; }
sudo apt update
sudo apt install -y postgresql-16 postgresql-client-16 redis-server python3-werkzeug prometheus prometheus-node-exporter ufw
sudo systemctl start postgresql@16-main
bash scripts/init-database.sh
sudo python3 scripts/configure-data.py
sudo promtool check config config/prometheus/prometheus.yml
sudo install -m 644 config/prometheus/prometheus.yml /etc/prometheus/prometheus.yml
sudo systemctl enable --now postgresql redis-server prometheus prometheus-node-exporter
sudo systemctl restart prometheus
echo 'DATA installation finished. Apply the documented UFW rules before continuing.'
