#!/usr/bin/env bash
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo 'Run: sudo bash install.sh' >&2; exit 2; }
[[ $(hostname) == project-data01-32223745 ]] || { echo 'Wrong DATA hostname.' >&2; exit 2; }
cd "$(dirname "${BASH_SOURCE[0]}")"

destinations=(
  /usr/local/sbin/project-db-backup
  /etc/systemd/system/project-db-backup.service
  /etc/systemd/system/project-db-backup.timer
  /etc/systemd/system/project-db-backup-check.timer
  /var/backups/project-db-scheduled
)
for path in "${destinations[@]}"; do
  [[ ! -e "$path" && ! -L "$path" ]] || {
    echo "Existing installation/path found; stopped without overwriting: $path" >&2
    exit 2
  }
done
for command in bash python3 pg_dump pg_restore psql flock systemctl systemd-analyze runuser; do
  command -v "$command" >/dev/null || { echo "Missing dependency: $command" >&2; exit 2; }
done
getent passwd postgres >/dev/null
getent group postgres >/dev/null
runuser -u postgres -- psql -X --no-password -At -d project_db -c 'SELECT 1' >/dev/null
bash -n backup-db-scheduled.sh

install -d -o postgres -g postgres -m 700 /var/backups/project-db-scheduled
install -o root -g root -m 755 backup-db-scheduled.sh /usr/local/sbin/project-db-backup
for unit in project-db-backup.service project-db-backup.timer project-db-backup-check.timer; do
  install -o root -g root -m 644 "$unit" "/etc/systemd/system/$unit"
done
systemd-analyze verify /etc/systemd/system/project-db-backup.service \
  /etc/systemd/system/project-db-backup.timer /etc/systemd/system/project-db-backup-check.timer
systemctl daemon-reload
systemctl enable --now project-db-backup.timer
systemctl start project-db-backup-check.timer
printf '\nINSTALL_OK\nDaily backup: 03:00 Asia/Seoul (18:00 UTC).\n'
printf 'Verification timer: automatic triggers at about 15s and 135s after activation; no continuous rapid schedule.\n'
printf 'Private backup directory: /var/backups/project-db-scheduled\n'
systemctl list-timers --all --no-pager 'project-db-backup*.timer'
