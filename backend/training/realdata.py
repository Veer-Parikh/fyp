"""Labelled real captures. `train` may only ever receive ordinary traffic."""

from pathlib import Path

from parallax.ids.behaviour import windows
from parallax.ids.packets import CaptureReader

SAMPLES = Path('/samples/captures')
ATTACKER = '172.16.0.5'  # the attacking machine in the CIC-DDoS-2019 captures
REAL_ATTACKS = {
    'CIC-DDoS-2019-SynFlood.pcap': 'syn_flood',
    'CIC-DDoS-2019-DNS.pcap': 'udp_flood',
    'CIC-DDoS-2019-WebDDoS.pcap': 'web_flood',
}
REAL_NORMAL = ('CIC-DDoS-2019-Benign.pcap', 'tcp.pcap', 'new.pcap', 'ftp.pcap', 'capture_flood.pcap')
BENIGN_SPLIT = 0.4


def capture_windows(path):
    return windows(CaptureReader(Path(path).read_bytes()))


def benign_split():
    """The first 40% of the CIC normal capture by time may train; the rest is only for testing."""
    rows = capture_windows(SAMPLES / 'CIC-DDoS-2019-Benign.pcap')
    first, last = rows[0].start, rows[-1].start
    edge = first + (last - first) * BENIGN_SPLIT
    return [w for w in rows if w.start < edge], [w for w in rows if w.start >= edge]
