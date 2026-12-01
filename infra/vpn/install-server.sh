#!/usr/bin/env bash
# Met en place le VPN WireGuard du site de dev (canal dev uniquement).
# Caddy sert DEV_DOMAIN (dev.siliciumlabs.org -> 10.77.0.1) sur :443 en coupant toute IP hors
# du VPN WireGuard (10.77.0.0/24) et du serveur local. TLS utilise le certificat Let's Encrypt
# issu par certbot DNS-01 (/etc/letsencrypt/live/$DEV_DOMAIN), ou tls internal tant qu'il est absent.
#
# Usage, sur le VPS, en root :  sudo SIL_DOMAIN=<domaine de prod> bash install-server.sh
# Idempotent. Sauvegarde le Caddyfile avant toute modification et ne le remplace que si Caddy le valide.
set -euo pipefail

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

# DNS privé : aucune modification du DNS public ou des postes clients.
WG_IF="$WG_IF" WG_ADDR="$WG_ADDR" DEV_DOMAIN="$DEV_DOMAIN" bash "$(dirname -- "${BASH_SOURCE[0]}")/install-dns.sh"

# 2. Pare-feu : WireGuard en UDP public ; le site dev seulement depuis l'interface VPN.
if ufw status 2>/dev/null | grep -q '^Status: active'; then
  ufw allow "$WG_PORT/udp" comment 'silicium dev wireguard' >/dev/null
  ufw allow in on "$WG_IF" to any port "$DEV_SITE_PORT" proto tcp comment 'silicium dev site via vpn' >/dev/null
else
  echo "ufw inactif : aucune règle ajoutée. Vérifier le pare-feu à la main." >&2
fi

# 3. Caddy : le bloc dev public est remplacé par le bloc VPN. Le reste (prod) reste tel quel.
[[ -f "$CADDYFILE" ]] || { echo "Caddyfile absent : $CADDYFILE" >&2; exit 1; }
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
backup="$CADDYFILE.bak-vpn-$stamp"
cp -p "$CADDYFILE" "$backup"
echo "sauvegarde : $backup"

work="$(mktemp)"
trap 'rm -f "$work"' EXIT
# Retire l'ancien bloc public du dev et tout bloc VPN/domaine précédent, puis écrit le bloc dev (VPN uniquement).
awk -v host="$DEV_PUBLIC_HOST" -v old_vpn="https://$WG_ADDR:8443 {" -v domain="$DEV_DOMAIN" '
  $0 == host " {" || $0 == old_vpn || $0 == domain " {" || $0 == "https://" domain " {" { skip = 1; next }
  /^# Site DEV/ { next }
  skip { if ($0 == "}") skip = 0; next }
  { print }
' "$CADDYFILE" > "$work"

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
fi

cat >> "$work" <<CADDY

# Site DEV : $DEV_DOMAIN (-> $WG_ADDR), joignable seulement depuis le VPN WireGuard ($WG_NET).
$DEV_DOMAIN {
	@outside {
		not remote_ip $WG_NET 127.0.0.1 ::1
	}
	abort @outside
	$tls_line
	encode zstd gzip
	# Adresse réelle du client pour les limites de débit de l'API (header_up remplace la valeur du client).
	reverse_proxy 127.0.0.1:$DEV_API_PORT {
		header_up X-Real-IP {remote_host}
	}
	header {
		Strict-Transport-Security "max-age=31536000"
		-Server
	}
}
CADDY

if ! SIL_DOMAIN="$SIL_DOMAIN" caddy validate --config "$work" --adapter caddyfile >/dev/null 2>&1; then
  echo "Caddyfile proposé invalide : rien n'est changé (voir $work)." >&2
  trap - EXIT
  exit 1
fi
install -o root -g root -m 0644 "$work" "$CADDYFILE"
# Redémarrage (pas rechargement) : libère l'ancien port 8443 si présent. Coupure brève de la prod.
if ! systemctl restart caddy; then
  echo "Redémarrage Caddy refusé : restauration de $backup" >&2
  cp -p "$backup" "$CADDYFILE"
  systemctl restart caddy || true
  exit 1
fi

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
