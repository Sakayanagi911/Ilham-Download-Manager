# ⬇️ Ilham Download Manager `v1.0.3` (Windows Rust Edition) & `v1.0.2` (Linux)

**Ultra-lightweight desktop download manager for Windows & Linux — seamlessly integrated with Chrome, Brave, Edge, & Chromium.**

[![Windows Version](https://img.shields.io/badge/Windows-v1.0.3%20Rust%20%2B%20Tauri%202-0078D6?style=flat-square&logo=rust)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/tag/v1.0.3)
[![Linux Version](https://img.shields.io/badge/Linux-v1.0.2%20x86__64-FCC624?style=flat-square&logo=linux&logoColor=black)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/tag/v1.0.2)
[![Release](https://img.shields.io/github/v/release/Sakayanagi911/Ilham-Download-Manager?style=flat-square&color=10B981)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/latest)

An IDM-inspired desktop download manager combining three integrated components in one sleek package:

1. 🖥️ **Desktop GUI App** — Luxury Obsidian & Pearl interface (*Light / Dark / System mode*, custom anime chibi mascot, Settings dialog, Queue & History tabs, and completion chimes) with IDM-style confirmation and live progress modals.
2. 🌐 **Browser Extension (Manifest V3)** — Floating draggable **Download with Ilham Download Manager** button on YouTube and universal `<video>` players, right-click context menu download for any link/image/audio/video/page, and optional browser download interception.
3. ⚙️ **Integrated Local Server (Port 5000)** — Runs natively inside the desktop app with **System Tray** background mode, single-instance lock, and `/wakeup` support — no separate terminal needed.

---

## ✨ What's New in `v1.0.3` (Windows Rust + Tauri 2 Edition)

- **Native Rust + Tauri 2 Rewrite (~10x Smaller & Faster):** Rebuilt the Windows app from scratch in **Rust** (`Tauri 2` + `Tokio` + `Axum` + `Reqwest`) using Windows native WebView2. The thin Windows installer drops from ~117 MB down to **under 10 MB**, launches near-instantly, and sips RAM in the system tray.
- **Multi-Segment Parallel HTTP Downloader (Up to 8x Connections):** Accelerates large direct files (`ZIP`, `ISO`, `EXE`, `PDF`, direct media) with lock-free parallel byte-range streams and exact `.part.meta.json` pause/resume recovery.
- **Thin Auto-Managed Media Engine (`yt-dlp` & `FFmpeg`):** Automatically downloads and configures the latest `yt-dlp.exe` and BtbN FFmpeg binaries into `%LOCALAPPDATA%\IlhamDownloadManager\bin\` on first launch (with a live progress banner and one-click **Update / Reinstall Engine** button in Settings). Direct HTTP & image downloads work right away!
- **Pure-Rust Image Conversion:** Converts downloaded images natively to `PNG`, `JPG`, `WEBP`, `BMP`, `ICO`, or `GIF` without external dependencies.
- **Seamless Upgrade from `v1.0.2`:** Automatically removes legacy PyInstaller folders (`_internal`, `bin`) during installation while preserving your existing `settings.json`, `history.json`, and `cookies.txt`.

> **Note:** Linux remains on [`v1.0.2`](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/tag/v1.0.2) (`.deb`, `.AppImage`, `.tar.gz`) in [`linux/`](./linux) and will receive the Rust port in a follow-up update.

---

## 🚀 Core Features

- **Up to 4K / 2K / 1080p Video Downloads (Anti-AV1 H.264):** Prioritizes H.264/AAC MP4 output for wide hardware playback compatibility.
- **Universal Media & File Support:**
  - **Video:** MP4 (H.264), MP4 (Auto), MKV (H.264), MKV (Auto), WEBM, or audio extraction (MP3 / M4A / WAV)
  - **Images:** PNG, JPG, WEBP, BMP, ICO, GIF (pure-Rust native conversion on Windows)
  - **Audio:** MP3, M4A, WAV, FLAC, OGG (conversion via FFmpeg)
  - **Documents, Archives & Binaries:** PDF, ZIP, RAR, 7Z, EXE, MSI, ISO, APK, etc. with parallel HTTP Range resuming
- **Multi-Language & Settings Menu:** Defaults to **100% English**, switchable anytime in Settings to **Bahasa Indonesia**, **日本語 (Japanese)**, and **Español (Spanish)**, alongside Light/Dark/System themes, parallel connection count (`1x–8x`), tray behavior, sound toggle, history logging, IDM prompt toggle, and OS startup launch.
- **Persistent Download History Tab:** Live search, category filters (`All`, `Video`, `Image`, `Audio`, `Document`, `Archive`, `File`), *Open File*, *Reveal in Folder*, *Re-download*, *Copy URL*, and individual/bulk clearing.
- **Draggable Floating Browser Button & Clean Prompt Dismissal:** Drag and reposition the floating download button anywhere on video pages, and cleanly dismiss pending confirmation items with zero stuck prompts.
- **Automatic Browser Cookie Sync:** Syncs live browser cookies (bypassing Windows DPAPI restrictions) for YouTube memberships and authenticated sites.

---

## 📦 Download & Quick Installation

### 🪟 Windows (10 / 11) — [`v1.0.3` Rust Thin Installer](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/tag/v1.0.3)
1. Download **`IlhamDownloadManager_Setup_1.0.3.exe`** or **`IlhamDownloadManager_v1.0.3_Windows.zip`**
2. Run the installer *(if upgrading from `v1.0.x`, right-click the **System Tray icon → Quit** first)*
3. Launch the app — `yt-dlp` and `FFmpeg` auto-install on first run with live progress

### 🐧 Linux (`x86_64` / `amd64`) — [`v1.0.2`](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/tag/v1.0.2)
- **Ubuntu / Debian / Linux Mint / Pop!_OS (`.deb`):**
  ```bash
  sudo apt install ./ilham-download-manager_1.0.2_amd64.deb
  ```
- **Universal Distros (`.AppImage`):**
  ```bash
  chmod +x IlhamDownloadManager-1.0.2-x86_64.AppImage
  ./IlhamDownloadManager-1.0.2-x86_64.AppImage
  ```

### 🌐 Install the Browser Extension (Chrome / Brave / Edge / Chromium)
1. Open `chrome://extensions` (Chrome), `brave://extensions` (Brave), `edge://extensions` (Edge), or `chromium://extensions` (Chromium)
2. Enable **Developer mode** (top-right toggle)
3. Click **Load unpacked** and select the `browser-extension/` folder *(accessible quickly via System Tray → **Open Extension Folder**, or Start Menu → **Browser Extension Folder** on Windows)*

---

## 📁 Repository Structure

```text
Ilham-Download-Manager/
├── windows/                         # 🪟 Windows v1.0.3 (Rust + Tauri 2 Thin Installer)
│   ├── src-tauri/                   # Rust backend (Axum API, Multi-segment HTTP, Auto-Tools)
│   ├── ui/                          # Luxury Obsidian & Pearl Vanilla HTML/CSS/JS frontend
│   ├── browser-extension/           # Manifest V3 Chrome/Brave/Edge extension (v1.0.3)
│   ├── installer.iss / build.bat    # Inno Setup thin installer & local build script
│   └── README.md / README_INSTALL.txt
│
├── linux/                           # 🐧 Linux v1.0.2 (.deb, AppImage, tar.gz)
│   ├── app.py / server.py / ...
│   ├── build_linux.sh / build_deb.sh
│   └── browser-extension/
│
├── .github/workflows/
│   ├── build-windows.yml            # 🤖 CI workflow to build & release Windows Rust Edition
│   └── build-linux.yml              # 🤖 CI workflow to build & release Linux Edition
├── .gitignore
├── .gitattributes
└── README.md
```

---

## 🛠️ Local Backend API Endpoints (`127.0.0.1:5000`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | Backend server info & engine metadata |
| `GET` | `/health` | Server health, version, engine, language, sound toggle, cookie sync, & `yt-dlp`/FFmpeg readiness |
| `POST` | `/wakeup` | Restore and focus the desktop window from the System Tray |
| `POST` | `/sync-cookies` | Sync browser cookies (`cookies.txt`) from the extension |
| `POST` | `/download` | Start a background download or open the IDM desktop confirmation modal |
| `POST` | `/pause/:id` | Pause an active download while preserving `.part` / segment progress |
| `POST` | `/resume/:id` | Resume a `paused` / `error` / `cancelled` download |
| `POST` | `/cancel/:id` | Cancel an active download |
| `POST/DELETE` | `/remove/:id` | Remove/dismiss a queue item (including `awaiting_confirm`) |
| `POST` | `/clear-completed` | Clear completed, cancelled, errored, and stale awaiting items |
| `GET` | `/status` | List tracked queue downloads (extension-compatible JSON array) |
| `GET` | `/status/:id` | Query status of a specific download |
| `GET/POST` | `/settings` | Read or update application default settings |
| `GET/DELETE` | `/history` | Read or clear persistent download history (`history.json`) |
| `GET` | `/tools/status` | Check managed `yt-dlp` & `FFmpeg` installation progress/readiness |
| `POST` | `/tools/setup` | Trigger background install or forced update of `yt-dlp` & `FFmpeg` |

---

## 📜 Release History
- **`v1.0.3` (Windows):** Full Rust + Tauri 2 native rewrite, <10 MB thin installer, 1x–8x multi-segment parallel HTTP downloader, auto-managed `yt-dlp`/FFmpeg engine, pure-Rust image conversion.
- **`v1.0.2` (Windows & Linux):** Settings menu, English default + 4 languages, Download History tab, draggable floating browser button, fixed stuck `awaiting_confirm` entries, luxury UI & chibi anime mascot.
- **`v1.0.1` (Windows & Linux):** Added Linux Edition (`.deb`, `.AppImage`, `.tar.gz`) and FFmpeg GPL Shared 8.1 optimization.

---

*Made with ❤️ by [Sakayanagi911](https://github.com/Sakayanagi911) — Powered by Rust, Tauri 2, Axum, yt-dlp, & FFmpeg*
