# ⬇️ Ilham Download Manager `v1.0.3` — Windows Edition (Rust + Tauri 2)

This directory contains the native **Rust + Tauri 2** desktop application, Vanilla HTML/CSS/JS frontend, Manifest V3 browser extension, and Inno Setup thin installer configuration for **Windows 10/11**.

> For full cross-platform documentation, API endpoints, and GitHub Releases, see the [main README](../README.md).

## ✨ What's New in `v1.0.3` (Windows)
- **Native Rust + Tauri 2 Rewrite (~10x Lighter):** Replaced the Python + CustomTkinter + Flask bundle with a compiled Rust backend (`Tokio` + `Axum` + `Reqwest`) and native Windows WebView2 frontend — cutting installer size from ~117 MB down to **under 10 MB** with instant startup and minimal idle tray RAM.
- **Multi-Segment Parallel HTTP Engine:** Accelerates direct file downloads (`ZIP`, `ISO`, `EXE`, `PDF`, media) using configurable `1x–8x` parallel HTTP byte-range streams with exact `.part.meta.json` resume state.
- **Thin Auto-Managed Media Engine (`yt-dlp` & `FFmpeg`):** Automatically downloads and extracts the latest `yt-dlp.exe` and BtbN FFmpeg binaries into `%LOCALAPPDATA%\IlhamDownloadManager\bin\` on first launch (with live progress banner and one-click **Update / Reinstall Engine** in Settings).
- **Pure-Rust Image Conversion:** Native image conversion to `PNG`, `JPG`, `WEBP`, `BMP`, `ICO`, and `GIF` via the Rust `image` crate.
- **Seamless Upgrade from `v1.0.2`:** Inno Setup automatically cleans up legacy `_internal\` and `bin\` directories while keeping your existing `settings.json`, `history.json`, and `cookies.txt`.

## 📁 Architecture (`windows/`)
- `src-tauri/src/lib.rs` — Tauri 2 app setup, single-instance lock, Windows system tray, and IPC commands
- `src-tauri/src/server.rs` — Integrated `Axum` local API server (`127.0.0.1:5000`) with CORS & Private Network Access
- `src-tauri/src/downloader.rs` — Multi-segment parallel HTTP downloader, live metadata prober, pure-Rust image converter, and `yt-dlp`/FFmpeg runner
- `src-tauri/src/tools.rs` — Managed auto-downloader and selective ZIP extractor for `yt-dlp.exe` and `FFmpeg`
- `src-tauri/src/state.rs`, `models.rs`, `paths.rs`, `classify.rs` — Atomic JSON persistence, Windows startup registry (`HKCU\...\Run`), media classification
- `ui/` — Zero-bundler Luxury Obsidian & Pearl SPA (`index.html`, `styles.css`, `i18n.js`, `app.js`, mascot assets)
- `browser-extension/` — Chrome / Brave / Edge Manifest V3 extension (`v1.0.3`)

## 🏗️ Build Locally (Optional)
1. Install [Rust (`rustup`)](https://rustup.rs/) with MSVC Build Tools and [Inno Setup 6](https://jrsoftware.org/isinfo.php).
2. Run:
   ```powershell
   .\build.bat
   ```
3. Outputs are generated in `installer_output\IlhamDownloadManager_Setup_1.0.3.exe` and `installer_output\IlhamDownloadManager_v1.0.3_Windows.zip`.

*(Official Windows releases are compiled automatically via GitHub Actions in `.github/workflows/build-windows.yml`.)*
