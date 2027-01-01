"""A decoy. It answers like old software so a scanner has something to find, but nothing here can be broken into."""

import asyncio
import contextlib

PAGES = {
    '/': '<h1>Northwind Parts</h1><p>Catalogue and order tracking.</p><a href="/catalogue">Catalogue</a> <a href="/login">Staff sign in</a> <a href="/about">About</a>',
    '/catalogue': '<h1>Catalogue</h1>' + ''.join(f'<p>Part {n}: in stock</p>' for n in range(1, 60)) + '<a href="/">Home</a>',
    '/login': '<h1>Staff sign in</h1><form method="post" action="/login"><input name="user"><input name="password" type="password"><button>Sign in</button></form>',
    '/about': '<h1>About</h1><p>A made-up company used for practice.</p><script src="/static/site.js"></script>',
    '/static/site.js': 'console.log("decoy")',
}
REDIS = '# Server\r\nredis_version:7.0.10\r\nredis_mode:standalone\r\nos:Linux 5.10 x86_64\r\ntcp_port:6379\r\n'


async def ftp(reader, writer):
    writer.write(b'220 (vsFTPd 3.0.3)\r\n')
    while line := await asyncio.wait_for(reader.readline(), 20):
        command = line.strip().split(b' ')[0].upper()
        writer.write({b'USER': b'331 Please specify the password.\r\n', b'PASS': b'530 Login incorrect.\r\n',
                      b'QUIT': b'221 Goodbye.\r\n'}.get(command, b'530 Please login with USER and PASS.\r\n'))
        await writer.drain()
        if command == b'QUIT':
            return


async def ssh(reader, writer):
    writer.write(b'SSH-2.0-OpenSSH_8.5p1\r\n')
    await writer.drain()
    await asyncio.wait_for(reader.read(256), 10)


async def redis(reader, writer):
    while data := await asyncio.wait_for(reader.read(512), 20):
        writer.write(f'${len(REDIS)}\r\n{REDIS}\r\n'.encode() if b'INFO' in data.upper() else b'-NOAUTH Authentication required.\r\n')
        await writer.drain()


async def web(reader, writer):
    while True:
        request = await asyncio.wait_for(reader.readuntil(b'\r\n\r\n'), 20)
        first, *lines = request.decode('latin1').split('\r\n')
        method, path, *_ = (first.split(' ') + ['/', ''])[:3]
        length = next((int(x.split(':')[1]) for x in lines if x.lower().startswith('content-length:') and x.split(':')[1].strip().isdigit()), 0)
        if 0 < length <= 4096:
            await asyncio.wait_for(reader.readexactly(length), 5)
        body = PAGES.get(path.split('?')[0])
        status = '401 Unauthorized' if method == 'POST' else '200 OK' if body else '404 Not Found'
        page = f'<!doctype html><title>Northwind Parts</title>{body or "<h1>Not found</h1>"}'.encode()
        kind = 'text/javascript' if path.endswith('.js') else 'text/html; charset=utf-8'
        close = 'connection: close' in request.decode('latin1').lower() or 'HTTP/1.0' in first
        head = (f'HTTP/1.1 {status}\r\nDate: Fri, 01 Jan 2027 00:00:00 GMT\r\nServer: Apache/2.4.49 (Unix)\r\nX-Powered-By: PHP/7.4.3\r\n'
                f'Set-Cookie: session=decoy; Path=/\r\nContent-Type: {kind}\r\nContent-Length: {len(page)}\r\nConnection: {"close" if close else "keep-alive"}\r\n\r\n')
        writer.write(head.encode() + (b'' if method == 'HEAD' else page))
        await writer.drain()
        if close:
            return


def guarded(handler):
    async def run(reader, writer):
        with contextlib.suppress(Exception):
            await handler(reader, writer)
        with contextlib.suppress(Exception):
            writer.close()
            await writer.wait_closed()
    return run


async def main():
    servers = [await asyncio.start_server(guarded(handler), '0.0.0.0', port) for handler, port in ((ftp, 21), (ssh, 22), (web, 80), (redis, 6379))]
    print('decoy ready on 21, 22, 80, 6379', flush=True)
    await asyncio.gather(*(s.serve_forever() for s in servers))


asyncio.run(main())
