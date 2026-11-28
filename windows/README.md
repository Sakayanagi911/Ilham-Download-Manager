# ⬇️ Ilham Download Manager v1.0.1 — Windows Edition

Folder ini berisi seluruh source code, skrip build PyInstaller, dan konfigurasi Inno Setup Installer untuk **Windows 10/11**.

> Untuk dokumentasi lengkap fitur, API endpoints, dan rilis multi-platform, lihat [README utama](../README.md).

## 🚀 Jalankan dari Source Code
```powershell
pip install -r requirements.txt
python app.py
```
*(Atau klik dua kali `start.bat`)*

## 🏗️ Build Ulang Standalone `.exe` & Installer
1. Pastikan **Python 3.10+**, **FFmpeg GPL Shared 8.1** (`winget install BtbN.FFmpeg.GPL.Shared.8.1`), dan **Inno Setup 6** (`winget install JRSoftware.InnoSetup`) terpasang.
2. Jalankan:
   ```powershell
   .\build.bat
   ```
3. Hasil build bersih tersedia di `installer_output\IlhamDownloadManager_Setup_1.0.1.exe` (`~79.9 MB`) dan aplikasi portabel di `dist\IlhamDownloadManager\`.
