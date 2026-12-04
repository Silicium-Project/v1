#!/usr/bin/env python3
"""Check that component pins are consistent and come from reviewed history.

1. Consistency (always enforced): every git dependency on v1-network declared in chain/*/Cargo.toml and
   recorded in chain/*/Cargo.lock uses the same commit as the network pin. Otherwise the chain binaries
   would be built from a network revision other than the tested one.
2. Provenance (--provenance, needs GH_TOKEN with read access to contents and pull requests): every pinned
   commit is on the default branch of its component and belongs to a merged pull request.
   Reported as warnings, enforced when SIL_STRICT_PINS=true.
"""
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

root = Path(__file__).resolve().parents[1]
lock = json.loads((root / 'components.lock.json').read_text())
components = lock['components']
errors = []
warnings = []


def check_network_revisions():
    network_pin = components['network']['commit']
    rev_pattern = re.compile(r'v1-network(?:\.git)?["?].*?rev\s*[=]\s*"?([0-9a-f]{7,40})')
    files = sorted((root / 'chain').glob('*/Cargo.toml')) + sorted((root / 'chain').glob('*/Cargo.lock'))
    if not files:
        errors.append('chain is not checked out: cannot compare its network revision with the pin')
        return
    for path in files:
        for number, line in enumerate(path.read_text().splitlines(), 1):
            match = rev_pattern.search(line)
            if match and not network_pin.startswith(match.group(1)):
                errors.append(f'{path.relative_to(root)}:{number} uses v1-network {match.group(1)}, '
                              f'network pin is {network_pin}')


def github(path):
    request = urllib.request.Request(f'https://api.github.com/{path}', headers={
        'Authorization': f"Bearer {os.environ['GH_TOKEN']}",
        'Accept': 'application/vnd.github+json',
    })
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def check_provenance():
    if not os.environ.get('GH_TOKEN'):
        errors.append('GH_TOKEN is required for --provenance')
        return
    for name, component in components.items():
        repository, commit = component['repository'], component['commit']
        try:
            branch = github(f'repos/{repository}')['default_branch']
            status = github(f'repos/{repository}/compare/{branch}...{commit}')['status']
            if status not in ('identical', 'behind'):
                warnings.append(f'{name}: {commit[:12]} is not on {repository}@{branch} ({status})')
            pulls = github(f'repos/{repository}/commits/{commit}/pulls')
            if not any(pull.get('merged_at') for pull in pulls):
                warnings.append(f'{name}: {commit[:12]} does not come from a merged pull request')
        except Exception as error:  # an unreadable component is a finding, not a crash
            warnings.append(f'{name}: provenance not verifiable ({error})')


check_network_revisions()
if '--provenance' in sys.argv:
    check_provenance()

strict = os.environ.get('SIL_STRICT_PINS') == 'true'
for message in warnings:
    print(f"::{'error' if strict else 'warning'}::{message}")
for message in errors:
    print(f'::error::{message}')
if errors or (strict and warnings):
    sys.exit(1)
print('Pins consistent' + (' (provenance warnings above)' if warnings else ''))
