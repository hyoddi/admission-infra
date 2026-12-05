#!/usr/bin/env python3
"""Fresh DATA VM only; run after package installation and DB initialization."""
import getpass
import os
from pathlib import Path
import re
import shutil
import subprocess

def main():
    if os.geteuid() != 0:
        raise SystemExit("Run with sudo python3 scripts/configure-data.py")
    addresses = subprocess.check_output(["ip", "-4", "-o", "addr", "show", "dev", "ens3"], text=True)
    if "192.168.50.30/24" not in addresses:
        raise SystemExit("This is not the expected DATA VM.")
    conf = Path("/etc/redis/redis.conf")
    backup = conf.with_name("redis.conf.before-project")
    if backup.exists():
        raise SystemExit("DATA configuration has already been staged; no changes made.")
    text = conf.read_text()
    if re.search(r"(?m)^\s*(aclfile|include|user)\s+", text):
        raise SystemExit("Additional Redis config/ACL detected; manual review is required.")
    password = getpass.getpass("New Redis password (16+ characters): ")
    if len(password) < 16 or any(ord(c) < 32 for c in password):
        raise SystemExit("Use 16+ characters without control characters.")
    if password != getpass.getpass("Confirm: "):
        raise SystemExit("Passwords differ; no changes made.")
    shutil.copy2(conf, backup)
    os.chmod(backup, 0o600)
    quoted = chr(34) + password.replace(chr(92), chr(92)*2).replace(chr(34), chr(92)+chr(34)) + chr(34)
    settings = {"bind": "127.0.0.1 192.168.50.30", "protected-mode": "yes", "requirepass": quoted}
    for key in settings:
        text = re.sub(rf"(?m)^[ \t]*{re.escape(key)}[ \t]+.*$", "", text)
    conf.write_text(text.rstrip() + "\n" + "\n".join(f"{k} {v}" for k, v in settings.items()) + "\n")
    subprocess.run(["sudo", "-u", "postgres", "psql", "-X", "-d", "postgres", "-v", "ON_ERROR_STOP=1", "-c", "ALTER SYSTEM SET listen_addresses = '127.0.0.1,192.168.50.30'"], check=True)
    hba = Path("/etc/postgresql/16/main/pg_hba.conf")
    shutil.copy2(hba, hba.with_name("pg_hba.conf.before-project"))
    content = hba.read_text()
    for host in ("192.168.50.20", "192.168.50.21"):
        rule = f"host project_db project_app {host}/32 scram-sha-256"
        if rule not in content:
            content += "\n" + rule + "\n"
    hba.write_text(content)
    subprocess.run(["systemctl", "restart", "postgresql@16-main", "redis-server"], check=True)
    print("DATA database/Redis connection settings installed.")

if __name__ == "__main__":
    main()
