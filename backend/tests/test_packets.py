import struct
from pathlib import Path

import pytest

from parallax.ids.behaviour import windows
from parallax.ids.packets import ACK, RST, SYN, CaptureError, CaptureReader, Packet

SAMPLES = Path(__file__).parents[2] / 'samples' / 'captures'


def ipv4(src, dst, sport, dport, flags=SYN, payload=b''):
    tcp = struct.pack('!HHIIBBHHH', sport, dport, 0, 0, 80, flags, 0, 0, 0) + payload
    head = struct.pack('!BBHHHBBH4s4s', 69, 0, 20 + len(tcp), 0, 0, 64, 6, 0, bytes(map(int, src.split('.'))), bytes(map(int, dst.split('.'))))
    return head + tcp


def pcap(frames, link=101):
    out = struct.pack('<IHHiIII', 0xA1B2C3D4, 2, 4, 0, 0, 65535, link)
    for when, frame in frames:
        out += struct.pack('<IIII', int(when), int(when % 1 * 1e6), len(frame), len(frame)) + frame
    return out


def pcapng(frames):
    def block(kind, body):
        body += b'\0' * (-len(body) % 4)
        return struct.pack('<II', kind, len(body) + 12) + body + struct.pack('<I', len(body) + 12)
    out = block(0x0A0D0D0A, struct.pack('<IHHq', 0x1A2B3C4D, 1, 0, -1)) + block(1, struct.pack('<HHI', 101, 0, 65535))
    for when, frame in frames:
        ticks = int(when * 1e6)
        out += block(6, struct.pack('<IIIII', 0, ticks >> 32, ticks & 0xFFFFFFFF, len(frame), len(frame)) + frame)
    return out


@pytest.mark.skipif(not SAMPLES.exists(), reason='samples not mounted')
def test_every_sample_capture_is_read():
    files = sorted(SAMPLES.glob('*.pcap'))
    assert len(files) >= 13
    for path in files:
        reader = CaptureReader(path.read_bytes())
        assert sum(1 for _ in reader) > 0, path.name


@pytest.mark.parametrize('build', [pcap, pcapng])
def test_both_formats_give_the_same_packet(build):
    packet, = CaptureReader(build([(100.5, ipv4('10.0.0.1', '10.0.0.2', 4000, 80, payload=b'hello'))]))
    assert packet == Packet(100.5, '10.0.0.1', '10.0.0.2', 'tcp', 4000, 80, SYN, 45, 5)


def test_truncated_capture_keeps_whole_packets():
    data = pcap([(1, ipv4('10.0.0.1', '10.0.0.2', 1, 80)), (2, ipv4('10.0.0.1', '10.0.0.2', 2, 80))])[:-5]
    reader = CaptureReader(data)
    assert len(list(reader)) == 1 and reader.truncated


@pytest.mark.parametrize('data', [b'', b'hello world, not a capture'])
def test_other_files_are_refused(data):
    with pytest.raises(CaptureError):
        CaptureReader(data)


def tcp(t, src, dst, sport, dport, flags, payload=0):
    return Packet(t, src, dst, 'tcp', sport, dport, flags, 40 + payload, payload)


def test_scan_is_one_window_not_a_hundred_flows():
    packets = []
    for port in range(1, 101):
        packets.append(tcp(port / 100, 'A', 'B', 50000, port, SYN))
        packets.append(tcp(port / 100 + .001, 'B', 'A', port, 50000, SYN | ACK if port == 80 else RST | ACK))
    w, = windows(packets)
    assert (w.source, w.target) == ('A', 'B')
    assert w.features['ports_tried'] == 100
    assert w.features['unanswered'] == 0
    assert w.features['refused'] == pytest.approx(.99)
    assert w.answered == {80}


def test_capture_starting_mid_conversation_keeps_roles():
    w, = windows([tcp(0, 'server', 'client', 443, 51000, ACK, 1200), tcp(.1, 'client', 'server', 51000, 443, ACK)])
    assert (w.source, w.target) == ('client', 'server')


def test_windows_split_at_ten_seconds():
    assert len(windows([tcp(0, 'A', 'B', 4000, 80, SYN), tcp(12, 'A', 'B', 4001, 80, SYN)])) == 2
