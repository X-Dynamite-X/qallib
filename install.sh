#!/bin/sh
# Install from a copy of the source code: ./install.sh [shortcut], for example ./install.sh ctrl+alt+q
# Uninstall: ~/.local/bin/qallib --remove
cd "$(dirname "$0")" && exec python3 -B -m qallib --install "$@"
