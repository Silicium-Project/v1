#!/usr/bin/env python3
"""Reuse keys of the CI: one sha256 per brick and job, from the exact inputs of that job.

A key covers the pinned commits of the components the job reads, the v1 files it reads (git object
ids), the text of its job in the workflow and the workflow's top-level env (toolchains), and the
release channel when the output depends on it. Two runs with the same key do the same work.

Step E1 of the incremental CI plan only measures: it says which keys already have a successful
result (a `verdict-<name>-<key>` cache entry saved by an earlier run in a reachable scope) and
nothing is skipped yet.

Usage: ci_keys.py [--github-output] [--lookup] NAME...
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / '.github' / 'workflows'
# Bumped to invalidate every key at once.
SCHEMA = 1

# Each key: the git paths it reads (submodules give their pinned commit, files and folders their
# object id), the workflow jobs whose text defines the work, and whether the channel matters.
SPECS = {
    'network-test': {'paths': ['network'], 'jobs': [('tests.yml', 'components')]},
    'chain-test': {'paths': ['chain'], 'jobs': [('tests.yml', 'components')]},
    'api-test': {'paths': ['services/api'], 'jobs': [('tests.yml', 'components')]},
    'web-test': {'paths': ['apps/web'], 'jobs': [('tests.yml', 'components')]},
    'multinode': {
        'paths': ['network', 'services/api', 'tools/verify-governance.py'],
        'jobs': [('governance.yml', 'multinode')],
    },
    'functional': {
        'paths': ['services/api', 'apps/web', 'infra/podman', 'infra/vps/deploy-governance-web.sh',
                  'tools/test-governance-web.sh'],
        'jobs': [('governance.yml', 'functional')],
    },
    'bin-linux': {
        'paths': ['chain', 'network', 'services/api', 'tools/runtime', 'apps/desktop'],
        'jobs': [('release.yml', 'linux-binaries')],
        'distribution': True,
    },
    'bin-windows': {
        'paths': ['chain', 'network', 'tools/runtime'],
        'jobs': [('release.yml', 'windows-binaries')],
        'distribution': True,
    },
    'pkg-linux': {
        'paths': ['chain', 'network', 'services/api', 'tools/runtime', 'apps/desktop', 'apps/web', 'infra/release'],
        'jobs': [('release.yml', 'linux-binaries'), ('release.yml', 'linux-packages')],
        'distribution': True,
        'channel': True,
    },
    'pkg-windows': {
        'paths': ['chain', 'network', 'services/api', 'tools/runtime', 'apps/desktop', 'apps/web', 'infra/release'],
        'jobs': [('release.yml', 'linux-binaries'), ('release.yml', 'windows-binaries'),
                 ('release.yml', 'windows-installer')],
        'distribution': True,
        'channel': True,
    },
}

JOB_LINE = re.compile(r'^  ([A-Za-z0-9_-]+):\s*$')


def job_block(text, name):
    """Text of one job under `jobs:` (two-space indent), up to the next job; error if absent."""
    lines = text.splitlines()
    try:
        start = lines.index('jobs:')
    except ValueError:
        raise KeyError('no jobs: section') from None
    block, inside = [], False
    for line in lines[start + 1:]:
        match = JOB_LINE.match(line)
        if match:
            if inside:
                break
            inside = match.group(1) == name
        if inside:
            block.append(line)
    if not block:
        raise KeyError(f'job {name} not found')
    return '\n'.join(block).rstrip() + '\n'


def top_env(text):
    """Top-level `env:` block of a workflow (toolchains, channel variables), empty if none."""
    lines = text.splitlines()
    if 'env:' not in lines:
        return ''
    block = []
    for line in lines[lines.index('env:') + 1:]:
        if line and not line.startswith(' ') and not line.startswith('#'):
            break
        block.append(line)
    return '\n'.join(block).rstrip() + '\n'


def compiles_distribution_commit(text):
    """True while the workflow still sets SIL_DISTRIBUTION_COMMIT for the build (top-level env)."""
    return re.search(r'^\s+SIL_DISTRIBUTION_COMMIT:', top_env(text), re.M) is not None


def inputs(name, git_object, workflow_text, channel, head):
    """Every input of one key, as a sorted, serialisable structure."""
    spec = SPECS[name]
    found = {'schema': SCHEMA, 'name': name, 'paths': {}, 'jobs': {}}
    for path in sorted(spec['paths']):
        found['paths'][path] = git_object(path)
    for workflow, job in spec['jobs']:
        text = workflow_text(workflow)
        found['jobs'][f'{workflow}:{job}'] = sha(job_block(text, job))
        found['jobs'][f'{workflow}:env'] = sha(top_env(text))
        # While the v1 commit is compiled into the binaries, every v1 commit is a new build.
        if spec.get('distribution') and compiles_distribution_commit(text):
            found['distribution'] = head
    if spec.get('channel'):
        found['channel'] = channel
    return found


def key(found):
    return sha(json.dumps(found, sort_keys=True, separators=(',', ':')))


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def git_object(path):
    return subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', f'HEAD:{path}'], text=True).strip()


def workflow_text(name):
    return (WORKFLOWS / name).read_text()


def channel():
    return 'prod' if os.environ.get('GITHUB_REF') == 'refs/heads/main' else 'dev'


def reachable_refs():
    """Cache scopes a run may restore from: its own ref, the base branch of a PR, the default branch."""
    refs = {os.environ.get('GITHUB_REF', ''), 'refs/heads/main'}
    if os.environ.get('GITHUB_BASE_REF'):
        refs.add('refs/heads/' + os.environ['GITHUB_BASE_REF'])
    return {ref for ref in refs if ref}


def lookup(prefix):
    """Ref of a reachable cache entry whose key is exactly `prefix`, None if none, '?' if unknown."""
    repo, token = os.environ.get('GITHUB_REPOSITORY'), os.environ.get('GH_TOKEN')
    if not repo or not token:
        return '?'
    url = (f'https://api.github.com/repos/{repo}/actions/caches?per_page=100&key='
           + urllib.parse.quote(prefix))
    request = urllib.request.Request(url, headers={'Authorization': f'Bearer {token}',
                                                   'Accept': 'application/vnd.github+json'})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            entries = json.load(response).get('actions_caches', [])
    except OSError as error:
        print(f'cache lookup failed: {error}', file=sys.stderr)
        return '?'
    refs = reachable_refs()
    for entry in entries:
        if entry.get('key') == prefix and entry.get('ref') in refs:
            return entry['ref']
    return None


def main(argv):
    flags = {arg for arg in argv if arg.startswith('--')}
    names = [arg for arg in argv if not arg.startswith('--')]
    unknown = [name for name in names if name not in SPECS]
    if not names or unknown or flags - {'--github-output', '--lookup'}:
        raise SystemExit(f'usage: ci_keys.py [--github-output] [--lookup] NAME... (unknown: {unknown})')
    head = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip()
    rows, outputs = [], []
    for name in names:
        value = key(inputs(name, git_object, workflow_text, channel(), head))
        found = lookup(f'verdict-{name}-{value}') if '--lookup' in flags else '?'
        outputs.append(f'{name}={value}')
        state = 'not checked' if found == '?' else ('new' if found is None else f'reusable (from {found})')
        rows.append(f'| `{name}` | `{value[:12]}` | {state} |')
        print(f'{name} {value} {state}')
    if '--github-output' in flags and os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as out:
            out.write('\n'.join(outputs) + '\n')
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as out:
            out.write('### Reuse keys (measure only, nothing skipped)\n\n| Key | Value | Result |\n|---|---|---|\n')
            out.write('\n'.join(rows) + '\n\n')


if __name__ == '__main__':
    main(sys.argv[1:])
