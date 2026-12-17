#!/usr/bin/env bash
# First install only, from a reviewed distribution checkout.
set -euo pipefail
cd "$(dirname "$0")/.."
repo=${1:?Pass owner/A2Tools-Atomic}
[[ $repo =~ ^[a-zA-Z0-9_.-]+/A2Tools-Atomic$ && $EUID -ne 0 ]]
[[ $(cat public.hex) =~ ^[0-9a-f]{64}$ ]]
/usr/bin/python3 -I -c 'import cryptography, hashlib; assert hasattr(hashlib, "file_digest")'
test -x /usr/bin/pkexec && test -x /usr/sbin/setcap || exit 1
root=/var/opt/a2tools-atomic
if [[ -e "$root" ]]; then
    echo "The installation directory already exists. Check $root before continuing." >&2
    exit 1
fi
sudo mkdir -m 755 "$root"
sudo install -o root -g root -m 644 scripts/deploy.py public.hex "$root/"
printf '%s\n' "$repo" | sudo tee "$root/repository" >/dev/null
/usr/bin/python3 -I "$root/deploy.py" update
mkdir -p "$HOME/.local/share/applications"
cat > "$HOME/.local/share/applications/a2tools-atomic.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=A2Tools Atomic
Exec=$root/current/a2tools-dps-meter
Categories=Game;
Terminal=false
EOF
