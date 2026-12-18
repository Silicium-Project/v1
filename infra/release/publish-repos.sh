#!/usr/bin/env bash
# Publishes the DNF and APT repositories of one environment: filters server packages strictly to
# the target package (`silicium` in prod, `silicium-dev` in dev), adds the new ones, regenerates
# signed metadata and the `.repo` definition, and uploads the result.
#
# Usage (CI, after the packages are downloaded): SIL_ENV=prod|dev RELEASE_KEY_FPR=<fingerprint> \
#   GPG_PASSPHRASE=<optional> infra/release/publish-repos.sh <user@host> <dossier des paquets>
#
# The release key must already be imported in the GPG keyring (the workflow does it).
set -euo pipefail

host="${1:?usage : publish-repos.sh user@host dossier-des-paquets}"
packages="${2:?dossier des paquets manquant}"
fpr="${RELEASE_KEY_FPR:?RELEASE_KEY_FPR absent (empreinte de la clé de release)}"

case "${SIL_ENV:-prod}" in
  prod)
    remote_root="/opt/silicium/web/download"
    expected_pkg="silicium"
    repo_file="silicium.repo"
    repo_name="Silicium"
    base_url="https://siliciumlabs.org/download"
    ;;
  dev)
    remote_root="/opt/silicium-dev/web/download"
    expected_pkg="silicium-dev"
    repo_file="silicium-dev.repo"
    repo_name="Silicium (dev)"
    base_url="https://dev.siliciumlabs.org/download"
    ;;
  *) echo "SIL_ENV inconnu : ${SIL_ENV}" >&2; exit 1 ;;
esac

key="${SIL_SSH_KEY:?SIL_SSH_KEY absent}"
known="${SIL_SSH_KNOWN_HOSTS:?SIL_SSH_KNOWN_HOSTS absent}"
ssh_opts=(-o BatchMode=yes -o ConnectTimeout=15 -o StrictHostKeyChecking=yes -i "$key" -o "UserKnownHostsFile=$known")

work="$(mktemp -d)"
# Le dossier de travail est envoyé tel quel (tar) puis extrait en root sur le serveur : son mode doit
# être 755. mktemp le crée en 700, et la racine web download/ devenait root:700 : l'API ne lisait plus les dépôts.
chmod 755 "$work"
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/dnf/Packages" "$work/apt/pool/main/s" "$work/apt/dists/stable/main/binary-amd64"

# 1. Current repositories from the server (read-only through deploy helper).
ssh "${ssh_opts[@]}" "$host" "sudo /usr/local/sbin/silicium-deploy $SIL_ENV repos-get" | tar -C "$work" -xf -

# 2. Purge any cross-channel leftovers from previous polluted runs before adding new artifacts.
shopt -s nullglob
for rpm in "$work/dnf/Packages"/*.rpm; do
  name="$(rpm -qp --queryformat '%{NAME}' "$rpm" 2>/dev/null || true)"
  if [ "$name" != "$expected_pkg" ]; then
    rm -f "$rpm"
  fi
done
for dir in "$work/apt/pool/main/s"/*; do
  if [ "$(basename "$dir")" != "$expected_pkg" ]; then
    rm -rf "$dir"
  fi
done

# 3. Validate and add new packages strictly matching this channel.
rpms=("$packages"/*.rpm); debs=("$packages"/*.deb)
(( ${#rpms[@]} + ${#debs[@]} > 0 )) || { echo "aucun paquet dans $packages" >&2; exit 1; }
for rpm in "${rpms[@]}"; do
  name="$(rpm -qp --queryformat '%{NAME}' "$rpm")"
  [ "$name" = "$expected_pkg" ] || { echo "refus RPM inter-canal : $rpm ($name != $expected_pkg)" >&2; exit 1; }
  cp -f "$rpm" "$work/dnf/Packages/"
done
for deb in "${debs[@]}"; do
  name="$(dpkg-deb -f "$deb" Package)"
  [ "$name" = "$expected_pkg" ] || { echo "refus DEB inter-canal : $deb ($name != $expected_pkg)" >&2; exit 1; }
  mkdir -p "$work/apt/pool/main/s/$name"
  cp -f "$deb" "$work/apt/pool/main/s/$name/"
done
shopt -u nullglob

# 4. Channel .repo definition (download/<repo_file>).
cat > "$work/$repo_file" <<EOF
[$expected_pkg]
name=$repo_name
baseurl=$base_url/dnf/
enabled=1
gpgcheck=0
repo_gpgcheck=1
metadata_expire=300
gpgkey=$base_url/silicium-release.asc
EOF

# 5. DNF metadata, signed (repomd.xml.asc).
rm -rf "$work/dnf/repodata"
createrepo_c --quiet "$work/dnf"
gpg --batch --yes --pinentry-mode loopback ${GPG_PASSPHRASE:+--passphrase "$GPG_PASSPHRASE"} \
  --local-user "$fpr" --detach-sign --armor -o "$work/dnf/repodata/repomd.xml.asc" "$work/dnf/repodata/repomd.xml"

# 6. APT indexes, signed (Release.gpg and InRelease).
(
  cd "$work/apt"
  apt-ftparchive packages pool > dists/stable/main/binary-amd64/Packages
  gzip -kf dists/stable/main/binary-amd64/Packages
  tmp_release="$(mktemp)"
  apt-ftparchive \
    -o "APT::FTPArchive::Release::Origin=Silicium" \
    -o "APT::FTPArchive::Release::Label=$repo_name" \
    -o "APT::FTPArchive::Release::Suite=stable" \
    -o "APT::FTPArchive::Release::Codename=stable" \
    -o "APT::FTPArchive::Release::Architectures=amd64" \
    -o "APT::FTPArchive::Release::Components=main" \
    release dists/stable > "$tmp_release"
  mv -f "$tmp_release" dists/stable/Release
  chmod 644 dists/stable/Release
  gpg --batch --yes --pinentry-mode loopback ${GPG_PASSPHRASE:+--passphrase "$GPG_PASSPHRASE"} \
    --local-user "$fpr" --detach-sign --armor -o dists/stable/Release.gpg dists/stable/Release
  gpg --batch --yes --pinentry-mode loopback ${GPG_PASSPHRASE:+--passphrase "$GPG_PASSPHRASE"} \
    --local-user "$fpr" --clearsign -o dists/stable/InRelease dists/stable/Release
)

# 7. Public key served next to the repositories.
gpg --batch --armor --export "$fpr" > "$work/silicium-release.asc"

# 8. Checks before upload: signatures verify, Release metadata is valid, and no cross-channel package leaked.
gpg --batch --verify "$work/dnf/repodata/repomd.xml.asc" "$work/dnf/repodata/repomd.xml"
gpg --batch --verify "$work/apt/dists/stable/Release.gpg" "$work/apt/dists/stable/Release"
gpg --batch --verify "$work/apt/dists/stable/InRelease"
grep -Fxq "Suite: stable" "$work/apt/dists/stable/Release"
grep -Fxq "Codename: stable" "$work/apt/dists/stable/Release"
grep -Fxq "Architectures: amd64" "$work/apt/dists/stable/Release"
grep -Fxq "Components: main" "$work/apt/dists/stable/Release"
if grep -qE '[[:space:]]Release$' "$work/apt/dists/stable/Release"; then
  echo "entrée Release parasite détectée dans dists/stable/Release" >&2
  exit 1
fi
other_pkg="silicium-dev"
if [ "$expected_pkg" = "silicium-dev" ]; then other_pkg="silicium"; fi
if grep -q "^Package: $other_pkg\$" "$work/apt/dists/stable/main/binary-amd64/Packages"; then
  echo "fuite détectée dans l'index APT : $other_pkg présent sur $SIL_ENV" >&2
  exit 1
fi
tmp_primary="$(mktemp)"
gzip -dc "$work/dnf/repodata/"*-primary.xml.gz > "$tmp_primary"
if grep -Fq "<name>$other_pkg</name>" "$tmp_primary"; then
  rm -f "$tmp_primary"
  echo "fuite détectée dans l'index DNF : $other_pkg présent sur $SIL_ENV" >&2
  exit 1
fi
rm -f "$tmp_primary"

# 9. Upload through the helper.
if [ -n "${UPDATE_DIR:-}" ]; then
  mkdir -p "$work/update"
  cp -a "$UPDATE_DIR/." "$work/update/"
fi
chmod -R a+rX "$work"
tar -C "$work" -cf - . | ssh "${ssh_opts[@]}" "$host" "sudo /usr/local/sbin/silicium-deploy $SIL_ENV repos"
echo "dépôts publiés ($SIL_ENV) : $remote_root"
