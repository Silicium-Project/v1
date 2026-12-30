"""Checks silicium-deploy-helper: the dev probe goes to the VPN endpoint, and the units come only from the
models installed on the server."""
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


SYSTEMD = HELPER.parents[1] / 'systemd'
MODELS = ['silicium-api.service', 'silicium-node.service', 'silicium-api-dev.conf', 'silicium-node-dev.conf']


def settings(text: str) -> list[str]:
    return [line for line in text.splitlines() if line and not line.startswith(('#', '['))]


class ServerCase(unittest.TestCase):
    """A server in a temporary folder: the helper with its two fixed folders moved there."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.models, self.units, self.bin = (self.root / n for n in ('models', 'units', 'bin'))
        for folder in (self.models, self.units, self.bin):
            folder.mkdir()
        for name in MODELS:
            (self.models / name).write_bytes((SYSTEMD / name).read_bytes().replace(b'\r', b''))
        script = HELPER.read_text()
        for line, folder in (('unit_models=/usr/local/lib/silicium-deploy', self.models), ('unit_dir=/etc/systemd/system', self.units)):
            self.assertEqual(script.count(line + '\n'), 1)
            script = script.replace(line, f"{line.split('=')[0]}={folder}")
        self.helper = self.root / 'helper.sh'
        self.helper.write_text(script)
        self.command('id', 'echo 0')
        self.env = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}")

    def command(self, name: str, body: str):
        path = self.bin / name
        path.write_text(f'#!/usr/bin/env bash\n{body}\n')
        path.chmod(0o755)


class HelperUnitTests(ServerCase):
    def run_helper(self, *args: str, sent: str = ''):
        return subprocess.run(['bash', str(self.helper), *args], env=self.env, input=sent, capture_output=True, text=True)

    def test_each_environment_gets_its_own_paths_and_version(self):
        for env, suffix in (('prod', ''), ('dev', '-dev')):
            for unit in ('silicium-api', 'silicium-node'):
                res = self.run_helper(env, 'unit', unit, '1.2.3')
                self.assertEqual(res.returncode, 0, res.stderr)
                lines = settings((self.units / f'{unit}{suffix}.service').read_text())
                self.assertTrue(any(line.startswith(f'ExecStart=/opt/silicium{suffix}/bin/{unit}') for line in lines))
                self.assertIn('User=silicium', lines)
                self.assertEqual(unit == 'silicium-node', 'Environment=SIL_APP_VERSION=1.2.3' in lines)
                self.assertEqual(env == 'dev' and unit == 'silicium-api', 'Environment=SIL_API_GOVERNANCE_ACCESS=dev_vpn' in lines)
        self.assertEqual(len(list(self.units.iterdir())), 4)

    def test_what_the_caller_sends_is_never_used(self):
        res = self.run_helper('dev', 'unit', 'silicium-node', '1.2.3', sent='[Service]\nUser=silicium\nUser=root\nExecStart=/bin/sh\n')
        self.assertEqual(res.returncode, 0, res.stderr)
        lines = settings((self.units / 'silicium-node-dev.service').read_text())
        self.assertEqual([line for line in lines if line.startswith('User=')], ['User=silicium'])
        self.assertEqual(len([line for line in lines if line.startswith('ExecStart=')]), 1)

    def test_other_names_and_versions_are_refused(self):
        for args in (('ssh', '1.2.3'), ('../silicium-node', '1.2.3'), ('silicium-node', '1.2.3\nUser=root'),
                     ('silicium-node', '1.2.3/e;id'), ('silicium-node', '1.2')):
            self.assertEqual(self.run_helper('dev', 'unit', *args).returncode, 2, args)
        self.assertEqual(list(self.units.iterdir()), [])

    def test_a_missing_model_writes_nothing(self):
        (self.models / 'silicium-api-dev.conf').unlink()
        self.assertNotEqual(self.run_helper('dev', 'unit', 'silicium-api').returncode, 0)
        self.assertEqual(list(self.units.iterdir()), [])
        self.assertNotEqual(self.run_helper('dev', 'units').returncode, 0)


class DeployTests(ServerCase):
    """deploy.sh against that server: ssh runs the command locally."""

    def deploy(self):
        repo = self.root / 'repo'
        (repo / 'infra/vps').mkdir(parents=True)
        (repo / 'infra/systemd').mkdir()
        (repo / 'dist/linux-amd64').mkdir(parents=True)
        (repo / 'infra/vps/deploy.sh').write_text(HELPER.with_name('deploy.sh').read_text())
        for name in MODELS:
            (repo / 'infra/systemd' / name).write_bytes((SYSTEMD / name).read_bytes())
        for name in ('silicium-api', 'silicium-node', 'sil-sandbox-launch', 'sil-raytracer-block', 'sil-pdf-block.wasm', 'libonnxruntime.so'):
            (repo / 'dist/linux-amd64' / name).write_text(name)
        (repo / 'dist/linux-amd64/app-version').write_text('1.2.3')
        (self.root / 'key').write_text('')
        log = self.root / 'calls'
        # Only the unit commands reach the helper; the others are recorded and accepted.
        self.command('ssh', f'''command="${{@: -1}}"
echo "${{command#sudo /usr/local/sbin/silicium-deploy }}" >> {log}
case "$command" in *" dev unit"*) bash {self.helper} ${{command#sudo /usr/local/sbin/silicium-deploy }} ;; *) cat > /dev/null ;; esac''')
        env = dict(self.env, SIL_ENV='dev', SIL_SSH_KEY=str(self.root / 'key'))
        res = subprocess.run(['bash', str(repo / 'infra/vps/deploy.sh'), 'user@server'], env=env, capture_output=True, text=True)
        return res, log.read_text().splitlines()

    def test_a_deployment_checks_the_units_then_copies_and_restarts(self):
        res, calls = self.deploy()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(calls[0], 'dev units')
        self.assertEqual(calls[-3:], ['dev unit silicium-api 1.2.3', 'dev unit silicium-node 1.2.3', 'dev restart'])
        self.assertEqual(len(calls), 10)

    def test_a_deployment_stops_before_any_copy_when_the_units_differ(self):
        (self.models / 'silicium-node.service').write_text('[Service]\n')
        res, calls = self.deploy()
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(calls, ['dev units'])
        self.assertIn('install-deploy-helper.sh', res.stderr)


if __name__ == '__main__':
    unittest.main()
