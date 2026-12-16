#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "$(id -u)" -ne 0 ]; then
    echo 'Run: sudo ./install.sh' >&2
    exit 1
fi
install -Dm755 screenshot-clone.py /usr/local/bin/screenshot-plus
install -Dm644 gnome-screenshot-plus.svg /usr/local/share/icons/hicolor/scalable/apps/gnome-screenshot-plus.svg
install -Dm644 gnome-screenshot-plus.desktop /usr/local/share/applications/gnome-screenshot-plus.desktop
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database /usr/local/share/applications || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t /usr/local/share/icons/hicolor || true
fi
printf '%s\n' 'Installed GNOME Screenshot Plus. Run screenshot-plus or open it from your application menu.'
