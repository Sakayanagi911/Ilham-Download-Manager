# ⬇️ Ilham Download Manager `v1.0.2` — Windows Edition

This directory contains the complete Windows source code, PyInstaller spec, and Inno Setup installer configuration for **Windows 10/11**.

> For full cross-platform documentation, API endpoints, and GitHub Releases, see the [main README](../README.md).

## ✨ What's New in `v1.0.2`
- **Settings Menu & Multi-Language Support:** Both the desktop app and browser extension now default to **100% English**, with selectable **Bahasa Indonesia**, **日本語 (Japanese)**, and **Español (Spanish)** in Settings alongside Light/Dark/System themes, default folder/quality/format/browser cookies, tray minimize toggle, sound toggle, auto-history toggle, IDM prompt toggle, and Windows startup auto-launch (`HKCU\...\Run`).
- **Persistent Download History Tab:** New **History** tab (`history.json`) with live search, category filtering (`All`, `Video`, `Image`, `Audio`, `File`), *Open File*, *Reveal in Folder*, *Redownload Again*, *Copy URL*, and individual/bulk clearing.
- **Draggable Browser Floating Button:** Press and hold with the mouse on the floating download popup button (YouTube & universal HTML5 players) to reposition it anywhere without blocking player controls.
- **Fixed Stuck `Waiting for save location` Items:** Unconfirmed `awaiting_confirm` dialogs are never restored across restarts and can be dismissed directly via `[✕]` or `Clear` in the extension popup, or by closing the dialog.
- **Luxury UI & Custom Chibi Mascot:** New HiDPI sapphire-gold branding icons, crisp `Segoe UI` typography, aligned Settings panels, 2×2 utility buttons grid, and custom anime chibi mascot illustrations.

## 🚀 Run from Source Code
```powershell
pip install -r requirements.txt
python app.py
```
*(Or double-click `start.bat`)*

## 🏗️ Build Standalone `.exe` & Windows Setup Installer
1. Ensure **Python 3.10+**, **FFmpeg GPL Shared 8.1** (`winget install BtbN.FFmpeg.GPL.Shared.8.1`), and **Inno Setup 6** (`winget install JRSoftware.InnoSetup`) are installed.
2. Run:
   ```powershell
   .\build.bat
   ```
3. Clean build outputs will be generated at `installer_output\IlhamDownloadManager_Setup_1.0.2.exe` and `dist\IlhamDownloadManager\`.
