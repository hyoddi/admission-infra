#!/usr/bin/env bash
set -euo pipefail
backup=${1:?Usage: bash scripts/verify-restore.sh /path/to/backup.dump}
[[ -r "$backup" ]] || { echo 'Unreadable dump.' >&2; exit 1; }
sudo -v
verify_db="project_restore_$(date -u +%Y%m%dT%H%M%S)_$$"
sudo -u postgres createdb -T template0 -O project_owner "$verify_db"
TIMEFORMAT='Restore command elapsed: %3R seconds'
time sudo -u postgres pg_restore --exit-on-error --single-transaction -d "$verify_db" < "$backup"
sudo -u postgres psql -X -d "$verify_db" -v ON_ERROR_STOP=1 <<'SQL'
SELECT current_database();
SELECT count(*) AS total_applicants FROM public.applicants;
SELECT count(*) AS announcements FROM public.announcement;
SELECT application_no,result,waitlist_no FROM public.applicants WHERE application_no IN ('20260001','20260002','20260003') ORDER BY application_no;
SELECT has_table_privilege('project_app','public.applicants','SELECT') AS app_can_select,
       has_table_privilege('project_app','public.applicants','INSERT') AS app_can_insert;
\dt public.*
SQL
echo "Verification DB retained for inspection: $verify_db"
echo 'This measures the restore command, not complete service recovery RTO.'
