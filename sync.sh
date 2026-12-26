#!/usr/bin/env bash
# sync.sh — untuk maintainer: menarik ulang salinan dari mesin pengembang ke dalam repo.
# Sumber kebenaran di mesin pengembang: ~/.config/easyconnect, ~/.local/bin/easyconnect,
# ~/.config/systemd/user/*.service, dan widget di ~/.config/omarchy/plugins/chandika.easyconnect.
# TIDAK pernah menyalin .env. Jalankan `git diff` setelah ini untuk memastikan tidak ada rahasia.
set -euo pipefail

VPN=easyconnect
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLUGIN="$HOME/.config/omarchy/plugins/chandika.$VPN"

rsync -a --delete --exclude .env --exclude 'config.bak.*' --exclude README.md --exclude __pycache__ \
  --exclude .gitignore "$HOME/.config/$VPN/" "$SRC/files/config/"
cp -a "$HOME/.local/bin/$VPN" "$SRC/files/bin/$VPN"
cp -a "$HOME/.config/systemd/user/easyconnect-dns.service" "$HOME/.config/systemd/user/easyconnect.service" "$SRC/files/systemd/"

for f in manifest.json BarWidget.qml i18n preview.png .qmllint.ini lint.sh; do
  rm -rf "$SRC/$f"
  cp -a "$PLUGIN/$f" "$SRC/"
done

echo "Tersinkron. Cek: git -C '$SRC' status --short && git -C '$SRC' diff"
