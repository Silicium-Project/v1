#!/usr/bin/env bash
# Functional filesystem test: run ONLY in a disposable container with /wrapper.sh.
set -euo pipefail
[[ -f /run/.containerenv || -f /.dockerenv ]] || { echo 'Disposable container required.' >&2; exit 1; }
[[ "$(id -u)" -eq 0 && -f /wrapper.sh ]]
web=/opt/silicium-dev/web
mkdir -p "$web/downloads" "$web/assets" /tmp/test-bin /tmp/new-site/assets
printf 'original-installer' > "$web/downloads/installer.bin"
truncate -s 5368709120 "$web/downloads/installer.bin"
original="$(stat -c '%i %s' "$web/downloads/installer.bin")"
printf 'old index' > "$web/index.html"
printf 'new index' > /tmp/new-site/index.html
printf 'new asset' > /tmp/new-site/assets/app.js
tar -C /tmp/new-site -cf /tmp/new-site.tar index.html assets
cat > /tmp/test-bin/id <<'ID'
#!/bin/sh
echo silicium-deploy-dev
ID
cat > /tmp/test-bin/sudo <<'SUDO'
#!/bin/sh
test "$1" = -n
shift
exec "$@"
SUDO
cat > /usr/local/sbin/silicium-deploy <<'HELPER'
#!/bin/bash
set -euo pipefail
[[ "$*" == 'dev web' ]]
touch /tmp/helper-called
web=/opt/silicium-dev/web
[[ ! -e "$web/downloads" ]] || rm -r -- "$web/downloads"
[[ ! -e "$web/assets" ]] || rm -r -- "$web/assets"
[[ "${MOCK_WEB_FAIL:-0}" != 1 ]] || exit 1
tar -C "$web" -xf -
HELPER
chmod +x /tmp/test-bin/id /tmp/test-bin/sudo /usr/local/sbin/silicium-deploy
export PATH="/tmp/test-bin:$PATH"
check_installer() {
  [[ "$(stat -c '%i %s' "$web/downloads/installer.bin")" == "$original" ]]
  [[ "$(head -c 18 "$web/downloads/installer.bin")" == original-installer ]]
}
bash /wrapper.sh < /tmp/new-site.tar
check_installer
[[ "$(cat "$web/index.html")" == 'new index' && -f "$web/assets/app.js" ]]
if MOCK_WEB_FAIL=1 bash /wrapper.sh < /tmp/new-site.tar; then echo 'Failure was hidden.' >&2; exit 1; fi
check_installer
mv "$web/downloads" "$web/.governance-preserved-downloads"
bash /wrapper.sh < /tmp/new-site.tar
check_installer
mkdir "$web/.governance-preserved-downloads"
printf 'other installer' > "$web/.governance-preserved-downloads/other.bin"
rm -- /tmp/helper-called
if bash /wrapper.sh < /tmp/new-site.tar; then echo 'Conflicting directories were overwritten.' >&2; exit 1; fi
check_installer
[[ -f "$web/.governance-preserved-downloads/other.bin" && ! -e /tmp/helper-called ]]
echo 'PASS: 5 GiB installer inode/content preserved on success, failure and interrupted recovery; conflicts leave both copies untouched.'
