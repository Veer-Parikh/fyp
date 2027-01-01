"""Decide whether a target may be scanned. Every scanner goes through here."""

import os
import re
import socket
import struct
from dataclasses import dataclass
from ipaddress import ip_address, ip_network
from pathlib import Path
from urllib.parse import urlsplit

DECOY = '10.77.0.10'    # the practice target, the only part of Parallax that may be scanned
ROUTES = Path('/proc/net/route')
HOSTNAME = re.compile(r'(?=.{1,253}\Z)[A-Za-z0-9_]([A-Za-z0-9_-]{0,61}[A-Za-z0-9_])?(\.[A-Za-z0-9_]([A-Za-z0-9_-]{0,61}[A-Za-z0-9_])?)*\.?\Z')


class ScopeError(ValueError):
    """The target is not allowed. The message is written for the person who typed it."""


@dataclass(frozen=True)
class Target:
    host: str
    address: str
    scheme: str | None = None
    port: int | None = None


def own_networks() -> list:
    """The Docker networks Parallax itself runs on, read from the container's routes. Empty outside the Compose stack."""
    if not os.getenv('LAB_RUNNER_URL'):
        return []
    found = []
    for line in ROUTES.read_text().splitlines()[1:]:
        _, network, gateway, *rest = line.split()
        mask = rest[4]
        if int(gateway, 16) == 0 and int(mask, 16):
            found.append(ip_network(tuple(socket.inet_ntoa(struct.pack('<L', int(x, 16))) for x in (network, mask))))
    return found


def public_allowed() -> bool:
    return os.getenv('PARALLAX_ALLOW_PUBLIC_TARGETS') == '1'


def resolve(text: str) -> Target:
    text = text.strip()
    if re.fullmatch(r'[\d.]+(/\d+|-[\d.]+|\.\*)|[0-9a-fA-F:]+/\d+', text):
        raise ScopeError('Check one system at a time. Enter a single address, not a range.')
    try:
        parts = urlsplit(text if '://' in text else f'//{text}')
        host, port = parts.hostname or '', parts.port
    except ValueError:
        raise ScopeError('That address is not valid. Use a name like server.local or an address like 192.168.1.10.') from None
    if parts.scheme not in ('', 'http', 'https'):
        raise ScopeError('Only http and https addresses can be checked.')
    try:
        address = ip_address(host)
    except ValueError:
        if not HOSTNAME.match(host):
            raise ScopeError('That address is not valid. Use a name like server.local or an address like 192.168.1.10.') from None
        try:
            found = {ip_address(row[4][0].split('%')[0]) for row in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)}
        except OSError:
            raise ScopeError(f'{host} could not be found. Check the name, or use its IP address.') from None
        # Every address must pass, so a name cannot hide a forbidden one behind an allowed one.
        for candidate in found:
            check(candidate)
        address = min(found, key=lambda a: (a.version, int(a)))
    check(address)
    return Target(host, str(address), parts.scheme or None, port)


def check(address):
    address = getattr(address, 'ipv4_mapped', None) or address
    if address.is_loopback or address.is_unspecified:
        raise ScopeError('That address points at Parallax itself. To check this computer, use host.docker.internal.')
    if str(address) != DECOY and any(address in network for network in own_networks()):
        raise ScopeError('That address is part of Parallax itself. To check this computer, use host.docker.internal.')
    if address.is_link_local or address.is_multicast or address.is_reserved:
        raise ScopeError('That address is reserved and cannot be checked.')
    if not address.is_private and not public_allowed():
        raise ScopeError('That is a public internet address. Parallax only checks private networks unless the operator turns on public targets.')
