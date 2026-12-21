"""Verify that silicium-deploy-helper dev probe resolves to the VPN endpoint and handles ACME/local CA."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

HELPER = Path(__file__).with_name('silicium-deploy-helper.sh').resolve()


class HelperProbeTests(unittest.TestCase):
    def run_probe(self, curl_script: str):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            id_bin = root / 'id'
            id_bin.write_text('#!/usr/bin/env bash\necho 0\n')
            id_bin.chmod(0o755)
            curl_bin = root / 'curl'
            curl_bin.write_text(curl_script)
            curl_bin.chmod(0o755)
            log = root / 'curl.log'
            env = dict(os.environ, PATH=f"{root}:{os.environ['PATH']}", CURL_LOG=str(log))
            res = subprocess.run(['bash', str(HELPER), 'dev', 'probe', '/health'], env=env,
                                 capture_output=True, text=True)
            calls = log.read_text().splitlines() if log.exists() else []
            return res, calls

    def test_dev_probe_resolves_to_vpn_address_for_acme_cert(self):
        res, calls = self.run_probe('''#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$CURL_LOG"
exit 0
''')
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.strip(), 'ok https://dev.siliciumlabs.org/health')
        self.assertEqual(len(calls), 1)
        self.assertIn('--resolve dev.siliciumlabs.org:443:10.77.0.1', calls[0])
        self.assertIn('https://dev.siliciumlabs.org/health', calls[0])

    def test_dev_probe_fails_loudly_when_site_is_unreachable(self):
        res, calls = self.run_probe('''#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$CURL_LOG"
exit 28
''')
        self.assertNotEqual(res.returncode, 0)
        self.assertGreaterEqual(len(calls), 1)


if __name__ == '__main__':
    unittest.main()
