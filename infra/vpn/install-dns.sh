#!/usr/bin/env bash
# Installs the private DNS view for all dev VPN clients; leaves public DNS and Caddy untouched.
set -euo pipefail
[[ "$(id -u)" -eq 0 ]] || { echo 'Run on the VPN server as root.' >&2; exit 1; }
WG_IF="${WG_IF:-wg0}"
WG_ADDR="${WG_ADDR:-10.77.0.1}"
DEV_DOMAIN="${DEV_DOMAIN:-dev.siliciumlabs.org}"
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ip -4 addr show dev "$WG_IF" | grep -Fq "inet $WG_ADDR/" || { echo 'VPN address not active.' >&2; exit 1; }
if ! command -v dnsmasq >/dev/null; then
  apt-get update -q
  apt-get install -y -q --no-install-recommends dnsmasq-base
fi
binary="$(command -v dnsmasq)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
python3 "$script_dir/dns_config.py" --domain "$DEV_DOMAIN" --address "$WG_ADDR" > "$work/dns.conf"
"$binary" --test --conf-file="$work/dns.conf"
install -d -m 0755 /etc/silicium-vpn-dns
[[ ! -e /etc/silicium-vpn-dns/dns.conf ]] || cp -p /etc/silicium-vpn-dns/dns.conf "$work/previous.conf"
install -m 0644 "$work/dns.conf" /etc/silicium-vpn-dns/dns.conf
cat > "$work/silicium-vpn-dns.service" <<EOF
[Unit]
Description=Silicium development VPN DNS
After=network-online.target wg-quick@$WG_IF.service
Requires=wg-quick@$WG_IF.service

[Service]
Type=simple
DynamicUser=yes
ExecStart=$binary --keep-in-foreground --conf-file=/etc/silicium-vpn-dns/dns.conf --pid-file= --log-facility=-
AmbientCapabilities=CAP_NET_BIND_SERVICE
CapabilityBoundingSet=CAP_NET_BIND_SERVICE
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
Restart=on-failure
RestartSec=2

[Install]
WantedBy=multi-user.target
EOF
install -m 0644 "$work/silicium-vpn-dns.service" /etc/systemd/system/silicium-vpn-dns.service
if command -v ufw >/dev/null && ufw status | grep -q '^Status: active'; then
  ufw allow in on "$WG_IF" to "$WG_ADDR" port 53 proto udp comment 'silicium dev VPN DNS'
  ufw allow in on "$WG_IF" to "$WG_ADDR" port 53 proto tcp comment 'silicium dev VPN DNS'
fi
systemctl daemon-reload
systemctl enable silicium-vpn-dns.service
if ! systemctl restart silicium-vpn-dns.service; then
  if [[ -f "$work/previous.conf" ]]; then
    install -m 0644 "$work/previous.conf" /etc/silicium-vpn-dns/dns.conf
    systemctl restart silicium-vpn-dns.service || true
  fi
  exit 1
fi
systemctl is-active --quiet silicium-vpn-dns.service
echo "Private VPN DNS ready: $DEV_DOMAIN -> $WG_ADDR. Client profiles must specify DNS = $WG_ADDR."
