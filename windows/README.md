# ⬇️ Ilham Download Manager `v1.0.4` — Windows Edition (Rust + Tauri 2)

This directory contains the native **Rust + Tauri 2** desktop application, Vanilla HTML/CSS/JS frontend, Manifest V3 browser extension, and Inno Setup thin installer configuration for **Windows 10/11**.

> For full cross-platform documentation, API endpoints, and GitHub Releases, see the [main README](../README.md).

## ✨ What's New in `v1.0.4` (Windows)
- **Instant-Start Pre-Probing & Speed Optimization (`1x–16x`):** Background pre-probing reads HTTP metadata & `yt-dlp` info JSON *before* you click **Start Download**, launching transfers immediately on click via cached metadata / `--load-info-json` alongside a pooled HTTP/2 client, `8x` default (up to `16x`) parallel segments, and `256 KB` write buffers.
- **Zero-Duplicate Browser Download Redirection:** Hardened interception using synchronous `downloads.pause`, `downloads.onDeterminingFilename` commit holding, URL deduplication, and completed-file purge (`removeFile` + `erase`).
- **Non-Obstructive YouTube & Video Hover Controls:** Skips YouTube Home/Search/Feed hover previews so Mute/CC icons are never blocked; anchors universal player buttons at top-left (above the video when possible) with hover-grace stability and a 1-click `✕` hide button; defaults YouTube Shorts button to top-left.
- **Exact Completed Filenames, Auto-Close on Open & Frozen Timer:** Always displays the exact saved filename on disk, automatically closes the finished progress modal when clicking **Open**, and stops the elapsed timer immediately upon completion/pause/cancel/error.
- **Incognito / Private Window Download Support:** Full `"incognito": "spanning"` extension support with isolated Incognito cookie-store reading, popup **Enable Incognito** helper, and strict desktop privacy isolation (never persists Incognito cookies, queue entries, or history to disk).

## 📁 Architecture (`windows/`)
- `src-tauri/src/lib.rs` — Tauri 2 app setup, single-instance lock, Windows system tray, and IPC commands
- `src-tauri/src/server.rs` — Integrated `Axum` local API server (`127.0.0.1:5000`) with CORS & Private Network Access
- `src-tauri/src/downloader.rs` — Multi-segment parallel HTTP downloader, live metadata prober, pure-Rust image converter, and `yt-dlp`/FFmpeg runner
- `src-tauri/src/tools.rs` — Managed auto-downloader and selective ZIP extractor for `yt-dlp.exe` and `FFmpeg`
- `src-tauri/src/state.rs`, `models.rs`, `paths.rs`, `classify.rs` — Atomic JSON persistence, Windows startup registry (`HKCU\...\Run`), media classification
- `ui/` — Zero-bundler Luxury Obsidian & Pearl SPA (`index.html`, `styles.css`, `i18n.js`, `app.js`, mascot assets)
- `browser-extension/` — Chrome / Brave / Edge Manifest V3 extension (`v1.0.4`)

## 🏗️ Build Locally (Optional)
1. Install [Rust (`rustup`)](https://rustup.rs/) with MSVC Build Tools and [Inno Setup 6](https://jrsoftware.org/isinfo.php).
2. Run:
   ```powershell
   .\build.bat
   ```
3. Outputs are generated in `installer_output\IlhamDownloadManager_Setup_1.0.4.exe` and `installer_output\IlhamDownloadManager_v1.0.4_Windows.zip`.

*(Official Windows releases are compiled automatically via GitHub Actions in `.github/workflows/build-windows.yml`.)*
