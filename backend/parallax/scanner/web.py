"""A light, read-only check of a website: visit pages on one site and read what the server reveals."""

import re
import ssl
import threading
import time
from contextlib import contextmanager
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

import httpx

from .ports import known_flaws
from .scope import Target

PAGES, BODY = 25, 1_000_000
BUDGET = 60    # seconds for the whole check
CPES = {'php': 'cpe:/a:php:php:', 'apache': 'cpe:/a:apache:http_server:', 'nginx': 'cpe:/a:f5:nginx:', 'openssl': 'cpe:/a:openssl:openssl:'}
REVEALED = re.compile(r'(PHP|Apache|nginx|OpenSSL)/(\d+(?:\.\d+)+[a-z]?)', re.I)


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.scripts, self.forms, self.passwords, self.title, self._in_title = [], [], 0, False, '', False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'a' and a.get('href'):
            self.links.append(a['href'])
        elif tag == 'script' and a.get('src'):
            self.scripts.append(a['src'])
        elif tag == 'form':
            self.forms += 1
        elif tag == 'input' and (a.get('type') or '').lower() == 'password':
            self.passwords = True
        self._in_title = tag == 'title'

    def handle_data(self, data):
        if self._in_title:
            self.title += data.strip()[:120]


@contextmanager
def _stop_after(seconds: float, client: httpx.Client):
    """A website can answer one byte at a time for ever. Closing the connection ends whatever is waiting."""
    timer = threading.Timer(seconds, client.close)
    timer.daemon = True
    timer.start()
    try:
        yield
    finally:
        timer.cancel()


def check(target: Target, port: int, secure: bool) -> dict:
    scheme = 'https' if secure else 'http'
    default = port == (443 if secure else 80)
    site = f'{scheme}://{target.host}' + ('' if default else f':{port}')
    literal = f'[{target.address}]' if ':' in target.address else target.address
    pages, weak, queue, seen, first = [], [], ['/'], {'/'}, None
    # Connect to the address that was checked, not to whatever the name resolves to later.
    context = ssl.create_default_context()
    context.check_hostname, context.verify_mode = False, ssl.CERT_NONE
    end = time.monotonic() + BUDGET
    # Compressed answers are not asked for and not unpacked: a small one can hide gigabytes.
    headers = {'Host': urlsplit(site).netloc, 'User-Agent': 'Parallax web check', 'Accept-Encoding': 'identity'}
    with httpx.Client(verify=context, timeout=8, follow_redirects=False, trust_env=False, headers=headers) as client, _stop_after(BUDGET, client):
        while queue and len(pages) < PAGES and time.monotonic() < end:
            path = queue.pop(0)
            try:
                with client.stream('GET', f'{scheme}://{literal}:{port}{path}', extensions={'sni_hostname': target.host}) as r:
                    body = b''
                    for chunk in r.iter_raw():
                        body += chunk
                        if len(body) > BODY or time.monotonic() > end:
                            break
            except (httpx.HTTPError, RuntimeError):  # RuntimeError: the time ran out between two pages
                if first is None:
                    slow = time.monotonic() > end
                    return {'site': site, 'port': port, 'pages': [], 'weaknesses': [], 'error': f'The website on port {port} answered too slowly to check.' if slow else f'Nothing on port {port} answered as a website.'}
                continue
            page = Page()
            if 'html' in r.headers.get('content-type', '') and r.headers.get('content-encoding', 'identity') == 'identity':
                page.feed(body.decode(r.encoding or 'utf-8', 'replace'))
            first = first or r
            pages.append({'path': path, 'status': r.status_code, 'title': page.title, 'forms': page.forms, 'sign_in': page.passwords})
            follow = [r.headers['location']] if r.is_redirect and 'location' in r.headers else page.links
            for link in follow:
                full = urlsplit(urljoin(site + path, link))
                if f'{full.scheme}://{full.netloc}' == site and (full.path or '/') not in seen and len(seen) < 200:
                    seen.add(full.path or '/')
                    queue.append(full.path or '/')
            _cookies(r, secure, path, weak)
    weak += _headers(first, secure)
    if not secure and any(p['sign_in'] for p in pages):
        where = next(p['path'] for p in pages if p['sign_in'])
        weak.append(_weak('tls', 'high', 'Sign-in page without encryption', 'Passwords typed here can be read by anyone who can see the traffic.', f'{where} has a password field and is served over http.'))
    for w in weak:
        w.update(port=port, url=site)
    revealed = {}
    for name, version in REVEALED.findall(' '.join(first.headers.get(h, '') for h in ('server', 'x-powered-by'))):
        revealed[name] = version
        weak += [{**f, 'url': site} for f in known_flaws(CPES[name.lower()] + version, port, name, 'Web check')]
    return {'site': site, 'port': port, 'pages': pages, 'weaknesses': _unique(weak), 'revealed': revealed, 'finished': time.monotonic() < end}


def _weak(fix, severity, title, detail, evidence):
    return {'kind': 'web', 'fix': fix, 'severity': severity, 'title': title, 'detail': detail, 'evidence': evidence, 'source': 'Web check'}


def _headers(r, secure):
    h, out = r.headers, []
    policy = h.get('content-security-policy', '')
    if not policy:
        out.append(_weak('headers', 'medium', 'No content security policy', 'If an attacker slips a script into a page, the browser has no rule telling it not to run.', 'The Content-Security-Policy header is missing.'))
    if 'x-frame-options' not in h and 'frame-ancestors' not in policy:
        out.append(_weak('headers', 'low', 'Pages can be embedded in other sites', 'Another site could show this one invisibly and trick people into clicking.', 'Neither X-Frame-Options nor frame-ancestors is set.'))
    if h.get('x-content-type-options', '').lower() != 'nosniff':
        out.append(_weak('headers', 'low', 'Browsers may guess file types', 'An uploaded file could be treated as a script.', 'X-Content-Type-Options is not set to nosniff.'))
    if secure and 'strict-transport-security' not in h:
        out.append(_weak('headers', 'low', 'Browsers are not told to stay on https', 'A first visit could be redirected to an unprotected copy.', 'The Strict-Transport-Security header is missing.'))
    shown = ', '.join(h[k] for k in ('server', 'x-powered-by') if re.search(r'\d', h.get(k, '')))
    if shown:
        out.append(_weak('headers', 'low', 'The server announces its software versions', 'This tells an attacker exactly which known flaws to try.', f'Responses include "{shown[:120]}".'))
    return out


def _cookies(r, secure, path, out):
    for cookie in r.headers.get_list('set-cookie'):
        name, flags = cookie.split('=')[0].strip()[:60], cookie.lower()
        missing = [label for flag, label in (('httponly', 'HttpOnly'), ('samesite', 'SameSite')) if flag not in flags] + (['Secure'] if secure and 'secure' not in flags else [])
        if missing:
            out.append(_weak('headers', 'low', f'Cookie "{name}" is not fully protected', 'A script or another site could misuse the visitor\'s session.', f'{" and ".join(missing)} missing, first seen on {path}.'))


def _unique(rows):
    return list({(w['title'], w['port']): w for w in rows}.values())
