#!/bin/bash
set -euo pipefail

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT

echo "Downloading Google Chrome…"
wget --https-only --timeout=30 --tries=3 -O "$work/package.deb" https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb
if [[ $(dpkg-deb -f "$work/package.deb" Package) != google-chrome-stable ||
      $(dpkg-deb -f "$work/package.deb" Architecture) != amd64 ]]; then
    echo "Error: Unexpected Google Chrome package." >&2
    exit 1
fi

echo "Installing Google Chrome…"
apt-get update
apt-get install -y "$work/package.deb"
