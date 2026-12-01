#!/usr/bin/env bash
set -euo pipefail
echo 'Use: sudo bash infra/vpn/linux/install-client.sh /etc/wireguard/sildev3.conf <linux relay binary>' >&2
echo 'Never reapply an externally created WireGuard interface through NetworkManager.' >&2
exit 2
