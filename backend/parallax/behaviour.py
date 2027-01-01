"""Describe how one machine behaved toward another over ten seconds.

Judging one connection at a time misses scans and floods, because each connection
looks harmless. A window collects everything a source did to a target.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from statistics import fmean, pstdev
from typing import Iterable

from .packets import ACK, RST, SYN, Packet

SECONDS = 10
MIN_SPAN = 1.0
LOGIN_PORTS = frozenset({21, 22, 23, 110, 139, 143, 389, 445, 1433, 3306, 3389, 5432, 5900, 5985})
COMMAND_PORTS = frozenset({21, 110, 143})  # plain-text sign-in: one attempt is two client messages (user, password)
WEB_PORTS = frozenset({80, 443, 591, 3000, 5000, 8000, 8008, 8080, 8081, 8443, 8888})

# name -> (what people see, unit). Order is the model's input order.
FEATURES = {
    'ports_tried': ('Different ports tried', 'ports'),
    'packets_per_port': ('Packets sent to each port', 'packets'),
    'connections_per_s': ('New connections', 'per second'),
    'unanswered': ('Connection attempts with no answer', 'share'),
    'refused': ('Connection attempts refused', 'share'),
    'packets_per_s': ('Packets sent', 'per second'),
    'bytes_per_packet': ('Average packet size', 'bytes'),
    'reply_ratio': ('Replies for each packet sent', 'ratio'),
    'udp_share': ('Share of packets using UDP', 'share'),
    'packets_per_connection': ('Packets in each connection', 'packets'),
    'logins_per_s': ('Sign-in attempts (estimated)', 'per second'),
    'web_requests_per_s': ('Requests to web ports', 'per second'),
    'busiest_port': ('Share of traffic on one port', 'share'),
    'sources': ('Machines contacting the target', 'machines'),
    'target_packets_per_s': ('All packets reaching the target', 'per second'),
    'rhythm': ('Variation in timing', 'ratio'),
}
NAMES = tuple(FEATURES)


@dataclass
class Window:
    source: str
    target: str
    start: float
    end: float = 0.0
    packets: int = 0
    replies: int = 0
    bytes: int = 0
    bytes_back: int = 0
    connections: int = 0
    requests: int = 0
    ports: dict[int, int] = field(default_factory=lambda: defaultdict(int))
    answered: set[int] = field(default_factory=set)
    closed: set[int] = field(default_factory=set)
    protocols: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    features: dict[str, float] = field(default_factory=dict)


class _Tally:
    __slots__ = ('first', 'last', 'out', 'back', 'bytes', 'bytes_back', 'ports', 'flows', 'syn', 'synack', 'rst',
                 'logins', 'commands', 'requests', 'udp', 'gaps', 'previous', 'answered', 'closed', 'protocols')

    def __init__(self, when):
        self.first = self.last = when
        self.out = self.back = self.bytes = self.bytes_back = 0
        self.syn = self.synack = self.rst = self.logins = self.commands = self.requests = self.udp = 0
        self.ports, self.protocols = defaultdict(int), defaultdict(int)
        self.flows, self.answered, self.closed = set(), set(), set()
        self.gaps, self.previous = [], None


class Roles:
    """Remember which side of a conversation is the client."""

    def __init__(self):
        self.client: dict[tuple, str] = {}

    def sender_is_client(self, p: Packet) -> bool:
        a, b = (p.src, p.sport), (p.dst, p.dport)
        key = (p.protocol, a, b) if a <= b else (p.protocol, b, a)
        known = self.client.get(key)
        if known is None:
            known = self.client[key] = p.src if self._starts(p) else p.dst
        return known == p.src

    @staticmethod
    def _starts(p: Packet) -> bool:
        if p.protocol == 'tcp':
            if p.flags & SYN:
                return not p.flags & ACK
            if p.flags & RST and not p.payload:
                # A lone reset answers something we did not see.
                return not _looks_like_service(p.sport, p.dport)
        if p.protocol in ('tcp', 'udp'):
            # A capture can begin mid-conversation. The service side has the well-known port.
            return not _looks_like_service(p.sport, p.dport)
        return True


def _looks_like_service(port: int, other: int) -> bool:
    return port < 1024 <= other or (port in WEB_PORTS | LOGIN_PORTS and other >= 32768)


MOST_WINDOWS = 150_000    # about 650 MB while they are being counted


def windows(packets: Iterable[Packet], seconds: float = SECONDS, roles: Roles | None = None,
            origin: float | None = None) -> list[Window]:
    """Group packets into windows. `origin` anchors the grid; it defaults to the first packet.
    Stops adding windows at MOST_WINDOWS, so a recording of millions of machines cannot use up the memory."""
    roles = roles or Roles()
    tallies: dict[tuple[int, str, str], _Tally] = {}
    for p in packets:
        if origin is None:
            origin = p.time
        slot = int((p.time - origin) // seconds)
        outbound = roles.sender_is_client(p)
        source, target = (p.src, p.dst) if outbound else (p.dst, p.src)
        t = tallies.get((slot, source, target))
        if t is None:
            if len(tallies) >= MOST_WINDOWS:
                continue
            t = tallies[slot, source, target] = _Tally(p.time)
        t.last = max(t.last, p.time)
        t.first = min(t.first, p.time)
        t.protocols[p.protocol] += 1
        if outbound:
            t.out += 1
            t.bytes += p.size
            t.udp += p.protocol == 'udp'
            if p.protocol in ('tcp', 'udp') and p.dport:
                t.ports[p.dport] += 1
                t.flows.add((p.sport, p.dport))
                if p.flags & SYN and not p.flags & ACK:
                    t.syn += 1
                    t.logins += p.dport in LOGIN_PORTS
                if p.payload and p.protocol == 'tcp':
                    t.requests += p.dport in WEB_PORTS
                    t.commands += p.dport in COMMAND_PORTS
            if t.previous is not None and len(t.gaps) < 2000:
                t.gaps.append(max(0.0, p.time - t.previous))
            t.previous = p.time
        else:
            t.back += 1
            t.bytes_back += p.size
            if p.protocol == 'tcp':
                if p.flags & SYN and p.flags & ACK:
                    t.synack += 1
                    t.answered.add(p.sport)
                elif p.flags & RST:
                    t.rst += 1
                    if p.sport not in t.answered:
                        t.closed.add(p.sport)
    return _describe(tallies, seconds, origin or 0.0)


def _describe(tallies, seconds, origin) -> list[Window]:
    sources, load, spans = defaultdict(int), defaultdict(int), {}
    for (slot, _, target), t in tallies.items():
        key = slot, target
        sources[key] += 1
        load[key] += t.out
        low, high = spans.get(key, (t.first, t.last))
        spans[key] = min(low, t.first), max(high, t.last)
    result = []
    for (slot, source, target), t in tallies.items():
        if not t.out:
            continue
        span = max(MIN_SPAN, t.last - t.first)
        low, high = spans[slot, target]
        ports = max(1, len(t.ports))
        average = fmean(t.gaps) if t.gaps else 0.0
        w = Window(source, target, t.first, t.last, t.out, t.back, t.bytes, t.bytes_back,
                   t.syn or len(t.flows), t.requests, t.ports,
                   t.answered, t.closed, t.protocols)
        w.features = {
            'ports_tried': float(len(t.ports)),
            'packets_per_port': t.out / ports,
            'connections_per_s': (t.syn or (len(t.flows) if t.udp else 0)) / span,
            'unanswered': max(0.0, 1 - (t.synack + t.rst) / t.syn) if t.syn else 0.0,
            'refused': min(1.0, len(t.closed) / len(t.ports)) if t.ports else 0.0,
            'packets_per_s': t.out / span,
            'bytes_per_packet': t.bytes / t.out,
            'reply_ratio': min(5.0, t.back / t.out),
            'udp_share': t.udp / t.out,
            'packets_per_connection': t.out / max(1, len(t.flows)),
            'logins_per_s': max(t.logins, t.commands / 2) / span,
            'web_requests_per_s': t.requests / span,
            'busiest_port': max(t.ports.values()) / t.out if t.ports else 0.0,
            'sources': float(sources[slot, target]),
            'target_packets_per_s': load[slot, target] / max(MIN_SPAN, high - low),
            'rhythm': min(10.0, pstdev(t.gaps) / average) if len(t.gaps) > 2 and average > 0 else 1.0,
        }
        result.append(w)
    result.sort(key=lambda w: w.start)
    return result
