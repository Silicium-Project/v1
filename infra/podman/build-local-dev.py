#!/usr/bin/env python3
"""Build the chain-enabled node with this checkout's network component, without changing its pins."""
import os
import pathlib
import shutil
import subprocess
import tempfile
import tomllib

ROOT = pathlib.Path(__file__).resolve().parents[2]
TAG = os.environ.get('SIL_NODE_IMAGE', 'localhost/silicium-node:dev-dcutr2')
env = dict(os.environ)
env.update(CARGO_TARGET_DIR=str(ROOT / 'outputs/rust-target'), CARGO_PROFILE_DEV_DEBUG='0', CARGO_BUILD_JOBS='3')
for key, repo in [('SIL_BUILD_COMMIT', ROOT / 'network'), ('SIL_DISTRIBUTION_COMMIT', ROOT)]:
    env[key] = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip()
lock = ROOT / 'chain/node/Cargo.lock'
baseline = lock.read_bytes()
output = ROOT / 'outputs'
output.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(prefix='silicium-image-', dir=output) as temp:
    stage = pathlib.Path(temp)
    lines = ['[patch."https://github.com/Silicium-Project/v1-network"]']
    for manifest in sorted((ROOT / 'network').glob('sil-*/Cargo.toml')):
        name = tomllib.loads(manifest.read_text(encoding='utf-8-sig'))['package']['name']
        lines.append(f'"{name}" = {{ path = "{manifest.parent}" }}')
    patch = stage / 'network-patch.toml'
    patch.write_text('\n'.join(lines) + '\n')
    try:
        subprocess.run([str(pathlib.Path.home() / '.cargo/bin/cargo'), '+1.99.1', 'build',
                        '--offline', '--manifest-path', str(ROOT / 'chain/node/Cargo.toml'),
                        '--config', str(patch)], cwd=ROOT, env=env, check=True)
    finally:
        lock.write_bytes(baseline)
    shutil.copy2(ROOT / 'outputs/rust-target/debug/silicium-node', stage / 'silicium-node')
    shutil.copyfile(ROOT / 'infra/podman/Containerfile', stage / 'Containerfile')
    subprocess.run(['podman', 'build', '-t', TAG, '--label',
                    f'org.opencontainers.image.revision={env["SIL_BUILD_COMMIT"]}', str(stage)], check=True)
print(TAG)
