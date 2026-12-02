#!/usr/bin/env bash
# LOCAL administrator only. No root access to the VPS is used.
set -euo pipefail
profile="${1:?usage: install-client.sh /etc/wireguard/<interface>.conf <relay binary>|remove}"
binary="${2:?relay binary or remove required}"
[[ "$(uname -s)" == Linux && "$(id -u)" -eq 0 ]] || { echo 'Run with sudo on the Linux client.' >&2; exit 1; }
[[ "$profile" == /*.conf && -f "$profile" && ! -L "$profile" ]] || { echo 'Expected an existing absolute WireGuard config path.' >&2; exit 1; }
interface="$(basename "$profile" .conf)"
[[ "$interface" =~ ^[a-zA-Z0-9_=+.-]{1,15}$ ]] || exit 2
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
base=/etc/silicium-vpn-dns-client
unit=/etc/systemd/system/silicium-vpn-dns-client.service
if [[ -f "$base/profile" && "$(cat "$base/profile")" != "$profile" ]]; then
  echo 'A different WireGuard profile is already configured.' >&2; exit 1
fi
if [[ -f "$unit" ]]; then
  grep -Fqx '# Managed by Silicium dev VPN DNS' "$unit" || { echo 'Conflicting service.' >&2; exit 1; }
fi
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
if [[ "$binary" == remove ]]; then
  python3 "$script_dir/../wgquick_config.py" "$profile" --remove > "$work/profile"
  cp -p "$profile" "$profile.bak-dns-$(date -u +%Y%m%dT%H%M%SZ)"
  install -m 0600 "$work/profile" "$profile"
  resolvectl revert "$interface" || true
  systemctl disable --now silicium-vpn-dns-client.service || true
  [[ ! -e "$unit" ]] || rm -- "$unit"
  [[ ! -e "$base/profile" ]] || rm -- "$base/profile"
  systemctl daemon-reload
  exit
fi
[[ -f "$binary" && -x "$binary" ]]
command -v resolvectl >/dev/null
systemctl is-active --quiet systemd-resolved.service
python3 "$script_dir/../wgquick_config.py" "$profile" > "$work/profile"
dig +tcp +time=2 +tries=1 +short @10.77.0.1 -p 8443 dev.siliciumlabs.org A | grep -Fxq 10.77.0.1 || {
  echo 'Connect the VPN first. No client settings changed.' >&2; exit 1;
}
install -d -m 0755 "$base" /usr/local/libexec
install -m 0755 "$binary" /usr/local/libexec/silicium-vpn-dns-relay.new
mv /usr/local/libexec/silicium-vpn-dns-relay.new /usr/local/libexec/silicium-vpn-dns-relay
cat > "$unit" <<'UNIT'
# Managed by Silicium dev VPN DNS
[Unit]
Description=Silicium development VPN DNS relay
After=network.target
[Service]
ExecStart=/usr/local/libexec/silicium-vpn-dns-relay --listen 127.0.0.55:1054
DynamicUser=yes
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
Restart=on-failure
RestartSec=2
MemoryMax=64M
TasksMax=32
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl restart silicium-vpn-dns-client.service
for transport in udp tcp; do
  flags=()
  [[ "$transport" != tcp ]] || flags+=(+tcp)
  ready=no
  for attempt in 1 2 3 4 5 6 7 8 9 10; do
    if dig +time=1 +tries=1 +short "${flags[@]}" @127.0.0.55 -p 1054 dev.siliciumlabs.org A | grep -Fxq 10.77.0.1; then
      ready=yes
      break
    fi
    sleep 0.2
  done
  [[ "$ready" == yes ]] || {
    systemctl stop silicium-vpn-dns-client.service
    echo 'Relay check failed; VPN profile unchanged.' >&2; exit 1;
  }
done
# Only resolved is changed. NetworkManager must not reapply an externally
# created WireGuard device: its inferred profile may lack key and peer data.
if ! { resolvectl dns "$interface" 127.0.0.55:1054 &&
       resolvectl domain "$interface" '~dev.siliciumlabs.org' &&
       resolvectl default-route "$interface" no &&
       getent ahostsv4 dev.siliciumlabs.org | awk '{print $1}' | grep -Fxq 10.77.0.1; }; then
  resolvectl revert "$interface" || true
  systemctl stop silicium-vpn-dns-client.service
  echo 'System resolution check failed; VPN profile unchanged.' >&2
  exit 1
fi
cp -p "$profile" "$profile.bak-dns-$(date -u +%Y%m%dT%H%M%SZ)"
install -m 0600 "$work/profile" "$profile"
printf '%s\n' "$profile" > "$base/profile"
systemctl enable silicium-vpn-dns-client.service
echo 'Private dev DNS installed with wg-quick hooks. No VPS root or extra web authentication.'
