#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT_SRC="$SCRIPT_DIR/wacom-remap.py"
INSTALL_DIR="$HOME/.local/bin"
INSTALL_PATH="$INSTALL_DIR/wacom-remap"
SERVICE_NAME="wacom-remap"
UDEV_RULE="/etc/udev/rules.d/99-wacom-remap.rules"
SETUP_UDEV=false

for arg in "$@"; do
  case "$arg" in
  --udev) SETUP_UDEV=true ;;
  *)
    echo "Usage: $0 [--udev]" >&2
    echo "  --udev  Install udev rules and add user to 'input' group" >&2
    exit 1
    ;;
  esac
done

if [[ ! -f "$SCRIPT_SRC" ]]; then
  echo "Error: wacom-remap.py not found in $SCRIPT_DIR" >&2
  exit 1
fi

# --- Install python-evdev dependency ---
if command -v pacman &>/dev/null; then
  sudo pacman -S --needed --noconfirm python-evdev
fi

# --- Install the script ---
mkdir -p "$INSTALL_DIR"
cp "$SCRIPT_SRC" "$INSTALL_PATH"
chmod +x "$INSTALL_PATH"
echo "Installed $INSTALL_PATH"

# --- udev rules for input + uinput access (opt-in) ---
if [[ "$SETUP_UDEV" == true ]]; then
  echo "Setting up udev rules (requires sudo)..."
  sudo tee "$UDEV_RULE" >/dev/null <<'EOF'
# Allow 'input' group members to access input devices and uinput
KERNEL=="event*", SUBSYSTEM=="input", MODE="0660", GROUP="input"
KERNEL=="uinput", SUBSYSTEM=="misc", MODE="0660", GROUP="input"
EOF
  sudo udevadm control --reload-rules
  sudo udevadm trigger
  echo "Installed udev rules at $UDEV_RULE"

  if ! id -nG "$USER" | grep -qw input; then
    echo "Adding $USER to the 'input' group (requires sudo)..."
    sudo usermod -aG input "$USER"
    echo "You MUST log out and back in (or reboot) for group changes to take effect."
  fi
fi

# --- Install systemd user service ---
SERVICE_DIR="$HOME/.config/systemd/user"
mkdir -p "$SERVICE_DIR"

cat >"$SERVICE_DIR/$SERVICE_NAME.service" <<EOF
[Unit]
Description=Wacom pad button/ring remapper
ConditionPathIsDirectory=/dev/input

[Service]
Type=simple
ExecStart=$INSTALL_PATH
Restart=on-failure
RestartSec=3

[Install]
WantedBy=default.target
EOF
echo "Installed systemd user service"

# --- Enable and start ---
systemctl --user daemon-reload
systemctl --user enable "$SERVICE_NAME.service"
systemctl --user restart "$SERVICE_NAME.service"
echo "Service '$SERVICE_NAME' enabled and started."
echo ""
echo "Useful commands:"
echo "  systemctl --user status $SERVICE_NAME"
echo "  journalctl --user -u $SERVICE_NAME -f"
