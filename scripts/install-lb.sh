#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
node=${1:?Usage: bash scripts/install-lb.sh lb01-or-lb02}
case "$node" in lb01) expected=192.168.50.10;; lb02) expected=192.168.50.11;; *) exit 2;; esac
ip -4 -o addr show dev ens3 | awk '{print $4}' | cut -d/ -f1 | grep -Fxq "$expected" || { echo 'Wrong VM or interface.' >&2; exit 1; }
[[ ! -e /etc/nginx/sites-available/project && ! -e /etc/keepalived/keepalived.conf ]] || { echo 'Existing project configuration found; stopped.' >&2; exit 1; }
sudo apt update
sudo apt install -y nginx keepalived prometheus-node-exporter
sudo install -m 644 "config/$node/nginx-project.conf" /etc/nginx/sites-available/project
sudo ln -s /etc/nginx/sites-available/project /etc/nginx/sites-enabled/project
sudo rm -f /etc/nginx/sites-enabled/default
sudo install -m 600 "config/$node/keepalived.conf" /etc/keepalived/keepalived.conf
sudo nginx -t
sudo keepalived -t -f /etc/keepalived/keepalived.conf
sudo systemctl enable --now nginx prometheus-node-exporter
sudo systemctl reload nginx
sudo systemctl enable --now keepalived
ip -br -4 addr show ens3
curl --fail --max-time 5 http://127.0.0.1/healthz
