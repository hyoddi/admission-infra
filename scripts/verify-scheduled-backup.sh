#!/usr/bin/env bash
# Consolidated from the successful inline verification; not a new live run.
set -euo pipefail
[[ $(hostname) == project-data01-32223745 ]] || { echo 'Wrong DATA hostname.' >&2; exit 2; }
backup=${1:?Usage: bash verify-scheduled-backup.sh /path/to/backup.dump expected_sha256}
expected=${2:?Expected SHA256 required}
[[ $expected =~ ^[0-9a-fA-F]{64}$ ]] || { echo 'Invalid SHA256' >&2; exit 2; }
sudo -v
verify_db="project_sched_restore_$(date -u +%Y%m%dT%H%M%SZ)_$$"
# The caller can own a mode-600 off-host copy; postgres cannot open that path.
# Read such a file in the caller's shell and stream it through stdin.
if [[ -r "$backup" ]]; then
  read_mode=caller_stdin
  actual=$(sha256sum -- "$backup" | cut -d ' ' -f 1)
elif sudo -n -u postgres test -r "$backup"; then
  read_mode=postgres_path
  actual=$(sudo -n -u postgres sha256sum -- "$backup" | cut -d ' ' -f 1)
else
  echo 'FAILED: neither caller nor postgres can read this dump' >&2
  exit 2
fi
[[ "${actual,,}" == "${expected,,}" ]] || { echo 'FAILED: backup SHA256 mismatch' >&2; exit 2; }
printf 'BACKUP_READ_MODE=%s\nSHA256_CHECK_PASSED\n' "$read_mode"
sql="SELECT 'applicants', count(*), md5(string_agg(to_jsonb(a)::text, E'\n' ORDER BY application_no)) FROM public.applicants a UNION ALL SELECT 'announcement', count(*), md5(string_agg(to_jsonb(a)::text, E'\n' ORDER BY id)) FROM public.announcement a;"
fingerprint() {
  sudo -n -u postgres env PGOPTIONS='-c timezone=UTC' psql -X -At -v ON_ERROR_STOP=1 -d "$1" -c "$sql"
}
before=$(fingerprint project_db)
echo "VERIFY_DB=$verify_db"
printf 'SOURCE_BEFORE:\n%s\n' "$before"
sudo -n -u postgres createdb -T template0 -O project_owner "$verify_db"
if [[ "$read_mode" == caller_stdin ]]; then
  sudo -n -u postgres pg_restore --no-password --exit-on-error --single-transaction -d "$verify_db" < "$backup"
else
  sudo -n -u postgres pg_restore --no-password --exit-on-error --single-transaction -d "$verify_db" "$backup"
fi
restored=$(fingerprint "$verify_db")
after=$(fingerprint project_db)
printf 'RESTORED:\n%s\n' "$restored"
[[ "$before" == "$after" ]] || { echo 'FAILED: source data changed'; exit 1; }
[[ "$before" == "$restored" ]] || { echo 'FAILED: restored content differs'; exit 1; }
sudo -n -u postgres psql -X -d "$verify_db" -v ON_ERROR_STOP=1 <<'SQL'
SELECT COUNT(*) AS restored_applicants FROM public.applicants;
SELECT application_no, result, waitlist_no FROM public.applicants WHERE application_no IN ('20260001','20260002','20260003') ORDER BY application_no;
SQL
echo 'RESTORE_CHECK_PASSED'
