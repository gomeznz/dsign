#!/bin/bash
# dsign installer for Raspberry Pi OS Lite (64-bit).
# Run as your normal user from inside this folder:   ./install.sh
set -e

DIR="$(cd "$(dirname "$0")" && pwd)"
USER_NAME="$(id -un)"
if [ "$USER_NAME" = "root" ]; then
  echo "Run this as your normal user (not with sudo): ./install.sh"
  exit 1
fi

echo "== Installing packages (this takes a few minutes on a Pi 3B) =="
sudo apt-get update
if apt-cache policy chromium 2>/dev/null | grep -q 'Candidate: [0-9]'; then
  CHROMIUM_PKG=chromium
else
  CHROMIUM_PKG=chromium-browser
fi
sudo apt-get install -y --no-install-recommends \
  python3-flask python3-waitress cage "$CHROMIUM_PKG" curl \
  fonts-noto-core fonts-noto-color-emoji fonts-dejavu-core

echo "== Installing the signage service =="
# Remove the service from before the project was renamed, if present.
if [ -f /etc/systemd/system/asi-signage.service ]; then
  sudo systemctl disable --now asi-signage.service || true
  sudo rm -f /etc/systemd/system/asi-signage.service
fi
sudo tee /etc/systemd/system/dsign.service >/dev/null <<EOF
[Unit]
Description=dsign server
After=network.target

[Service]
User=$USER_NAME
WorkingDirectory=$DIR
Environment=PORT=80
AmbientCapabilities=CAP_NET_BIND_SERVICE
ExecStart=/usr/bin/python3 $DIR/app.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now dsign.service

echo "== Setting the screen to start the player at boot =="
chmod +x "$DIR/kiosk.sh"
sudo raspi-config nonint do_boot_behaviour B2   # boot to console, logged in
PROFILE="$HOME/.bash_profile"
if ! grep -q "$DIR/kiosk.sh" "$PROFILE" 2>/dev/null; then
  cat >>"$PROFILE" <<EOF

# dsign kiosk: start the full-screen player on the HDMI screen
if [ -z "\$WAYLAND_DISPLAY" ] && [ "\$(tty)" = "/dev/tty1" ]; then
  exec cage -s -- "$DIR/kiosk.sh"
fi
EOF
fi

IP="$(hostname -I | awk '{print $1}')"
echo
echo "Done. Reboot to start the screen:   sudo reboot"
echo "Then open the admin page from another computer:"
echo "   http://$IP/admin    or    http://$(hostname).local/admin"
