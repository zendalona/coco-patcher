#!/bin/bash
set -euo pipefail

source /etc/os-release
case "$VERSION_CODENAME" in
    jammy|noble|resolute) ;;
    *) echo "Error: Unsupported Ubuntu release." >&2; exit 1 ;;
esac

echo "Configuring WineHQ for $VERSION_CODENAME…"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
base=https://dl.winehq.org/wine-builds
wget --https-only -O "$work/winehq.key" "$base/winehq.key"
gpg --batch --dearmor -o "$work/winehq-archive.key" "$work/winehq.key"
sources="winehq-$VERSION_CODENAME.sources"
wget --https-only -O "$work/$sources" "$base/ubuntu/dists/$VERSION_CODENAME/$sources"

dpkg --add-architecture i386
install -Dm644 "$work/winehq-archive.key" /etc/apt/keyrings/winehq-archive.key
install -m644 "$work/$sources" "/etc/apt/sources.list.d/$sources"
apt-get update
apt-get install --install-recommends -y winehq-stable
