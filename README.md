<div align="center">

<img src="docs/assets/banner.jpg" alt="AI Took Our Main Job — Doom Scrolling Edition" width="100%" />

# AI Took Our Main Job
### *Doom Scrolling Edition — Because Scrolling Manually Is So 2024*

![Status](https://img.shields.io/badge/Main%20Job-Outsourced%20to%20AI-ff4d6d?style=for-the-badge)
![Tests](https://img.shields.io/badge/pytest-31%20passed-2ea043?style=for-the-badge)
![Mode](https://img.shields.io/badge/default-DRY--RUN-58a6ff?style=for-the-badge)
![Tickets](https://img.shields.io/badge/tickets-11%2F11%20DONE-8957e5?style=for-the-badge)

> *"They said AI would replace software engineers.*
> *Nobody warned us AI would replace our **real** full-time job: **doom scrolling at 2 AM**."*
>
> — Every dev staring at `session_summary.json` after outsourcing their thumb.

</div>

---

## Meme Lore (Kenapa Repo Ini Ada?)

| Zaman | Pekerjaan Utama Manusia | Pekerjaan AI |
|---|---|---|
| **2020** | Doom scrolling sendiri sampai jempol kapalan | Ngetik `Hello World` |
| **2024** | Ngoding sambil curi-curi scroll | Bantu bikin regex |
| **2026 (`ai-took-our-main-job`)** | Ngopi sambil ngeliatin terminal | **Cari konten → tonton → nilai → Like/Save → log → hitung doom score** |

**Proyek ini bukan cuma becandaan** — di balik meme-nya, foldernya beneran disusun rapi pakai **Hexagonal Architecture (Ports & Adapters)**, **11 tiket progres lokal (`docs/tickets/BOARD.md`)**, **Android ADB controller aman**, **Chrome/Edge MV3 Web Extension**, **Loopback HTTP Bridge + dashboard**, dan **31 unit/integration test lulus**.

---

## Fitur Utama

1. **Search-First Discovery Flow (`--search`)** — Cari kata kunci target dulu di TikTok (bukan pasrah nunggu feed For You dingin), buka video pertama, baru masuk loop kurasi.
2. **Android ADB Adapter (`--mode adb`)** — Auto-detect `adb.exe` dari Android SDK, `shell=False` aman, validasi serial, sanitasi query pencarian, parser XML `uiautomator` untuk tombol Like/Favorite/Search/Tab Videos/First Video Card, plus verifikasi player sudah terbuka.
3. **Chrome / Edge MV3 Web Extension** (`extensions/web_extension/`) — Bisa jalan **Standalone** atau terhubung ke **Local Python Bridge**, punya input **Search & Start**, overlay *Start / Save / Stop*, auto-continue lintas navigasi `/video/`, dan ekspor JSON/CSV.
4. **Local Loopback Bridge + Live Dashboard (`--mode bridge`)** — Server stdlib khusus `127.0.0.1` dengan autentikasi `X-Bridge-Token` (`hmac.compare_digest`), CORS ketat, dan dashboard HTML auto-refresh.
5. **Pluggable Non-Sensitive Classifiers** — Hashtag, keyword, allow/block list kreator, `search_boost`, plus opsi lazy-loaded **OpenCLIP** untuk *topik/estetika* visual (bukan inferensi wajah sensitif).
6. **Simulation Mode (`--mode sim`)** — Uji full pipeline tanpa HP & tanpa browser dalam < 1 detik.
7. **Local Ticketing System** — Lacak progres fitur & bugfix langsung di [docs/tickets/BOARD.md](docs/tickets/BOARD.md) (sekarang **11/11 tiket `DONE`**).

---

## Batasan Etis & Keamanan (Serius Dikit)

- **No creepy face inference:** Tidak ada inferensi ras/etnis/gender/identitas dari wajah. Filter bekerja dari **query pencarian, hashtag, keyword caption, kreator, dan opsi prompt topik visual non-sensitif**.
- **Dry-Run by default:** Tidak ada tap/klik Like atau Save otomatis sampai kamu sendiri menyalakan `--live-actions` (CLI) atau mematikan centang *Dry-Run Mode* (ekstensi).
- **CAPTCHA = Pause Manual:** Sistem **tidak pernah** mem-bypass CAPTCHA/anti-bot/login wall — begitu terdeteksi (EN/ID), langsung berhenti menunggu manusia.
- **No credential theft:** Login tetap manual di HP atau browser.
- **Risiko ToS:** Otomasi interaksi di TikTok berisiko rate limit, shadowban, atau blokir akun. Selalu uji pakai akun cadangan & kuota konservatif.

---

## Arsitektur Folder (`Hexagonal / Ports & Adapters`)

```text
Doom Scrolling/
├── .github/skills/          # Skill architect, ticket-system, & superpower skills
├── docs/
│   ├── assets/banner.jpg    # Banner repo meme resmi
│   ├── adr/                 # Architecture Decision Records (0001–0003)
│   ├── specs/               # Spesifikasi teknis
│   └── tickets/             # Sistem ticketing lokal (BOARD.md + T-001..T-011)
├── config/
│   ├── profiles.example.json
│   └── adb_layout.example.json
├── src/doomscroller/
│   ├── domain/              # Entities, rules, challenge detector, doom score
│   ├── ports/               # Protocol contracts (FeedPort, ClassifierPort, StoragePort)
│   ├── application/         # RateLimitGuard, SessionTracker, ScrollLoopService
│   └── adapters/
│       ├── android_adb/     # ADB controller (auto-detect SDK, shell=False) + XML parser
│       ├── classifiers/     # Metadata, optional CLIP topic, composite, simulation
│       ├── simulation/      # Offline demo feed
│       ├── storage/         # JSONL/CSV logs + deduplicated saved_videos.jsonl
│       ├── bridge/          # Loopback 127.0.0.1 HTTP bridge + HTML status dashboard
│       └── cli/             # CLI entrypoint (`python -m doomscroller`)
├── extensions/
│   └── web_extension/       # Chrome/Edge Manifest V3 extension
└── tests/                   # 31 unit & integration tests + XML fixtures
```

---

## Cara Pakai (Quick Start)

Persyaratan dasar: **Python 3.9+** (zero mandatory dependencies untuk mode sim, ADB, dan bridge).

### 1. Uji Simulasi (tanpa HP & browser)

```powershell
$env:PYTHONPATH = "src"
python -m doomscroller --mode sim --search "tokyo fashion" --max-videos 6
```

### 2. Chrome / Edge Web Extension (paling gampang)

1. Buka `chrome://extensions` (atau `edge://extensions`) → aktifkan **Developer mode** → **Load unpacked** → pilih folder `extensions/web_extension`.
2. Buka `https://www.tiktok.com` dan **login manual**.
3. Klik ikon **Doom Scroller** → isi kata kunci → klik **Search & Start**.
4. *(Opsional — Bridge Mode)* jalankan server lokal lalu tempel `X-Bridge-Token` ke halaman **Options** ekstensi:

```powershell
$env:PYTHONPATH = "src"
python -m doomscroller --mode bridge --bridge-port 8765
# Dashboard lokal: http://127.0.0.1:8765/
```

### 3. Android ADB Mode

1. Colok HP Android (Developer Options → **USB Debugging** aktif) dan tekan **Allow** di popup RSA (atau nyalakan emulator).
2. Buka aplikasi TikTok secara manual (sudah login).
3. Jalankan (otomatis mendeteksi `adb.exe` dari `PATH` maupun Android SDK default):

```powershell
$env:PYTHONPATH = "src"
python -m doomscroller --mode adb --search "kfashion lookbook" --max-videos 20
# Tambahkan --live-actions hanya jika siap tap Like/Save sungguhan di akun uji
```

*(Opsional CLIP topik visual: `pip install -e ".[vision]"` lalu tambah `--capture-frames --use-clip`.)*

---

## Verifikasi & Tests

```powershell
python -m pytest -v
```

- `31 passed` (unit + integration tests)
- `node --check` lulus untuk seluruh JS di `extensions/web_extension/`
- Cek status & riwayat tiket di [docs/tickets/BOARD.md](docs/tickets/BOARD.md)

---

<div align="center">
  <sub><i>Dibuat dengan kopi, arsitektur hexagonal yang terlalu serius untuk lelucon doom scrolling, dan rasa ikhlas karena AI akhirnya mengambil alih pekerjaan utama kita.</i></sub>
</div>
