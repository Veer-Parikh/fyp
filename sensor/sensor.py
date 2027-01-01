"""Watch a network adapter and send packet headers to Parallax. Payloads never leave this process.

  python sensor/sensor.py --list
  python sensor/sensor.py --interface 4 --key KEY        (Windows or macOS, needs Wireshark's dumpcap)
  sudo python3 sensor/sensor.py --interface eth0 --key KEY        (Linux, no extra software)
"""

import argparse
import collections
import json
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from parallax.ids.packets import PCAP_MAGIC, decode  # noqa: E402

SNAP = 128
BATCH = 4000


def linux_frames(interface, until=float('inf')):
    s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.ntohs(3))
    s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 8 << 20)
    s.bind((interface, 0))
    s.settimeout(1)
    buffer = bytearray(SNAP)
    while time.time() < until:
        try:
            size = s.recv_into(buffer, SNAP, socket.MSG_TRUNC)
        except TimeoutError:
            continue
        yield time.time(), 1, bytes(buffer[:min(size, SNAP)]), size


def dumpcap_path():
    found = shutil.which('dumpcap') or next((p for p in (r'C:\Program Files\Wireshark\dumpcap.exe', '/Applications/Wireshark.app/Contents/MacOS/dumpcap') if Path(p).exists()), None)
    if not found:
        sys.exit('Wireshark is needed to read this adapter. Install it with Npcap, then run this again.')
    return found


def dumpcap_frames(interface):
    process = subprocess.Popen([dumpcap_path(), '-i', interface, '-s', str(SNAP), '-F', 'pcap', '-q', '-w', '-'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    pipe = process.stdout
    header = pipe.read(24)
    if header[:4] not in PCAP_MAGIC:
        sys.exit('That adapter could not be opened. Check its number with --list and that you have permission.')
    order, tick = PCAP_MAGIC[header[:4]]
    link = struct.unpack_from(order + 'I', header, 20)[0] & 0xFFFF
    while len(head := pipe.read(16)) == 16:
        seconds, fraction, kept, wire = struct.unpack(order + 'IIII', head)
        yield seconds + fraction * tick, link, pipe.read(kept), wire


def post(url, key, packets, dropped):
    body = json.dumps({'packets': packets, 'dropped': dropped}).encode()
    request = urllib.request.Request(url, body, {'Content-Type': 'application/json', 'X-Sensor-Key': key})
    with urllib.request.urlopen(request, timeout=5) as response:
        response.read()


class Pending:
    """Packets waiting to be sent. Anything that has to be thrown away is counted, so the interface can say so."""

    def __init__(self, most=200_000):
        self.rows, self.most, self.missed, self.lock = collections.deque(), most, 0, threading.Lock()

    def add(self, row):
        with self.lock:
            if len(self.rows) < self.most:
                self.rows.append(row)
            else:
                self.missed += 1

    def take(self):
        with self.lock:
            rows, missed = [self.rows.popleft() for _ in range(min(BATCH, len(self.rows)))], self.missed
            self.missed = 0
            return rows, missed

    def lost(self, count):
        with self.lock:
            self.missed += count


def sender(pending, url, read_key):
    complained = False
    while True:
        rows, missed = pending.take()
        try:
            post(url, read_key(), rows, missed)
            if complained:
                print('Connected again.', flush=True)
            complained = False
        except (OSError, urllib.error.URLError) as error:
            pending.lost(len(rows) + missed)
            if not complained:
                print(f'Parallax is not accepting packets yet: {error}', flush=True)
            complained = True
        # A full batch means more is waiting, so send again straight away.
        if complained or len(rows) < BATCH:
            time.sleep(.5)


def record(frames, path, seconds):
    """Write a PCAP for the evaluation set."""
    end = time.time() + seconds
    with open(path, 'wb') as out:
        out.write(struct.pack('<IHHiIII', 0xA1B2C3D4, 2, 4, 0, 0, SNAP, 1))
        for when, _, frame, wire in frames:
            if when > end:
                return
            out.write(struct.pack('<IIII', int(when), int(when % 1 * 1e6), len(frame), wire) + frame)


def main():
    p = argparse.ArgumentParser(description='Send packet headers from a network adapter to Parallax.')
    p.add_argument('--list', action='store_true', help='show adapters and exit')
    p.add_argument('--interface')
    p.add_argument('--key', default='')
    p.add_argument('--key-file')
    p.add_argument('--url', default='http://127.0.0.1:3300/api/sensor/host')
    p.add_argument('--record')
    p.add_argument('--seconds', type=float, default=60)
    a = p.parse_args()
    linux = hasattr(socket, 'AF_PACKET')
    if a.list:
        print('\n'.join(name for _, name in socket.if_nameindex()) if linux else subprocess.run([dumpcap_path(), '-D'], capture_output=True, text=True).stdout)
        return
    if not a.interface:
        p.error('choose an adapter with --interface, or see them with --list')
    frames = linux_frames(a.interface, time.time() + a.seconds if a.record else float('inf')) if linux else dumpcap_frames(a.interface)
    if a.record:
        return record(frames, a.record, a.seconds)
    own = urllib.parse.urlsplit(a.url).port or 80
    pending = Pending()
    read_key = (lambda: Path(a.key_file).read_text().strip()) if a.key_file else lambda: a.key
    threading.Thread(target=sender, args=(pending, a.url, read_key), daemon=True).start()
    print(f'Watching {a.interface}. Press Ctrl+C to stop.', flush=True)
    cache = {}
    for when, link, frame, wire in frames:
        packet = decode(when, link, frame, wire, cache)
        if packet and own not in (packet.sport, packet.dport):
            pending.add(list(packet))


if __name__ == '__main__':
    import urllib.parse
    try:
        main()
    except KeyboardInterrupt:
        pass
