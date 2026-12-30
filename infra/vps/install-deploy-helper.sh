#!/usr/bin/env bash
# Installs the root helper of the deployments and the systemd units it uses. Run as root from a checkout
# of the repository, the first time and after each change to infra/systemd or to the helper:
#   sudo bash infra/vps/install-deploy-helper.sh
# It restarts nothing: the next deployment applies the units.
set -euo pipefail

[[ "$(id -u)" -eq 0 ]] || { echo "Run as root." >&2; exit 1; }
here="$(cd "$(dirname "$0")" && pwd)"
units="$here/../systemd"
target=/usr/local/lib/silicium-deploy

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
# A checkout made on Windows has CRLF line endings, which bash and systemd do not accept.
for name in silicium-api.service silicium-node.service silicium-api-dev.conf silicium-node-dev.conf; do
  tr -d '\r' < "$units/$name" > "$tmp/$name"
done
tr -d '\r' < "$here/silicium-deploy-helper.sh" > "$tmp/helper"
bash -n "$tmp/helper"

install -d -o root -g root -m 0755 "$target"
for name in silicium-api.service silicium-node.service silicium-api-dev.conf silicium-node-dev.conf; do
  install -o root -g root -m 0644 "$tmp/$name" "$target/$name"
done
install -o root -g root -m 0755 "$tmp/helper" /usr/local/sbin/silicium-deploy
echo "helper and units installed"
