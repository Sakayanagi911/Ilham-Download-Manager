# ⬇️ Ilham Download Manager `v1.0.5` — Windows Edition (Rust + Tauri 2)

This directory contains the native **Rust + Tauri 2** desktop application, Vanilla HTML/CSS/JS frontend, Manifest V3 browser extension, and Inno Setup thin installer configuration for **Windows 10/11**.

> For full cross-platform documentation, API endpoints, and GitHub Releases, see the [main README](../README.md).

## ✨ What's New in `v1.0.5` (Windows)
- **Zero-Stall Multi-Segment HTTP & YouTube Engine:** Dedicated HTTP/1.1 parallel segment pool with `read_timeout` & per-chunk timeouts, smart size-based segment scaling, immediate sibling-worker abort + original-URL single-stream fallback, per-host cookie rebuilding after redirects, slim ~450 KB pre-probe `.info.json` (25× smaller), seamless in-flight pre-probe joining, ephemeral cookie snapshots (preventing `cookies.txt` locks), `PYTHONUNBUFFERED=1`, and dual `stdout`+`stderr` progress parsing.
- **Always-Clickable Start, Live UI Safety Sync & Clean Extension Handoff:** Never disables Start Download during pre-probing, adds a 1.2s IPC safety sync, and releases Chromium `onDeterminingFilename` callbacks cleanly.
- **Includes All `v1.0.4` Features:** Non-obstructive YouTube/video hover overlays, zero-duplicate browser download redirection, exact completed filenames + auto-close on Open, frozen elapsed timers, and full Incognito / Private Window download support.

## 📁 Architecture (`windows/`)
- `src-tauri/src/lib.rs` — Tauri 2 app setup, single-instance lock, Windows system tray, and IPC commands
- `src-tauri/src/server.rs` — Integrated `Axum` local API server (`127.0.0.1:5000`) with CORS & Private Network Access
- `src-tauri/src/downloader.rs` — Multi-segment parallel HTTP downloader, live metadata prober, pure-Rust image converter, and `yt-dlp`/FFmpeg runner
- `src-tauri/src/tools.rs` — Managed auto-downloader and selective ZIP extractor for `yt-dlp.exe` and `FFmpeg`
- `src-tauri/src/state.rs`, `models.rs`, `paths.rs`, `classify.rs` — Atomic JSON persistence, Windows startup registry (`HKCU\...\Run`), media classification
- `ui/` — Zero-bundler Luxury Obsidian & Pearl SPA (`index.html`, `styles.css`, `i18n.js`, `app.js`, mascot assets)
- `browser-extension/` — Chrome / Brave / Edge Manifest V3 extension (`v1.0.5`)

## 🏗️ Build Locally (Optional)
1. Install [Rust (`rustup`)](https://rustup.rs/) with MSVC Build Tools and [Inno Setup 6](https://jrsoftware.org/isinfo.php).
2. Run:
   ```powershell
   .\build.bat
   ```
3. Outputs are generated in `installer_output\IlhamDownloadManager_Setup_1.0.5.exe` and `installer_output\IlhamDownloadManager_v1.0.5_Windows.zip`.

*(Official Windows releases are compiled automatically via GitHub Actions in `.github/workflows/build-windows.yml`.)*
