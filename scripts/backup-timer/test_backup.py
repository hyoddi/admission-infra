"""Isolated file-commit tests; never use a real PostgreSQL server or install units."""
import hashlib
import json
import os
from pathlib import Path
import shlex
import socket
import subprocess
import tempfile
import unittest

BASE = Path(__file__).resolve().parent


class BackupTests(unittest.TestCase):
    def run_fixture(self, failure):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            backups = root / 'backups'
            backups.mkdir(mode=0o700)
            dump = root / 'pg_dump'
            restore = root / 'pg_restore'
            dump.write_text('''#!/usr/bin/python3
import os,sys
from pathlib import Path
target=next(a.split('=',1)[1] for a in sys.argv[1:] if a.startswith('--file='))
Path(target).write_bytes(b'fixture custom archive')
sys.exit(12 if os.environ.get('TEST_FAIL')=='dump' else 0)
''')
            restore.write_text('''#!/usr/bin/python3
import os,sys
sys.exit(13 if os.environ.get('TEST_FAIL')=='list' else 0)
''')
            dump.chmod(0o755)
            restore.chmod(0o755)
            original = (BASE / 'backup-db-scheduled.sh').read_text()
            source = original
            # Only the isolated copy changes host/user guards, destination and PG commands.
            for line in original.splitlines():
                if line.startswith('[[ $(hostname)') or line.startswith('[[ $(id -un)'):
                    source = source.replace(line, ': # fixture host/user guard', 1)
            source = source.replace('backup_dir=/var/backups/project-db-scheduled',
                                    'backup_dir=' + shlex.quote(str(backups)), 1)
            source = source.replace('/usr/bin/pg_dump', shlex.quote(str(dump)), 1)
            source = source.replace('/usr/bin/pg_restore', shlex.quote(str(restore)), 1)
            script = root / 'fixture.sh'
            script.write_text(source)
            completed = subprocess.run(['bash', str(script)], env={**os.environ, 'TEST_FAIL': failure},
                                       capture_output=True, text=True, timeout=10)
            self.assertFalse(list(backups.glob('.dump-partial.*')))
            if failure:
                self.assertNotEqual(completed.returncode, 0)
                self.assertFalse(list(backups.glob('*.dump')))
                self.assertFalse(list(backups.glob('*.json')))
                self.assertNotIn('BACKUP_OK', completed.stdout)
            else:
                self.assertEqual(completed.returncode, 0, completed.stderr)
                files = list(backups.glob('*.dump'))
                self.assertEqual(len(files), 1)
                archive = files[0]
                digest = hashlib.sha256(archive.read_bytes()).hexdigest()
                self.assertEqual(archive.stat().st_mode & 0o777, 0o600)
                record = json.loads(archive.with_suffix('.dump.json').read_text())
                self.assertEqual(record['sha256'], digest)
                self.assertEqual(record['archive_list_check'], 'passed')
                self.assertEqual(record['restore_check'], 'not_performed_by_backup_job')
                self.assertEqual(archive.with_suffix('.dump.sha256').read_text(), f'{digest}  {archive.name}\n')
                self.assertIn('BACKUP_OK', completed.stdout)

    def test_success_commits_archive_and_checksum(self):
        self.run_fixture('')

    def test_dump_failure_never_commits(self):
        self.run_fixture('dump')

    def test_invalid_archive_never_commits(self):
        self.run_fixture('list')

    @unittest.skipIf(socket.gethostname() == 'project-data01-32223745', 'Wrong-host guard test only')
    def test_production_script_refuses_wrong_host(self):
        result = subprocess.run(['bash', str(BASE / 'backup-db-scheduled.sh')], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn('Wrong DATA hostname', result.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=2)
