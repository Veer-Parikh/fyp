import struct
import hashlib
import ipaddress
import json
import tempfile
import unittest
from pathlib import Path

from app.ids_pipeline import analyze_capture, tcp_packet
from app.evaluate import ids_report


def capture(flags):
    header = bytes.fromhex('d4c3b2a1') + struct.pack('<HHIIII', 2, 4, 0, 0, 65535, 1)
    records = []
    for flag in flags:
        packet = bytearray(54)
        packet[12:14] = b'\x08\x00'
        packet[14] = 0x45
        packet[16:18] = b'\x00\x28'
        packet[23] = 6
        packet[26:34] = bytes([192, 0, 2, 1, 192, 0, 2, 2])
        struct.pack_into('!HH', packet, 34, 6000, 443)
        packet[46] = 0x50
        packet[47] = flag
        records.append(struct.pack('<IIII', 0, 0, len(packet), len(packet)) + packet)
    return header + b''.join(records)


class IdsTests(unittest.TestCase):
    def test_golden_feature_schema_and_explanation(self):
        result = analyze_capture(capture([2, 18, 16, 16, 17]))
        self.assertEqual(result['flows_processed'], 1)
        self.assertEqual(result['predictions'][0]['features'], {'packets': 5, 'syn_only': 1, 'syn_only_ratio': 0.2})
        self.assertEqual(result['predictions'][0]['label'], 'no_signal')
        self.assertEqual(analyze_capture(capture([2] * 5))['flagged_flows'], 1)

    def test_truncation_is_a_bounded_failure(self):
        for bad in (b'pcapng', capture([2])[:-1]):
            with self.assertRaises(ValueError):
                analyze_capture(bad)

    def test_vlan_ipv6_tcp_and_extension(self):
        ethernet = bytes(12) + bytes.fromhex('8100000186dd')
        ip = struct.pack('!IHBB', 0x60000000, 28, 60, 64)
        ip += ipaddress.IPv6Address('2001:db8::1').packed + ipaddress.IPv6Address('2001:db8::2').packed
        extension = bytes([6, 0]) + bytes(6)
        tcp = struct.pack('!HHIIHHHH', 1234, 443, 0, 0, 0x5010, 0, 0, 0)
        source, destination, flags = tcp_packet(memoryview(ethernet + ip + extension + tcp))
        self.assertEqual((source[1], destination[1], flags), (1234, 443, 16))
        self.assertIsNone(tcp_packet(memoryview(ethernet + ip + extension + tcp[:-1])))

    def test_offline_ids_evaluation_uses_declared_labels_and_digests(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / 'labels.json'
            cases = []
            for filename, data, review in (
                ('review.pcap', capture([2] * 5), True), ('routine.pcap', capture([2, 18, 16]), False)
            ):
                (root / filename).write_bytes(data)
                cases.append({'file': filename, 'sha256': hashlib.sha256(data).hexdigest(), 'review': review})
            manifest.write_text(json.dumps(cases), encoding='utf-8')
            self.assertEqual(ids_report(manifest), {
                'tp': 1, 'fp': 0, 'tn': 1, 'fn': 0, 'unsupported': 0,
                'precision': 1.0, 'recall': 1.0, 'false_positive_rate': 0.0,
            })
            cases[0]['sha256'] = 'wrong'
            manifest.write_text(json.dumps(cases), encoding='utf-8')
            with self.assertRaises(ValueError):
                ids_report(manifest)
