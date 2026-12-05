# ⬇️ Ilham Download Manager `v1.0.3` — Linux Edition (Rust + Tauri 2)

This directory contains the native **Rust + Tauri 2** desktop application, Vanilla HTML/CSS/JS frontend, Manifest V3 browser extension, and Linux packaging scripts (`.deb`, `.AppImage`, `.tar.gz`) for **Linux `x86_64` / `amd64`**.

> For full cross-platform documentation, API endpoints, and GitHub Releases, see the [main README](../README.md).

## ✨ What's New in `v1.0.3` (Linux)
- **Native Rust + Tauri 2 Rewrite (~15× Lighter):** Replaced the Python + CustomTkinter + Flask bundle with a compiled Rust backend (`Tokio` + `Axum` + `Reqwest`) and native WebKitGTK frontend — reducing `.deb` / `.AppImage` / `.tar.gz` sizes from ~80–120 MB down to **~5–6 MB** with instant startup and minimal idle tray RAM.
- **Multi-Segment Parallel HTTP Engine:** Accelerates direct file downloads (`ZIP`, `ISO`, `DEB`, `TAR.GZ`, `PDF`, media) using configurable `1x–8x` parallel HTTP byte-range streams with `.part.meta.json` resume state and automatic single-stream fallback.
- **Auto-Managed Media Engine (`yt-dlp`, `FFmpeg`, & JS Runtime):** Automatically detects system `ffmpeg` / `yt-dlp` / `node` / `deno`, and fetches missing binaries into `~/.local/share/IlhamDownloadManager/bin/` on first launch (with live progress banner & one-click **Update / Reinstall Engine** in Settings).
- **Pure-Rust Image Conversion:** Native image conversion to `PNG`, `JPG`, `WEBP`, `BMP`, `ICO`, and `GIF`.
- **Native Linux Desktop Integration:**
  - Persistent XDG data in `~/.local/share/IlhamDownloadManager` (preserving existing `v1.0.2` settings, history, and cookies)
  - XDG Autostart (`~/.config/autostart/ilham-download-manager.desktop`, AppImage-aware via `$APPIMAGE`)
  - Native, Flatpak, and Snap browser detection (Brave, Chrome, Chromium, Edge, Firefox, Opera)
  - Direct `xdg-open` file launching and DBus `org.freedesktop.FileManager1.ShowItems` exact file reveal

## 🏗️ Build Locally (Linux)
1. Install Rust (`rustup`) and Tauri 2 Linux dependencies:
   ```bash
   sudo apt install libwebkit2gtk-4.1-dev libgtk-3-dev libayatana-appindicator3-dev librsvg2-dev libssl-dev pkg-config build-essential patchelf
   ```
2. Build `.tar.gz`, `.deb`, and `.AppImage`:
   ```bash
   chmod +x build_linux.sh build_deb.sh
   ./build_linux.sh
   ```
3. Packages are generated in `installer_output/`.

*(Official Linux releases are compiled automatically via GitHub Actions in `.github/workflows/build-linux.yml`.)*
