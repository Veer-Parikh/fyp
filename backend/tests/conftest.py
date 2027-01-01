import os
import tempfile
from pathlib import Path

os.environ.setdefault('PARALLAX_DATA', tempfile.mkdtemp())
os.environ.setdefault('PARALLAX_ARCHIVE', '/srv/parallax/archive.sqlite')

import pytest

from parallax.ids.detections import analyse_capture
from parallax.ids.detector import detector
from parallax.ids.packets import ACK, RST, SYN, Packet

DEMO = Path(__file__).parents[1] / 'data' / 'demo'


@pytest.fixture(scope='session')
def demo():
    import json

    from parallax.scanner import ports
    analysis, table = analyse_capture((DEMO / 'capture.pcap').read_bytes(), detector())
    scans = json.loads((DEMO / 'scans.json').read_text())
    scans[0]['weaknesses'] = ports.weaknesses(scans[0]['services'])
    return {'recording': {'id': 'r', 'title': 'Practice <b>lab</b> & more', 'name': 'demo', 'analysis': analysis}, 'table': table,
            'system': {'id': 's', 'title': 'Decoy <b>&', 'target': '10.77.0.10', 'address': '10.77.0.10', 'scans': scans, 'problem': None}}


def scan_packets(count=100, src='10.0.0.9', dst='10.0.0.1', start=1000.0, gap=.01):
    for n in range(count):
        yield Packet(start + n * gap, src, dst, 'tcp', 40000 + n, n + 1, SYN, 44, 0)
        yield Packet(start + n * gap + .001, dst, src, 'tcp', n + 1, 40000 + n, RST | ACK, 40, 0)
