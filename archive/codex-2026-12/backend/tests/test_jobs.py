import tempfile
import unittest
from pathlib import Path

from app.jobs import JobStore, Conflict


class JobTests(unittest.TestCase):
    def test_restart_ownership_idempotency_and_fencing(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'jobs.db'
            store = JobStore(path)
            store.initialize()
            first = store.submit('alice', 'one', 'check', b'input')
            self.assertEqual(store.submit('alice', 'one', 'check', b'input'), first)
            with self.assertRaises(Conflict):
                store.submit('alice', 'one', 'check', b'different')
            self.assertIsNone(store.get('bob', first))
            claim = store.claim(now=10)
            restarted = JobStore(path)
            restarted.initialize()
            self.assertIsNone(restarted.claim(now=11))
            retry = restarted.claim(now=100)
            self.assertEqual(retry['id'], first)
            self.assertFalse(store.finish(claim, {'stale': True}))
            self.assertTrue(restarted.finish(retry, {'verified': True}))
            self.assertEqual(restarted.artifact('alice', first), {'verified': True})
            self.assertIsNone(restarted.artifact('bob', first))
