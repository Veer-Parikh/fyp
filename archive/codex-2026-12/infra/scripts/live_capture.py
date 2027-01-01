"""Send bounded metadata from an explicitly selected local interface to IDS XAI."""

import argparse
import getpass
import ipaddress
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

FIELDS = (
    'frame.len', 'ip.src', 'ip.dst', 'ipv6.src', 'ipv6.dst',
    'tcp.srcport', 'tcp.dstport', 'udp.srcport', 'udp.dstport',
    'tcp.flags.reset', 'tcp.analysis.retransmission', 'dns.flags.response',
    'dns.flags.rcode', 'icmp.type', 'icmpv6.type',
)
KEY = re.compile(r'[A-Za-z0-9_-]{43}\Z')


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def collector_url(base):
    url = urlsplit(base)
    if (url.scheme not in ('http', 'https') or url.hostname not in ('127.0.0.1', 'localhost', '::1')
            or url.username or url.password or url.query or url.fragment or url.path not in ('', '/')):
        raise ValueError('Select a local IDS XAI origin such as http://127.0.0.1:3000.')
    port = url.port or (443 if url.scheme == 'https' else 80)
    return base.rstrip('/') + '/api/workspace/live/ingest', port


def tool_path(name):
    if path := shutil.which(name):
        return path
    installed = Path(os.environ.get('ProgramFiles', 'C:/Program Files')) / 'Wireshark' / f'{name}.exe'
    if installed.is_file():
        return str(installed)
    raise ValueError(f'{name} was not found. Install Wireshark with its local capture driver, or use --demo.')


def parse_row(line):
    values = line.rstrip('\r\n').split('\t')
    if len(values) != len(FIELDS):
        return None
    length, v4src, v4dst, v6src, v6dst, tcp_src, tcp_dst, udp_src, udp_dst, reset, retransmit, reply, rcode, icmp, icmpv6 = values
    source, destination = (v4src, v4dst) if v4src and v4dst else (v6src, v6dst)
    try:
        packet = {'source': str(ipaddress.ip_address(source)), 'destination': str(ipaddress.ip_address(destination)),
                  'length': int(length)}
        if not 0 <= packet['length'] <= 262144:
            return None
        if reply or rcode:
            protocol = 'DNS'
        elif tcp_src:
            protocol = 'TCP'
        elif udp_src:
            protocol = 'UDP'
        elif icmp or icmpv6:
            protocol = 'ICMPv6' if icmpv6 else 'ICMP'
        else:
            protocol = 'Other IP'
        packet['protocol'] = protocol
        for name, value in (('source_port', tcp_src or udp_src), ('destination_port', tcp_dst or udp_dst)):
            if value:
                packet[name] = int(value)
                if not 0 <= packet[name] <= 65535:
                    return None
        if protocol == 'TCP':
            packet['reset'] = reset in ('1', 'True', 'true')
            packet['retransmit'] = bool(retransmit)
        if protocol == 'DNS' and reply in ('1', 'True', 'true') and rcode:
            packet['dns_code'] = int(rcode)
        return packet
    except ValueError:
        return None


def capture_commands(dumpcap, tshark, interface, duration, port):
    address_filter = f'not (tcp port {port} and (host 127.0.0.1 or host ::1))'
    capture = [dumpcap, '-p', '-i', interface, '-s', '256',
               '-f', f'(ip or ip6) and {address_filter}', '-a', f'duration:{duration}', '-w', '-']
    decoder = [tshark, '-n', '-l', '-r', '-', '-T', 'fields', '-E', 'occurrence=f']
    for field in FIELDS:
        decoder.extend(('-e', field))
    return capture, decoder


def send(opener, url, key, mode, packets, dropped=0, finished=False):
    body = json.dumps({'mode': mode, 'packets': packets, 'dropped': dropped, 'finished': finished}).encode()
    request = Request(url, data=body, headers={'Content-Type': 'application/json', 'X-Capture-Key': key}, method='POST')
    with opener.open(request, timeout=3):
        pass


def demo_packets(tick):
    packets = []
    for number in range(8 + ((tick * 7 + tick // 3) % 18)):
        slot = (number + tick) % 9
        packet = {'source': '192.0.2.' + str(10 + (number % 5)), 'destination': '198.51.100.14',
                  'length': 64 + (number * 41 + tick * 13) % 930,
                  'protocol': 'TCP', 'source_port': 53000 + number, 'destination_port': 443}
        if slot == 0:
            packet.update(protocol='DNS', source='198.51.100.53', source_port=53,
                          destination='192.0.2.12', destination_port=55000, dns_code=3 if tick % 5 == 0 else 0)
        elif slot == 2:
            packet.update(protocol='UDP', destination_port=123)
        elif slot == 4 and tick % 3 == 0:
            packet['retransmit'] = True
        elif slot == 5 and tick % 11 == 0:
            packet['reset'] = True
        packets.append(packet)
    return packets


@contextmanager
def running(command, **options):
    with subprocess.Popen(command, **options) as process:
        try:
            yield process
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def live_batches(capture, decoder):
    pending = queue.Queue(maxsize=768)
    lost = 0
    guard = threading.Lock()
    ended = threading.Event()

    with running(capture, stdout=subprocess.PIPE) as wire, running(
        decoder, stdin=wire.stdout, stdout=subprocess.PIPE, text=True, encoding='utf-8', errors='replace'
    ) as decoded:
        wire.stdout.close()
        def read():
            nonlocal lost
            try:
                for line in decoded.stdout:
                    if packet := parse_row(line):
                        try:
                            pending.put_nowait(packet)
                        except queue.Full:
                            with guard:
                                lost += 1
            finally:
                ended.set()

        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        try:
            while not ended.is_set() or not pending.empty():
                batch = []
                for _ in range(128):
                    try:
                        batch.append(pending.get_nowait())
                    except queue.Empty:
                        break
                with guard:
                    dropped, lost = lost, 0
                yield batch, min(dropped, 1000000)
                time.sleep(0.5)
            if decoded.wait(timeout=3) != 0 or wire.wait(timeout=3) != 0:
                raise ValueError('The selected interface could not be captured or decoded.')
        finally:
            if ended.is_set():
                reader.join(timeout=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--interface', help='Capture on the chosen local adapter.')
    mode.add_argument('--list-interfaces', action='store_true')
    mode.add_argument('--demo', action='store_true', help='Send synthetic metadata without capturing traffic.')
    parser.add_argument('--seconds', default=120, type=int)
    parser.add_argument('--url', default='http://127.0.0.1:3000', help='Local IDS XAI origin.')
    options = parser.parse_args()
    if not 1 <= options.seconds <= 840:
        parser.error('Choose a duration from 1 to 840 seconds.')
    try:
        if options.list_interfaces:
            return subprocess.run([tool_path('dumpcap'), '-D'], check=False).returncode
        url, port = collector_url(options.url)
        commands = None if options.demo else capture_commands(
            tool_path('dumpcap'), tool_path('tshark'), options.interface, options.seconds, port
        )
        key = (getpass.getpass('Capture key from the dashboard: ') if sys.stdin.isatty()
               else sys.stdin.readline()).strip()
        if not KEY.fullmatch(key):
            raise ValueError('Copy the current capture key from the dashboard.')
        opener = build_opener(ProxyHandler({}), NoRedirect())
        source = 'demo' if options.demo else 'live'
        send(opener, url, key, source, [])
        try:
            if options.demo:
                for tick in range(options.seconds):
                    send(opener, url, key, source, demo_packets(tick))
                    time.sleep(1)
            else:
                batches = live_batches(*commands)
                try:
                    for packets, dropped in batches:
                        send(opener, url, key, source, packets, dropped)
                finally:
                    batches.close()
        finally:
            try:
                send(opener, url, key, source, [], finished=True)
            except (HTTPError, URLError, TimeoutError):
                pass
        return 0
    except KeyboardInterrupt:
        return 0
    except HTTPError as exc:
        print(f'Collector stopped. The workspace rejected a request (HTTP {exc.code}).', file=sys.stderr)
    except (OSError, ValueError) as exc:
        print(f'Collector stopped. {exc}', file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(main())
