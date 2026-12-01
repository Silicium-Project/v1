#!/usr/bin/env bash
set -euo pipefail
output="${1:?usage: build-client-bundles.sh <output directory>}"
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$output"
output="$(cd "$output" && pwd)"
for os in linux darwin windows; do
  for arch in amd64 arm64; do
    name="silicium-dev-vpn-$os-$arch"
    dir="$output/$name"
    [[ ! -e "$dir" ]] || { echo "Already exists: $dir" >&2; exit 1; }
    mkdir -p "$dir"
    extension=''
    [[ "$os" != windows ]] || extension=.exe
    (cd "$script_dir/windows" && GOOS="$os" GOARCH="$arch" CGO_ENABLED=0 go build -buildvcs=false -trimpath -ldflags='-s -w' -o "$dir/dns-relay$extension" .)
    cp "$script_dir/README.md" "$dir/README.md"
    case "$os" in
      linux)
        mkdir "$dir/linux"
        cp "$script_dir/linux/install-client.sh" "$dir/linux/"
        cp "$script_dir/wgquick_config.py" "$dir/"
        ;;
      darwin)
        mkdir "$dir/macos"
        cp "$script_dir/macos/"*.sh "$dir/macos/"
        ;;
      windows)
        mkdir "$dir/windows"
        cp "$script_dir/windows/"*.ps1 "$script_dir/windows/README.md" "$dir/windows/"
        ;;
    esac
    (cd "$dir" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
    tar -czf "$output/$name.tar.gz" -C "$output" "$name"
  done
done
(cd "$output" && sha256sum silicium-dev-vpn-*.tar.gz > SHA256SUMS)
