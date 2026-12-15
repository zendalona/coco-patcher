#!/bin/bash
set -euo pipefail

target="$HOME/.local/opt/coco-telegram"
mkdir -p "$target"
work=$(mktemp -d "$target/.install.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT

echo "Downloading Telegram Desktop…"
wget --https-only --timeout=30 --tries=3 --progress=dot:mega \
    -O "$work/telegram.tar.xz" https://telegram.org/dl/desktop/linux
tar -xJf "$work/telegram.tar.xz" -C "$work" Telegram/Telegram Telegram/Updater

for file in "$work/Telegram/"{Telegram,Updater}; do
    [[ -f "$file" && ! -L "$file" && -s "$file" ]] || exit 1
    chmod 755 "$file"
done
mv -f "$work/Telegram/Updater" "$work/Telegram/Telegram" "$target/"

echo "Starting Telegram Desktop…"
setsid -f "$target/Telegram" </dev/null >/dev/null 2>&1
