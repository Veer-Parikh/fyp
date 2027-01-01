"""Runs bounded drills against the decoy, and nothing else.

The target is fixed here. Requests choose a drill by name and cannot supply an address,
a port or a rate. The lab network has no route out.
"""

import asyncio
import json
import random
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TARGET = '10.77.0.10'
state = {'running': None, 'started': 0.0, 'last': None}
lock = threading.Lock()


def port_scan():
    subprocess.run(['nmap', '-sT', '-Pn', '-n', '-T4', '--max-rate', '400', '-p', '1-2500', TARGET], capture_output=True, timeout=60)


async def _ftp_guess(word):
    reader, writer = await asyncio.wait_for(asyncio.open_connection(TARGET, 21), 3)
    await reader.readline()
    for line in (b'USER admin\r\n', f'PASS {word}\r\n'.encode()):
        writer.write(line)
        await asyncio.wait_for(reader.readline(), 3)
    writer.close()


def password_guessing():
    async def run():
        for n in range(90):
            await asyncio.gather(_ftp_guess(f'practice-{n}'), return_exceptions=True)
            await asyncio.sleep(.16)
    asyncio.run(run())


async def _get(path):
    reader, writer = await asyncio.wait_for(asyncio.open_connection(TARGET, 80), 3)
    writer.write(f'GET {path} HTTP/1.1\r\nHost: {TARGET}\r\nConnection: close\r\n\r\n'.encode())
    await asyncio.wait_for(reader.read(), 5)
    writer.close()


def web_flood():
    async def run():
        for _ in range(120):  # about 1,200 small requests over 12 seconds
            await asyncio.gather(*(_get('/catalogue') for _ in range(10)), return_exceptions=True)
            await asyncio.sleep(.08)
    asyncio.run(run())


DRILLS = {'port-scan': port_scan, 'password-guessing': password_guessing, 'web-flood': web_flood}


def full_story():
    port_scan()
    time.sleep(4)
    password_guessing()
    time.sleep(3)
    web_flood()


DRILLS['full-attack'] = full_story


def launch(name):
    with lock:
        if state['running']:
            return False
        state.update(running=name, started=time.time())

    def work():
        try:
            DRILLS[name]()
        finally:
            state.update(running=None, last=name)
    threading.Thread(target=work, daemon=True).start()
    return True


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.reply(200, {**state, 'drills': list(DRILLS)})

    def do_POST(self):
        name = self.path.removeprefix('/drills/')
        if name not in DRILLS:
            return self.reply(404, {'detail': 'Unknown drill.'})
        self.reply(202 if launch(name) else 409, {**state})

    def log_message(self, *_):
        pass


def visitor():
    """Ordinary browsing, so the live view has something normal to compare against."""
    async def run():
        while True:
            for path in random.sample(['/', '/catalogue', '/about', '/login', '/static/site.js'], random.randint(1, 4)):
                await asyncio.gather(_get(path), return_exceptions=True)
                await asyncio.sleep(random.uniform(.1, 1.2))
            await asyncio.sleep(random.uniform(1, 5))
    asyncio.run(run())


if __name__ == '__main__':
    visitor() if sys.argv[1:] == ['visitor'] else ThreadingHTTPServer(('0.0.0.0', 7000), Handler).serve_forever()
