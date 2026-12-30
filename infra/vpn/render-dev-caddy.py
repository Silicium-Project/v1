#!/usr/bin/env python3
"""Render only the named dev host; preserve other sites and the legacy VPN endpoint."""
import argparse
import re
from pathlib import Path


def render(source: str, domain: str, tls: str = "tls internal", public_host: str = "vps-910c1dbc.vps.ovh.net") -> str:
    if not re.fullmatch(r"[a-z0-9]+(?:[.-][a-z0-9]+)+", domain):
        raise ValueError("invalid dev DNS name")
    header = re.compile(r"^\s*(?:https://)?(?:" + re.escape(domain) + "|" + re.escape(public_host) + r")(?::443)?\s*\{\s*(?:#.*)?$")
    lines = source.splitlines(keepends=True)
    kept = []
    depth = 0
    skipping = False
    for line in lines:
        if not skipping and header.match(line):
            skipping, depth = True, 0
        if skipping:
            code = re.sub(r'"(?:\\.|[^"\\])*"', '""', line).split('#', 1)[0]
            depth += code.count('{') - code.count('}')
            if depth == 0:
                skipping = False
            elif depth < 0:
                raise ValueError("unbalanced dev site")
        else:
            kept.append(line)
    if skipping:
        raise ValueError("unclosed dev site; nothing written")
    tls_block = f"\n    {tls}" if tls else ""
    return ''.join(kept).rstrip() + f'''

{domain} {{
    @outside {{
        not remote_ip 10.77.0.0/24 127.0.0.1 ::1
    }}
    abort @outside{tls_block}
    encode zstd gzip
    reverse_proxy 127.0.0.1:8081 {{
        header_up X-Real-IP {{remote_host}}
    }}
    header {{
        Strict-Transport-Security "max-age=31536000"
        -Server
    }}
}}
'''


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('--domain', default='dev.siliciumlabs.org')
    p.add_argument('--tls', default='tls internal')
    args = p.parse_args()
    print(render(args.source.read_text(), args.domain, args.tls), end='')
