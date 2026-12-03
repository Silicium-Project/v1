"""Verify that an old server helper cannot make the new hostname check pass."""
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).with_name('post-deploy-check.sh').resolve()


class ProbeContractTests(unittest.TestCase):
    def run_check(self, endpoint, wrong_hash=False):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for binary in ('silicium-node', 'silicium-api'):
                (root / binary).write_bytes(b'test artifact')
            ssh = root / 'ssh'
            ssh.write_text('''#!/usr/bin/env bash
command="${!#}"
case "$command" in
 "systemctl is-active "*) echo active ;;
 "sha256sum "*) echo "$EXPECTED_HASH" ;;
 "curl "*) exit 0 ;;
 "sudo /usr/local/sbin/silicium-deploy dev probe "*) echo "ok $TEST_ENDPOINT${command##* }" ;;
 *) echo "Unexpected command: $command" >&2; exit 2 ;;
esac
''')
            ssh.chmod(0o755)
            env = dict(os.environ, PATH=f"{root}:{os.environ['PATH']}", SIL_ENV='dev',
                       SIL_SSH_KEY='/unused-test-key', SIL_SSH_KNOWN_HOSTS='/unused-test-hosts',
                       EXPECTED_HASH='wrong' if wrong_hash else hashlib.sha256(b'test artifact').hexdigest(),
                       TEST_ENDPOINT=endpoint)
            return subprocess.run(['bash', str(SCRIPT), 'fixture-server', str(root)], env=env,
                                  capture_output=True, text=True)

    def test_old_helper_fails_even_when_legacy_site_is_healthy(self):
        result = self.run_check('https://10.77.0.1:8443')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('wrong endpoint', result.stderr)
        self.assertNotIn('POST_DEPLOY_OK', result.stdout)

    def test_current_helper_checks_domain_and_all_package_endpoints(self):
        result = self.run_check('https://dev.siliciumlabs.org')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('https://dev.siliciumlabs.org/downloads/app-linux.json', result.stdout)
        self.assertIn('POST_DEPLOY_OK dev', result.stdout)

    def test_binary_mismatch_still_blocks_success(self):
        self.assertNotEqual(self.run_check('https://dev.siliciumlabs.org', True).returncode, 0)


if __name__ == '__main__':
    unittest.main()
