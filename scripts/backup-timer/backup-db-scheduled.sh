#!/usr/bin/env bash
set -euo pipefail

[[ $(hostname) == project-data01-32223745 ]] || { echo 'Wrong DATA hostname.' >&2; exit 2; }
[[ $(id -un) == postgres ]] || { echo 'Run as postgres through the service.' >&2; exit 2; }

umask 077
backup_dir=/var/backups/project-db-scheduled
[[ -d "$backup_dir" && ! -L "$backup_dir" ]] || { echo 'Backup directory missing or unsafe.' >&2; exit 2; }
exec 9>"$backup_dir/.backup.lock"
flock -n 9 || { echo 'Another scheduled backup is running.' >&2; exit 75; }

started=$(date -u +%Y-%m-%dT%H:%M:%S.%NZ)
target="$backup_dir/project_db_$(date -u +%Y%m%dT%H%M%SZ)_$$.dump"
temporary=$(mktemp "$backup_dir/.dump-partial.XXXXXX")
trap 'rm -f -- "$temporary"' EXIT
trap 'exit 143' TERM
trap 'exit 130' INT

printf 'BACKUP_START utc=%s database=project_db\n' "$started"
/usr/bin/pg_dump --no-password --format=custom --dbname=project_db --file="$temporary"
/usr/bin/pg_restore --list "$temporary" >/dev/null
[[ ! -e "$target" ]] || { echo 'Unexpected backup filename collision.' >&2; exit 2; }
mv -T -- "$temporary" "$target"
digest=$(sha256sum "$target" | cut -d ' ' -f 1)
printf '%s  %s\n' "$digest" "$(basename "$target")" > "$target.sha256"
finished=$(date -u +%Y-%m-%dT%H:%M:%S.%NZ)
/usr/bin/python3 - "$target" "$started" "$finished" "$digest" <<'PY'
import json
import os
import sys
from pathlib import Path
target = Path(sys.argv[1])
record = {
    'database': 'project_db',
    'backup_file': target.name,
    'started_at_utc': sys.argv[2],
    'completed_at_utc': sys.argv[3],
    'sha256': sys.argv[4],
    'bytes': target.stat().st_size,
    'archive_list_check': 'passed',
    'restore_check': 'not_performed_by_backup_job',
}
with target.with_suffix(target.suffix + '.json').open('x', encoding='utf-8') as stream:
    os.fchmod(stream.fileno(), 0o600)
    json.dump(record, stream, indent=2)
    stream.write('\n')
PY
printf 'BACKUP_OK utc=%s file=%s sha256=%s\n' "$finished" "$(basename "$target")" "$digest"
