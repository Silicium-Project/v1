#!/usr/bin/env python3
"""Fail if component declarations differ from the committed submodule revisions."""
import json
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
lock = json.loads((root / 'components.lock.json').read_text())
for component in lock['components'].values():
    actual = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD:' + component['path']], text=True).strip()
    if component['commit'] != actual:
        raise SystemExit(f"Stale lock: {component['path']} expects {component['commit']}, gitlink is {actual}")
print('Component lock matches all committed gitlinks')
