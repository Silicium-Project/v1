#!/usr/bin/env bash
# Helper root du déploiement, installé en /usr/local/sbin/silicium-deploy par install-deploy-helper.sh.
# C'est le seul point privilégié des comptes de déploiement. sudoers n'autorise qu'une forme :
#   silicium-deploy-<env> ALL=(root) NOPASSWD: /usr/local/sbin/silicium-deploy <env> *
# Les contenus arrivent sur stdin (binaires, archives) : le helper ne lit jamais un chemin fourni par
# l'appelant, donc pas de lien symbolique à suivre. Chaque nom est validé par liste blanche.
# Les unités systemd ne viennent jamais de l'appelant : le helper part des modèles que root a installés
# dans /usr/local/lib/silicium-deploy, et l'appelant ne donne que la version affichée par le nœud.
#
# Usage :
#   silicium-deploy <prod|dev> bin <nom>            < binaire
#   silicium-deploy <prod|dev> units                empreintes des modèles d'unités installés
#   silicium-deploy <prod|dev> unit <silicium-api|silicium-node> [version]
#   silicium-deploy <prod|dev> restart
#   silicium-deploy <prod|dev> web                  < archive tar du site
#   silicium-deploy <prod|dev> repos                < archive tar des dépôts (relative à download/)
#   silicium-deploy <prod|dev> repos-get            > archive tar des paquets existants
#   silicium-deploy <prod|dev> probe <chemin>       contrôle HTTPS du site de l'environnement
set -euo pipefail

usage() {
  echo "usage : silicium-deploy <prod|dev> bin|units|unit|restart|web|repos|repos-get|probe [argument]" >&2
  exit 2
}

[[ "$(id -u)" -eq 0 ]] || { echo "silicium-deploy : lancer par sudo." >&2; exit 1; }

env_name="${1:-}"
action="${2:-}"
arg="${3:-}"
version="${4:-unknown}"

case "$env_name" in
  prod) sfx=""; base="https://siliciumlabs.org"; ca=""; le_cert="" ;;
  dev) sfx="-dev"; base="https://dev.siliciumlabs.org"
       le_cert="/etc/caddy/certs/dev.siliciumlabs.org/fullchain.pem"
       ca=/var/lib/caddy/.local/share/caddy/pki/authorities/local/root.crt ;;
  *) usage ;;
esac
opt="/opt/silicium$sfx"
web="$opt/web"
download="$web/download"
unit_models=/usr/local/lib/silicium-deploy
unit_dir=/etc/systemd/system

case "$action" in
  bin)
    case "$arg" in
      silicium-api|silicium-node|sil-sandbox-launch|sil-raytracer-block|sil-pdf-block.wasm|libonnxruntime.so) ;;
      *) echo "binaire refusé : $arg" >&2; exit 2 ;;
    esac
    install -d -m 0755 "$opt/bin"
    tmp="$opt/bin/.$arg.new"
    cat > "$tmp"
    chmod 0755 "$tmp"
    mv -f "$tmp" "$opt/bin/$arg"
    echo "ok binaire $env_name $arg"
    ;;
  units)
    for name in silicium-api.service silicium-node.service silicium-api-dev.conf silicium-node-dev.conf; do
      sum="$(sha256sum < "$unit_models/$name")"
      echo "${sum%% *} $name"
    done
    ;;
  unit)
    case "$arg" in
      silicium-api|silicium-node) ;;
      *) echo "unité refusée : $arg" >&2; exit 2 ;;
    esac
    [[ "$version" =~ ^([0-9]+\.[0-9]+\.[0-9]+|unknown)$ ]] || { echo "version refusée" >&2; exit 2; }
    [[ -f "$unit_models/$arg.service" ]] || { echo "modèle d'unité absent : $arg (install-deploy-helper.sh)" >&2; exit 1; }
    tmp="$(mktemp "$unit_dir/.silicium-unit.XXXXXX")"
    trap 'rm -f "$tmp"' EXIT
    {
      sed -e "s#/opt/silicium/#$opt/#g; s#/etc/silicium/#/etc/silicium$sfx/#g; s#/var/lib/silicium/#/var/lib/silicium$sfx/#g" \
        -e "s/^Environment=SIL_APP_VERSION=.*/Environment=SIL_APP_VERSION=$version/" "$unit_models/$arg.service"
      if [[ "$env_name" == dev ]]; then
        echo
        cat "$unit_models/$arg-dev.conf"
      fi
    } > "$tmp"
    chmod 0644 "$tmp"
    mv -f "$tmp" "$unit_dir/$arg$sfx.service"
    echo "ok unité $env_name $arg$sfx.service"
    ;;
  restart)
    systemctl daemon-reload
    systemctl try-restart "silicium-node$sfx.service" "silicium-api$sfx.service"
    echo "ok redémarrage $env_name"
    ;;
  web)
    install -d -m 0755 "$web"
    # Purge old hashed assets and previous release installers (`downloads/`), leaving `download/`
    # (APT/DNF repos, models, updates) untouched.
    rm -rf "$web/downloads" "$web/assets"
    # Modes et propriétaires du dossier de travail du CI ne doivent pas remplacer ceux du serveur (un dossier
    # 0700 cassait le téléchargement).
    tar -C "$web" --no-same-owner --no-same-permissions -xf -
    echo "ok site $env_name"
    ;;
  repos)
    install -d -o root -g root -m 0755 "$download"
    # Replace repository metadata and update manifests cleanly so deleted/filtered packages disappear.
    rm -rf "$download/dnf/repodata" "$download/apt/dists" "$download/update"
    rm -f "$download/silicium-prod.repo"
    if [[ "$env_name" == "dev" ]]; then
      rm -f "$download/silicium.repo"
      find "$download/dnf/Packages" -maxdepth 1 -type f -name '*.rpm' ! -name 'silicium-dev-*' -delete 2>/dev/null || true
      rm -rf "$download/apt/pool/main/s/silicium"
    else
      rm -f "$download/silicium-dev.repo"
      find "$download/dnf/Packages" -maxdepth 1 -type f -name 'silicium-dev-*' -delete 2>/dev/null || true
      rm -rf "$download/apt/pool/main/s/silicium-dev"
    fi
    tar -C "$download" --no-same-owner --no-same-permissions -xf -
    chmod -R a+rX "$download"
    echo "ok dépôts $env_name"
    ;;
  repos-get)
    install -d -m 0755 "$download"
    tar -C "$download" -cf - --ignore-failed-read dnf/Packages apt/pool
    ;;
  probe)
    [[ "$arg" =~ ^/[A-Za-z0-9._/-]*$ ]] || { echo "chemin refusé : $arg" >&2; exit 2; }
    resolve_args=()
    if [[ "$env_name" == "dev" ]]; then
      resolve_args=(--resolve "dev.siliciumlabs.org:443:10.77.0.1")
    fi
    if [[ -n "$le_cert" && -s "$le_cert" ]]; then
      curl -fsS --max-time 20 "${resolve_args[@]}" "$base$arg" > /dev/null
    elif curl -fsS --max-time 20 "${resolve_args[@]}" "$base$arg" > /dev/null 2>/dev/null; then
      :
    elif [[ -n "$ca" && -s "$ca" ]]; then
      curl -fsS --max-time 20 "${resolve_args[@]}" --cacert "$ca" "$base$arg" > /dev/null
    else
      curl -fsS --max-time 20 "${resolve_args[@]}" "$base$arg" > /dev/null
    fi
    echo "ok $base$arg"
    ;;
  *)
    usage
    ;;
esac
