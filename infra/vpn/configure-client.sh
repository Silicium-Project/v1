#!/usr/bin/env bash
# Apply the DNS carried by the VPN profile, without editing /etc/hosts.
set -euo pipefail
connection="${1:?usage: configure-client.sh <NetworkManager WireGuard connection>}"
server=10.77.0.1
domain=dev.siliciumlabs.org
[[ "$(nmcli -g connection.type connection show "$connection")" == wireguard ]] || { echo 'Not a WireGuard profile.' >&2; exit 1; }
interface="$(nmcli -g connection.interface-name connection show "$connection")"
[[ -n "$interface" ]] || { echo 'VPN interface not set.' >&2; exit 1; }
# Do not install a DNS setting until the private resolver is actually serving this name.
dig +time=2 +tries=1 +short "@$server" "$domain" A | grep -Fxq "$server" || {
  echo 'The private DNS service is not ready; client configuration unchanged.' >&2; exit 1;
}
previous_dns="$(nmcli -g ipv4.dns connection show "$connection")"
previous_domains="$(nmcli -g ipv4.dns-search connection show "$connection")"
rollback() {
  nmcli connection modify "$connection" ipv4.dns "$previous_dns" ipv4.dns-search "$previous_domains"
  nmcli device reapply "$interface" || true
}
nmcli connection modify "$connection" ipv4.dns "$server" ipv4.dns-search "~$domain"
if ! nmcli device reapply "$interface"; then
  rollback
  exit 1
fi
if ! getent ahostsv4 "$domain" | awk '{print $1}' | grep -Fxq "$server"; then
  rollback
  echo 'Private resolution did not apply; previous DNS configuration restored.' >&2
  exit 1
fi
echo 'Private resolution applied to the VPN profile. Public DNS and hosts files unchanged.'
