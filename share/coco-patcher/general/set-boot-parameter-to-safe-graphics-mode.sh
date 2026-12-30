#!/bin/bash
set -euo pipefail

config=/etc/default/grub
# Only edit a single, literal assignment. Never evaluate the GRUB file as shell code.
mapfile -t entries < <(grep -nE '^[[:blank:]]*GRUB_CMDLINE_LINUX_DEFAULT=' "$config")
pattern="^[[:blank:]]*GRUB_CMDLINE_LINUX_DEFAULT=([\"'])([^\"'\$\`]*)\\1([[:blank:]]*(#.*)?)$"
if [[ ${#entries[@]} != 1 || -L $config || ! ${entries[0]#*:} =~ $pattern ]]; then
    echo "Error: Unrecognized GRUB settings. No changes made." >&2
    exit 1
fi
options=${BASH_REMATCH[2]}
backup=
if [[ ! " $options " =~ [[:space:]]nomodeset[[:space:]] ]]; then
    backup=$(mktemp "$config.XXXXXX")
    trap 'rm -f -- "$backup"' EXIT
    cp -p -- "$config" "$backup"
    line=${entries[0]%%:*}
    sed -i -E "${line}s/^([^=]+=([\"'])[^\"']*)\\2/\\1${options:+ }nomodeset\\2/" "$config"
fi
if ! update-grub; then
    echo "Error: update-grub failed to regenerate the boot menu." >&2
    if [[ -n $backup ]]; then
        trap - EXIT
        mv -- "$backup" "$config"
        echo "Error: Restored the original GRUB settings." >&2
    fi
    exit 1
fi
