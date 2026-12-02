"""Tests for preserving live sites while migrating the dev hostname."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('render_dev', Path(__file__).with_name('render-dev-caddy.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
render = module.render
PROD = '''{$SIL_DOMAIN} {
    reverse_proxy 127.0.0.1:8080 {
        header_up X-Real-IP {remote_host}
    }
}
'''
LEGACY = '''https://10.77.0.1:8443 {
    bind 10.77.0.1
    tls internal
    reverse_proxy 127.0.0.1:8081
}
'''


class DevCaddyTests(unittest.TestCase):
    def test_preserves_production_and_legacy_endpoint(self):
        result = render(PROD + LEGACY, 'dev.siliciumlabs.org')
        self.assertTrue(result.startswith(PROD + LEGACY))
        self.assertIn('not remote_ip 10.77.0.0/24 127.0.0.1 ::1', result)
        self.assertIn('abort @outside', result)

    def test_idempotent_with_nested_sections(self):
        once = render(PROD + LEGACY, 'dev.siliciumlabs.org')
        self.assertEqual(render(once, 'dev.siliciumlabs.org'), once)
        self.assertEqual(once.count('dev.siliciumlabs.org {'), 1)

    def test_explicit_https_and_whitespace_are_replaced(self):
        source = PROD + 'https://dev.siliciumlabs.org:443 { # old\n reverse_proxy 127.0.0.1:9999\n}\n'
        result = render(source, 'dev.siliciumlabs.org')
        self.assertNotIn(':9999', result)
        self.assertTrue(result.startswith(PROD))

    def test_missing_close_refuses_instead_of_removing_other_sites(self):
        with self.assertRaises(ValueError):
            render(PROD + 'dev.siliciumlabs.org {\n reverse_proxy 127.0.0.1:8081\n', 'dev.siliciumlabs.org')

    def test_external_certificate_paths(self):
        tls = 'tls /etc/caddy/certs/dev/fullchain.pem /etc/caddy/certs/dev/privkey.pem'
        self.assertIn(tls, render(PROD, 'dev.siliciumlabs.org', tls))

    def test_automatic_acme_omits_tls_directive(self):
        result = render(PROD, 'dev.siliciumlabs.org', '')
        self.assertNotIn('tls internal', result)
        self.assertNotIn('\n    \n', result)

    def test_legacy_public_dev_host_is_removed(self):
        result = render(PROD + 'vps-910c1dbc.vps.ovh.net {\n reverse_proxy 127.0.0.1:8081\n}\n', 'dev.siliciumlabs.org')
        self.assertNotIn('vps-910c1dbc', result)
        self.assertTrue(result.startswith(PROD))

    def test_invalid_domain_refused(self):
        with self.assertRaises(ValueError):
            render(PROD, 'dev.example.org {\n malicious')


if __name__ == '__main__':
    unittest.main()
