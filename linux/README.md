# ⬇️ Ilham Download Manager `v1.0.2` — Linux Edition

**Versatile desktop download manager for Linux — feature-identical to the [Windows Edition](../windows/README.md), fully integrated with Chrome, Chromium, Brave, Edge, and Firefox.**

[![Version](https://img.shields.io/badge/Version-1.0.2-2563EB?style=flat-square)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/tag/v1.0.2)
[![Platform](https://img.shields.io/badge/Platform-Linux%20x86__64-FCC624?style=flat-square&logo=linux&logoColor=black)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/latest)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Release](https://img.shields.io/github/v/release/Sakayanagi911/Ilham-Download-Manager?style=flat-square&color=10B981)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/latest)

An IDM-style desktop downloader built with **CustomTkinter + Flask + yt-dlp + FFmpeg**, combining three integrated components:

1. 🖥️ **Desktop GUI App** — Luxury Obsidian & Pearl interface (*Light / Dark / System mode*, custom anime chibi mascot, Settings dialog, Queue & History tabs, and non-blocking WAV sound effects via `pw-play`/`paplay`/`aplay`)
2. 🌐 **Browser Extension (Manifest V3)** — Floating draggable **Download with Ilham Download Manager** button on YouTube and universal video sites, right-click context menu download for any link/media, and optional browser download interception
3. ⚙️ **Integrated Backend Server (Port 5000)** — Runs automatically inside the GUI process with **System Tray** support (`AppIndicator` / `GTK`), single-instance locking (`fcntl.flock`), and `/wakeup` support

---

## ✨ What's New in `v1.0.2` (Linux)

- **Settings Menu & Multi-Language Support (English Default):** Full English default across the app and browser extension, with instant switching to **Bahasa Indonesia**, **日本語**, or **Español**, plus Light/Dark/System themes, default folder/quality/format/browser cookies, tray minimize toggle, sound effects toggle, history saving toggle, IDM prompt toggle, and XDG autostart (`~/.config/autostart/ilham-download-manager.desktop`).
- **Persistent Download History Tab:** Searchable & filterable download history (`history.json`) with *Open File* (`xdg-open`), *Reveal in File Manager* (`org.freedesktop.FileManager1` DBus), *Redownload Again*, *Copy URL*, single delete, and bulk clear.
- **Draggable Floating Browser Button:** Press and hold on the extension's floating download button to drag it anywhere in the viewport.
- **Fixed Stuck `Waiting for save location` Items:** Unconfirmed prompts no longer survive restarts and can be dismissed directly with `[✕]` or `Clear` in the extension popup.
- **Luxury UI & Custom Chibi Mascot:** New HiDPI sapphire-gold icons, `DejaVu Sans` clean typography, 2×2 utility buttons grid, and custom anime chibi mascot illustrations.

---

## 📦 Download & Quick Installation (Linux Users)

Download pre-built Linux packages from the **[Latest GitHub Release (`v1.0.2`)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/latest)**:

### Option 1: Debian / Ubuntu `.deb` Package (Ubuntu / Debian / Linux Mint / Pop!_OS)
```bash
sudo apt install ./ilham-download-manager_1.0.2_amd64.deb
```
*(Automatically creates the **Ilham Download Manager** application menu shortcut and installs system dependencies including `ffmpeg`.)*

### Option 2: Portable `AppImage` (Fedora, Arch, Ubuntu, Mint, openSUSE, etc.)
```bash
chmod +x IlhamDownloadManager-1.0.2-x86_64.AppImage
./IlhamDownloadManager-1.0.2-x86_64.AppImage
```
*(Single portable executable with **FFmpeg GPL Shared 8.1** bundled inside.)*

### Option 3: Source Auto-Installer (`install.sh`)
```bash
git clone https://github.com/Sakayanagi911/Ilham-Download-Manager.git
cd Ilham-Download-Manager/linux
chmod +x install.sh start.sh
./install.sh
./start.sh
```
The `install.sh` script automatically checks and installs required OS packages (`python3-tk`, `ffmpeg`, `xdg-utils`, `python3-gi`, `gir1.2-ayatanaappindicator3-0.1`), creates a `--system-site-packages` virtual environment (compatible with Ubuntu 24.04+ / Debian 12+ PEP 668), generates PNG icons, and installs the `.desktop` menu entry.

### Install the Browser Extension (Chrome / Chromium / Brave / Edge)
1. Open `chrome://extensions`, `brave://extensions`, `edge://extensions`, or `chromium://extensions`
2. Enable **Developer mode** (top-right toggle)
3. Click **Load unpacked** and choose `browser-extension/` *(located in `/opt/ilham-download-manager/browser-extension` for `.deb` installs, or accessible anytime via System Tray → **Open Extension Folder**)*

---

## 🛠️ Rebuild Linux Packages from Source

```bash
chmod +x build_linux.sh build_deb.sh
./build_linux.sh
```

Clean outputs generated in `installer_output/`:
- `ilham-download-manager_1.0.2_amd64.deb`
- `IlhamDownloadManager_v1.0.2_Linux_x86_64.tar.gz`
- `IlhamDownloadManager-1.0.2-x86_64.AppImage` *(when `appimagetool` is installed)*
- `browser-extension/` & `README.txt`

---

## 📁 Directory Layout (`linux/`)

```text
linux/
├── app.py                     # 🖥️ Desktop GUI + Linux Tray + fcntl Lock + Port 5000 Server
├── idm_window.py              # 🪟 IDM-style Save Location & Live Progress Window
├── settings_window.py         # ⚙ Settings Dialog (Language, Theme, Defaults, XDG Autostart)
├── i18n.py                    # 🌐 English / Indonesian / Japanese / Spanish Localization
├── server.py                  # ⚙️ Integrated Flask Backend Server (Port 5000)
├── downloader_core.py         # 🧠 Core Downloader (yt-dlp, Direct HTTP, Linux Browsers, FFmpeg)
├── app_paths.py               # 📂 XDG Paths, xdg-open/DBus Reveal, & Autostart Helpers
├── ui_effects.py              # 🎨 Obsidian & Pearl Theme, Mascot Loader, & Linux Audio Chimes
├── generate_icons.py          # 🎯 HiDPI PNG Icon Generator (app_icon.png, app_logo.png, Extension)
├── install.sh                 # 🔧 Linux Auto-Installer (.venv + .desktop Shortcut)
├── start.sh                   # ▶️ Launcher Script
├── build_linux.spec           # 🛠️ PyInstaller Spec
├── build_linux.sh             # 🏗️ Bundle, .deb, & AppImage Builder
├── build_deb.sh               # 📦 Debian Package Builder
├── requirements.txt           # 📋 Python Dependencies
├── README_INSTALL.txt         # 📖 End-User Guide
├── app_icon.png / app_logo.png / app_mascot.png / mascot_badge.png
└── browser-extension/         # 🌐 Chromium-Based Browser Extension (Manifest V3)
```

---

## 🛠️ Local API Endpoints (`127.0.0.1:5000`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | Backend server status page |
| `GET` | `/health` | Health check, language, sound status, cookie sync count, & FFmpeg readiness |
| `GET/POST` | `/wakeup` | Restore desktop GUI window from tray |
| `POST` | `/sync-cookies` | Sync cookies from browser extension |
| `POST` | `/download` | Start download or open IDM confirmation dialog |
| `POST` | `/pause/<id>` | Pause an active download (keeps `.part` progress) |
| `POST` | `/resume/<id>` | Resume a paused, errored, or cancelled download |
| `POST` | `/cancel/<id>` | Cancel an active download |
| `POST/DELETE` | `/remove/<id>` | Remove/dismiss a queue item (including `awaiting_confirm`) |
| `POST` | `/clear-completed` | Clear finished, cancelled, and stale items from extension popup |
| `GET` | `/status` | List all queue downloads |
| `GET` | `/status/<id>` | Get status of a specific download |
| `GET/POST` | `/settings` | Read or update application default settings |
| `GET/DELETE` | `/history` | Read or clear persistent download history (`history.json`) |

---

*Made with ❤️ by [Sakayanagi911](https://github.com/Sakayanagi911) — Linux Edition (`v1.0.2`) • Also available for [Windows](https://github.com/Sakayanagi911/Ilham-Download-Manager)*
