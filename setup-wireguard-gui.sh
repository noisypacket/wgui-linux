#!/bin/sh
set -eu

APP_NAME="WireGuard GUI"
SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)"
APP_FILE="$SCRIPT_DIR/wgui.py"
SUDOERS_FILE="/etc/sudoers.d/wg-gui"
sudoers_tmp=""
runner_tmp=""
desktop_tmp=""

cleanup() {
    [ -z "$sudoers_tmp" ] || rm -f -- "$sudoers_tmp"
    [ -z "$runner_tmp" ] || rm -f -- "$runner_tmp"
    [ -z "$desktop_tmp" ] || rm -f -- "$desktop_tmp"
}
trap cleanup EXIT HUP INT TERM

fail() {
    printf 'Error: %s\n' "$*" >&2
    exit 1
}

run_root() {
    if [ "$(id -u)" -eq 0 ]; then
        "$@"
    else
        sudo "$@"
    fi
}

add_missing() {
    case " $missing " in
        *" $1 "*) ;;
        *) missing="${missing}${missing:+ }$1" ;;
    esac
}

[ -f "$APP_FILE" ] || fail "wgui.py must be in the same folder as this setup script."

if [ "$(id -u)" -eq 0 ]; then
    if [ -z "${SUDO_USER:-}" ] || [ "$SUDO_USER" = "root" ]; then
        fail "Run this script as your normal desktop user, not from a root login."
    fi
    TARGET_USER="$SUDO_USER"
else
    TARGET_USER="$(id -un)"
    command -v sudo >/dev/null 2>&1 || fail "sudo is required."
    printf 'Administrator access is needed to configure WireGuard.\n'
    sudo -v
fi

command -v getent >/dev/null 2>&1 || fail "getent is required."
TARGET_HOME="$(getent passwd "$TARGET_USER" | cut -d: -f6)"
[ -n "$TARGET_HOME" ] && [ -d "$TARGET_HOME" ] || \
    fail "Could not find the home folder for $TARGET_USER."
TARGET_GROUP="$(id -gn "$TARGET_USER")"

missing=""
[ -x /usr/bin/wg ] || add_missing wireguard-tools
[ -x /usr/bin/wg-quick ] || add_missing wireguard-tools
command -v pkexec >/dev/null 2>&1 || add_missing policykit-1
if command -v python3 >/dev/null 2>&1; then
    if ! python3 -c \
        'import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk' \
        >/dev/null 2>&1; then
        add_missing python3-gi
        add_missing gir1.2-gtk-3.0
    fi
else
    add_missing python3
fi

if [ -n "$missing" ]; then
    printf 'Missing prerequisite(s): %s\n' "$missing" >&2
    printf 'On Ubuntu, Debian, or Linux Mint, install them with:\n' >&2
    printf '  sudo apt install wireguard-tools python3-gi gir1.2-gtk-3.0 policykit-1\n' >&2
    exit 1
fi

printf 'Configuring WireGuard access for %s...\n' "$TARGET_USER"
run_root groupadd -f wireguard
run_root install -d -o root -g wireguard -m 0750 /etc/wireguard
run_root usermod -aG wireguard "$TARGET_USER"

sudoers_tmp="$(mktemp)"
printf '%s\n' \
    '%wireguard ALL=(root) NOPASSWD: /usr/bin/wg show all dump' \
    '%wireguard ALL=(root) NOPASSWD: /usr/bin/wg-quick' \
    > "$sudoers_tmp"
run_root visudo -cf "$sudoers_tmp" >/dev/null
run_root install -o root -g root -m 0440 "$sudoers_tmp" "$SUDOERS_FILE"

bin_dir="$TARGET_HOME/.local/bin"
applications_dir="$TARGET_HOME/.local/share/applications"
runner="$bin_dir/wireguard-gui"
desktop_entry="$applications_dir/wireguard-gui.desktop"

case "$APP_FILE" in
    *"'"*) fail "The app folder path cannot contain a single quote." ;;
esac

runner_tmp="$(mktemp)"
printf '#!/bin/sh\nexec python3 '\''%s'\''\n' "$APP_FILE" > "$runner_tmp"

desktop_tmp="$(mktemp)"
cat > "$desktop_tmp" <<EOF
[Desktop Entry]
Type=Application
Name=$APP_NAME
Comment=Manage WireGuard tunnels
Exec="$runner"
TryExec=$runner
Icon=network-vpn
Terminal=false
Categories=Network;Utility;
StartupNotify=true
EOF

if [ "$(id -u)" -eq 0 ]; then
    install -d -o "$TARGET_USER" -g "$TARGET_GROUP" -m 0755 "$bin_dir" "$applications_dir"
    install -o "$TARGET_USER" -g "$TARGET_GROUP" -m 0755 "$runner_tmp" "$runner"
    install -o "$TARGET_USER" -g "$TARGET_GROUP" -m 0755 "$desktop_tmp" "$desktop_entry"
else
    install -d -m 0755 "$bin_dir" "$applications_dir"
    install -m 0755 "$runner_tmp" "$runner"
    install -m 0755 "$desktop_tmp" "$desktop_entry"
fi

desktop_dir="$TARGET_HOME/Desktop"
if [ -d "$desktop_dir" ]; then
    desktop_shortcut="$desktop_dir/wireguard-gui.desktop"
    if [ "$(id -u)" -eq 0 ]; then
        install -o "$TARGET_USER" -g "$TARGET_GROUP" -m 0755 "$desktop_tmp" "$desktop_shortcut"
    else
        install -m 0755 "$desktop_tmp" "$desktop_shortcut"
    fi
    printf 'Desktop shortcut: %s\n' "$desktop_shortcut"
fi

printf '\n%s setup is complete.\n' "$APP_NAME"
printf 'Application launcher: %s\n' "$desktop_entry"
printf 'Command-line launcher: %s\n' "$runner"
printf '\nLog out and back in (or restart) before opening the app.\n'

