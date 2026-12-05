#!/usr/bin/env bash
set -euo pipefail
[[ $(id -un) == ubuntu ]] || { echo 'Run as ubuntu.' >&2; exit 1; }
sudo -v
umask 077
mkdir -p "$HOME/project-backups"
chmod 700 "$HOME/project-backups"
target="$HOME/project-backups/project_db_$(date -u +%Y%m%dT%H%M%S)_$$.dump"
trap 'rm -f "$target.partial"' EXIT
sudo -u postgres pg_dump -Fc -d project_db > "$target.partial"
pg_restore --list "$target.partial" > /dev/null
mv "$target.partial" "$target"
sha256sum "$target" > "$target.sha256"
ls -lh "$target"
