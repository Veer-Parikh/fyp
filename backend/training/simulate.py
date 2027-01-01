"""Simulated traffic for training. Nothing here touches a network: it only builds packet records."""

import math
from random import Random

from parallax.ids.behaviour import COMMAND_PORTS, LOGIN_PORTS
from parallax.ids.packets import ACK, FIN, PSH, RST, SYN, Packet

LABELS = ('normal', 'port_scan', 'password_guessing', 'syn_flood', 'udp_flood', 'web_flood')
CAP = 9000


def log_uniform(r: Random, low, high):
    return math.exp(r.uniform(math.log(low), math.log(high)))


def arrivals(r, count, span):
    """Send times across a span: even, jittered or in bursts."""
    style = r.randrange(3)
    if style == 0:
        return [n / count * span for n in range(count)]
    if style == 1:
        return sorted(r.random() * span for _ in range(count))
    bursts = [r.random() * span for _ in range(r.randint(3, 40))]
    return sorted(min(span, max(0.0, r.choice(bursts) + r.expovariate(20 / span))) for _ in range(count))


def host(r, prefix='10.0'):
    return f'{prefix}.{r.randrange(256)}.{r.randrange(1, 255)}'


def ephemeral(r):
    return r.randrange(32768, 61000)


def conversation(r, t, client, server, port, up, down, spread, up_size=(60, 500), down_size=(200, 1460), close=True, sport=None):
    """A completed TCP connection."""
    sport, rtt = sport or ephemeral(r), log_uniform(r, .0003, .15)
    yield Packet(t, client, server, 'tcp', sport, port, SYN, 60, 0)
    yield Packet(t + rtt, server, client, 'tcp', port, sport, SYN | ACK, 60, 0)
    yield Packet(t + rtt * 1.05, client, server, 'tcp', sport, port, ACK, 52, 0)
    t += rtt * 1.1
    for count, a, b, pa, pb, size in ((up, client, server, sport, port, up_size), (down, server, client, port, sport, down_size)):
        for _ in range(count):
            load = r.randint(*size)
            yield Packet(t + r.random() ** 1.5 * spread, a, b, 'tcp', pa, pb, PSH | ACK, 52 + load, load)
    for _ in range(down // 2):
        yield Packet(t + r.random() * spread, client, server, 'tcp', sport, port, ACK, 52, 0)
    if close:
        yield Packet(t + spread, client, server, 'tcp', sport, port, FIN | ACK, 52, 0)
        yield Packet(t + spread + rtt, server, client, 'tcp', port, sport, FIN | ACK, 52, 0)


def datagrams(r, t, a, b, sport, port, up, down, spread, up_size, down_size):
    for count, s, d, sp, dp, size in ((up, a, b, sport, port, up_size), (down, b, a, port, sport, down_size)):
        for _ in range(count):
            load = r.randint(*size)
            yield Packet(t + r.random() * spread, s, d, 'udp', sp, dp, 0, 28 + load, load)


# ---- ordinary behaviour, including the kinds that are easy to mistake for an attack ----

def browsing(r, a, b):
    port = r.choice((443, 443, 443, 80, 8080))
    for _ in range(r.randint(1, 40)):
        yield from conversation(r, r.random() * 8, a, b, port, r.randint(1, 12), r.randint(1, 40), r.uniform(.05, 4))


def keep_alive(r, a, b):
    sport, port = ephemeral(r), r.choice((443, 80, 5228))
    for n in range(r.randint(1, 12)):
        t = n * r.uniform(.5, 3)
        yield Packet(t, a, b, 'tcp', sport, port, ACK, 52 + n % 2, n % 2)
        yield Packet(t + .05, b, a, 'tcp', port, sport, ACK, 52, 0)


def download(r, a, b):
    yield from conversation(r, r.random(), a, b, r.choice((443, 80, 22)), r.randint(2, 20), int(log_uniform(r, 200, 5000)), r.uniform(1, 9), down_size=(1200, 1460))


def upload(r, a, b):
    yield from conversation(r, r.random(), a, b, r.choice((443, 22, 445, 80)), int(log_uniform(r, 200, 5000)), r.randint(20, 400), r.uniform(1, 9), up_size=(900, 1460))


def quic(r, a, b):
    down = int(log_uniform(r, 20, 5000))
    yield from datagrams(r, r.random(), a, b, ephemeral(r), 443, max(4, int(down * r.uniform(.1, .9))), down, r.uniform(1, 9), (30, 1250), (600, 1330))


def call(r, a, b):
    rate = r.randint(20, 250)
    yield from datagrams(r, 0, a, b, ephemeral(r), r.choice((3478, 8801, 19302, ephemeral(r))), rate * 9, int(rate * 9 * r.uniform(.6, 1.2)), 9, (80, 1150), (80, 1150))


def lookups(r, a, b):
    for _ in range(r.randint(1, 60)):
        yield from datagrams(r, r.random() * 9, a, b, ephemeral(r), 53, 1, r.choice((1, 1, 1, 1, 0)), .05, (25, 60), (50, 400))


def one_way(r, a, b):
    port = r.choice((1900, 5353, 514, 137, 67, 123, 5355))
    yield from datagrams(r, 0, a, b, r.choice((port, ephemeral(r))), port, int(log_uniform(r, 1, 200)), 0, r.uniform(.1, 9), (40, 500), (0, 0))


def dead_host(r, a, b):
    """Retries to something that is switched off. All SYN and no answer, yet harmless."""
    for _ in range(r.randint(1, 12)):
        port, sport, t = r.choice((443, 80, 22, 445, 8080, 9100)), ephemeral(r), r.random() * 3
        for delay in (0, 1, 3, 7)[:r.randint(1, 4)]:
            yield Packet(t + delay, a, b, 'tcp', sport, port, SYN, 60, 0)


def refused(r, a, b):
    port = r.choice((8080, 5432, 3306, 9000))
    for n in range(r.randint(1, 15)):
        sport, t = ephemeral(r), n * r.uniform(.2, .7)
        yield Packet(t, a, b, 'tcp', sport, port, SYN, 60, 0)
        yield Packet(t + .002, b, a, 'tcp', port, sport, RST | ACK, 40, 0)


def shell(r, a, b):
    yield from conversation(r, r.random(), a, b, r.choice((22, 3389, 23)), r.randint(10, 400), r.randint(10, 600), 9, up_size=(36, 120), down_size=(36, 900), close=False)


def admin_logins(r, a, b):
    port = r.choice(sorted(LOGIN_PORTS))
    for _ in range(r.randint(1, 5)):
        yield from conversation(r, r.random() * 8, a, b, port, r.randint(4, 30), r.randint(4, 40), r.uniform(.5, 2))


def database_pool(r, a, b):
    port = r.choice((5432, 3306, 1433, 6379, 27017))
    for _ in range(r.randint(1, 8)):
        yield from conversation(r, r.random() * 2, a, b, port, r.randint(20, 250), r.randint(20, 300), 7, close=False)


def health_checks(r, a, b):
    ports = r.sample((80, 443, 22, 25, 5432, 8080, 9100, 9090, 6379, 3306), r.randint(2, 8))
    for port in ports:
        for n in range(r.randint(1, 3)):
            yield from conversation(r, n * 3 + r.random(), a, b, port, 1, 1, .01)


def busy_api(r, a, b):
    for _ in range(r.randint(20, 150)):
        yield from conversation(r, r.random() * 9, a, b, r.choice((443, 8080, 8000)), r.randint(1, 3), r.randint(1, 6), r.uniform(.01, .3))


def pooled_api(r, a, b):
    """One service calling another over connections it keeps open."""
    yield from repeated(r, a, b, r.choice((443, 80, 8080, 8000)), log_uniform(r, 1, 30), r.randint(1, 2), (80, 900), (100, 1460))


def peer_to_peer(r, a, b):
    for _ in range(r.randint(1, 8)):
        yield from datagrams(r, r.random() * 5, a, b, ephemeral(r), r.randrange(1024, 65535), r.randint(1, 80), r.randint(0, 80), 4, (20, 1400), (20, 1400))


def ping(r, a, b):
    for n in range(r.randint(1, 20)):
        yield Packet(n * .5, a, b, 'icmp', 0, 0, 0, 84, 0)
        if r.random() < .9:
            yield Packet(n * .5 + .02, b, a, 'icmp', 0, 0, 0, 84, 0)


def mail_check(r, a, b):
    """A person's mail or file client: a short run of commands, then quiet."""
    yield from conversation(r, r.random() * 5, a, b, r.choice(sorted(COMMAND_PORTS)), r.randint(3, 14), r.randint(4, 60), r.uniform(.5, 4), up_size=(5, 60))


NORMAL = (browsing, browsing, keep_alive, download, upload, quic, quic, call, lookups, one_way, dead_host, refused, shell,
          admin_logins, mail_check, database_pool, health_checks, busy_api, pooled_api, peer_to_peer, ping)


# ---- attacks ----

def port_scan(r, a, b):
    if r.random() < .3:
        yield from udp_scan(r, a, b)
        return
    rate, seconds = log_uniform(r, 2, 25000), r.uniform(1, 10)
    count = max(12, min(int(rate * seconds), int(log_uniform(r, 1000, 22000))))
    ports = r.sample(range(1, 65536 if r.random() < .6 else max(1100, count + 1)), count)
    filtered, open_share = r.choice((0, 0, r.random(), 1)), r.choice((0, .002, .01, .05))
    source, tries, size = ephemeral(r), 1 if r.random() < .6 else 2, r.choice((40, 44, 60))
    for t, port in zip(arrivals(r, count, count / rate), ports):
        sport = source if r.random() < .5 else ephemeral(r)
        silent = r.random() < filtered
        for k in range(tries if silent else 1):
            yield Packet(t + k, a, b, 'tcp', sport, port, SYN, size, 0)
        if silent:
            continue
        if r.random() < open_share:
            yield from conversation(r, t, a, b, port, r.randint(0, 4), r.randint(0, 4), .3, sport=sport)
        else:
            yield Packet(t + .001, b, a, 'tcp', port, sport, RST | ACK, 40, 0)


def udp_scan(r, a, b):
    """Most systems answer only about one closed UDP port a second, so a UDP scan looks mostly unanswered."""
    rate, tries, allowance = log_uniform(r, 1.5, 800), r.randint(1, 4), r.choice((1, 1, 10, 1000))
    count = max(12, min(int(rate * r.uniform(2, 10)), 3000))
    answered = -1.0
    for t, port in zip(arrivals(r, count, count / rate), r.sample(range(1, 65536 if r.random() < .5 else max(1100, count + 1)), count)):
        for k in range(r.randint(1, tries)):
            load = r.choice((0, 0, 12, 30, 48, r.randint(1, 200)))
            yield Packet(t + k * r.uniform(.3, 1), a, b, 'udp', ephemeral(r), port, 0, 28 + load, load)
        if t - answered > 1 / allowance:
            answered = t
            yield Packet(t + .002, b, a, 'icmp', 0, 0, 0, 56, 0)


def repeated(r, client, server, port, rate, messages, up_size, down_size, limit=2500):
    """The same exchange again and again. How fast it goes and how many connections it uses are independent:
    some tools open one connection for each attempt, others push everything down a few."""
    count = max(9, min(limit, int(rate * r.uniform(3, 10))))
    reuse, acks, rtt = r.random() < .5, r.choice((0, .5, 1)), log_uniform(r, .0001, .02)
    pool = [ephemeral(r) for _ in range(int(log_uniform(r, 1, 64)))]
    opened, whole = set(), r.random() < .6  # a window can begin after the connections were opened
    for n, t in enumerate(arrivals(r, count, count / rate)):
        sport = pool[n % len(pool)] if reuse else 32768 + n % 28000
        if sport not in opened:
            opened.add(sport)
            if whole or not reuse:
                yield Packet(t, client, server, 'tcp', sport, port, SYN, 60, 0)
                yield Packet(t + rtt, server, client, 'tcp', port, sport, SYN | ACK, 60, 0)
                yield Packet(t + rtt, client, server, 'tcp', sport, port, ACK, 52, 0)
        for _ in range(messages):
            up, down = r.randint(*up_size), r.randint(*down_size)
            yield Packet(t + rtt, client, server, 'tcp', sport, port, PSH | ACK, 52 + up, up)
            yield Packet(t + 2 * rtt, server, client, 'tcp', port, sport, PSH | ACK, 52 + down, down)
            if r.random() < acks:
                yield Packet(t + 2 * rtt, client, server, 'tcp', sport, port, ACK, 52, 0)
            t += 2 * rtt
        if not reuse and r.random() < .9:
            yield Packet(t + rtt, client, server, 'tcp', sport, port, FIN | ACK, 52, 0)
            yield Packet(t + 2 * rtt, server, client, 'tcp', port, sport, FIN | ACK, 52, 0)


def password_guessing(r, a, b):
    if r.random() < .35:
        port, rate, seconds = r.choice(sorted(LOGIN_PORTS)), log_uniform(r, 1.2, 60), r.uniform(4, 10)
        for _ in range(min(400, max(9, int(rate * seconds)))):
            yield from conversation(r, r.random() * seconds, a, b, port, r.randint(2, 14), r.randint(2, 16), r.uniform(.05, 2.5),
                                    up_size=(8, 160), down_size=(8, 300), close=r.random() < .9)
    else:  # plain-text services: two short messages for each password
        yield from repeated(r, a, b, r.choice(sorted(COMMAND_PORTS)), log_uniform(r, 1.2, 3000), 2, (8, 30), (15, 60))


def syn_flood(r, a, b):
    scattered = r.random() < .4  # some flood tools spray random ports, which resembles a very fast scan
    count, span = int(log_uniform(r, 7000 if scattered else 250, 20000 if scattered else CAP)), log_uniform(r, .05, 1) if r.random() < .6 or scattered else r.uniform(1, 9)
    pool = r.randrange(2000, 65535)
    ports = None if scattered else r.choice(([80], [443], [r.randrange(1, 65535)], [80, 443, 22]))
    answer = r.choice((0, 0, .1, .4, 1))
    spoofed = r.random() < .35
    size, repeats = r.choice((40, 40, 44, 52, 60)), r.choice((1, 1, 2, 3))  # several tools send each SYN more than once
    for t in arrivals(r, count // repeats, span):
        src, sport = (host(r, f'{r.randrange(11, 220)}.{r.randrange(256)}') if spoofed else a), r.randrange(1024, 65535)
        port = r.choice(ports) if ports else r.randrange(1, pool)
        for _ in range(repeats):
            yield Packet(t, src, b, 'tcp', sport, port, SYN, size, 0)
        if r.random() < answer:
            yield Packet(t + .001, b, src, 'tcp', port, sport, (SYN | ACK) if ports else (RST | ACK), 44, 0)


def udp_flood(r, a, b):
    count, span = int(log_uniform(r, 300, CAP)), log_uniform(r, .05, 1) if r.random() < .6 else r.uniform(1, 9)
    size = r.choice((1472, 1400, 512, 64, 18))
    port = r.choice((None, None, r.randrange(1, 65535), 53, 80))
    reflected = r.choice((None, None, 53, 123, 389, 1900, 11211))
    sources = [host(r, '198.51') for _ in range(r.choice((1, 1, 1, 30, 400)))]
    fixed = ephemeral(r)
    for t in arrivals(r, count, span):
        src = a if len(sources) == 1 else r.choice(sources)
        load = max(0, size + r.randint(-10, 10))
        yield Packet(t, src, b, 'udp', reflected or r.choice((fixed, r.randrange(500, 65535))), port or r.randrange(1, 65535), 0, 28 + load, load)
        if r.random() < .02:
            yield Packet(t, b, src, 'icmp', 0, 0, 0, 56, 0)


def web_flood(r, a, b):
    port = r.choice((80, 443, 8080))
    if r.random() < .5:
        yield from repeated(r, a, b, port, log_uniform(r, 50, 6000), 1, (60, 600), (100, 1460))
        return
    rate, seconds = log_uniform(r, 25, 6000), r.uniform(1, 10)
    sources = [a] if r.random() < .7 else [host(r, '203.0') for _ in range(r.randint(5, 60))]
    total = min(2500, max(60, int(rate * seconds)))
    slow = r.random() < .25
    for _ in range(total):
        yield from conversation(r, r.random() * total / rate, r.choice(sources), b, port, 1 if slow else r.randint(1, 4),
                                0 if slow else r.randint(0, 3), r.uniform(.5, 6) if slow else r.uniform(.005, .4),
                                up_size=(10, 40) if slow else (80, 600), close=not slow)


ATTACKS = {'port_scan': port_scan, 'password_guessing': password_guessing, 'syn_flood': syn_flood, 'udp_flood': udp_flood, 'web_flood': web_flood}


def scene(r: Random, label: str):
    """Ten seconds on a small network. Returns packets in order and the (target, label) under attack."""
    target = host(r, '192.168')
    packets = []
    for _ in range(r.randint(1, 5)):
        packets += r.choice(NORMAL)(r, host(r), r.choice((target, host(r, '172.16'))))
    attackers = None
    if label != 'normal':
        attack = list(ATTACKS[label](r, '45.9.148.7', target))
        attackers = {p.src for p in attack if p.dst == target}
        packets += attack
    if r.random() < .25:  # a capture or window that caught only part of it
        start = r.uniform(0, 4)
        packets = [p for p in packets if p.time >= start] or packets
    packets.sort(key=lambda p: p.time)
    return [p for p in packets if p.time < 10], target, attackers
