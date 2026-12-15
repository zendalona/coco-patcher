#!/bin/bash
set -euo pipefail

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT

echo "Downloading TeamViewer…"
wget --https-only --timeout=30 --tries=3 -O "$work/package.deb" https://download.teamviewer.com/download/linux/teamviewer_amd64.deb
if [[ $(dpkg-deb -f "$work/package.deb" Package) != teamviewer ||
      $(dpkg-deb -f "$work/package.deb" Architecture) != amd64 ]]; then
    echo "Error: Unexpected TeamViewer package." >&2
    exit 1
fi

echo "Installing TeamViewer…"
apt-get install -y "$work/package.deb"
