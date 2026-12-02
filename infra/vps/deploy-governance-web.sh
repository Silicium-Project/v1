#!/usr/bin/env bash
# Run as silicium-deploy-dev on the VPS; the qualified web tar arrives on stdin.
# Retain large existing installers in place, including through helper rollback.
set -euo pipefail
[[ "$(id -un)" == silicium-deploy-dev ]] || { echo 'Development deploy account required.' >&2; exit 1; }
web=/opt/silicium-dev/web
downloads="$web/downloads"
saved="$web/.governance-preserved-downloads"
exec 9>"$web/.governance-web.lock"
flock 9
exists() { [[ -e "$1" || -L "$1" ]]; }
# Recover an interrupted previous rename without deleting either directory.
if exists "$saved"; then
  if exists "$downloads"; then
    echo 'Both installer directories exist; refusing to overwrite either.' >&2
    exit 1
  fi
  mv -T -- "$saved" "$downloads"
fi
restore_installers() {
  status=$?
  trap - EXIT
  if exists "$saved"; then
    if exists "$downloads"; then
      echo 'Installer directory conflict; preserved copy retained.' >&2
      status=1
    else
      mv -T -- "$saved" "$downloads" || status=1
    fi
  fi
  exit "$status"
}
trap restore_installers EXIT
if exists "$downloads"; then mv -T -- "$downloads" "$saved"; fi
# The helper only replaces index/assets. The preserved sibling is untouched.
sudo -n /usr/local/sbin/silicium-deploy dev web
