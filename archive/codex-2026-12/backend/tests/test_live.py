import unittest

from app.live_capture import LiveCaptures, PacketBatch


class LiveTests(unittest.TestCase):
    def test_pairing_ownership_diagnostics_and_stop(self):
        captures = LiveCaptures()
        key = captures.start('owner-a', now=100)
        batch = PacketBatch.model_validate({'mode': 'demo', 'packets': [
            {'source': '192.0.2.5', 'destination': '192.0.2.10', 'protocol': 'DNS',
             'length': 92, 'dns_code': 3, 'source_port': 53, 'destination_port': 60000},
            {'source': '192.0.2.10', 'destination': '192.0.2.5', 'protocol': 'TCP',
             'length': 60, 'reset': True, 'source_port': 60001, 'destination_port': 443},
        ]})
        self.assertFalse(captures.ingest('wrong', batch, now=101))
        self.assertTrue(captures.ingest(key, batch, now=101))
        self.assertEqual(captures.snapshot('owner-b', now=101)['status'], 'idle')
        snapshot = captures.snapshot('owner-a', now=101)
        self.assertEqual(snapshot['status'], 'receiving')
        self.assertEqual(snapshot['window']['packets'], 2)
        self.assertEqual(snapshot['window']['bytes'], 152)
        self.assertEqual(snapshot['window']['dns_errors'], 1)
        self.assertEqual(snapshot['window']['resets'], 1)
        self.assertEqual(len(snapshot['packets']), 2)
        captures.stop('owner-a')
        self.assertFalse(captures.ingest(key, batch, now=102))

    def test_expiration_and_bounds(self):
        captures = LiveCaptures()
        key = captures.start('owner', now=10)
        batch = PacketBatch(mode='demo', packets=[])
        self.assertFalse(captures.ingest(key, batch, now=1000))
        self.assertEqual(captures.snapshot('owner', now=1000)['status'], 'idle')
        with self.assertRaises(ValueError):
            PacketBatch.model_validate({'mode': 'demo', 'packets': [
                {'source': '192.0.2.1', 'destination': '192.0.2.2', 'protocol': 'TCP', 'length': 60, 'payload': 'data'}
            ]})
