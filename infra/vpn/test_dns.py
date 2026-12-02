"""Exercise the real dnsmasq resolver without root or changes to host DNS."""
import importlib.util
import pathlib
import shutil
import socket
import socketserver
import struct
import subprocess
import tempfile
import threading
import time
import unittest

spec = importlib.util.spec_from_file_location('dns_config', pathlib.Path(__file__).with_name('dns_config.py'))
config = importlib.util.module_from_spec(spec)
spec.loader.exec_module(config)


def question_end(data):
    n = 12
    while data[n]:
        n += data[n] + 1
    return n + 5


class Upstream(socketserver.BaseRequestHandler):
    def handle(self):
        data, connection = self.request
        self.server.calls += 1
        question = data[12:question_end(data)]
        header = data[:2] + struct.pack('!HHHHH', 0x8180, 1, 1, 0, 0)
        answer = b'\xc0\x0c' + struct.pack('!HHIH', 1, 1, 60, 4) + socket.inet_aton('192.0.2.7')
        connection.sendto(header + question + answer, self.client_address)


@unittest.skipUnless(shutil.which('dnsmasq'), 'dnsmasq required')
class ResolverTests(unittest.TestCase):
    private_only = False
    @classmethod
    def setUpClass(cls):
        cls.upstream = socketserver.UDPServer(('127.0.0.1', 0), Upstream)
        cls.upstream.calls = 0
        cls.thread = threading.Thread(target=cls.upstream.serve_forever, daemon=True)
        cls.thread.start()
        cls.temp = tempfile.TemporaryDirectory()
        root = pathlib.Path(cls.temp.name)
        with socket.socket() as reserve:
            reserve.bind(('127.0.0.1', 0))
            cls.port = reserve.getsockname()[1]
        cfg = config.render(listen='127.0.0.1', port=cls.port, private_only=cls.private_only,
                            upstream=None if cls.private_only else f'127.0.0.1#{cls.upstream.server_address[1]}')
        path = root / 'dns.conf'
        path.write_text(cfg)
        cls.log = (root / 'dns.log').open('w+')
        cls.process = subprocess.Popen(['dnsmasq', '--keep-in-foreground', f'--conf-file={path}',
                                        '--pid-file=', '--log-facility=-'], stdout=cls.log, stderr=cls.log)
        for _ in range(40):
            try:
                cls.query('dev.siliciumlabs.org')
                return
            except (OSError, TimeoutError):
                if cls.process.poll() is not None:
                    cls.log.seek(0)
                    raise RuntimeError(cls.log.read())
                time.sleep(.025)
        raise RuntimeError('resolver did not start')

    @classmethod
    def tearDownClass(cls):
        cls.process.terminate()
        cls.process.wait(timeout=3)
        cls.log.close()
        cls.upstream.shutdown()
        cls.upstream.server_close()
        cls.temp.cleanup()

    @classmethod
    def query(cls, name, kind=1, tcp=False):
        encoded = b''.join(bytes([len(p)]) + p.encode() for p in name.split('.')) + b'\0'
        data = struct.pack('!HHHHHH', 1234, 0x100, 1, 0, 0, 0) + encoded + struct.pack('!HH', kind, 1)
        with socket.socket(type=socket.SOCK_STREAM if tcp else socket.SOCK_DGRAM) as client:
            client.settimeout(.4)
            if tcp:
                client.connect(('127.0.0.1', cls.port))
                client.sendall(struct.pack('!H', len(data)) + data)
                length = struct.unpack('!H', client.recv(2))[0]
                result = b''
                while len(result) < length:
                    result += client.recv(length - len(result))
            else:
                client.sendto(data, ('127.0.0.1', cls.port))
                result = client.recv(4096)
        return result

    def test_private_answer_over_udp_and_tcp(self):
        for tcp in [False, True]:
            result = self.query('dev.siliciumlabs.org', tcp=tcp)
            self.assertEqual(struct.unpack('!H', result[6:8])[0], 1)
            self.assertEqual(socket.inet_ntoa(result[-4:]), '10.77.0.1')

    def test_no_public_ipv6_or_subdomain_leak(self):
        before = self.upstream.calls
        for name, kind in [('dev.siliciumlabs.org', 28), ('unknown.dev.siliciumlabs.org', 1)]:
            result = self.query(name, kind)
            self.assertEqual(struct.unpack('!H', result[6:8])[0], 0)
        self.assertEqual(self.upstream.calls, before)

    def test_other_domains_are_forwarded(self):
        result = self.query('other.example')
        self.assertEqual(socket.inet_ntoa(result[-4:]), '192.0.2.7')
        self.assertGreater(self.upstream.calls, 0)


class PrivateOnlyTests(ResolverTests):
    private_only = True

    def test_other_domains_are_forwarded(self):
        # The unprivileged shared service serves only its private zone.
        before = self.upstream.calls
        for tcp in (False, True):
            result = self.query('other.example', tcp=tcp)
            self.assertEqual(struct.unpack('!H', result[2:4])[0] & 15, 5)
            self.assertEqual(struct.unpack('!H', result[6:8])[0], 0)
        self.assertEqual(self.upstream.calls, before)


class ConfigurationTests(unittest.TestCase):
    def test_default_binds_only_vpn_address(self):
        rendered = config.render()
        self.assertIn('listen-address=10.77.0.1\n', rendered)
        self.assertIn('bind-interfaces\n', rendered)
        self.assertNotIn('0.0.0.0', rendered)

    def test_rejects_configuration_injection(self):
        with self.assertRaises(ValueError):
            config.render(domain='dev.example\nserver=203.0.113.1')


if __name__ == '__main__':
    unittest.main()
