#!/bin/bash
# Install the relay as the logged-in user; resolver configuration is a separate
# local-admin operation. No private WireGuard key or VPS password is involved.
set -euo pipefail
[[ "$(uname -s)" == Darwin && "$(id -u)" -ne 0 ]] || { echo 'Run as the logged-in macOS user.' >&2; exit 1; }
binary="${1:?usage: install-relay.sh <macOS relay binary>|remove}"
base="$HOME/Library/Application Support/Silicium/VPN DNS"
plist="$HOME/Library/LaunchAgents/org.silicium.vpn-dns.plist"
label="gui/$(id -u)/org.silicium.vpn-dns"
if [[ -f "$plist" ]]; then
  grep -Fq '<string>org.silicium.vpn-dns</string>' "$plist" || { echo 'Conflicting launch agent.' >&2; exit 1; }
fi
if [[ "$binary" == remove ]]; then
  launchctl bootout "$label" 2>/dev/null || true
  rm -f "$plist"
  echo 'Relay removed. Also run: sudo bash configure-client.sh remove'
  exit
fi
[[ -f "$binary" && -x "$binary" ]]
dig +tcp +time=2 +tries=1 +short @10.77.0.1 -p 8443 dev.siliciumlabs.org A | grep -Fxq 10.77.0.1
mkdir -p "$base" "$(dirname "$plist")"
install -m 0755 "$binary" "$base/dns-relay.new"
mv "$base/dns-relay.new" "$base/dns-relay"
escaped="$(printf '%s' "$base/dns-relay" | sed 's/\&/\&amp;/g;s/</\&lt;/g;s/>/\&gt;/g')"
cat > "$plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>org.silicium.vpn-dns</string>
<key>ProgramArguments</key><array><string>$escaped</string><string>--listen</string><string>127.0.0.55:1054</string></array>
<key>RunAtLoad</key><true/><key>KeepAlive</key><true/>
<key>ThrottleInterval</key><integer>5</integer>
</dict></plist>
PLIST
plutil -lint "$plist"
launchctl bootout "$label" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$plist"
# Do not install the domain resolver until UDP and TCP relay paths work.
for attempt in 1 2 3 4 5; do
  if dig +time=1 +tries=1 +short @127.0.0.55 -p 1054 dev.siliciumlabs.org A | grep -Fxq 10.77.0.1; then
    echo 'Relay ready. Run: sudo bash infra/vpn/macos/configure-client.sh apply'
    exit
  fi
  sleep 1
done
launchctl bootout "$label" 2>/dev/null || true
rm -f "$plist"
echo 'Relay failed to start; DNS configuration unchanged.' >&2
exit 1
