#!/usr/bin/env bash
# Run as the ordinary SSH user on the existing VPN server. No sudo or Caddy change.
set -euo pipefail
[[ "$(id -u)" -ne 0 ]] || { echo 'Run as the ordinary server user, without sudo.' >&2; exit 1; }
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ip -4 address show | grep -Fq 'inet 10.77.0.1/' || { echo 'VPN address 10.77.0.1 is not active.' >&2; exit 1; }
base="$HOME/.local/share/silicium-vpn-dns"
unit_dir="$HOME/.config/systemd/user"
mkdir -p "$base" "$unit_dir"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
binary="$(command -v dnsmasq || true)"
if [[ -z "$binary" && -x "$base/dnsmasq" ]]; then binary="$base/dnsmasq"; fi
if [[ -z "$binary" ]]; then
  # APT verifies the download against the signed repository metadata. This does
  # not install a system package, update /etc, or run its maintainer scripts.
  (cd "$work" && apt-get download dnsmasq-base)
  packages=("$work"/dnsmasq-base_*.deb)
  [[ "${#packages[@]}" -eq 1 && -f "${packages[0]}" ]]
  dpkg-deb --extract "${packages[0]}" "$work/package"
  candidate="$work/package/usr/sbin/dnsmasq"
  "$candidate" --version >/dev/null
  install -m 0755 "$candidate" "$base/dnsmasq.new"
  mv "$base/dnsmasq.new" "$base/dnsmasq"
  binary="$base/dnsmasq"
fi
python3 "$script_dir/dns_config.py" --port 8443 --private-only > "$work/dns.conf"
"$binary" --test --conf-file="$work/dns.conf"
# Keep the user service alive after SSH logout and start it at boot. logind may
# authorize a user to enable their own linger; fail explicitly if it does not.
if [[ "$(loginctl show-user "$(id -un)" -p Linger --value)" != yes ]]; then
  loginctl --no-ask-password enable-linger "$(id -un)"
fi
[[ "$(loginctl show-user "$(id -un)" -p Linger --value)" == yes ]] || { echo 'User linger is required for persistence.' >&2; exit 1; }
unit=silicium-vpn-dns-user.service
[[ ! -e "$base/dns.conf" ]] || cp -p "$base/dns.conf" "$work/previous.conf"
[[ ! -e "$unit_dir/$unit" ]] || cp -p "$unit_dir/$unit" "$work/previous.service"
install -m 0600 "$work/dns.conf" "$base/dns.conf"
cat > "$unit_dir/$unit" <<EOF
[Unit]
Description=Silicium private dev DNS (unprivileged VPN listener)

[Service]
ExecStart="$binary" --keep-in-foreground --conf-file="$base/dns.conf" --pid-file= --log-facility=-
Restart=on-failure
RestartSec=5
NoNewPrivileges=yes
UMask=0077
MemoryMax=64M
TasksMax=16

[Install]
WantedBy=default.target
EOF
systemctl --user daemon-reload
if ! systemctl --user restart "$unit" || ! systemctl --user is-active --quiet "$unit"; then
  if [[ -f "$work/previous.conf" && -f "$work/previous.service" ]]; then
    cp -p "$work/previous.conf" "$base/dns.conf"
    cp -p "$work/previous.service" "$unit_dir/$unit"
    systemctl --user daemon-reload
    systemctl --user restart "$unit" || true
  else
    systemctl --user stop "$unit" || true
    rm -f "$unit_dir/$unit"
    systemctl --user daemon-reload
  fi
  echo 'DNS service failed; clients have not been changed.' >&2
  exit 1
fi
systemctl --user enable "$unit"
echo 'Private dev DNS running on 10.77.0.1:8443 (TCP used by client relays), without root. Test reachability from the VPN before distributing client settings.'
