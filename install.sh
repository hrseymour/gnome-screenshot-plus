#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "$(id -u)" -ne 0 ]; then
    echo 'Run: sudo ./install.sh' >&2
    exit 1
fi
# Install missing Ubuntu/Debian runtime dependencies only.
if ! command -v apt-get >/dev/null 2>&1; then
    echo 'This installer requires Ubuntu or a compatible Debian-based distribution.' >&2
    exit 1
fi
missing=''
for pkg in python3 python3-gi gir1.2-gtk-3.0 maim xdotool \
    xdg-desktop-portal-gnome gnome-screenshot libsecret-tools gnome-keyring; do
    if ! dpkg-query -W -f='${Status}\n' "$pkg" 2>/dev/null | grep -qx 'install ok installed'; then
        missing="$missing $pkg"
    fi
done
if [ -n "$missing" ]; then
    echo "Installing missing dependencies:$missing"
    apt-get update
    # Intentional word splitting: package names are fixed above.
    apt-get install -y $missing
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
