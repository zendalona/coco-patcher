#!/bin/bash
set -euo pipefail

config=/etc/default/grub
if ! grep -Eq '^GRUB_CMDLINE_LINUX_DEFAULT="[^"]*\bnomodeset\b' "$config"; then
    if ! grep -qx 'GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"' "$config"; then
        echo "Error: Unrecognized GRUB settings. No changes made." >&2
        exit 1
    fi
    sed -i '/^GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"$/s/"$/ nomodeset"/' "$config"
fi
update-grub
