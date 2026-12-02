#!/usr/bin/env bash
# Met en place le VPN WireGuard du site de dev (canal dev uniquement).
# Caddy sert DEV_DOMAIN (dev.siliciumlabs.org -> 10.77.0.1) sur :443 en coupant toute IP hors
# du VPN WireGuard (10.77.0.0/24) et du serveur local. TLS utilise le certificat Let's Encrypt
# issu par certbot DNS-01 (/etc/letsencrypt/live/$DEV_DOMAIN), ou tls internal tant qu'il est absent.
#
# Usage: sudo SIL_DOMAIN=<prod domain> bash install-server.sh [--caddy-only]
# --caddy-only migrates an existing server without changing WireGuard or firewall rules.
# Idempotent. Sauvegarde le Caddyfile avant toute modification et ne le remplace que si Caddy le valide.
set -euo pipefail

mode="${1:-}"
[[ -z "$mode" || "$mode" == --caddy-only ]] || { echo "usage: $0 [--caddy-only]" >&2; exit 2; }
script_dir="$(cd "$(dirname "$0")" && pwd)"
WG_IF=wg0
WG_ADDR=10.77.0.1
WG_NET=10.77.0.0/24
WG_PORT=51820
DEV_DOMAIN="${DEV_DOMAIN:-dev.siliciumlabs.org}"
DEV_SITE_PORT=443
DEV_API_PORT=8081
DEV_PUBLIC_HOST=vps-910c1dbc.vps.ovh.net
CADDYFILE=/etc/caddy/Caddyfile
WG_CONF="/etc/wireguard/$WG_IF.conf"
CADDY_CERT_DIR="/etc/caddy/certs/$DEV_DOMAIN"
LE_LIVE_DIR="/etc/letsencrypt/live/$DEV_DOMAIN"
DEPLOY_HOOK="/etc/letsencrypt/renewal-hooks/deploy/silicium-dev-caddy"
CA_ROOT=/var/lib/caddy/.local/share/caddy/pki/authorities/local/root.crt
MARK="# Managed by Silicium dev VPN"

[[ "$(id -u)" -eq 0 ]] || { echo "Lancer en root : sudo SIL_DOMAIN=... bash install-server.sh" >&2; exit 1; }
: "${SIL_DOMAIN:?SIL_DOMAIN absent (domaine de prod, nécessaire pour valider le Caddyfile)}"

if [[ "$mode" != --caddy-only ]]; then
  if ! command -v wg >/dev/null || ! command -v wg-quick >/dev/null; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -q
    apt-get install -y -q --no-install-recommends wireguard-tools
  fi

  # 1. Interface serveur. La clé privée est créée ici et ne sort jamais du serveur.
  install -d -m 0700 /etc/wireguard
  if [[ -e "$WG_CONF" ]] && ! grep -Fqx "$MARK" "$WG_CONF"; then
    echo "Refus : configuration WireGuard non gérée déjà présente : $WG_CONF" >&2
    exit 1
  fi
  if [[ ! -s "$WG_CONF" ]]; then
    umask 077
    key="$(wg genkey)"
    printf '%s\n[Interface]\nAddress = %s/24\nListenPort = %s\nPrivateKey = %s\n' \
      "$MARK" "$WG_ADDR" "$WG_PORT" "$key" > "$WG_CONF"
    chmod 0600 "$WG_CONF"
  fi
  grep -Eq "^Address[[:space:]]*=[[:space:]]*${WG_ADDR}/" "$WG_CONF" \
    || { echo "Configuration WireGuard inattendue (adresse) : $WG_CONF" >&2; exit 1; }
  wg-quick strip "$WG_IF" >/dev/null
  systemctl enable --now "wg-quick@$WG_IF.service"
  ip -4 addr show dev "$WG_IF" | grep -Eq "inet[[:space:]]+${WG_ADDR}/" \
    || { echo "L'interface $WG_IF n'a pas $WG_ADDR." >&2; exit 1; }

  # 2. Pare-feu : WireGuard en UDP public ; le site dev seulement depuis l'interface VPN.
  if ufw status 2>/dev/null | grep -q '^Status: active'; then
    ufw allow "$WG_PORT/udp" comment 'silicium dev wireguard' >/dev/null
    ufw allow in on "$WG_IF" to any port "$DEV_SITE_PORT" proto tcp comment 'silicium dev site via vpn' >/dev/null
  else
    echo "ufw inactif : aucune règle ajoutée. Vérifier le pare-feu à la main." >&2
  fi

fi # Full VPN installation; --caddy-only leaves interfaces and firewall untouched.

# 3. Migrate the dev hostname; retain the old VPN address for existing clients.
[[ -f "$CADDYFILE" ]] || { echo "Caddyfile absent : $CADDYFILE" >&2; exit 1; }
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
backup="$CADDYFILE.bak-vpn-$stamp"
cp -p "$CADDYFILE" "$backup"
echo "sauvegarde : $backup"

work="$(mktemp)"
trap 'rm -f "$work"' EXIT
tls_line="tls internal"
if [[ -s "$LE_LIVE_DIR/fullchain.pem" && -s "$LE_LIVE_DIR/privkey.pem" ]]; then
  caddy_owner="root"
  caddy_group="root"
  if id -u caddy >/dev/null 2>&1; then
    caddy_owner="caddy"
    caddy_group="caddy"
  fi
  install -d -o "$caddy_owner" -g "$caddy_group" -m 0750 /etc/caddy/certs "$CADDY_CERT_DIR"
  install -o "$caddy_owner" -g "$caddy_group" -m 0644 "$LE_LIVE_DIR/fullchain.pem" "$CADDY_CERT_DIR/fullchain.pem"
  install -o "$caddy_owner" -g "$caddy_group" -m 0600 "$LE_LIVE_DIR/privkey.pem" "$CADDY_CERT_DIR/privkey.pem"
  install -d -m 0755 "$(dirname "$DEPLOY_HOOK")"
  cat > "$DEPLOY_HOOK" <<HOOK
#!/usr/bin/env bash
set -euo pipefail
case "\${RENEWED_LINEAGE:-}" in
  "$LE_LIVE_DIR")
    install -d -o "$caddy_owner" -g "$caddy_group" -m 0750 /etc/caddy/certs "$CADDY_CERT_DIR"
    install -o "$caddy_owner" -g "$caddy_group" -m 0644 "$LE_LIVE_DIR/fullchain.pem" "$CADDY_CERT_DIR/fullchain.pem"
    install -o "$caddy_owner" -g "$caddy_group" -m 0600 "$LE_LIVE_DIR/privkey.pem" "$CADDY_CERT_DIR/privkey.pem"
    systemctl reload caddy
    ;;
esac
HOOK
  chmod 0755 "$DEPLOY_HOOK"
  tls_line="tls $CADDY_CERT_DIR/fullchain.pem $CADDY_CERT_DIR/privkey.pem"
elif awk -v domain="$DEV_DOMAIN" '
  $0 ~ "^[[:space:]]*(https://)?" domain "(:443)?[[:space:]]*\\{" { in_block=1; next }
  in_block && /^[[:space:]]*\}/ { exit !has_internal }
  in_block && /^[[:space:]]*tls[[:space:]]+internal/ { has_internal=1 }
  END { if (!in_block) exit 1 }
' "$CADDYFILE"; then
  tls_line="tls internal"
elif grep -Eq "^[[:space:]]*(https://)?${DEV_DOMAIN//./\\.}(:443)?[[:space:]]*\\{" "$CADDYFILE"; then
  # Preserve Caddy automatic ACME TLS if the existing dev block does not use tls internal.
  tls_line=""
fi

# Keep the legacy IP endpoint while older clients finish updating.
python3 "$script_dir/render-dev-caddy.py" "$CADDYFILE" --domain "$DEV_DOMAIN" --tls "$tls_line" > "$work"

if ! SIL_DOMAIN="$SIL_DOMAIN" caddy validate --config "$work" --adapter caddyfile >/dev/null 2>&1; then
  echo "Caddyfile proposé invalide : rien n'est changé (voir $work)." >&2
  trap - EXIT
  exit 1
fi
install -o root -g root -m 0644 "$work" "$CADDYFILE"
# Reload validates and switches configurations without restarting the shared proxy.
if ! systemctl reload caddy; then
  echo "Rechargement Caddy refusé : restauration de $backup" >&2
  cp -p "$backup" "$CADDYFILE"
  systemctl reload caddy || true
  exit 1
fi

# Verify the actual domain and TLS; a failed probe restores the previous configuration.
probe=(curl -fsS --retry 3 --retry-all-errors --retry-delay 1 --max-time 15 --resolve "$DEV_DOMAIN:443:$WG_ADDR")
if [[ "$tls_line" == "tls internal" ]]; then probe+=(--cacert "$CA_ROOT"); fi
if ! "${probe[@]}" "https://$DEV_DOMAIN/health" >/dev/null; then
  echo "Dev domain probe failed: restoring $backup" >&2
  cp -p "$backup" "$CADDYFILE"
  systemctl reload caddy || true
  exit 1
fi
# Install the matching restricted helper so subsequent CI checks probe the new domain.
install -o root -g root -m 0755 "$script_dir/../vps/silicium-deploy-helper.sh" /usr/local/sbin/silicium-deploy

# 4. Vérifications et données à transmettre (publiques : clé publique du serveur, état TLS).
ss -tlnp | grep -qE "(\*|0\.0\.0\.0|\[::\]|$WG_ADDR):$DEV_SITE_PORT" || { echo "Caddy n'écoute pas sur :$DEV_SITE_PORT" >&2; exit 1; }
echo "Site dev : https://$DEV_DOMAIN (VPN uniquement, DNS -> $WG_ADDR)"
echo "Clé publique du serveur : $(wg show "$WG_IF" public-key)"
echo "Endpoint : $DEV_PUBLIC_HOST:$WG_PORT"
echo "Ajouter un pair : sudo bash infra/vpn/manage-peer.sh add <nom> <clé publique>"
if [[ -s "$CADDY_CERT_DIR/fullchain.pem" ]]; then
  echo "Certificat TLS dev actif : $CADDY_CERT_DIR/fullchain.pem"
else
  echo "Certificat Let's Encrypt absent ($LE_LIVE_DIR) : mode tls internal temporaire." >&2
  echo "Pour activer TLS public via DNS-01 OVH :" >&2
  echo "  apt-get install -y python3-certbot-dns-ovh && certbot certonly --dns-ovh --dns-ovh-credentials /etc/letsencrypt/ovh.ini -d $DEV_DOMAIN" >&2
  echo "Puis relancer : sudo SIL_DOMAIN=$SIL_DOMAIN bash infra/vpn/install-server.sh" >&2
fi
echo "VPN_DEV_OK"
