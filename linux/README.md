# ⬇️ Ilham Download Manager `v1.0.5` — Linux Edition (Rust + Tauri 2)

This directory contains the native **Rust + Tauri 2** desktop application, Vanilla HTML/CSS/JS frontend, Manifest V3 browser extension, and Linux packaging scripts (`.deb`, `.AppImage`, `.tar.gz`) for **Linux `x86_64` / `amd64`**.

> For full cross-platform documentation, API endpoints, and GitHub Releases, see the [main README](../README.md).

## ✨ What's New in `v1.0.5` (Linux)
- **Zero-Stall Multi-Segment HTTP & YouTube Engine:** Dedicated HTTP/1.1 parallel segment pool with `read_timeout` & per-chunk timeouts, smart size-based segment scaling, immediate sibling-worker abort + original-URL single-stream fallback, per-host cookie rebuilding after redirects, slim ~450 KB pre-probe `.info.json` (25× smaller), seamless in-flight pre-probe joining, ephemeral cookie snapshots (preventing `cookies.txt` locks), `PYTHONUNBUFFERED=1`, and dual `stdout`+`stderr` progress parsing.
- **Always-Clickable Start, Live UI Safety Sync & Clean Extension Handoff:** Never disables Start Download during pre-probing, adds a 1.2s IPC safety sync, and releases Chromium `onDeterminingFilename` callbacks cleanly.
- **Includes All `v1.0.4` Features & Native Linux Desktop Integration:** Non-obstructive YouTube/video hover overlays, zero-duplicate browser download redirection, exact completed filenames + auto-close on Open, frozen elapsed timers, Incognito / Private Window support, XDG Autostart, `xdg-open`, and DBus `FileManager1.ShowItems`.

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
