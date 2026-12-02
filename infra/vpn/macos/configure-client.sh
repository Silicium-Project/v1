#!/bin/bash
# macOS per-domain resolver. Requires local administrator rights, never VPS root.
set -euo pipefail
[[ "$(uname -s)" == Darwin ]] || { echo 'Run on macOS.' >&2; exit 1; }
[[ "$(id -u)" -eq 0 ]] || { echo 'Run with sudo on the Mac.' >&2; exit 1; }
action="${1:-apply}"
path=/etc/resolver/dev.siliciumlabs.org
marker='# Managed by Silicium dev VPN DNS'
[[ "$action" == apply || "$action" == remove ]] || exit 2
if [[ -e "$path" ]]; then
  [[ "$(head -1 "$path")" == "$marker" ]] || { echo 'Existing resolver is not managed by this installer.' >&2; exit 1; }
fi
flush() { dscacheutil -flushcache; killall -HUP mDNSResponder; }
if [[ "$action" == remove ]]; then
  [[ ! -e "$path" ]] || rm "$path"
  flush
  echo 'Silicium per-domain resolver removed.'
  exit
fi
for transport in udp tcp; do
  flags=()
  [[ "$transport" != tcp ]] || flags+=(+tcp)
  dig +time=2 +tries=1 +short "${flags[@]}" @127.0.0.55 -p 1054 dev.siliciumlabs.org A | grep -Fxq 10.77.0.1 || {
    echo 'Connect the VPN first; private DNS is unreachable. Nothing changed.' >&2; exit 1;
  }
done
mkdir -p /etc/resolver
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
[[ ! -e "$path" ]] || cp -p "$path" "$work/previous"
printf '%s\nnameserver 127.0.0.55\nport 1054\ntimeout 2\n' "$marker" > "$work/resolver"
install -m 0644 "$work/resolver" "$path"
flush
if ! dscacheutil -q host -a name dev.siliciumlabs.org | grep -Eq '^ip_address: 10\.77\.0\.1$'; then
  if [[ -f "$work/previous" ]]; then cp -p "$work/previous" "$path"; else rm "$path"; fi
  flush
  echo 'Resolution check failed; previous resolver restored.' >&2
  exit 1
fi
echo 'Private dev resolution installed. Other domains keep their existing DNS; dev requires the VPN.'
