#!/usr/bin/env python3
"""Render the DNS view served exclusively on the dev VPN address."""
import argparse
import ipaddress
import re


def render(domain='dev.siliciumlabs.org', address='10.77.0.1', listen=None, port=53, upstream=None, private_only=False):
    domain = domain.rstrip('.').lower()
    if len(domain) > 253 or not all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', p) for p in domain.split('.')):
        raise ValueError('invalid DNS domain')
    address = str(ipaddress.IPv4Address(address))
    listen = str(ipaddress.IPv4Address(listen or address))
    if not 1 <= port <= 65535:
        raise ValueError('invalid DNS port')
    lines = ['# Managed Silicium dev VPN DNS', f'listen-address={listen}', f'port={port}',
             'bind-interfaces', 'no-hosts', 'domain-needed', 'bogus-priv', 'cache-size=256',
             f'host-record={domain},{address},60', f'local=/{domain}/']
    if private_only:
        if upstream:
            raise ValueError('private-only DNS cannot have an upstream')
        lines += ['no-resolv', 'no-poll']
    elif upstream:
        parts = upstream.split('#')
        ipaddress.IPv4Address(parts[0])
        if len(parts) > 2 or (len(parts) == 2 and not 1 <= int(parts[1]) <= 65535):
            raise ValueError('invalid upstream')
        lines += ['no-resolv', f'server={upstream}']
    else:
        lines += ['resolv-file=/etc/resolv.conf']
    return '\n'.join(lines) + '\n'


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--domain', default='dev.siliciumlabs.org')
    p.add_argument('--address', default='10.77.0.1')
    p.add_argument('--listen')
    p.add_argument('--port', type=int, default=53)
    p.add_argument('--upstream')
    p.add_argument('--private-only', action='store_true')
    print(render(**vars(p.parse_args())), end='')
