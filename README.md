# ⬇️ Ilham Download Manager v1.0.1

**Download manager serbaguna untuk Windows — terintegrasi penuh dengan Chrome, Brave, & Edge.**

[![Version](https://img.shields.io/badge/Version-1.0.1-2563EB?style=flat-square)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/tag/v1.0.1)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6?style=flat-square&logo=windows)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/latest)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Release](https://img.shields.io/github/v/release/Sakayanagi911/Ilham-Download-Manager?style=flat-square&color=10B981)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/latest)

Aplikasi downloader desktop ala IDM berbasis **CustomTkinter + Flask + yt-dlp + FFmpeg** dengan 3 komponen terpadu dalam satu aplikasi:

1. 🖥️ **Desktop GUI App** — Antarmuka modern (*Light/Dark mode*, animasi halus, efek suara UI) dengan jendela konfirmasi & progres ala IDM
2. 🌐 **Browser Extension (Manifest V3)** — Mendeteksi video player secara otomatis di berbagai situs, klik kanan **Download with Ilham Download Manager**, dan opsi pengalihan unduhan browser (*Save As* / klik download)
3. ⚙️ **Integrated Backend Server (Port 5000)** — Berjalan otomatis di belakang layar (*System Tray*) tanpa perlu membuka terminal terpisah

---

## ✨ Fitur Utama

- **Download Video hingga 4K / 2K / 1080p (Anti-AV1 H.264)** — Otomatis memprioritaskan codec H.264/AAC agar lancar diputar di Windows Media Player & perangkat umum
- **Dukungan Media Universal:**
  - **Video:** MP4 (H.264), MP4 (Auto), MKV (H.264), MKV (Auto), WEBM, atau ekstrak Audio (MP3/M4A/WAV)
  - **Gambar:** PNG, JPG, WEBP, BMP, ICO, GIF (termasuk konversi otomatis via Pillow)
  - **Audio:** MP3, M4A, WAV, FLAC, OGG (konversi via FFmpeg)
  - **Dokumen, Arsip & File Lain:** PDF, ZIP, RAR, 7Z, EXE, MSI, APK, dll. lewat HTTP Range streaming
- **Pause / Resume & Retry** — Progres `.part` tersimpan aman jika dijeda atau koneksi terputus
- **Auto-Sync Cookies Browser (Anti-DPAPI)** — Mendukung video membership YouTube & konten login tanpa export cookies manual
- **Standalone `.exe` + Windows Installer Ringan (~79.9 MB)** — Sudah membawa runtime Python & **FFmpeg GPL Shared 8.1** bawaan (tetap 100% offline), ditambah minimize ke **System Tray** dan proteksi **Single-Instance**

---

## 🆕 Pembaruan di v1.0.1

- **Ukuran Jauh Lebih Ringan (~50% Lebih Kecil):** Beralih ke **FFmpeg GPL Shared 8.1** (`bin/` turun dari `440.5 MB` → **`190.6 MB`**) dan mengecualikan modul `numpy` yang tidak dipakai (`_internal/` turun `~25.9 MB`). Ukuran installer menyusut dari `153.8 MB` → **`79.9 MB`** (total terinstal `~254.6 MB`) tanpa mengurangi fitur apa pun.
- **Pembaruan Label Versi (`Version 1.0.1`):** Mengganti badge header aplikasi desktop menjadi **`Version 1.0.1`**, serta menyelaraskan versi pada Browser Extension (`manifest.json`, popup header/footer, dan panel YouTube).

---

## 📦 Download & Instalasi Cepat (Pengguna Windows)

Tidak perlu menginstal Python, PIP, FFmpeg, atau menjalankan terminal secara manual:

1. Buka halaman **[Releases Terbaru (v1.0.1)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/latest)**
2. Unduh **`IlhamDownloadManager_Setup_1.0.1.exe`** (`79.9 MB`) atau **`IlhamDownloadManager_v1.0.1_Windows.zip`** (`79.5 MB` — berisi installer + `README.txt` + folder extension)
3. Jika sebelumnya sudah memasang versi lama (`v1.0.0`), **tutup aplikasi terlebih dahulu** lewat klik kanan ikon **System Tray → Keluar**, lalu jalankan installer baru hingga selesai
4. Pasang atau perbarui **Browser Extension**:
   - Buka `chrome://extensions` (Chrome), `brave://extensions` (Brave), atau `edge://extensions` (Edge)
   - Aktifkan **Developer mode** (pojok kanan atas)
   - Klik **Load unpacked** lalu pilih folder `browser-extension` dari folder instalasi *(bisa dibuka cepat lewat Start Menu → **Folder Browser Extension**, atau klik kanan ikon System Tray → **Buka Folder Extension**)* — atau klik ikon **Reload** pada kartu extension jika sudah terpasang

> Menutup jendela utama (`×`) pada aplikasi `.exe` akan memperkecil aplikasi ke **System Tray** agar server Port 5000 tetap siap menerima klik dari browser. Klik ganda ikon tray untuk membuka jendela kembali, atau klik kanan → **Keluar** untuk menutup sepenuhnya.

---

## 📁 Struktur Repository

```text
Ilham-Download-Manager/
├── app.py                   # 🖥️ Desktop GUI + System Tray + Single-Instance + Server terintegrasi
├── idm_window.py            # 🪟 Jendela Save Location & Live Progress ala IDM
├── server.py                # ⚙️ Flask backend server (Port 5000) untuk komunikasi extension
├── downloader_core.py       # 🧠 Logika unduhan video (yt-dlp), direct file HTTP, cookies & FFmpeg
├── app_paths.py             # 📂 Path resolver lintas mode Development & PyInstaller (.exe)
├── ui_effects.py            # 🎨 Tema Light/Dark, animasi UI, dan efek suara WAV
├── generate_ico.py          # 🎯 Generator app_icon.ico multi-resolusi (16px–256px)
├── generate_icons.py        # 🎯 Generator ikon PNG extension (16px, 48px, 128px)
├── build_exe.spec           # 🛠️ Konfigurasi PyInstaller one-dir
├── build.bat                # 🏗️ Skrip build otomatis (.exe + FFmpeg + Inno Setup installer)
├── installer.iss            # 📦 Skrip Inno Setup 6 Windows Installer
├── install.bat              # 🔧 Auto-installer dependencies mode Python source
├── start.bat                # ▶️ Launcher mode Python source
├── requirements.txt         # 📋 Daftar library Python
├── README_INSTALL.txt       # 📖 Panduan pengguna akhir (disertakan dalam installer)
├── app_icon.ico             # 🖼️ Ikon aplikasi Windows
└── browser-extension/       # 🌐 Extension Chrome / Brave / Edge (Manifest V3)
    ├── manifest.json
    ├── background.js
    ├── content.js
    ├── popup.html
    ├── popup.js
    ├── styles.css
    └── icons/
        ├── icon16.png
        ├── icon48.png
        └── icon128.png
```

---

## 🔧 Menjalankan atau Mem-Build dari Source Code

### 1. Clone Repository & Install Dependencies
Pastikan **Python 3.10+** dan **FFmpeg** sudah terpasang (disarankan versi GPL Shared agar ukuran build ringan):
```powershell
winget install BtbN.FFmpeg.GPL.Shared.8.1
```

Lalu clone & install dependensi:
```powershell
git clone https://github.com/Sakayanagi911/Ilham-Download-Manager.git
cd Ilham-Download-Manager
pip install -r requirements.txt
```

Lalu jalankan aplikasi:
```powershell
python app.py
```
*(Atau klik dua kali `start.bat`)*

### 2. Mem-Build Ulang `.exe` & Windows Installer
1. Pastikan **Inno Setup 6** sudah terpasang (`winget install JRSoftware.InnoSetup`)
2. Pastikan `ffmpeg.exe`, `ffprobe.exe`, dan library `*.dll` FFmpeg Shared ada di folder `bin\` (atau tersedia di `PATH` sistem)
3. Jalankan `build.bat` — hasil build bersih siap distribusi akan dibuat di `installer_output\` dan aplikasi portabel di `dist\IlhamDownloadManager\`.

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

## 📜 Lisensi & Penggunaan

Project ini dibuat untuk penggunaan pribadi dan edukasi. Gunakan secara bertanggung jawab dan patuhi ketentuan layanan dari masing-masing situs yang diunduh.

---

*Made with ❤️ by [Sakayanagi911](https://github.com/Sakayanagi911) — Powered by yt-dlp, CustomTkinter, Flask, & FFmpeg*
