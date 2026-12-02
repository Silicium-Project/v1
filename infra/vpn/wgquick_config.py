"""Add scoped resolved hooks without changing WireGuard keys, addresses or peers."""
import argparse
import pathlib
import re

BEGIN = '# BEGIN Silicium dev DNS'
END = '# END Silicium dev DNS'
BLOCK = '''# BEGIN Silicium dev DNS
PostUp = resolvectl dns %i 127.0.0.55:1054
PostUp = resolvectl domain %i ~dev.siliciumlabs.org
PostUp = resolvectl default-route %i no
PostDown = resolvectl revert %i || true
# END Silicium dev DNS
'''


def configure(text, remove=False):
    if text.count(BEGIN) != text.count(END) or text.count(BEGIN) > 1:
        raise ValueError('inconsistent managed DNS block')
    clean = re.sub(r'^# BEGIN Silicium dev DNS\n.*?^# END Silicium dev DNS\n?', '', text, flags=re.M | re.S)
    if remove:
        return clean
    headers = list(re.finditer(r'^[ \t]*\[([^\]\n]+)\][ \t]*$', clean, re.M))
    interfaces = [m for m in headers if m.group(1).lower() == 'interface']
    if len(interfaces) != 1 or not any(m.group(1).lower() == 'peer' for m in headers):
        raise ValueError('expected one Interface and at least one Peer')
    start = interfaces[0].end() + (1 if clean[interfaces[0].end():].startswith('\n') else 0)
    end = next((m.start() for m in headers if m.start() > start), len(clean))
    if re.search(r'^\s*DNS\s*=', clean[start:end], re.M | re.I):
        raise ValueError('existing DNS option requires review; profile unchanged')
    return clean[:start] + BLOCK + clean[start:]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile', type=pathlib.Path)
    parser.add_argument('--remove', action='store_true')
    args = parser.parse_args()
    print(configure(args.profile.read_text(), args.remove), end='')
