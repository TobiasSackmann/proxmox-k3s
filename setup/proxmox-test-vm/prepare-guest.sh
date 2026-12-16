#!/bin/sh
# Run inside the dedicated Debian guest as the development user, not on PVE.
set -eu
if [ "$(id -u)" = 0 ]; then
    echo 'Run as the development user with sudo access.' >&2
    exit 1
fi
sudo apt-get update
sudo env DEBIAN_FRONTEND=noninteractive apt-get -y full-upgrade
sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y \
    build-essential pkg-config libssl-dev ca-certificates curl git rsync \
    qemu-system-x86 qemu-utils qemu-guest-agent socat
sudo systemctl enable --now qemu-guest-agent
sudo usermod -aG kvm "$(id -un)"
if [ ! -x "$HOME/.cargo/bin/rustup" ]; then
    installer=$(mktemp)
    trap 'rm -f "$installer"' EXIT
    curl --proto '=https' --tlsv1.2 -fsS https://sh.rustup.rs -o "$installer"
    sh "$installer" -y --profile minimal --default-toolchain stable
else
    "$HOME/.cargo/bin/rustup" update stable
fi
echo 'Reconnect SSH for kvm group membership; then run the project smoke tests.'
