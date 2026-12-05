#!/usr/bin/env python3
"""Mock dispatch tests; no PostgreSQL server or real DB restore is exercised."""
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/verify-scheduled-backup.sh'


class RestoreDispatchTests(unittest.TestCase):
    def run_case(self, expected):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            backup = root / 'private-copy.dump'
            payload = b'MOCK-ARCHIVE-FOR-DISPATCH-TEST-ONLY\n'
            backup.write_bytes(payload)
            backup.chmod(0o600)
            host = root / 'hostname'
            host.write_text('#!/bin/sh\necho project-data01-32223745\n')
            host.chmod(0o755)
            sudo = root / 'sudo'
            sudo.write_text('''#!/usr/bin/python3
import os, pathlib, sys
args=sys.argv[1:]
if args == ['-v']: raise SystemExit(0)
assert args[:3] == ['-n','-u','postgres'], args
cmd=args[3:]
if cmd[0]=='env': cmd=cmd[2:]
if cmd[0]=='psql':
    if '-c' in cmd: print('applicants|1003|mock-fingerprint\\nannouncement|1|mock-fingerprint')
    else: sys.stdin.read()
elif cmd[0]=='createdb':
    pathlib.Path(os.environ['MOCK_CREATED']).write_text('created')
elif cmd[0]=='pg_restore':
    assert os.environ['MOCK_BACKUP'] not in cmd, 'caller-owned dump was incorrectly passed by path'
    assert sys.stdin.buffer.read() == pathlib.Path(os.environ['MOCK_BACKUP']).read_bytes()
    print('MOCK_STDIN_DISPATCH_PASSED')
else: raise SystemExit('Unexpected mock command')
''')
            sudo.chmod(0o755)
            env = dict(os.environ, PATH=str(root) + os.pathsep + os.environ['PATH'],
                       MOCK_BACKUP=str(backup), MOCK_CREATED=str(root / 'created'))
            digest = hashlib.sha256(payload).hexdigest() if expected else '0' * 64
            result = subprocess.run(['bash', str(SCRIPT), str(backup), digest], env=env,
                                    capture_output=True, text=True)
            return result, (root / 'created').exists()

    def test_mode_600_caller_copy_is_streamed_not_opened_by_postgres(self):
        result, created = self.run_case(True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(created)
        self.assertIn('BACKUP_READ_MODE=caller_stdin', result.stdout)
        self.assertIn('MOCK_STDIN_DISPATCH_PASSED', result.stdout)

    def test_hash_mismatch_stops_before_db_creation(self):
        result, created = self.run_case(False)
        self.assertEqual(result.returncode, 2)
        self.assertFalse(created)
        self.assertIn('SHA256 mismatch', result.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=2)
