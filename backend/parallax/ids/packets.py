"""Read captures into header-only records. Payload bytes are never kept."""

import json
import struct
import zlib
from array import array
from ipaddress import ip_address
from typing import Iterator, NamedTuple

MAX_PACKETS = 600_000
PCAP_MAGIC = {
    b'\xd4\xc3\xb2\xa1': ('<', 1e-6), b'\xa1\xb2\xc3\xd4': ('>', 1e-6),
    b'\x4d\x3c\xb2\xa1': ('<', 1e-9), b'\xa1\xb2\x3c\x4d': ('>', 1e-9),
}
PCAPNG_MAGIC = b'\x0a\x0d\x0d\x0a'
FIN, SYN, RST, PSH, ACK = 1, 2, 4, 8, 16
ETHERTYPES = {0x0800, 0x86DD}


class Packet(NamedTuple):
    time: float
    src: str
    dst: str
    protocol: str  # tcp, udp, icmp or other
    sport: int
    dport: int
    flags: int
    size: int      # IP length on the wire
    payload: int   # bytes carried above TCP or UDP


class CaptureError(ValueError):
    """The file cannot be used. The message is written for the person who uploaded it."""


class CaptureReader:
    """Iterates packets and counts what it could not use, so results can say so."""

    def __init__(self, data: bytes, limit: int = MAX_PACKETS):
        self.data, self.limit = data, limit
        self.total = self.skipped = 0
        self.truncated = self.limited = False
        if data[:4] in PCAP_MAGIC and len(data) >= 24:
            self._frames = self._pcap
        elif data[:4] == PCAPNG_MAGIC:
            self._frames = self._pcapng
        else:
            raise CaptureError('This is not a PCAP or PCAPNG file. Export it from Wireshark as .pcap or .pcapng.')

    def __iter__(self) -> Iterator[Packet]:
        cache: dict[bytes, str] = {}
        for when, link, frame, wire in self._frames():
            if self.total >= self.limit:
                self.limited = True
                return
            self.total += 1
            packet = decode(when, link, frame, wire, cache)
            if packet is None:
                self.skipped += 1
            else:
                yield packet

    def _pcap(self):
        data = self.data
        order, tick = PCAP_MAGIC[data[:4]]
        link = struct.unpack_from(order + 'I', data, 20)[0] & 0xFFFF
        record = struct.Struct(order + 'IIII')
        offset, end = 24, len(data)
        while offset + 16 <= end:
            seconds, fraction, kept, wire = record.unpack_from(data, offset)
            offset += 16
            if offset + kept > end:
                self.truncated = True
                return
            yield seconds + fraction * tick, link, data[offset:offset + kept], wire
            offset += kept
        self.truncated = offset != end

    def _pcapng(self):
        data, offset, order = self.data, 0, '<'
        interfaces: list[tuple[int, float]] = []
        while offset + 12 <= len(data):
            if data[offset:offset + 4] == PCAPNG_MAGIC:
                order = '<' if data[offset + 8:offset + 12] == b'\x4d\x3c\x2b\x1a' else '>'
                interfaces = []
            kind, length = struct.unpack_from(order + 'II', data, offset)
            if length < 12 or offset + length > len(data):
                self.truncated = True
                return
            body = data[offset + 8:offset + length - 4]
            if kind == 1 and len(body) >= 8:
                interfaces.append((struct.unpack_from(order + 'H', body)[0], _resolution(body[8:], order)))
            elif kind == 6 and len(body) >= 20:
                index, high, low, kept, wire = struct.unpack_from(order + 'IIIII', body)
                if index < len(interfaces):
                    link, tick = interfaces[index]
                    yield ((high << 32) | low) * tick, link, body[20:20 + kept], wire
            offset += length
        self.truncated = offset != len(data)


def _resolution(options: bytes, order: str) -> float:
    offset = 0
    while offset + 4 <= len(options):
        code, length = struct.unpack_from(order + 'HH', options, offset)
        if code == 0:
            break
        if code == 9 and length >= 1:
            value = options[offset + 4]
            return 2.0 ** -(value & 0x7F) if value & 0x80 else 10.0 ** -value
        offset += 4 + (length + 3) // 4 * 4
    return 1e-6


def _network_layer(link: int, frame: bytes) -> bytes | None:
    """Strip the link header and return the IP packet."""
    if link == 1:
        if len(frame) < 14:
            return None
        offset, kind = 14, (frame[12] << 8) | frame[13]
        while kind in (0x8100, 0x88A8) and len(frame) >= offset + 4:
            kind = (frame[offset + 2] << 8) | frame[offset + 3]
            offset += 4
        return frame[offset:] if kind in ETHERTYPES else None
    if link in (12, 14, 101, 228, 229):
        return frame
    if link in (0, 108):
        return frame[4:]
    if link == 113:
        return frame[16:] if len(frame) >= 16 and ((frame[14] << 8) | frame[15]) in ETHERTYPES else None
    if link == 276:
        return frame[20:] if len(frame) >= 20 and ((frame[0] << 8) | frame[1]) in ETHERTYPES else None
    return None


def decode(when: float, link: int, frame: bytes, wire: int, cache: dict[bytes, str]) -> Packet | None:
    ip = _network_layer(link, frame)
    if not ip or len(ip) < 20:
        return None
    version = ip[0] >> 4
    later_fragment = False
    if version == 4:
        start = (ip[0] & 15) * 4
        size = (ip[2] << 8) | ip[3] or wire
        protocol, source, target = ip[9], ip[12:16], ip[16:20]
        later_fragment = bool(((ip[6] << 8) | ip[7]) & 0x1FFF)
    elif version == 6 and len(ip) >= 40:
        start, protocol, source, target = 40, ip[6], ip[8:24], ip[24:40]
        size = 40 + ((ip[4] << 8) | ip[5])
        while protocol in (0, 43, 44, 60) and len(ip) >= start + 8:
            if protocol == 44:
                later_fragment = bool(((ip[start + 2] << 8) | ip[start + 3]) & 0xFFF8)
                protocol, start = ip[start], start + 8
            else:
                protocol, start = ip[start], start + (ip[start + 1] + 1) * 8
    else:
        return None
    if start < 20:
        return None
    src = cache.get(source) or cache.setdefault(source, str(ip_address(source)))
    dst = cache.get(target) or cache.setdefault(target, str(ip_address(target)))
    if later_fragment:
        name = {6: 'tcp', 17: 'udp'}.get(protocol, 'other')
        return Packet(when, src, dst, name, 0, 0, 0, size, max(0, size - start))
    if protocol == 6 and len(ip) >= start + 14:
        header = (ip[start + 12] >> 4) * 4
        return Packet(when, src, dst, 'tcp', (ip[start] << 8) | ip[start + 1], (ip[start + 2] << 8) | ip[start + 3],
                      ip[start + 13], size, max(0, size - start - header))
    if protocol == 17 and len(ip) >= start + 8:
        return Packet(when, src, dst, 'udp', (ip[start] << 8) | ip[start + 1], (ip[start + 2] << 8) | ip[start + 3],
                      0, size, max(0, size - start - 8))
    if protocol in (1, 58):
        return Packet(when, src, dst, 'icmp', 0, 0, 0, size, 0)
    return Packet(when, src, dst, 'other', 0, 0, 0, size, 0)


class PacketTable:
    """Header fields in columns: small enough to keep for replay and timelines."""

    COLUMNS = (('time', 'd'), ('src', 'I'), ('dst', 'I'), ('protocol', 'B'), ('sport', 'H'), ('dport', 'H'), ('flags', 'B'), ('size', 'I'), ('payload', 'I'))
    PROTOCOLS = ('tcp', 'udp', 'icmp', 'other')

    def __init__(self):
        self.hosts: list[str] = []
        self._index: dict[str, int] = {}
        self.columns = {name: array(code) for name, code in self.COLUMNS}

    def __len__(self):
        return len(self.columns['time'])

    def _host(self, address):
        number = self._index.get(address)
        if number is None:
            number = self._index[address] = len(self.hosts)
            self.hosts.append(address)
        return number

    def add(self, p: Packet):
        c = self.columns
        c['time'].append(p.time)
        c['src'].append(self._host(p.src))
        c['dst'].append(self._host(p.dst))
        c['protocol'].append(self.PROTOCOLS.index(p.protocol))
        c['sport'].append(p.sport)
        c['dport'].append(p.dport)
        c['flags'].append(p.flags)
        c['size'].append(p.size)
        c['payload'].append(p.payload)

    def __iter__(self) -> Iterator[Packet]:
        for when, src, dst, protocol, *rest in zip(*(self.columns[name] for name, _ in self.COLUMNS)):
            yield Packet(when, self.hosts[src], self.hosts[dst], self.PROTOCOLS[protocol], *rest)

    def dump(self) -> bytes:
        head = json.dumps({'hosts': self.hosts, 'count': len(self)}).encode()
        return zlib.compress(struct.pack('<I', len(head)) + head + b''.join(self.columns[name].tobytes() for name, _ in self.COLUMNS), 3)

    @classmethod
    def load(cls, data: bytes) -> 'PacketTable':
        raw = zlib.decompress(data)
        size, = struct.unpack_from('<I', raw)
        head, offset, table = json.loads(raw[4:4 + size]), 4 + size, cls()
        for name, code in cls.COLUMNS:
            length = head['count'] * array(code).itemsize
            table.columns[name].frombytes(raw[offset:offset + length])
            offset += length
        table.hosts = head['hosts']
        table._index = {h: n for n, h in enumerate(table.hosts)}
        return table
