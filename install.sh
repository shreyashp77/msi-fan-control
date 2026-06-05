#!/usr/bin/env bash
set -euo pipefail

echo "==> Installing msif (MSI Fan Control)..."

# 1. Install the pipx package
pipx install "$(dirname "$0")" --force

# 2. Install udev rule for group-writable sysfs files
echo "==> Installing udev rule..."
sudo install -m 644 99-msi-ec.rules /etc/udev/rules.d/99-msi-ec.rules
sudo udevadm control --reload-rules

# 3. Ensure msi-ec module loads at boot
if [ ! -f /etc/modules-load.d/msi-ec.conf ]; then
    echo "msi-ec" | sudo tee /etc/modules-load.d/msi-ec.conf > /dev/null
fi

# 4. Apply permissions now (in case module is already loaded)
if [ -d /sys/devices/platform/msi-ec ]; then
    sudo chown -R :wheel /sys/devices/platform/msi-ec/
    sudo chmod -R g+w /sys/devices/platform/msi-ec/
fi

echo "==> Done! Run 'msif --help' to get started."
echo "    If you get permission errors, ensure your user is in the 'wheel' group."
