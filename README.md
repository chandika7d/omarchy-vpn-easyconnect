# EasyConnect VPN untuk Omarchy — widget bar + CLI

Sangfor EasyConnect dijalankan di dalam container Docker
([`hagb/docker-easyconnect`](https://github.com/Hagb/docker-easyconnect)), dikendalikan dari bar Omarchy
(widget `chandika.easyconnect`) atau dari terminal (`easyconnect <perintah>`).

Tunnel **dikurung di container**. Host hanya mengambil *route* dan *DNS* jaringan private yang dipilih
(`easyconnect sync`, tabel routing 230) — internet lokal tetap lewat jaringan biasa, tidak ikut ke VPN.

```
┌──────────── host (Omarchy) ────────────┐        ┌──── container (docker) ────┐
│ bar widget ──► ~/.local/bin/easyconnect │ ─────► │ EasyConnect client (tun0)  │
│ route tabel 230 + DNS ~domain ◄─ sync ──│ ◄────── │ route yang di-push server  │
└────────────────────────────────────────┘        └────────────────────────────┘
```

| Komponen | Letak |
|---|---|
| Widget bar (QML) | `~/.config/omarchy/plugins/chandika.easyconnect/` — root repo ini |
| CLI | `~/.local/bin/easyconnect` |
| Config default (non-rahasia) + `.env` (rahasia) | `~/.config/easyconnect/` |
| Helper root (route/DNS) | `/usr/local/bin/easyconnect-sync` + sudoers `/etc/sudoers.d/easyconnect` |
| Forwarder DNS (systemd user) | `easyconnect-dns.service` → `127.0.0.1:5354` |

Repo yang saudara: [omarchy-vpn-globalprotect](https://github.com/chandika7d/omarchy-vpn-globalprotect) —
pola yang sama untuk Palo Alto GlobalProtect, memakai helper root yang sama.

## Syarat

- **Omarchy 4.x** (shell Quickshell). Widgetnya tidak jalan di Omarchy 3 atau desktop lain.
- **Docker** — sudah ada di Omarchy. Setup memasukkan user ke grup `docker` (Docker tanpa sudo, lihat
  [Keamanan](#keamanan)).
- `python3`, `iproute2` (`ip`), `systemd-resolved`, `sudo` — semua bawaan Omarchy.
- Akun VPN EasyConnect dari kantor (server, user, password) dan versi client yang dipakai server.

## Pasang

### 1. Widget ke bar

```bash
omarchy plugin add https://github.com/chandika7d/omarchy-vpn-easyconnect --enable
```

`--enable` langsung menaruh ikonnya di bar (sebelah `omarchy.network`). Sampai langkah 4 selesai,
ikonnya menampilkan *perlu setup* — itu wajar. Tanpa `--enable`:

```bash
omarchy bar put chandika.easyconnect --after omarchy.network
```

> Pasang manual: `git clone https://github.com/chandika7d/omarchy-vpn-easyconnect`, lalu salin
> `manifest.json`, `BarWidget.qml`, dan `i18n/` ke `~/.config/omarchy/plugins/chandika.easyconnect/`.

### 2. CLI + config (tanpa root)

```bash
bash ~/.config/omarchy/plugins/chandika.easyconnect/install.sh
```

Memasang `~/.local/bin/easyconnect`, file config ke `~/.config/easyconnect/`, unit systemd user,
dan **membuat `.env` dari `.env.example` kalau belum ada** (chmod 600). Aman dijalankan ulang;
`.env` yang sudah ada tidak pernah disentuh, `config` lokal yang berbeda di-backup dulu.

### 3. Isi kredensial

```bash
easyconnect edit
```

Buka `$EDITOR` (atau aplikasi default) pada `~/.config/easyconnect/.env`. Minimal:

```ini
EC_MODE=cli                      # cli = auto-login user+password tanpa jendela | gui = login lewat browser
EC_SERVER=vpn.perusahaan.co.id:443
EC_USER=nama.anda
EC_PASSWORD=***
EC_VERSION=7.6.7                 # samakan dengan versi server (7.6.7 atau 7.6.3)
EC_DOMAINS=corp.perusahaan.co.id # domain private yang DNS-nya lewat VPN (boleh beberapa, pisah spasi); kosong = hanya route
```

Mode `gui` juga butuh `VNC_PASSWORD` (maks. 8 karakter). **Baris kosong menimpa nilai di `config`** —
hapus baris yang tidak kamu isi. Seluruh kunci: lihat [`.env.example`](files/config/.env.example).

### 4. Bagian yang butuh root (sekali)

```bash
easyconnect setup
```

Meminta password (sudo di terminal, dialog Omarchy kalau tidak): user masuk grup `docker`, helper
`easyconnect-sync` dipasang ke `/usr/local/bin`, aturan sudoers NOPASSWD khusus helper itu, dan image
`docker-easyconnect` ditarik (±1 GB).

### 5. Reboot, lalu nyalakan

```bash
# REBOOT — grup docker baru aktif di sesi baru
easyconnect start && easyconnect status
```

Mode `cli`: langsung connect. Mode `gui`: `easyconnect login` membuka jendela login di browser
(noVNC `http://127.0.0.1:8080`, password = `VNC_PASSWORD`), atau `easyconnect weblogin`.
Begitu `status` bilang tersambung, widget memanggil `sync` otomatis (bisa dimatikan di pengaturan widget).

Opsional — container nyala sendiri saat login:

```bash
systemctl --user enable --now easyconnect.service
```

## Pakai

```
easyconnect start | stop | restart    nyalakan / matikan container VPN
easyconnect login                     buka jendela login EasyConnect di browser (noVNC http://127.0.0.1:8080)
easyconnect weblogin                  login lewat halaman web server VPN (tanpa VNC; bisa captcha/SSO)
easyconnect status [--json]           status: container, tunnel, route, DNS (dibaca widget bar)
easyconnect sync | unsync             pasang / lepas route + DNS VPN di host (helper root, tanpa password)
easyconnect routes                    route, rule & DNS yang dipasang di host
easyconnect log [-f] [-a]             log container tanpa baris yang bukan error (200 terakhir); -a = mentah
easyconnect logs                      buka terminal baru yang mengikuti log
easyconnect urls [--open]             link yang dibuka client (SSO/CAPTCHA); --open = buka link terakhir
easyconnect edit                      edit .env (rahasia). edit config → config
easyconnect setup                     SEKALI, butuh root: helper + grup docker + pull image
easyconnect compose ...               akses docker compose langsung
```

Di bar:

| Klik | Aksi |
|---|---|
| Kiri | popup status: Start / Stop / Login / Sync routes / Log / Refresh |
| Kanan | start / stop cepat |
| Tengah | buka jendela login |

Ikon `󰖂` redup = mati · `󰖂` merah (menunggu login) · `󰅇` = tersambung · `󰖂` dengan tanda seru = login ditolak
server (fail-safe menghentikan container sebelum mengulang — lihat [Troubleshooting](#troubleshooting)).

Pengaturan widget (panel pengaturan bar, atau `omarchy bar set chandika.easyconnect <kunci> <nilai>`):
`autoSync` (default on), `pollIntervalSec` (5), `showLabel` (off). Widget tidak menjalankan timer/proses
apa pun saat VPN mati.

Proxy untuk aplikasi yang mau lewat VPN tanpa route: `socks5://127.0.0.1:1080`, `http://127.0.0.1:8888`.

## Config

Dua file, dibaca berurutan (`.env` menimpa `config`):

| File | Isi |
|---|---|
| `~/.config/easyconnect/config` | Default non-rahasia: `EC_VERSION`, tabel/prioritas route, `EC_DNS_ALL=0`, dst. Jarang perlu disentuh. |
| `~/.config/easyconnect/.env` | **Rahasia + override**: mode, server, user, password, domain/DNS private, route tambahan. chmod 600. Jangan pernah disalin ke backup/vault. |

| Kunci (`.env`) | Keterangan |
|---|---|
| `EC_MODE` | `cli` — auto-login user+password, auto-reconnect, tanpa jendela. `gui` — login lewat browser. |
| `EC_SERVER` | `host:port` server VPN (untuk `cli`). |
| `EC_USER`, `EC_PASSWORD` | Kredensial (untuk `cli`). Karakter spesial aman. |
| `EC_VERSION` | Versi client: `7.6.7` (default) atau `7.6.3` — harus cocok dengan server. |
| `VNC_PASSWORD` | Mode `gui`: password noVNC, maks. 8 karakter. |
| `EC_DOMAINS` | Domain private yang di-resolve lewat resolver VPN, pisah spasi. Kosong = DNS host tidak disentuh. |
| `EC_DNS` | IP DNS VPN langsung (bila diketahui), tidak lewat forwarder. Kosong = otomatis dari container. |
| `EC_EXTRA_ROUTES` | CIDR tambahan yang dipaksa lewat VPN. |
| `EC_ALLOW_DEFAULT` | `1` = ikuti `0.0.0.0/0` kalau server push full-tunnel. |
| `EC_DNS_ALL` | `1` = SEMUA DNS host lewat VPN. **Berbahaya** — kalau resolver VPN berhenti menjawab, internet mati; watchdog melepasnya otomatis. |

## Cara kerja sync route + DNS

1. Setelah login, `tun0` muncul di container dengan route yang di-push server.
2. `route-parse.py` membaca `/proc/net/route` container → CIDR lewat `tun0` (`0.0.0.0/0` hanya kalau
   `EC_ALLOW_DEFAULT=1`).
3. Helper root memasang di host: `ip route replace <cidr> via <ip-container> dev <bridge> mtu 1400 table 230`
   + `ip rule add iif lo table 230 priority 2300` (cara resmi README docker-easyconnect).
4. **DNS hanya kalau `EC_DOMAINS` diisi**: `systemd-resolved` diarahkan `~domain` → forwarder lokal
   `127.0.0.1:5354` (`dns-fwd.py`) → resolver Sangfor di container. Forwarder membuang jawaban salah tipe
   (resolver Sangfor menjawab AAAA dengan record A; resolved menolak paket seperti itu). Resolver dicek
   5× (`dns-probe.py`) sebelum DNS dipasang.
5. Trafik host ke jaringan private → bridge → container (MASQUERADE ke `tun0`) → VPN.
6. Container mati / tunnel hilang → `status` melepas route & DNS lama otomatis (self-healing).

## Troubleshooting

Mulai dari `easyconnect status`:

| Gejala | Artinya | Yang dilakukan |
|---|---|---|
| `error: docker unreachable` / widget *perlu setup* | grup `docker` belum aktif di sesi ini | `easyconnect setup`, lalu **reboot** |
| `MENUNGGU LOGIN` terus (mode cli) | server menolak login / versi tidak cocok | `easyconnect log` — pesan versi → cocokkan `EC_VERSION`; *Invalid username or password* → cek `EC_USER`/`EC_PASSWORD` di `.env` |
| Widget ikon seru + *login ditolak server* | mode cli ditolak; fail-safe menghentikan container | login lewat `gui` (`EC_MODE=gui` di `.env`, `easyconnect login`) untuk lihat pesan sebenarnya (captcha/SMS) |
| Tersambung tapi nama internal tidak resolve | `EC_DOMAINS` kosong atau resolver tidak menjawab | `easyconnect routes` — harus ada DNS `127.0.0.1:5354` + `~domain`; isi `EC_DOMAINS`, `easyconnect sync` |
| Internet host mati saat VPN nyala | DNS/route salah pasang | `easyconnect unsync` SEGERA (memulihkan), baru diagnosis |
| Harus login tiap start | kebijakan server mematikan auto-login | normal untuk beberapa server; MAC container sudah di-pin |

**Jangan ulangi login yang gagal** — server Sangfor memunculkan captcha setelah beberapa kegagalan dan
bisa mengunci akun. Fail-safe di `start`/`status` menghentikan container begitu log menunjukkan penolakan.

## Keamanan

- **Docker tanpa sudo = grup `docker` = akses root tanpa password.** Ini konsekuensi yang disadari;
  kebijakan bawaan Omarchy menutupnya. Jangan pasang kalau tidak mau ini.
- Helper root hanya menerima `apply <file>` / `clear <tabel>` dengan input tervalidasi regex; sudoers
  hanya untuk helper itu.
- Password dikirim ke container lewat compose (env), `.env` chmod 600. Password VNC hanya melindungi
  noVNC; semua port (`1080`, `8888`, `8080`, `5901`, `54530`) terikat ke `127.0.0.1`.
- MAC container di-pin (`02:42:ac:11:00:02`): client Sangfor mengikat sesi/identitas perangkat ke MAC.

## Lepas

```bash
easyconnect stop
systemctl --user disable --now easyconnect.service easyconnect-dns.service 2>/dev/null; systemctl --user daemon-reload
omarchy plugin remove chandika.easyconnect --yes
rm -f ~/.local/bin/easyconnect ~/.config/systemd/user/easyconnect{,-dns}.service
rm -rf ~/.config/easyconnect            # .env ikut hilang — simpan dulu kalau masih perlu
# bagian root (kalau GlobalProtect tidak juga terpasang):
sudo rm -f /usr/local/bin/easyconnect-sync /etc/sudoers.d/easyconnect
sudo gpasswd -d "$USER" docker          # hanya kalau tidak ada lagi yang memakai Docker tanpa sudo
```

## Untuk maintainer

```
.
├── manifest.json  BarWidget.qml  i18n/   ← widget (root repo = yang dibaca `omarchy plugin add`)
├── preview.png                              ← gambar kartu di marketplace plugins.omarchy.org
├── .qmllint.ini  lint.sh                    ← kebijakan qmllint milik shell + runner (0 error/0 warning)
├── install.sh                               ← pasang CLI + config + unit (tanpa root)
├── sync.sh                                  ← tarik ulang dari mesin pengembang ke repo (tanpa .env)
└── files/
    ├── bin/easyconnect
    ├── config/{config,.env.example,compose.*.yaml,*.py,easyconnect-sync,setup-root.sh}
    └── systemd/{easyconnect-dns.service,easyconnect.service}
```

Setelah mengubah sesuatu di mesin pengembang (`~/.config/easyconnect`, `~/.local/bin/easyconnect`,
widget), jalankan `./sync.sh`, periksa `git diff` (tidak boleh ada `.env`, IP publik, atau nama klien),
lalu commit. Widget mendukung bar vertikal (`root.vertical`): label teks dimatikan di bar kiri/kanan,
ikon tetap; ukuran sumbu tipis diambil `WidgetButton` dari `barSize` dan popup ditambatkan `PopupCard`
ke sisi bar. Cek QML dengan `./lint.sh` — `qmllint -I "$OMARCHY_PATH/shell" *.qml` saja tidak bisa
me-resolve modul `qs.*` untuk plugin di luar pohon shell (pemetaan itu hanya ada di runtime Quickshell).
Pengguna lain memperbarui dengan `omarchy plugin update chandika.easyconnect` lalu
`install.sh` lagi.

## Lisensi

MIT. Container EasyConnect sendiri adalah perangkat lunak Sangfor — lisensinya berlaku untuk binary itu.
