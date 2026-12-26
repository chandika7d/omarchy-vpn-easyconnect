#!/usr/bin/env bash
# install.sh — memasang CLI, file config, dan unit systemd user untuk EasyConnect VPN di Omarchy.
#
# Tanpa root. Aman dijalankan berulang kali. TIDAK pernah menyentuh .env yang sudah ada.
# Bagian yang butuh root (grup docker, helper, sudoers, pull image) dijalankan terpisah:
#   easyconnect setup
set -euo pipefail

VPN=easyconnect
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CFG="$HOME/.config/$VPN"
BIN="$HOME/.local/bin"
UNITS="$HOME/.config/systemd/user"
CONFIG_FILES=(config .env.example compose.cli.yaml compose.gui.yaml dns-fwd.py dns-probe.py
              route-parse.py status-json.py easyconnect-sync setup-root.sh)

[[ -d $SRC/files ]] || { echo "Folder files/ tidak ditemukan — jalankan dari salinan repo yang lengkap." >&2; exit 1; }
mkdir -p "$CFG" "$BIN" "$UNITS"

# config lokal yang berbeda tidak ditimpa tanpa jejak
if [[ -f $CFG/config ]] && ! cmp -s "$SRC/files/config/config" "$CFG/config"; then
  bak="$CFG/config.bak.$(date +%Y%m%d-%H%M%S)"
  cp "$CFG/config" "$bak"
  echo "• config lokal berbeda dari repo → backup dibuat: $bak"
fi

for f in "${CONFIG_FILES[@]}"; do
  cp "$SRC/files/config/$f" "$CFG/$f"
done
chmod 755 "$CFG"/{easyconnect-sync,setup-root.sh,route-parse.py,status-json.py,dns-probe.py}

install -m 755 "$SRC/files/bin/$VPN" "$BIN/$VPN"

# Forwarder DNS (dipakai saat EC_DOMAINS diisi) + unit autostart opsional
cp "$SRC"/files/systemd/*.service "$UNITS/"
systemctl --user daemon-reload
systemctl --user enable --now easyconnect-dns.service >/dev/null 2>&1 || true

cp "$SRC/README.md" "$CFG/README.md"

if [[ ! -f $CFG/.env ]]; then
  cp "$SRC/files/config/.env.example" "$CFG/.env"
  chmod 600 "$CFG/.env"
  echo "• Dibuat $CFG/.env dari .env.example (chmod 600) — BELUM diisi."
fi

cat <<EOF

Terpasang: $BIN/$VPN, $CFG/, unit systemd user.

Langkah berikutnya:
  1. $VPN edit        isi EC_SERVER, EC_USER, EC_PASSWORD  (dan EC_MODE, EC_VERSION, EC_DOMAINS bila perlu)
  2. $VPN setup       butuh password admin: grup docker, helper root + sudoers, pull image (±1 GB)
  3. REBOOT           grup docker baru aktif di sesi baru
  4. $VPN start && $VPN status

Opsional:  systemctl --user enable --now easyconnect.service   (container nyala otomatis saat login)
EOF
