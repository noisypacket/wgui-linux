![WireGuard GUI screenshot](Wgui.png)

WireGuard GUI - installation

The supplied setup script now performs the permission and launcher setup.

1. Keep these files together in the same folder:
   - wgui.py
   - setup-wireguard-gui.sh

2. Open a terminal in that folder and run:

   sh setup-wireguard-gui.sh

3. Enter your administrator password when requested.

4. Log out and back in, or restart the computer. This is required before the
   new wireguard group membership is available to desktop applications.

5. Start "WireGuard GUI" from the application menu or the desktop shortcut.

The setup script is safe to run again. It:
   - checks that WireGuard, Python GTK, and PolicyKit are available;
   - adds the desktop user to the wireguard group;
   - secures /etc/wireguard as root:wireguard with mode 750;
   - installs and validates /etc/sudoers.d/wg-gui;
   - creates a command-line launcher and an application-menu entry;
   - creates a desktop shortcut when a Desktop folder exists.

If prerequisites are missing on Ubuntu, Debian, or Linux Mint, run:

   sudo apt install wireguard-tools python3-gi gir1.2-gtk-3.0 policykit-1

Then run the setup script again.

Security note:
The old passwordless sudo rules for tee and rm are no longer needed. Tunnel
configuration editing continues to use PolicyKit and may show an administrator
authentication prompt.
