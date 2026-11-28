# ⬇️ Ilham Download Manager v1.0.1 (Windows & Linux)

**Download manager serbaguna untuk Windows & Linux — terintegrasi penuh dengan Chrome, Brave, Edge, & Chromium.**

[![Version](https://img.shields.io/badge/Version-1.0.1-2563EB?style=flat-square)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/tag/v1.0.1)
[![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6?style=flat-square&logo=windows)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/latest)
[![Linux](https://img.shields.io/badge/Linux-x86__64-FCC624?style=flat-square&logo=linux&logoColor=black)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/latest)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Release](https://img.shields.io/github/v/release/Sakayanagi911/Ilham-Download-Manager?style=flat-square&color=10B981)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/latest)

Aplikasi downloader desktop ala IDM berbasis **CustomTkinter + Flask + yt-dlp + FFmpeg** dengan 3 komponen terpadu dalam satu aplikasi:

1. 🖥️ **Desktop GUI App** — Antarmuka modern (*Light/Dark mode*, animasi halus, efek suara WAV) dengan jendela konfirmasi & progres ala IDM
2. 🌐 **Browser Extension (Manifest V3)** — Mendeteksi video player secara otomatis di berbagai situs, klik kanan **Download with Ilham Download Manager**, dan opsi pengalihan unduhan browser (*Save As* / klik download)
3. ⚙️ **Integrated Backend Server (Port 5000)** — Berjalan otomatis di **System Tray** dengan **Single-Instance Lock** & `/wakeup` tanpa perlu membuka terminal terpisah

---

## ✨ Fitur Utama

- **Download Video hingga 4K / 2K / 1080p (Anti-AV1 H.264)** — Otomatis memprioritaskan codec H.264/AAC agar lancar diputar di semua perangkat
- **Dukungan Media Universal:**
  - **Video:** MP4 (H.264), MP4 (Auto), MKV (H.264), MKV (Auto), WEBM, atau ekstrak Audio (MP3/M4A/WAV)
  - **Gambar:** PNG, JPG, WEBP, BMP, ICO, GIF (konversi otomatis via Pillow)
  - **Audio:** MP3, M4A, WAV, FLAC, OGG (konversi via FFmpeg)
  - **Dokumen, Arsip & File Lain:** PDF, ZIP, RAR, 7Z, EXE, DEB, AppImage, APK, dll. lewat HTTP Range streaming
- **Pause / Resume & Retry** — Progres `.part` tersimpan aman jika dijeda atau koneksi terputus
- **Auto-Sync Cookies Browser** — Mendukung video membership YouTube & konten login tanpa export cookies manual
- **Multi-Platform dalam Satu Repo:** Folder [`windows/`](./windows) dan [`linux/`](./linux) terpisah rapi dengan paket rilis bersama di GitHub Releases

---

## 📦 Download & Instalasi Cepat (Tanpa Install Python)

Unduh installer langsung dari halaman **[Releases Terbaru (v1.0.1)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/latest)**:

### 🪟 Windows (10 / 11)
1. Unduh **`IlhamDownloadManager_Setup_1.0.1.exe`** (`79.9 MB`) atau **`IlhamDownloadManager_v1.0.1_Windows.zip`**
2. Jalankan installer hingga selesai *(sudah membawa **FFmpeg GPL Shared 8.1**, Port 5000 terintegrasi, & folder `browser-extension/`)*
3. Jika memperbarui dari `v1.0.0`, tutup aplikasi lama lewat klik kanan ikon **System Tray → Keluar** terlebih dahulu sebelum menjalankan installer baru

### 🐧 Linux (`x86_64` / `amd64`)
- **Ubuntu / Debian / Linux Mint / Pop!_OS (`.deb`):**
  ```bash
  sudo apt install ./ilham-download-manager_1.0.1_amd64.deb
  ```
- **Semua Distro (Fedora, Arch, Ubuntu, openSUSE — `.AppImage`):**
  ```bash
  chmod +x IlhamDownloadManager-1.0.1-x86_64.AppImage
  ./IlhamDownloadManager-1.0.1-x86_64.AppImage
  ```
- Atau unduh **`IlhamDownloadManager_v1.0.1_Linux_x86_64.tar.gz`** / **`IlhamDownloadManager_v1.0.1_Linux_Bundle.zip`**

### 🌐 Pasang Browser Extension (Windows & Linux)
1. Buka `chrome://extensions` (Chrome), `brave://extensions` (Brave), `edge://extensions` (Edge), atau `chromium://extensions` (Chromium)
2. Aktifkan **Developer mode** (pojok kanan atas)
3. Klik **Load unpacked** lalu pilih folder `browser-extension` *(bisa dibuka cepat dari klik kanan ikon System Tray → **Buka Folder Extension**; di Windows juga ada shortcut Start Menu **Folder Browser Extension**, di paket `.deb` Linux ada di `/opt/ilham-download-manager/browser-extension`)*

> Menutup jendela utama (`×`) akan memperkecil aplikasi ke **System Tray** agar server Port 5000 tetap aktif di background. Klik kanan ikon tray → **Keluar** untuk menutup sepenuhnya.

---

## 📁 Struktur Repository

```text
Ilham-Download-Manager/
├── windows/                     # 🪟 Versi Windows (EXE, Inno Setup, FFmpeg Shared)
│   ├── app.py
│   ├── app_paths.py
│   ├── idm_window.py
│   ├── server.py
│   ├── downloader_core.py
│   ├── ui_effects.py
│   ├── build_exe.spec / build.bat / installer.iss
│   ├── install.bat / start.bat
│   ├── README.md / README_INSTALL.txt
│   └── browser-extension/
│
├── linux/                       # 🐧 Versi Linux (.deb, AppImage, tar.gz, install.sh)
│   ├── app.py
│   ├── app_paths.py
│   ├── idm_window.py
│   ├── server.py
│   ├── downloader_core.py
│   ├── ui_effects.py
│   ├── build_linux.spec / build_linux.sh / build_deb.sh
│   ├── install.sh / start.sh
│   ├── README.md / README_INSTALL.txt
│   └── browser-extension/
│
├── .github/workflows/
│   └── build-linux.yml          # 🤖 CI otomatis build & upload rilis Linux ke GitHub Releases
├── .gitignore
├── .gitattributes
└── README.md                    # 📖 Dokumentasi utama repository
```

---

## 🔧 Menjalankan atau Build dari Source Code

### Clone Repository
```bash
git clone https://github.com/Sakayanagi911/Ilham-Download-Manager.git
cd Ilham-Download-Manager
```

### 🪟 Windows (`windows/`)
```powershell
cd windows
pip install -r requirements.txt
python app.py
```
Build ulang installer `.exe` *(butuh Inno Setup 6 & FFmpeg GPL Shared)*:
```powershell
.\build.bat
```
Detail lengkap tersedia di [windows/README.md](./windows/README.md).

### 🐧 Linux (`linux/`)
```bash
cd linux
chmod +x install.sh start.sh
./install.sh
./start.sh
```
Build ulang paket `.deb` / `.tar.gz` / `AppImage`:
```bash
chmod +x build_linux.sh build_deb.sh
./build_linux.sh
```
Detail lengkap tersedia di [linux/README.md](./linux/README.md).

---

## 🛠️ API Endpoints (Local Backend `127.0.0.1:5000`)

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

## 🆕 Changelog v1.0.1
- **Multi-Platform (Windows + Linux):** Penambahan port penuh untuk Linux (`xdg-open`, File Manager DBus reveal, `pw-play`/`paplay`/`aplay` WAV audio, `fcntl.flock` lock, deteksi browser native/Flatpak/Snap, ikon PNG, skrip `install.sh`, paket `.deb`, & `AppImage`).
- **Windows Lebih Ringan (~50%):** Beralih ke **FFmpeg GPL Shared 8.1** & mengecualikan `numpy` sehingga installer menyusut dari `153.8 MB` → **`79.9 MB`** (`~254.6 MB` terinstal).
- **Label Versi Selaras:** Badge Desktop App & Browser Extension diperbarui ke **`Version 1.0.1`**.

---

*Made with ❤️ by [Sakayanagi911](https://github.com/Sakayanagi911) — Powered by yt-dlp, CustomTkinter, Flask, & FFmpeg*
