# ⬇️ Ilham Download Manager v1.0.1 (Linux Edition)

**Download manager serbaguna untuk Linux — fitur dan tampilan identik dengan [versi Windows](../windows/README.md), terintegrasi penuh dengan Chrome, Chromium, Brave, Edge, & Firefox.**

[![Version](https://img.shields.io/badge/Version-1.0.1-2563EB?style=flat-square)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/tag/v1.0.1)
[![Platform](https://img.shields.io/badge/Platform-Linux%20x86__64-FCC624?style=flat-square&logo=linux&logoColor=black)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/latest)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Release](https://img.shields.io/github/v/release/Sakayanagi911/Ilham-Download-Manager?style=flat-square&color=10B981)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/latest)

Aplikasi downloader desktop ala IDM berbasis **CustomTkinter + Flask + yt-dlp + FFmpeg** dengan 3 komponen terpadu dalam satu aplikasi:

1. 🖥️ **Desktop GUI App** — Antarmuka modern (*Light/Dark mode*, animasi halus, efek suara WAV via `pw-play`/`paplay`/`aplay`) dengan jendela konfirmasi & progres ala IDM
2. 🌐 **Browser Extension (Manifest V3)** — Mendeteksi video player secara otomatis di berbagai situs, klik kanan **Download with Ilham Download Manager**, dan opsi pengalihan unduhan browser (*Save As* / klik download)
3. ⚙️ **Integrated Backend Server (Port 5000)** — Berjalan otomatis dengan dukungan **System Tray** (`AppIndicator`/`GTK`), **Single-Instance Lock** (`fcntl.flock`), dan endpoint `/wakeup`

---

## ✨ Fitur Utama

- **Download Video hingga 4K / 2K / 1080p (H.264 + AAC)** — Otomatis memprioritaskan format MP4 H.264/AAC agar kompatibel di semua pemutar media
- **Dukungan Media Universal:**
  - **Video:** MP4 (H.264), MP4 (Auto), MKV (H.264), MKV (Auto), WEBM, atau ekstrak Audio (MP3/M4A/WAV)
  - **Gambar:** PNG, JPG, WEBP, BMP, ICO, GIF (konversi otomatis via Pillow)
  - **Audio:** MP3, M4A, WAV, FLAC, OGG (konversi via FFmpeg)
  - **Dokumen, Arsip & File Lain:** PDF, ZIP, RAR, 7Z, DEB, AppImage, APK, dll. lewat HTTP Range streaming
- **Pause / Resume & Retry** — Progres `.part` tersimpan aman jika dijeda atau koneksi terputus
- **Auto-Sync Cookies Browser** — Mendukung video membership YouTube & konten login tanpa export cookies manual
- **Integrasi Desktop Linux Penuh:**
  - Shortcut `.desktop` di menu aplikasi + ikon PNG (`256x256`)
  - Buka file & sorot file di file manager (`xdg-open` & `org.freedesktop.FileManager1` DBus)
  - Penyimpanan data standar XDG (`~/.local/share/IlhamDownloadManager/`)
  - Deteksi browser native, Snap, dan Flatpak (`xdg-settings`)

---

## 📦 Download & Instalasi Cepat (Pengguna Linux)

Unduh paket siap pakai dari halaman **[Releases Terbaru (v1.0.1)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/latest)**:

### Opsi 1: Paket `.deb` (Ubuntu / Debian / Linux Mint / Pop!_OS)
```bash
sudo apt install ./ilham-download-manager_1.0.1_amd64.deb
```
*(Otomatis membuat shortcut **Ilham Download Manager** di menu aplikasi dan menginstal dependensi sistem seperti `ffmpeg`.)*

### Opsi 2: `AppImage` (Semua Distro: Fedora, Arch, Ubuntu, Mint, openSUSE)
```bash
chmod +x IlhamDownloadManager-1.0.1-x86_64.AppImage
./IlhamDownloadManager-1.0.1-x86_64.AppImage
```
*(Portabel dalam 1 file dan sudah membawa **FFmpeg GPL Shared 8.1** bawaan!)*

### Opsi 3: Auto-Installer dari Source (`install.sh`)
```bash
git clone https://github.com/Sakayanagi911/Ilham-Download-Manager.git
cd Ilham-Download-Manager/linux
chmod +x install.sh start.sh
./install.sh
./start.sh
```
Script `install.sh` otomatis memeriksa dependensi distro (`python3-tk`, `ffmpeg`, `xdg-utils`, `python3-gi`, `gir1.2-ayatanaappindicator3-0.1`), membuat `.venv --system-site-packages` (aman di Ubuntu 24.04+ / Debian 12+ PEP 668), membuat ikon PNG, dan memasang shortcut `.desktop`.

### Pasang Browser Extension (Chrome / Chromium / Brave / Edge)
1. Buka `chrome://extensions` (`brave://extensions`, `edge://extensions`, atau `chromium://extensions`)
2. Aktifkan **Developer mode** (pojok kanan atas)
3. Klik **Load unpacked** lalu pilih folder `browser-extension/` *(juga tersedia di `/opt/ilham-download-manager/browser-extension` pada paket `.deb`, atau klik kanan ikon System Tray → **Buka Folder Extension**)*

---

## 🛠️ Build Ulang Paket Linux dari Source

```bash
chmod +x build_linux.sh build_deb.sh
./build_linux.sh
```

Output bersih di `installer_output/`:
- `ilham-download-manager_1.0.1_amd64.deb`
- `IlhamDownloadManager_v1.0.1_Linux_x86_64.tar.gz`
- `IlhamDownloadManager-1.0.1-x86_64.AppImage` *(jika `appimagetool` tersedia)*
- `browser-extension/` & `README.txt`

---

## 📁 Struktur Folder (`linux/`)

```text
linux/
├── app.py                     # 🖥️ Desktop GUI + Linux Tray + fcntl Lock + Server Port 5000
├── idm_window.py              # 🪟 Jendela Save Location & Live Progress ala IDM
├── server.py                  # ⚙️ Flask backend server (Port 5000)
├── downloader_core.py         # 🧠 Core downloader (yt-dlp, direct HTTP, Linux browsers, FFmpeg)
├── app_paths.py               # 📂 Helper XDG paths, xdg-open/DBus reveal, & PNG window icon
├── ui_effects.py              # 🎨 Tema Light/Dark, animasi, & SoundFX (pw-play/paplay/aplay)
├── generate_icons.py          # 🎯 Generator app_icon.png (256px) & ikon extension PNG
├── install.sh                 # 🔧 Auto-installer distro Linux + .venv + shortcut .desktop
├── start.sh                   # ▶️ Launcher aplikasi
├── build_linux.spec           # 🛠️ Konfigurasi PyInstaller Linux
├── build_linux.sh             # 🏗️ Builder bundle portabel, .deb, & AppImage
├── build_deb.sh               # 📦 Packager paket Debian/Ubuntu (.deb)
├── requirements.txt           # 📋 Daftar library Python
├── README_INSTALL.txt         # 📖 Panduan pengguna akhir
├── app_icon.png               # 🖼️ Ikon aplikasi PNG (256x256)
└── browser-extension/         # 🌐 Extension Chrome / Brave / Edge / Chromium (Manifest V3)
```

---

## 🛠️ API Endpoints (`127.0.0.1:5000`)

| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| `GET` | `/` | Halaman status backend server |
| `GET` | `/health` | Health check, status sync cookies, & ketersediaan FFmpeg |
| `GET/POST` | `/wakeup` | Memunculkan kembali jendela aplikasi dari System Tray |
| `POST` | `/sync-cookies` | Sinkronisasi cookies dari browser extension |
| `POST` | `/download` | Memulai atau membuka dialog IDM untuk unduhan baru |
| `POST` | `/pause/<id>` | Menjeda unduhan (menyimpan progres `.part`) |
| `POST` | `/resume/<id>` | Melanjutkan unduhan dari status `paused` / `error` / `cancelled` |
| `POST` | `/cancel/<id>` | Membatalkan unduhan |
| `POST/DELETE` | `/remove/<id>` | Menghapus item dari daftar antrean |
| `GET` | `/status` | Status seluruh unduhan |
| `GET` | `/status/<id>` | Status unduhan tertentu |
| `GET` | `/settings` | Membaca konfigurasi default aplikasi |

---

*Made with ❤️ by [Sakayanagi911](https://github.com/Sakayanagi911) — Linux Edition (`v1.0.1`) • Tersedia juga untuk [Windows](https://github.com/Sakayanagi911/Ilham-Download-Manager)*
