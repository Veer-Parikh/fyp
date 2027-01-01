import http.server
import json
import threading
import time

import pytest

from parallax import knowledge
from parallax.exposure import imports, ports, scope, web


@pytest.mark.parametrize('text', ['--script=x', '-oN/tmp/x', '8.8.8.8', 'http://1.1.1.1', '127.0.0.1', 'localhost', '0.0.0.0', '169.254.169.254', '::1', '::ffff:127.0.0.1', '224.0.0.1', 'ftp://10.0.0.1',
                                  'a b', '10.0.0.0/24', '10.0.0.1-50', '10.0.0.*', 'fd00::/64', '10.0.0.1;id', '$(id)', '', 'http://10.0.0.1:99999', '[fe80::1]', '2001:4860:4860::8888'])
def test_refused_targets(text):
    with pytest.raises(scope.ScopeError):
        scope.resolve(text)


def test_allowed_targets(monkeypatch):
    assert scope.resolve('192.168.1.10').address == '192.168.1.10'
    t = scope.resolve('http://10.1.2.3:8080/login')
    assert (t.address, t.port, t.scheme) == ('10.1.2.3', 8080, 'http')
    monkeypatch.setenv('PARALLAX_ALLOW_PUBLIC_TARGETS', '1')
    assert scope.resolve('8.8.8.8').address == '8.8.8.8'
    with pytest.raises(scope.ScopeError):
        scope.resolve('169.254.169.254')


def test_name_with_one_forbidden_address_is_refused(monkeypatch):
    rows = [(2, 1, 6, '', (a, 0)) for a in ('10.0.0.5', '127.0.0.1')]
    monkeypatch.setattr(scope.socket, 'getaddrinfo', lambda *a, **k: rows)
    with pytest.raises(scope.ScopeError):
        scope.resolve('tricky.local')


def test_scanner_gets_only_the_checked_address(monkeypatch):
    seen = {}

    class Done:
        returncode, stdout = 0, b'<nmaprun></nmaprun>'
    monkeypatch.setattr(ports.subprocess, 'run', lambda command, **k: seen.update(command=command) or Done)
    ports.scan(scope.Target('server.local', '10.0.0.5'), 'quick')
    assert seen['command'][-1] == '10.0.0.5' and 'server.local' not in seen['command']


NMAP = b'''<?xml version="1.0"?><!DOCTYPE nmaprun><nmaprun><host><address addr="10.0.0.7" addrtype="ipv4"/><ports>
<port protocol="tcp" portid="80"><state state="open"/><service name="http" product="Apache httpd" version="2.4.49"><cpe>cpe:/a:apache:http_server:2.4.49</cpe></service></port>
<port protocol="tcp" portid="81"><state state="closed"/></port></ports></host></nmaprun>'''


def test_import_nmap_zap_sarif():
    n = imports.read(NMAP)
    assert [s['port'] for s in n['services']] == [80] and 'CVE-2021-42013' in {w.get('cve') for w in n['weaknesses']}
    z = imports.read(json.dumps({'site': [{'@name': 'http://10.0.0.7:8080', '@port': '8080', 'alerts': [{'alert': 'Missing header', 'riskdesc': 'Medium (High)', 'desc': '<p>Text</p>'}]}]}).encode())
    assert z['weaknesses'][0]['severity'] == 'medium' and z['weaknesses'][0]['port'] == 8080 and z['weaknesses'][0]['detail'] == 'Text'
    s = imports.read(json.dumps({'runs': [{'results': [{'ruleId': 'sql', 'level': 'error', 'message': {'text': 'Bad query'}, 'locations': [{'physicalLocation': {'artifactLocation': {'uri': 'a.py'}, 'region': {'startLine': 3}}}]}]}]}).encode())
    assert s['weaknesses'][0]['evidence'] == 'Reported at a.py:3.'


@pytest.mark.parametrize('data', [b'', b'hello', b'<html></html>', b'{}', b'[1]', b'{"runs":"x"}', b'<!DOCTYPE a [<!ENTITY x SYSTEM "file:///etc/passwd">]><nmaprun>&x;</nmaprun>', b'{"site":[1,null]}'])
def test_bad_reports(data):
    try:
        assert imports.read(data)['weaknesses'] == []
    except ports.ScanError as error:
        assert 'root:' not in str(error)


def test_web_check_reads_headers_and_stays_on_site():
    class Site(http.server.BaseHTTPRequestHandler):
        seen = []

        def do_GET(self):
            self.seen.append((self.path, self.headers['Host']))
            body = b'<title>Shop</title><a href="/login">x</a><a href="http://elsewhere.test/">y</a><form><input type=password></form>'
            self.send_response(200)
            self.send_header('Content-Type', 'text/html')
            self.send_header('Set-Cookie', 'id=1')
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    found = web.check(scope.Target('shop.test', '127.0.0.1'), port, False)
    server.shutdown()
    assert [p['path'] for p in found['pages']] == ['/', '/login']
    assert {h for _, h in Site.seen} == {f'shop.test:{port}'}
    titles = {w['title'] for w in found['weaknesses']}
    assert {'No content security policy', 'Sign-in page without encryption', 'Cookie "id" is not fully protected'} <= titles


def test_long_text_is_never_cut_inside_a_word():
    from parallax.wording import shorten
    assert shorten(' Short. ', 50) == 'Short.'
    assert shorten('This first sentence is long enough to keep. The second one is not finis', 70) == 'This first sentence is long enough to keep.'
    assert shorten('No full stop appears anywhere in this text, so it ends at a word', 45) == 'No full stop appears anywhere in this text…'
    assert len(shorten('x' * 900, 600)) <= 600


def test_the_archive_has_no_half_sentences():
    found, _ = knowledge.match('cpe:/a:apache:http_server:2.4.49')
    assert found and all(v['summary'][-1] in '.!?…)' for v in found)


def serve(answer):
    """A website that writes raw bytes, so it can misbehave."""
    import socketserver

    class Raw(socketserver.StreamRequestHandler):
        def handle(self):
            while self.rfile.readline().strip():
                pass
            try:
                answer(self.wfile)
            except OSError:
                pass
    server = socketserver.ThreadingTCPServer(('127.0.0.1', 0), Raw)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


@pytest.mark.parametrize('start', [b'HTTP/1.1 200 OK\r\nX-Slow: ', b'HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n\r\n'])
def test_a_website_that_never_finishes_cannot_hold_the_check(monkeypatch, start):
    def drip(out):
        out.write(start)
        for _ in range(200):
            out.write(b'a')
            time.sleep(.1)
    monkeypatch.setattr(web, 'BUDGET', 1)
    server, began = serve(drip), time.monotonic()
    found = web.check(scope.Target('slow.test', '127.0.0.1'), server.server_address[1], False)
    server.shutdown()
    assert time.monotonic() - began < 4
    assert found.get('error', '').endswith('too slowly to check.') or found['finished'] is False


def test_compressed_answers_are_never_unpacked():
    import gzip
    server = serve(lambda out: out.write(b'HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Encoding: gzip\r\nConnection: close\r\n\r\n' + gzip.compress(b'<title>Hidden</title>' + b' ' * 5_000_000)))
    found = web.check(scope.Target('zip.test', '127.0.0.1'), server.server_address[1], False)
    server.shutdown()
    assert [p['title'] for p in found['pages']] == ['']


def test_hostile_reports_are_read_quickly():
    began = time.monotonic()
    alerts = [{'alert': f'a{n}', 'riskdesc': 'High' if n == 4999 else 'Low'} for n in range(5000)]
    found = imports.read(json.dumps({'site': [{'@name': 'http://10.0.0.7', '@port': '80', 'alerts': [{**a, 'alert': f'{s}{a["alert"]}'} for a in alerts]} for s in range(10)]}).encode())
    kept, shortened = ports.bounded(found['weaknesses'])
    assert len(found['weaknesses']) == 50_000 and len(kept) == 1000 and shortened and kept[0]['severity'] == 'high'
    assert imports.read(b'<nmaprun>' + b'<host>' * 20_000 + b'</host>' * 20_000 + b'</nmaprun>')['services'] == []
    assert time.monotonic() - began < 5


def test_parallax_does_not_scan_itself(monkeypatch, tmp_path):
    routes = tmp_path / 'route'
    routes.write_text('Iface Destination Gateway Flags RefCnt Use Metric Mask MTU Window IRTT\n'
                      'eth0 00000000 010012AC 0003 0 0 0 00000000 0 0 0\neth0 000012AC 00000000 0001 0 0 0 0000FFFF 0 0 0\neth1 00004D0A 00000000 0001 0 0 0 00FFFFFF 0 0 0\n')
    monkeypatch.setattr(scope, 'ROUTES', routes)
    assert scope.resolve('172.18.0.3').address == '172.18.0.3'
    monkeypatch.setenv('LAB_RUNNER_URL', 'http://10.77.0.66:7000')
    for own in ('172.18.0.3', '10.77.0.5', '10.77.0.30'):
        with pytest.raises(scope.ScopeError):
            scope.resolve(own)
    assert scope.resolve('10.77.0.10').address and scope.resolve('192.168.1.10').address
