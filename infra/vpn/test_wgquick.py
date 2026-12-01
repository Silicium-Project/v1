import unittest
from wgquick_config import configure

PROFILE = '''[Interface]
PrivateKey = placeholder-not-a-real-key
Address = 10.77.0.3/32
PostUp = echo existing-hook

[Peer]
PublicKey = placeholder-public-key
Endpoint = 213.32.68.67:51820
AllowedIPs = 10.77.0.1/32
PersistentKeepalive = 25
'''


class ProfileTests(unittest.TestCase):
    def test_roundtrip_preserves_every_original_byte(self):
        updated = configure(PROFILE)
        self.assertIn('~dev.siliciumlabs.org', updated)
        self.assertIn('PostDown = resolvectl revert %i || true', updated)
        self.assertEqual(configure(updated, remove=True), PROFILE)
        self.assertEqual(configure(updated), updated)
        self.assertEqual(updated.split('[Peer]')[1], PROFILE.split('[Peer]')[1])

    def test_rejects_existing_dns_instead_of_overwriting(self):
        with self.assertRaises(ValueError):
            configure(PROFILE.replace('Address =', 'DNS = 192.0.2.1\nAddress ='))

    def test_rejects_malformed_or_ambiguous_profiles(self):
        for profile in ('[Peer]\nPublicKey = foo\n', PROFILE+'[Interface]\n',
                        PROFILE+'# BEGIN Silicium dev DNS\n'):
            with self.assertRaises(ValueError):
                configure(profile)


if __name__ == '__main__':
    unittest.main()
