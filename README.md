# ⬇️ Ilham Download Manager `v1.0.2` (Windows & Linux)

**All-in-one desktop download manager for Windows & Linux — seamlessly integrated with Chrome, Brave, Edge, & Chromium.**

[![Version](https://img.shields.io/badge/Version-1.0.2-2563EB?style=flat-square)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/tag/v1.0.2)
[![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6?style=flat-square&logo=windows)](./windows)
[![Linux](https://img.shields.io/badge/Linux-x86__64-FCC624?style=flat-square&logo=linux&logoColor=black)](./linux)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Release](https://img.shields.io/github/v/release/Sakayanagi911/Ilham-Download-Manager?style=flat-square&color=10B981)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/latest)

An IDM-inspired desktop downloader powered by **CustomTkinter + Flask + yt-dlp + FFmpeg** with three integrated components in one package:

1. 🖥️ **Desktop GUI App** — Luxury Obsidian & Pearl interface (*Light / Dark / System mode*, custom anime chibi mascot, Settings dialog, Queue & History tabs, and toggleable WAV chimes) with IDM-style save location and progress windows.
2. 🌐 **Browser Extension (Manifest V3)** — Floating draggable **Download with Ilham Download Manager** button on YouTube and universal `<video>` players, right-click context menu download for any link/image/audio/video/page, and optional browser download interception.
3. ⚙️ **Integrated Backend Server (Port 5000)** — Runs automatically inside the desktop app with **System Tray** background mode, single-instance lock, and `/wakeup` support — no separate terminal needed.

---

## ✨ What's New in `v1.0.2`

- **Settings Menu & Multi-Language Support (English Default):** Both the desktop application and browser extension now default to **100% English**, with live language switching in Settings between **English**, **Bahasa Indonesia**, **日本語 (Japanese)**, and **Español (Spanish)**, plus options for Light/Dark/System theme, default folder/quality/format/browser cookies, tray minimize behavior, UI sound effects, auto-history logging, IDM prompt toggle, and automatic OS startup (`HKCU\...\Run` on Windows, `~/.config/autostart/` on Linux).
- **Persistent Download History Tab:** Browse completed downloads in the new **History** tab (`history.json`) with live search, category filter (`All`, `Video`, `Image`, `Audio`, `File`), **Open File**, **Reveal in Folder**, **Redownload Again**, **Copy URL**, single-item removal, and **Clear History**.
- **Draggable Floating Download Button:** Press and hold the left mouse button on the floating download popup button (both on YouTube and universal web video players) to drag and reposition it anywhere inside the viewport without obstructing player controls.
- **Fixed Stuck `Waiting for save location` Items:** Transient `awaiting_confirm` entries are no longer persisted across server restarts and can be dismissed directly via `[✕]` or `Clear` in the extension popup, or by closing/canceling the desktop dialog.
- **Luxury UI, Mascot & HiDPI Branding:** Redesigned Midnight Sapphire & Champagne Gold branding (`app_icon`, `app_logo`), crisp typography (`Segoe UI` on Windows / `DejaVu Sans` on Linux), refined 2×2 Settings buttons layout, and a custom anime chibi mascot (`app_mascot.png` / `mascot_badge.png`) centered cleanly in empty states and window headers.

---

## 🚀 Core Features

- **Up to 4K / 2K / 1080p Video Downloads (Anti-AV1 H.264):** Prioritizes H.264/AAC MP4 output for wide hardware playback compatibility.
- **Universal Media & File Support:**
  - **Video:** MP4 (H.264), MP4 (Auto), MKV (H.264), MKV (Auto), WEBM, or audio extraction (MP3 / M4A / WAV)
  - **Images:** PNG, JPG, WEBP, BMP, ICO, GIF (automatic conversion via Pillow)
  - **Audio:** MP3, M4A, WAV, FLAC, OGG (conversion via FFmpeg)
  - **Documents, Archives & Binaries:** PDF, ZIP, RAR, 7Z, EXE, MSI, DEB, AppImage, APK, etc. with HTTP Range resuming
- **Pause / Resume & Retry:** `.part` progress files are preserved safely on pause, cancellation, or connection errors.
- **Automatic Browser Cookie Sync:** Syncs live browser cookies (bypassing DPAPI/keyring restrictions) for YouTube memberships and authenticated sites.
- **Multi-Platform Codebase:** Dedicated [`windows/`](./windows) and [`linux/`](./linux) builds with unified GitHub Releases.

---

## 📦 Download & Quick Installation (No Python Required)

Download pre-built installers from the **[Latest GitHub Release (`v1.0.2`)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/latest)**:

### 🪟 Windows (10 / 11)
1. Download **`IlhamDownloadManager_Setup_1.0.2.exe`** or **`IlhamDownloadManager_v1.0.2_Windows.zip`**
2. Run the installer *(includes integrated Port 5000 backend, bundled **FFmpeg GPL Shared 8.1**, and `browser-extension/`)*
3. If upgrading from an older version, right-click the **System Tray icon → Quit** first before running the new installer.

### 🐧 Linux (`x86_64` / `amd64`)
- **Ubuntu / Debian / Linux Mint / Pop!_OS (`.deb`):**
  ```bash
  sudo apt install ./ilham-download-manager_1.0.2_amd64.deb
  ```
- **Universal Distros (Fedora, Arch, Ubuntu, openSUSE — `.AppImage`):**
  ```bash
  chmod +x IlhamDownloadManager-1.0.2-x86_64.AppImage
  ./IlhamDownloadManager-1.0.2-x86_64.AppImage
  ```
- Or download **`IlhamDownloadManager_v1.0.2_Linux_x86_64.tar.gz`** / **`IlhamDownloadManager_v1.0.2_Linux_Bundle.zip`**.

### 🌐 Install the Browser Extension (Windows & Linux)
1. Open `chrome://extensions` (Chrome), `brave://extensions` (Brave), `edge://extensions` (Edge), or `chromium://extensions` (Chromium)
2. Enable **Developer mode** (top-right toggle)
3. Click **Load unpacked** and select the `browser-extension/` folder *(accessible quickly via System Tray → **Open Extension Folder**; also on Windows Start Menu **Browser Extension Folder** or `/opt/ilham-download-manager/browser-extension` on Debian `.deb`)*

> Closing the main window (`×`) minimizes to the **System Tray** (when enabled in Settings) so Port 5000 remains active in the background. Right-click the tray icon → **Quit** to exit completely.

---

## 📁 Repository Structure

```text
Ilham-Download-Manager/
├── windows/                     # 🪟 Windows Edition (EXE, Inno Setup, FFmpeg Shared)
│   ├── app.py
│   ├── app_paths.py
│   ├── idm_window.py
│   ├── settings_window.py
│   ├── i18n.py
│   ├── server.py
│   ├── downloader_core.py
│   ├── ui_effects.py
│   ├── build_exe.spec / build.bat / installer.iss
│   ├── install.bat / start.bat
│   ├── README.md / README_INSTALL.txt
│   └── browser-extension/
│
├── linux/                       # 🐧 Linux Edition (.deb, AppImage, tar.gz, install.sh)
│   ├── app.py
│   ├── app_paths.py
│   ├── idm_window.py
│   ├── settings_window.py
│   ├── i18n.py
│   ├── server.py
│   ├── downloader_core.py
│   ├── ui_effects.py
│   ├── build_linux.spec / build_linux.sh / build_deb.sh
│   ├── install.sh / start.sh
│   ├── README.md / README_INSTALL.txt
│   └── browser-extension/
│
├── .github/workflows/
│   └── build-linux.yml          # 🤖 CI workflow to build & attach Linux packages to GitHub Releases
├── .gitignore
├── .gitattributes
└── README.md                    # 📖 Main repository documentation
```

---

## 🔧 Running or Building from Source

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
Rebuild installer `.exe` *(requires Inno Setup 6 & FFmpeg GPL Shared)*:
```powershell
.\build.bat
```
See [windows/README.md](./windows/README.md) for full details.

### 🐧 Linux (`linux/`)
```bash
cd linux
chmod +x install.sh start.sh
./install.sh
./start.sh
```
Rebuild `.deb` / `.tar.gz` / `AppImage`:
```bash
chmod +x build_linux.sh build_deb.sh
./build_linux.sh
```
See [linux/README.md](./linux/README.md) for full details.

---

## 🛠️ Local Backend API Endpoints (`127.0.0.1:5000`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | Backend server status page |
| `GET` | `/health` | Server health, version, active language, sound toggle, cookie sync status, & FFmpeg readiness |
| `GET/POST` | `/wakeup` | Restore and focus the desktop window from the System Tray |
| `POST` | `/sync-cookies` | Sync browser cookies (`cookies.txt`) from the extension |
| `POST` | `/download` | Start a background download or open the IDM desktop confirmation dialog |
| `POST` | `/pause/<id>` | Pause an active download while preserving `.part` progress |
| `POST` | `/resume/<id>` | Resume a `paused` / `error` / `cancelled` download |
| `POST` | `/cancel/<id>` | Cancel an active download |
| `POST/DELETE` | `/remove/<id>` | Remove/dismiss a queue item (including `awaiting_confirm`) |
| `POST` | `/clear-completed` | Remove completed, cancelled, errored, and stale awaiting items from the extension popup list |
| `GET` | `/status` | List all tracked queue downloads |
| `GET` | `/status/<id>` | Query status of a specific download |
| `GET/POST` | `/settings` | Read or update application default settings |
| `GET/DELETE` | `/history` | Read or clear persistent download history (`history.json`) |

---

## 📜 Previous Release (`v1.0.1`)
- Added full **Linux Edition** (`xdg-open`, FileManager DBus reveal, `pw-play`/`paplay`/`aplay` sound chimes, `fcntl.flock` lock, native/Flatpak/Snap browser detection, `.deb`, `AppImage`).
- Switched Windows FFmpeg bundle to **FFmpeg GPL Shared 8.1** and excluded `numpy`, reducing Windows installer size by ~50%.

---

*Made with ❤️ by [Sakayanagi911](https://github.com/Sakayanagi911) — Powered by yt-dlp, CustomTkinter, Flask, & FFmpeg*
