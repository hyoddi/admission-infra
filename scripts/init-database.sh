#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
sudo -v
# Fresh database only: never rerun schema creation against the live database.
exists=$(sudo -u postgres psql -XAt -d postgres -v ON_ERROR_STOP=1 -c "SELECT 1 FROM pg_database WHERE datname='project_db'")
if [[ "$exists" == "1" ]]; then
    echo 'project_db already exists. No initialization was performed.' >&2
    exit 1
fi
sudo -u postgres psql -X -d postgres -v ON_ERROR_STOP=1 < database/roles.sql
sudo -u postgres createdb -T template0 -O project_owner project_db
sudo -u postgres psql -X -d project_db -v ON_ERROR_STOP=1 < database/schema.sql
sudo -u postgres psql -X -d project_db -v ON_ERROR_STOP=1 < database/permissions.sql
echo 'Set the NEW project_app database password (not the ubuntu password):'
sudo -u postgres psql -X -d postgres -v ON_ERROR_STOP=1 -c '\password project_app'
test_hash=$(python3 -c 'from werkzeug.security import generate_password_hash; print(generate_password_hash("TestPass123!", method="scrypt:32768:8:1"))')
sudo -u postgres psql -X -d project_db -v ON_ERROR_STOP=1 -v test_hash="$test_hash" < database/seed-demo.sql
unset test_hash
sudo -u postgres psql -X -d project_db -v ON_ERROR_STOP=1 < database/seed-load.sql
