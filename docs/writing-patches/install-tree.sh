#!/bin/bash
set -euo pipefail

echo "Installing the tree directory listing tool…"
apt-get update
apt-get install -y tree
