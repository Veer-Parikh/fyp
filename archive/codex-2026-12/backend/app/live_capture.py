"""Bounded, ephemeral packet metadata for a single-node deployment."""

from collections import Counter, deque
from dataclasses import dataclass, field
from hashlib import sha256
from secrets import token_urlsafe
from threading import Lock
from time import time
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, IPvAnyAddress

WINDOW = 60
SESSION_TTL = 900
SAMPLE_SIZE = 400
MAX_SESSIONS = 32
Protocol = Literal['TCP', 'UDP', 'DNS', 'ICMP', 'ICMPv6', 'Other IP']
Port = Annotated[int, Field(ge=0, le=65535, strict=True)]


class Packet(BaseModel):
    model_config = ConfigDict(extra='forbid')
    source: IPvAnyAddress
    destination: IPvAnyAddress
    protocol: Protocol
    length: Annotated[int, Field(ge=0, le=262144, strict=True)]
    source_port: Port | None = None
    destination_port: Port | None = None
    reset: bool = False
    retransmit: bool = False
    dns_code: Annotated[int, Field(ge=0, le=4095, strict=True)] | None = None


class PacketBatch(BaseModel):
    model_config = ConfigDict(extra='forbid')
    mode: Literal['live', 'demo']
    packets: Annotated[list[Packet], Field(max_length=128)]
    dropped: Annotated[int, Field(ge=0, le=1000000, strict=True)] = 0
    finished: bool = False


@dataclass
class Stream:
    key_digest: str
    expires: float
    mode: str | None = None
    last_seen: float | None = None
    finished: bool = False
    sequence: int = 0
    seconds: dict = field(default_factory=dict)
    sample: deque = field(default_factory=lambda: deque(maxlen=SAMPLE_SIZE))

    def trim(self, now):
        oldest = int(now) - WINDOW + 1
        for second in tuple(self.seconds):
            if second < oldest:
                del self.seconds[second]
        while self.sample and int(self.sample[0]['timestamp']) < oldest:
            self.sample.popleft()


class LiveCaptures:
    def __init__(self):
        self.streams = {}
        self.keys = {}
        self.lock = Lock()

    def _remove(self, identity):
        if stream := self.streams.pop(identity, None):
            self.keys.pop(stream.key_digest, None)

    def _expire(self, now):
        for identity, stream in tuple(self.streams.items()):
            if stream.expires <= now:
                self._remove(identity)
            else:
                stream.trim(now)

    def expire(self):
        with self.lock:
            self._expire(time())

    def start(self, identity, *, now=None):
        now = time() if now is None else now
        with self.lock:
            self._expire(now)
            if identity in self.streams or len(self.streams) >= MAX_SESSIONS:
                raise OverflowError
            key = token_urlsafe(32)
            digest = sha256(key.encode()).hexdigest()
            self.streams[identity] = Stream(digest, now + SESSION_TTL)
            self.keys[digest] = identity
            return key

    def stop(self, identity):
        with self.lock:
            self._remove(identity)

    def ingest(self, key, batch, *, now=None):
        now = time() if now is None else now
        with self.lock:
            self._expire(now)
            digest = sha256(key.encode()).hexdigest()
            stream = self.streams.get(self.keys.get(digest))
            if stream is None or stream.finished or stream.mode not in (None, batch.mode):
                return False
            bucket = stream.seconds.setdefault(int(now), Counter())
            if bucket['batches'] >= 8:
                raise OverflowError
            stream.mode = batch.mode
            stream.last_seen = now
            bucket['batches'] += 1
            bucket['dropped'] += batch.dropped
            for packet in batch.packets:
                stream.sequence += 1
                row = packet.model_dump(mode='json')
                stream.sample.append({**row, 'id': stream.sequence, 'timestamp': now})
                bucket['packets'] += 1
                bucket['bytes'] += packet.length
                bucket['resets'] += packet.protocol == 'TCP' and packet.reset
                bucket['retransmissions'] += packet.protocol == 'TCP' and packet.retransmit
                bucket['dns_errors'] += packet.protocol == 'DNS' and packet.dns_code not in (None, 0)
                bucket[packet.protocol] += 1
            if batch.finished:
                stream.finished = True
                self.keys.pop(digest, None)
            return True

    def snapshot(self, identity, *, now=None):
        now = time() if now is None else now
        with self.lock:
            self._expire(now)
            stream = self.streams.get(identity)
            if not stream:
                return {'status': 'idle'}
            totals = Counter()
            for bucket in stream.seconds.values():
                totals.update(bucket)
            senders = Counter()
            for row in stream.sample:
                senders[row['source']] += row['length']
            status = 'finished' if stream.finished else 'waiting'
            if not stream.finished and stream.last_seen is not None:
                status = 'receiving' if now - stream.last_seen < 5 else 'stale'
            return {
                'status': status, 'mode': stream.mode, 'expires': stream.expires,
                'window': {key: totals[key] for key in ('packets', 'bytes', 'dropped', 'resets', 'retransmissions', 'dns_errors')},
                'timeline': [{'second': second, 'packets': stream.seconds.get(second, {}).get('packets', 0)}
                             for second in range(int(now) - WINDOW + 1, int(now) + 1)],
                'protocols': [{'protocol': kind, 'packets': count} for kind, count in sorted(totals.items(), key=lambda item: -item[1])
                              if kind in ('TCP', 'UDP', 'DNS', 'ICMP', 'ICMPv6', 'Other IP') and count],
                'top_senders': [{'address': address, 'bytes': count} for address, count in senders.most_common(5)],
                'sample_count': len(stream.sample),
                'packets': list(reversed(stream.sample))[:120],
            }
