# ⬇️ Ilham Download Manager `v1.0.5` (Windows & Linux — Rust + Tauri 2 Edition)

**Ultra-lightweight desktop download manager for Windows & Linux — seamlessly integrated with Chrome, Brave, Edge, & Chromium (including Incognito / Private Windows).**

[![Version](https://img.shields.io/badge/Version-1.0.5%20Rust%20%2B%20Tauri%202-2563EB?style=flat-square&logo=rust)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/tag/v1.0.5)
[![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6?style=flat-square&logo=windows)](./windows)
[![Linux](https://img.shields.io/badge/Linux-x86__64-FCC624?style=flat-square&logo=linux&logoColor=black)](./linux)
[![Release](https://img.shields.io/github/v/release/Sakayanagi911/Ilham-Download-Manager?style=flat-square&color=10B981)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/latest)

An IDM-inspired desktop download manager rewritten natively in **Rust + Tauri 2** combining three integrated components in one tiny (~5 MB) package:

1. 🖥️ **Desktop GUI App** — Luxury Obsidian & Pearl interface (*Light / Dark / System mode*, custom anime chibi mascot, Settings dialog, Queue & History tabs, and completion chimes) with IDM-style confirmation and live progress modals.
2. 🌐 **Browser Extension (Manifest V3)** — Floating draggable **Download with Ilham Download Manager** button on YouTube and universal `<video>` players, right-click context menu download for any link/image/audio/video/page, and optional browser download interception.
3. ⚙️ **Integrated Local Server (Port 5000)** — Runs natively inside the Rust desktop app (`Axum` + `Tokio`) with **System Tray** background mode, single-instance lock, and `/wakeup` support — no Python or separate terminal needed.

---

## ✨ What's New in `v1.0.5` (Windows & Linux)

- **Zero-Stall Multi-Segment HTTP Engine (`1x–16x`):** Uses a dedicated HTTP/1.1 parallel segment pool (`read_timeout(25s)` + per-chunk timeouts) so each segment runs on a true independent TCP connection, scales connections smartly by file size (`<2 MB` single stream, `2–10 MB` 4x, `10–50 MB` 8x, `>=50 MB` up to 16x), retries incomplete segments up to 3×, aborts sibling workers immediately on CDN rejection to fall back cleanly on the original URL, and strictly scopes cookie/request headers per destination host.
- **Zero-Stall YouTube & Streaming Pre-Probe Engine:** Strips 11 MB+ `automatic_captions` before writing slim ~450 KB `.info.json` files (25× smaller & faster), seamlessly joins in-flight pre-probes instead of spawning duplicate `yt-dlp` processes, uses ephemeral cookie snapshots (eliminating `cookies.txt` lock/corruption races + automatic cookieless retry), sets `PYTHONUNBUFFERED=1`, and parses live progress from both `stdout` & `stderr` (including `[download] XX%` & HLS/DASH fragments).
- **Always-Clickable Start & Live Progress Safety Sync:** Keeps **Start Download** clickable immediately while pre-probing updates live, prevents confirm-to-progress modal races, and includes a 1.2s IPC progress safety sync so the Progress Modal never freezes visually.
- **Hardened Browser Extension Interception (`v1.0.5`):** Always releases Chromium `onDeterminingFilename` callbacks after cancellation and ensures Chrome fallback downloads resume cleanly without getting stuck paused.
- **All `v1.0.4` Enhancements Included:** Non-obstructive YouTube/video hover overlays with hover-grace & `✕` hide, exact completed filenames + auto-close on Open, frozen elapsed timers, and full Incognito / Private Window download support.

---

## 🚀 Core Features

- **Up to 4K / 2K / 1080p Video Downloads (Anti-AV1 H.264):** Prioritizes H.264/AAC MP4 output for wide hardware playback compatibility.
- **Universal Media & File Support:**
  - **Video:** MP4 (H.264), MP4 (Auto), MKV (H.264), MKV (Auto), WEBM, or audio extraction (MP3 / M4A / WAV)
  - **Images:** PNG, JPG, WEBP, BMP, ICO, GIF (pure-Rust native conversion)
  - **Audio:** MP3, M4A, WAV, FLAC, OGG (conversion via FFmpeg)
  - **Documents, Archives & Binaries:** PDF, ZIP, RAR, 7Z, EXE, MSI, DEB, AppImage, ISO, APK, etc. with parallel HTTP Range resuming
- **Multi-Language & Settings Menu:** Defaults to **100% English**, switchable anytime in Settings to **Bahasa Indonesia**, **日本語 (Japanese)**, and **Español (Spanish)**, alongside Light/Dark/System themes, parallel connection count (`1x–16x`), tray behavior, sound toggle, history logging, IDM prompt toggle, and OS startup launch (`HKCU\...\Run` on Windows / XDG Autostart on Linux).
- **Persistent Download History Tab:** Live search, category filters (`All`, `Video`, `Image`, `Audio`, `Document`, `Archive`, `File`), *Open File*, *Reveal in Folder*, *Re-download*, *Copy URL*, and individual/bulk clearing.
- **Draggable Floating Browser Button & Clean Prompt Dismissal:** Drag and reposition the floating download button anywhere on video pages, and cleanly dismiss pending confirmation items with zero stuck prompts.
- **Automatic Browser Cookie Sync:** Syncs live browser cookies (bypassing DPAPI/keyring restrictions) for YouTube memberships and authenticated sites.

---

## 📦 Download & Quick Installation

Download pre-built installers for both platforms from the **[Latest GitHub Release (`v1.0.5`)](https://github.com/Sakayanagi911/Ilham-Download-Manager/releases/tag/v1.0.5)**:

### 🪟 Windows (10 / 11)
1. Download **`IlhamDownloadManager_Setup_1.0.5.exe`** or **`IlhamDownloadManager_v1.0.5_Windows.zip`**
2. Run the installer *(if upgrading from `v1.0.x`, right-click the **System Tray icon → Quit** first)*
3. Launch the app — `yt-dlp` and `FFmpeg` auto-install on first run with live progress

### 🐧 Linux (`x86_64` / `amd64`)
- **Ubuntu / Debian / Linux Mint / Pop!_OS (`.deb`):**
  ```bash
  sudo apt install ./ilham-download-manager_1.0.5_amd64.deb
  ```
- **Universal Distros (Fedora, Arch, Ubuntu, openSUSE — `.AppImage`):**
  ```bash
  chmod +x IlhamDownloadManager-1.0.5-x86_64.AppImage
  ./IlhamDownloadManager-1.0.5-x86_64.AppImage
  ```
- Or download **`IlhamDownloadManager_v1.0.5_Linux_x86_64.tar.gz`** / **`IlhamDownloadManager_v1.0.5_Linux_Bundle.zip`**.

### 🌐 Install the Browser Extension (Chrome / Brave / Edge / Chromium)
1. Open `chrome://extensions` (Chrome), `brave://extensions` (Brave), `edge://extensions` (Edge), or `chromium://extensions` (Chromium)
2. Enable **Developer mode** (top-right toggle)
3. Click **Load unpacked** (or **Reload** if upgrading) and select the `browser-extension/` folder *(accessible quickly via System Tray → **Open Extension Folder**, Windows Start Menu → **Browser Extension Folder**, or `/opt/ilham-download-manager/browser-extension` on Debian/Ubuntu `.deb`)*
4. *(Optional — for Incognito / Private Windows)* Click **Details** on Ilham Download Manager → enable **Allow in Incognito** (or click the **Enable** prompt inside the extension popup)

---

## 📁 Repository Structure

```text
Ilham-Download-Manager/
├── windows/                         # 🪟 Windows v1.0.5 (Rust + Tauri 2 Thin Installer)
│   ├── src-tauri/                   # Rust backend (Axum API, Pre-Probe, 16x HTTP, Incognito, Win32 Shell)
│   ├── ui/                          # Luxury Obsidian & Pearl Vanilla HTML/CSS/JS frontend
│   ├── browser-extension/           # Manifest V3 Chrome/Brave/Edge extension (v1.0.5)
│   ├── installer.iss / build.bat    # Inno Setup thin installer & local build script
│   └── README.md / README_INSTALL.txt
│
├── linux/                           # 🐧 Linux v1.0.5 (Rust + Tauri 2 — .deb, AppImage, tar.gz)
│   ├── src-tauri/                   # Rust backend (Axum API, Pre-Probe, 16x HTTP, Incognito, XDG/DBus)
│   ├── ui/                          # Luxury Obsidian & Pearl Vanilla HTML/CSS/JS frontend
│   ├── browser-extension/           # Manifest V3 Chrome/Brave/Edge/Chromium extension (v1.0.5)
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
- **`v1.0.5` (Windows & Linux):** Critical fix for 0% / stalled downloads across HTTP multi-segment & YouTube (`HTTP/1.1` parallel pool with `read_timeout` + immediate sibling abort, per-host redirect header rebuilding, slim 450 KB pre-probe `.info.json`, in-flight pre-probe joining, ephemeral `yt-dlp` cookie snapshots, `PYTHONUNBUFFERED=1`, `stdout`+`stderr` progress parsing, UI safety-sync, and Chromium `onDeterminingFilename` release).
- **`v1.0.4` (Windows & Linux):** Instant-start background pre-probing (`--load-info-json`), `1x–16x` parallel speed boost (`8x` default + pooled HTTP/2 + `256 KB` write buffers), zero-duplicate browser download redirection (`onDeterminingFilename` + completed-file purge), non-obstructive YouTube/video hover overlays with hover-grace & `✕` hide, exact completed filenames + auto-close on Open, frozen elapsed timers, and full Incognito / Private Window download support.
- **`v1.0.3` (Windows & Linux):** Full Rust + Tauri 2 native rewrite for both Windows and Linux, ~5 MB thin installers, `1x–8x` multi-segment parallel HTTP downloader, auto-managed `yt-dlp`/FFmpeg/JS runtime engine, pure-Rust image conversion, lossless UTF-8 filepaths, and native Win32/DBus Open & Reveal.
- **`v1.0.2` (Windows & Linux):** Settings menu, English default + 4 languages, Download History tab, draggable floating browser button, fixed stuck `awaiting_confirm` entries, luxury UI & chibi anime mascot.
- **`v1.0.1` (Windows & Linux):** Added Linux Edition (`.deb`, `.AppImage`, `.tar.gz`) and FFmpeg GPL Shared 8.1 optimization.

---

*Made with ❤️ by [Sakayanagi911](https://github.com/Sakayanagi911) — Powered by Rust, Tauri 2, Axum, yt-dlp, & FFmpeg*
