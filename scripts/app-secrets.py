#!/usr/bin/env python3
"""Run as ubuntu on an APP VM. Writes local secrets only; never prints them."""
import getpass
import os
from pathlib import Path

def confirmed(prompt):
    value = getpass.getpass(prompt)
    if not value or any(ord(c) < 32 for c in value):
        raise SystemExit("Empty passwords and control characters are not supported.")
    if value != getpass.getpass("Confirm: "):
        raise SystemExit("Passwords differ; no files were changed.")
    return value

def main():
    if os.geteuid() == 0:
        raise SystemExit("Run as ubuntu, without sudo.")
    base = Path.home() / "project"
    if not base.is_dir():
        raise SystemExit("Install the app in ~/project first.")
    if any((base / n).exists() for n in ("db.pgpass", ".redis-password")):
        raise SystemExit("A secret file already exists; it was not overwritten.")
    db_password = confirmed("Existing project_app DB password: ")
    redis_password = confirmed("Existing Redis password: ")
    escaped = db_password.replace("\\", "\\\\").replace(":", "\\:")
    content = {
        "db.pgpass": f"192.168.50.30:5432:project_db:project_app:{escaped}\n",
        ".redis-password": redis_password,
    }
    for name, value in content.items():
        fd = os.open(base / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(value)
    print("Secret files saved with mode 600.")

if __name__ == "__main__":
    main()
