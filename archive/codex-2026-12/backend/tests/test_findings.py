import json
import tempfile
import unittest
from pathlib import Path

from app.findings import import_findings
from app.jobs import JobStore


class FindingTests(unittest.TestCase):
    def test_deduplication_and_triage(self):
        finding = {'ruleId': 'TEST', 'message': {'text': 'Review permissions'}}
        payload = json.dumps({'version': '2.1.0', 'runs': [{'results': [finding, finding]}]}).encode()
        report = import_findings(payload)
        self.assertEqual(len(report['findings']), 1)
        with tempfile.TemporaryDirectory() as directory:
            store = JobStore(Path(directory) / 'jobs.db')
            store.initialize()
            job = store.submit('a', 'key', 'findings', payload)
            store.finish(store.claim(), report)
            identifier = report['findings'][0]['id']
            self.assertIsNone(store.triage('b', job, identifier, 'resolved', ''))
            store.triage('a', job, identifier, 'resolved', 'Verified')
            result = store.artifact('a', job)['findings'][0]
            self.assertEqual(result['state'], 'resolved')
            self.assertEqual(result['history'][0]['previous'], 'open')

    def test_bad_reports(self):
        for payload in (b'[]', b'{"version":"2.1.0","runs":[null]}'):
            with self.assertRaises(ValueError):
                import_findings(payload)
