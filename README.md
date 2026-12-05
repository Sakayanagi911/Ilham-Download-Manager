# ⬇️ Ilham Download Manager `v1.0.3` (Windows & Linux — Rust + Tauri 2 Edition)

**Ultra-lightweight desktop download manager for Windows & Linux — seamlessly integrated with Chrome, Brave, Edge, & Chromium.**

[![Version](https://img.shields.io/badge/Version-1.0.3%20Rust%20%2B%20Tauri%202-2563EB?style=flat-square&logo=rust)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/tag/v1.0.3)
[![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6?style=flat-square&logo=windows)](./windows)
[![Linux](https://img.shields.io/badge/Linux-x86__64-FCC624?style=flat-square&logo=linux&logoColor=black)](./linux)
[![Release](https://img.shields.io/github/v/release/Sakayanagi911/Ilham-Download-Manager?style=flat-square&color=10B981)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/latest)

An IDM-inspired desktop download manager rewritten natively in **Rust + Tauri 2** combining three integrated components in one tiny (~5 MB) package:

1. 🖥️ **Desktop GUI App** — Luxury Obsidian & Pearl interface (*Light / Dark / System mode*, custom anime chibi mascot, Settings dialog, Queue & History tabs, and completion chimes) with IDM-style confirmation and live progress modals.
2. 🌐 **Browser Extension (Manifest V3)** — Floating draggable **Download with Ilham Download Manager** button on YouTube and universal `<video>` players, right-click context menu download for any link/image/audio/video/page, and optional browser download interception.
3. ⚙️ **Integrated Local Server (Port 5000)** — Runs natively inside the Rust desktop app (`Axum` + `Tokio`) with **System Tray** background mode, single-instance lock, and `/wakeup` support — no Python or separate terminal needed.

---

## ✨ What's New in `v1.0.3` (Windows & Linux)

- **Native Rust + Tauri 2 Rewrite (~15–25× Smaller & Faster):** Rebuilt both **Windows** and **Linux** editions from scratch in **Rust** (`Tauri 2` + `Tokio` + `Axum` + `Reqwest`) using native system WebViews (WebView2 on Windows, WebKitGTK on Linux). Installers drop from ~80–120 MB down to **~5 MB**, launch near-instantly, and use minimal RAM in the system tray.
- **Multi-Segment Parallel HTTP Downloader (`1x–8x`):** Accelerates large direct files (`ZIP`, `ISO`, `EXE`, `DEB`, `PDF`, direct media) with lock-free parallel byte-range workers, exact `.part.meta.json` pause/resume recovery, and automatic single-stream fallback for strict CDNs.
- **Auto-Managed Media Engine (`yt-dlp`, `FFmpeg`, & JS Runtime):** Automatically detects existing system binaries and downloads/updates `yt-dlp`, `FFmpeg`, and (if no JS runtime is installed) `Deno` into your local app data folder on first launch, with live progress banner and one-click **Update / Reinstall Engine** in Settings. Direct HTTP & image downloads work immediately!
- **Modern YouTube Support & Lossless UTF-8 Paths:** Automatic JS runtime discovery (`node`/`deno`/`bun`/`quickjs`) + `--remote-components ejs:github`, YouTube header protection, H.264 anti-AV1 priority, and `--print-to-file` lossless UTF-8 filepath tracking.
- **Pure-Rust Image Conversion:** Converts downloaded images natively to `PNG`, `JPG`, `WEBP`, `BMP`, `ICO`, or `GIF` with zero external dependencies.
- **Bulletproof Native File Open & Folder Reveal:** Uses Win32 `ShellExecuteW` + `SHOpenFolderAndSelectItems` on Windows and `xdg-open` + DBus `FileManager1.ShowItems` on Linux so filenames with `&`, `#`, `,`, spaces, Japanese/Unicode, or emoji always open and highlight cleanly in the exact folder.
- **Seamless Upgrade from `v1.0.2`:** Preserves your existing `settings.json`, `history.json`, and `cookies.txt` while automatically removing legacy Python/PyInstaller folders.

---

## 🚀 Core Features

- **Up to 4K / 2K / 1080p Video Downloads (Anti-AV1 H.264):** Prioritizes H.264/AAC MP4 output for wide hardware playback compatibility.
- **Universal Media & File Support:**
  - **Video:** MP4 (H.264), MP4 (Auto), MKV (H.264), MKV (Auto), WEBM, or audio extraction (MP3 / M4A / WAV)
  - **Images:** PNG, JPG, WEBP, BMP, ICO, GIF (pure-Rust native conversion)
  - **Audio:** MP3, M4A, WAV, FLAC, OGG (conversion via FFmpeg)
  - **Documents, Archives & Binaries:** PDF, ZIP, RAR, 7Z, EXE, MSI, DEB, AppImage, ISO, APK, etc. with parallel HTTP Range resuming
- **Multi-Language & Settings Menu:** Defaults to **100% English**, switchable anytime in Settings to **Bahasa Indonesia**, **日本語 (Japanese)**, and **Español (Spanish)**, alongside Light/Dark/System themes, parallel connection count (`1x–8x`), tray behavior, sound toggle, history logging, IDM prompt toggle, and OS startup launch (`HKCU\...\Run` on Windows / XDG Autostart on Linux).
- **Persistent Download History Tab:** Live search, category filters (`All`, `Video`, `Image`, `Audio`, `Document`, `Archive`, `File`), *Open File*, *Reveal in Folder*, *Re-download*, *Copy URL*, and individual/bulk clearing.
- **Draggable Floating Browser Button & Clean Prompt Dismissal:** Drag and reposition the floating download button anywhere on video pages, and cleanly dismiss pending confirmation items with zero stuck prompts.
- **Automatic Browser Cookie Sync:** Syncs live browser cookies (bypassing DPAPI/keyring restrictions) for YouTube memberships and authenticated sites.

---

## 📦 Download & Quick Installation

Download pre-built installers for both platforms from the **[Latest GitHub Release (`v1.0.3`)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/tag/v1.0.3)**:

### 🪟 Windows (10 / 11)
1. Download **`IlhamDownloadManager_Setup_1.0.3.exe`** or **`IlhamDownloadManager_v1.0.3_Windows.zip`**
2. Run the installer *(if upgrading from `v1.0.x`, right-click the **System Tray icon → Quit** first)*
3. Launch the app — `yt-dlp` and `FFmpeg` auto-install on first run with live progress

### 🐧 Linux (`x86_64` / `amd64`)
- **Ubuntu / Debian / Linux Mint / Pop!_OS (`.deb`):**
  ```bash
  sudo apt install ./ilham-download-manager_1.0.3_amd64.deb
  ```
- **Universal Distros (Fedora, Arch, Ubuntu, openSUSE — `.AppImage`):**
  ```bash
  chmod +x IlhamDownloadManager-1.0.3-x86_64.AppImage
  ./IlhamDownloadManager-1.0.3-x86_64.AppImage
  ```
- Or download **`IlhamDownloadManager_v1.0.3_Linux_x86_64.tar.gz`** / **`IlhamDownloadManager_v1.0.3_Linux_Bundle.zip`**.

### 🌐 Install the Browser Extension (Chrome / Brave / Edge / Chromium)
1. Open `chrome://extensions` (Chrome), `brave://extensions` (Brave), `edge://extensions` (Edge), or `chromium://extensions` (Chromium)
2. Enable **Developer mode** (top-right toggle)
3. Click **Load unpacked** and select the `browser-extension/` folder *(accessible quickly via System Tray → **Open Extension Folder**, Windows Start Menu → **Browser Extension Folder**, or `/opt/ilham-download-manager/browser-extension` on Debian/Ubuntu `.deb`)*

---

## 📁 Repository Structure

```text
Ilham-Download-Manager/
├── windows/                         # 🪟 Windows v1.0.3 (Rust + Tauri 2 Thin Installer)
│   ├── src-tauri/                   # Rust backend (Axum API, Multi-segment HTTP, Win32 Shell, Auto-Tools)
│   ├── ui/                          # Luxury Obsidian & Pearl Vanilla HTML/CSS/JS frontend
│   ├── browser-extension/           # Manifest V3 Chrome/Brave/Edge extension (v1.0.3)
│   ├── installer.iss / build.bat    # Inno Setup thin installer & local build script
│   └── README.md / README_INSTALL.txt
│
├── linux/                           # 🐧 Linux v1.0.3 (Rust + Tauri 2 — .deb, AppImage, tar.gz)
│   ├── src-tauri/                   # Rust backend (Axum API, Multi-segment HTTP, XDG/DBus, Auto-Tools)
│   ├── ui/                          # Luxury Obsidian & Pearl Vanilla HTML/CSS/JS frontend
│   ├── browser-extension/           # Manifest V3 Chrome/Brave/Edge/Chromium extension (v1.0.3)
│   ├── build_linux.sh / build_deb.sh
│   └── README.md / README_INSTALL.txt
│
├── .github/workflows/
│   ├── build-windows.yml            # 🤖 CI workflow to build & release Windows Rust Edition
│   └── build-linux.yml              # 🤖 CI workflow to build & release Linux Rust Edition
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
- **`v1.0.3` (Windows & Linux):** Full Rust + Tauri 2 native rewrite for both Windows and Linux, ~5 MB thin installers, `1x–8x` multi-segment parallel HTTP downloader, auto-managed `yt-dlp`/FFmpeg/JS runtime engine, pure-Rust image conversion, lossless UTF-8 filepaths, and native Win32/DBus Open & Reveal.
- **`v1.0.2` (Windows & Linux):** Settings menu, English default + 4 languages, Download History tab, draggable floating browser button, fixed stuck `awaiting_confirm` entries, luxury UI & chibi anime mascot.
- **`v1.0.1` (Windows & Linux):** Added Linux Edition (`.deb`, `.AppImage`, `.tar.gz`) and FFmpeg GPL Shared 8.1 optimization.

---

*Made with ❤️ by [Sakayanagi911](https://github.com/Sakayanagi911) — Powered by Rust, Tauri 2, Axum, yt-dlp, & FFmpeg*
