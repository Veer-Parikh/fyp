import tempfile
import unittest
import sqlite3
from contextlib import closing
from pathlib import Path

from app.backup import snapshot
from app.jobs import JobStore


class BackupTests(unittest.TestCase):
    def test_restored_snapshot_can_read_claim_and_finish(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            active = JobStore(directory / 'active.db')
            active.initialize()
            job = active.submit('owner', 'one', 'check', b'fixture')
            archive = directory / 'archive.db'
            snapshot(active.path, archive)
            with closing(sqlite3.connect(archive)) as exported:
                self.assertEqual(exported.execute('PRAGMA journal_mode').fetchone()[0], 'delete')
            target = directory / 'restored.db'
            snapshot(archive, target, immutable_source=True)
            restored = JobStore(target)
            restored.initialize()
            self.assertEqual(restored.get('owner', job)['status'], 'queued')
            self.assertTrue(restored.finish(restored.claim(), {'verified': True}))
            self.assertEqual(restored.artifact('owner', job), {'verified': True})
            self.assertEqual(active.get('owner', job)['status'], 'queued')
            with self.assertRaises(FileExistsError):
                snapshot(active.path, target)
