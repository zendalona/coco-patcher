#!/usr/bin/env bash
#
# Script Name: install-linda.sh
# Description: Installs Nix (with flakes) and the Linda screen reader on
#              Accessible Coconut / Ubuntu Wayland desktops.
# Repository: https://github.com/getlinda/linda
# License: GPL-2.0-or-later
#
# Overridable environment variables:
#   LINDA_FLAKE         Flake reference to install (default: github:Mudb0y/linda).
#                       Pin it to a commit: LINDA_FLAKE=github:Mudb0y/linda/<commit-sha>
#   LINDA_INSTALL_KEYD  Set to 0 to skip the linda-keyd helper (default: 1).
#   LINDA_KEYD_URL      URL of the linda-keyd .deb.

set -euo pipefail

export DEBIAN_FRONTEND=noninteractive

LINDA_FLAKE="${LINDA_FLAKE:-github:Mudb0y/linda}"
LINDA_INSTALL_KEYD="${LINDA_INSTALL_KEYD:-1}"
# Accessible Coconut runs Wayland, where keyd is what lets Linda capture keys.
LINDA_KEYD_URL="${LINDA_KEYD_URL-https://github.com/getlinda/linda/releases/download/linda-keyd/linda-keyd_amd64.deb}"

NIX_INSTALL_URL="https://nixos.org/nix/install"
KEYD_DEB="/tmp/linda-keyd_amd64.deb"

warn() { printf 'Warning: %s\n' "$*" >&2; }
die() { printf 'Error: %s\n' "$*" >&2; exit 1; }
trap 'rm -f "${KEYD_DEB}"' EXIT

# 1. Root privileges and the target desktop user
[[ "${EUID}" -eq 0 ]] || die "This script must be run with root privileges (via sudo or pkexec)."

TARGET_USER="${SUDO_USER:-}"
if [[ -z "${TARGET_USER}" && -n "${PKEXEC_UID:-}" ]]; then
    TARGET_USER="$(id -nu "${PKEXEC_UID}")"
fi
[[ -n "${TARGET_USER}" && "${TARGET_USER}" != "root" ]] \
    || die "Could not determine the non-root desktop user. Run via sudo or pkexec from your user session."

TARGET_HOME="$(getent passwd "${TARGET_USER}" | cut -d: -f6)"
[[ -n "${TARGET_HOME}" && -d "${TARGET_HOME}" ]] \
    || die "Could not resolve the home directory of '${TARGET_USER}'."

# sudo keeps HOME=/root, so user-level commands need -H or Nix installs into root's
# profile and the desktop user never sees the result.
user_do() { sudo -H -u "${TARGET_USER}" "$@"; }

echo "=== Installing Linda Screen Reader for user: ${TARGET_USER} ==="

# 2. System dependencies
echo "[1/6] Installing system dependencies..."
apt-get update -qq
DEPS=(curl xz-utils ca-certificates at-spi2-core sudo)
# pipewire-audio exists only from Ubuntu 24.04; older bases need the individual pieces.
apt-get install -y --no-install-recommends "${DEPS[@]}" pipewire-audio \
    || apt-get install -y --no-install-recommends "${DEPS[@]}" pipewire pipewire-pulse wireplumber

if getent group brlapi >/dev/null; then
    usermod -aG brlapi "${TARGET_USER}"
else
    warn "No 'brlapi' group (brltty not installed); skipping Braille group setup."
fi

# 3. Nix package manager (multi-user daemon mode, official installer)
if [[ ! -d /nix ]]; then
    echo "[2/6] Installing Nix from ${NIX_INSTALL_URL}..."
    # Runs as the desktop user because the installer calls sudo itself to create /nix.
    # pipefail stops a failed download from piping an empty script into sh and
    # reporting success.
    user_do bash -o pipefail -c '
        curl --proto "=https" --tlsv1.2 -fL "$1" | sh -s -- --daemon --yes
    ' nix-install "${NIX_INSTALL_URL}" \
        || die "The Nix installer failed. See the output above."
else
    echo "[2/6] Nix is already installed. Skipping."
fi

# 4. nix-command and flakes, system-wide and for the target user
echo "[3/6] Enabling nix-command and flakes..."
mkdir -p /etc/nix
grep -q "experimental-features" /etc/nix/nix.conf 2>/dev/null \
    || echo "experimental-features = nix-command flakes" >> /etc/nix/nix.conf

# Written as the target user so the file is not owned by root.
user_do mkdir -p "${TARGET_HOME}/.config/nix"
grep -q "experimental-features" "${TARGET_HOME}/.config/nix/nix.conf" 2>/dev/null \
    || printf 'experimental-features = nix-command flakes\n' \
        | user_do tee -a "${TARGET_HOME}/.config/nix/nix.conf" >/dev/null

# 5. Linda, into the user's Nix profile
# Note: the upstream flake is currently hosted at github:Mudb0y/linda (referenced by
# getlinda/linda). Pin LINDA_FLAKE to a commit for a reproducible install.
echo "[4/6] Installing Linda from '${LINDA_FLAKE}' (this may take ~15-20 minutes on first run)..."
user_do bash -lc '
    set -e
    if [ -e /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh ]; then
        . /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh
    fi
    if [ -e "$HOME/.nix-profile/etc/profile.d/nix.sh" ]; then
        . "$HOME/.nix-profile/etc/profile.d/nix.sh"
    fi
    nix profile install "$1"
' linda-install "${LINDA_FLAKE}" \
    || die "Could not install Linda from '${LINDA_FLAKE}'."

# 6. Accessibility environment
# A Wayland session exports these from the systemd user manager, which reads
# ~/.config/environment.d; ~/.profile and ~/.xprofile are shell/X11 only.
echo "[5/6] Configuring accessibility environment..."
A11Y_ENV_FILE="${TARGET_HOME}/.config/environment.d/50-linda-a11y.conf"
user_do mkdir -p "$(dirname "${A11Y_ENV_FILE}")"
printf 'ACCESSIBILITY_ENABLED=1\nQT_LINUX_ACCESSIBILITY_ALWAYS_ON=1\n' \
    | user_do tee "${A11Y_ENV_FILE}" >/dev/null

# 7. linda-keyd, the key-capture helper a Wayland session needs
echo "[6/6] Installing the linda-keyd helper..."
if [[ "${LINDA_INSTALL_KEYD}" == "0" ]]; then
    echo "         LINDA_INSTALL_KEYD=0: skipping."
elif [[ "$(uname -m)" != "x86_64" ]]; then
    warn "linda-keyd is only packaged for amd64; skipping on $(uname -m)."
else
    curl --proto '=https' --tlsv1.2 -fsSL "${LINDA_KEYD_URL}" -o "${KEYD_DEB}" \
        || die "Could not download linda-keyd from ${LINDA_KEYD_URL}."

    apt-get install -y "${KEYD_DEB}" \
        || die "Could not install the linda-keyd package (it requires systemd, polkitd and a system D-Bus)."
fi

# 8. Confirm the profile landed in the user's home, not root's
LINDA_BIN="${TARGET_HOME}/.nix-profile/bin/linda"
[[ -x "${LINDA_BIN}" ]] \
    || die "Linda was installed but ${LINDA_BIN} does not exist. Check 'nix profile list' as ${TARGET_USER}."

echo "         Linda installed at ${LINDA_BIN}"
echo "=== Linda installation complete! ==="
echo "Log out and back in (to activate PipeWire, the brlapi group, the accessibility"
echo "environment and the Nix PATH), stop Orca, and run 'linda'."
exit 0
