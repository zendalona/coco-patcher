#!/bin/bash
set -euo pipefail

if ! grep -qsE 'ppa[.]launchpad(content)?[.]net/zendalona-ac/accessible-coconut/' \
        /etc/apt/sources.list /etc/apt/sources.list.d/*.list /etc/apt/sources.list.d/*.sources; then
    add-apt-repository -y --no-update ppa:zendalona-ac/accessible-coconut
fi
apt-get update
apt-get install -y libbraille-input sharada-braille-writer ibus-braille
