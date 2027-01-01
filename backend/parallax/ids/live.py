"""Live traffic: rolling feeds from the sensors, and replays of saved captures."""

import threading
import time
from collections import Counter, OrderedDict, defaultdict, deque

from . import detections as analysis
from .behaviour import SECONDS, Roles, windows
from .detector import Detector, judgeable
from .packets import Packet, PacketTable
from .wording import outcome, response

KEEP = 600            # seconds of history a live feed shows
SERIES = 120          # seconds in the moving chart
MOST_PACKETS = 400_000
MOST_SHOWN = 60       # detections listed at once
QUIET = 15            # seconds without packets before a feed counts as silent
NAMES = {'lab': 'Practice lab', 'host': 'This computer', 'replay': 'Replay'}


class Feed:
    """One stream. Packets go in; `snapshot` describes the last minutes using the same analysis as an upload."""

    def __init__(self, name: str, detector: Detector, ignore: str = ''):
        self.name, self.detector, self.ignore = name, detector, ignore
        self._lock = threading.RLock()
        self._explained: OrderedDict = OrderedDict()
        self.reset()

    def reset(self, title: str = ''):
        with self._lock:
            self.title, self.table, self.roles = title, PacketTable(), Roles()
            self.origin = self.clock = None
            self.open: list[Packet] = []
            self.slot, self.done = 0, deque(maxlen=20_000)
            self.seconds: dict[int, Counter] = defaultdict(Counter)
            self.dropped, self.received, self.full = 0, 0.0, False
            self._cached, self._version, self._seen = None, 0, -1

    def add(self, packets: list[Packet], dropped: int = 0):
        with self._lock:
            self.received, self.dropped = time.time(), self.dropped + dropped
            for p in packets:
                if self.ignore and self.ignore in (p.src, p.dst):
                    continue    # Parallax checking the system itself is not an attack on it
                if len(self.table) >= MOST_PACKETS:
                    self.full = True
                    self.dropped += 1
                    continue
                if self.origin is None:
                    self.origin = p.time
                slot = int((p.time - self.origin) // SECONDS)
                if slot > self.slot:
                    self._close()
                    self.slot = slot
                self.open.append(p)
                self.table.add(p)
                self.clock = max(self.clock or p.time, p.time)
                self.seconds[int(p.time)][p.src, p.dst, p.sport if p.sport < p.dport else 0, p.dport if p.dport <= p.sport else 0] += 1
            oldest = int(self.clock or 0) - KEEP
            for second in [s for s in self.seconds if s < oldest]:
                del self.seconds[second]
            self._version += 1

    def _close(self):
        self.done.extend(analysis.score(windows(self.open, roles=self.roles, origin=self.origin), self.detector))
        self.open = []
        if len(self.roles.client) > 100_000:
            self.roles = Roles()

    def quiet(self) -> bool:
        return time.time() - self.received > QUIET

    def snapshot(self) -> dict:
        with self._lock:
            if self._cached is not None and self._seen == self._version:
                return {**self._cached, 'quiet': self.quiet()}
            now = self.clock or 0.0
            current = windows(self.open, roles=self.roles, origin=self.origin)
            scored = [s for s in self.done if s.window.end >= now - KEEP] + analysis.score(current, self.detector)
            joined = analysis.runs(scored)
            found = analysis.describe(joined, self.detector, self._explained, MOST_SHOWN)
            hostile = {(s.window.source, s.window.target): s.label for s in scored if s.label != 'normal'}
            marked, aimed = analysis.marks(scored, self.origin or 0.0), analysis.doors(found)
            series = []
            for second in range(int(now) - SERIES + 1, int(now) + 1):
                row, slot = {'t': second, 'ordinary': 0}, int((second + .5 - (self.origin or 0.0)) // SECONDS)
                for (a, b, sport, dport), n in self.seconds.get(second, {}).items():
                    label = marked.get((slot, a, b)) or marked.get((slot, b, a)) or 'ordinary'
                    if label != 'ordinary':
                        label = analysis.attack_on(aimed, second + .5, a, b, sport, dport, label)
                    row[label] = row.get(label, 0) + n
                series.append(row)
            recent = [w for w in [s.window for s in scored if s.window.end >= now - 30]]
            self._cached = {
                'feed': self.name, 'title': self.title or NAMES[self.name], 'now': now, 'started': self.origin, 'packets': len(self.table), 'dropped': self.dropped, 'full': self.full,
                'rate': sum(sum(self.seconds.get(int(now) - k, {}).values()) for k in range(1, 4)) / 3,
                'series': series, 'detections': [{**d, 'id': f'D{n}', 'outcome': outcome(d), 'response': response(d), 'active': d['end'] >= now - SECONDS} for n, d in enumerate(found, 1)],
                'unlisted': len(joined) - len(found),
                'conversations': analysis._conversations(recent, hostile, 40),
                'waiting': not any(judgeable(w) for w in current) and not self.done,
            }
            self._seen = self._version
            return {**self._cached, 'quiet': self.quiet()}

    def copy(self) -> PacketTable:
        with self._lock:
            return PacketTable.load(self.table.dump())


class Replay:
    """Plays a saved capture into a feed at a chosen speed."""

    def __init__(self, feed: Feed):
        self.feed, self._stop, self._thread = feed, threading.Event(), None
        self.state = {'running': False, 'progress': 0.0, 'speed': 1.0}

    def start(self, table: PacketTable, title: str, speed: float):
        self.stop()
        self.feed.reset(title)
        self._stop = stop = threading.Event()
        state = self.state = {'running': True, 'progress': 0.0, 'speed': speed}
        packets = sorted(table, key=lambda p: p.time)

        def run():
            first, span = packets[0].time, max(.001, packets[-1].time - packets[0].time)
            began, n = time.monotonic(), 0
            while n < len(packets) and not stop.is_set():
                reached = (time.monotonic() - began) * speed
                upto = n
                while upto < len(packets) and packets[upto].time - first <= reached and upto - n < 20_000:
                    upto += 1
                if upto > n:
                    self.feed.add(packets[n:upto])
                    n = upto
                state['progress'] = min(1.0, reached / span)
                stop.wait(.1)
            state.update(running=False, progress=1.0 if n == len(packets) else state['progress'])
        self._thread = threading.Thread(target=run, daemon=True, name='replay')
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3)
        self.state['running'] = False
