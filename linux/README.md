# ⬇️ Ilham Download Manager `v1.0.4` — Linux Edition (Rust + Tauri 2)

This directory contains the native **Rust + Tauri 2** desktop application, Vanilla HTML/CSS/JS frontend, Manifest V3 browser extension, and Linux packaging scripts (`.deb`, `.AppImage`, `.tar.gz`) for **Linux `x86_64` / `amd64`**.

> For full cross-platform documentation, API endpoints, and GitHub Releases, see the [main README](../README.md).

## ✨ What's New in `v1.0.4` (Linux)
- **Instant-Start Pre-Probing & Speed Optimization (`1x–16x`):** Background pre-probing reads HTTP metadata & `yt-dlp` info JSON *before* you click **Start Download**, launching transfers immediately via cached metadata / `--load-info-json` with a pooled HTTP/2 client, `8x` default (up to `16x`) parallel segments, and `256 KB` write buffers.
- **Zero-Duplicate Browser Download Redirection:** Hardened interception using synchronous `downloads.pause`, `downloads.onDeterminingFilename` commit holding, URL deduplication, and completed-file purge (`removeFile` + `erase`).
- **Non-Obstructive YouTube & Video Hover Controls:** Skips YouTube Home/Search/Feed hover previews so Mute/CC icons are never blocked; anchors universal player buttons at top-left (above the video when possible) with hover-grace stability and a 1-click `✕` hide button; defaults YouTube Shorts button to top-left.
- **Exact Completed Filenames, Auto-Close on Open & Frozen Timer:** Always displays the exact saved filename on disk, automatically closes the finished progress modal on clicking **Open**, and stops the elapsed timer immediately on finish/pause/cancel/error.
- **Incognito / Private Window Download Support:** Full `"incognito": "spanning"` extension support with isolated Incognito cookie-store reading, popup **Enable Incognito** helper, and strict privacy isolation (never writes Incognito cookies, queue entries, or history to `~/.local/share/IlhamDownloadManager`).
- **Native Linux Desktop Integration:** XDG data & autostart (`~/.config/autostart/`), native/Flatpak/Snap browser detection, `xdg-open` file launching, and DBus `FileManager1.ShowItems` exact file reveal.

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
