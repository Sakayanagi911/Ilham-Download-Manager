================================================================
  ILHAM DOWNLOAD MANAGER v1.0.3 - WINDOWS RUST EDITION GUIDE
================================================================

Ultra-lightweight Rust + Tauri 2 desktop download manager for
Windows 10/11 (YouTube & social videos up to 4K H.264, multi-
segment parallel direct HTTP files, pure-Rust image conversion,
audio, documents, archives, and any web file).

Includes an integrated native Rust local API server (Port 5000)
and automatic first-run setup for yt-dlp & FFmpeg — no Python,
terminal, or bloated runtime required.


----------------------------------------------------------------
1. INSTALLING ON WINDOWS
----------------------------------------------------------------
1. Double-click:
     IlhamDownloadManager_Setup_1.0.3.exe
2. Follow the setup wizard to completion (Next -> Install -> Finish).
3. Launch Ilham Download Manager from the Desktop shortcut or Start Menu.
   - If upgrading from v1.0.0 - v1.0.2, quit the older tray app first
     (right-click System Tray icon -> Quit). The installer automatically
     removes legacy Python files while keeping your settings & history.
4. On first launch, the app automatically downloads the latest yt-dlp
   and FFmpeg binaries into %LOCALAPPDATA%\IlhamDownloadManager\bin\.
   Direct HTTP files and image downloads work immediately!


----------------------------------------------------------------
2. INSTALLING THE BROWSER EXTENSION (CHROME / BRAVE / EDGE)
----------------------------------------------------------------
1. Open your browser's Extensions page:
   - Google Chrome :  chrome://extensions
   - Brave Browser :  brave://extensions
   - Microsoft Edge:  edge://extensions
2. Turn ON "Developer mode" (top-right toggle).
3. Click "Load unpacked" and choose the "browser-extension" folder from:
   - This release folder, OR
   - The installation folder (Start Menu -> "Browser Extension Folder",
     or right-click System Tray icon -> "Open Extension Folder").
4. Pin the Ilham Download Manager icon in your browser toolbar.


----------------------------------------------------------------
3. WHAT'S NEW IN v1.0.3 (WINDOWS RUST EDITION)
----------------------------------------------------------------
- Native Rust + Tauri 2 Rewrite (~10x Smaller Installer):
  Replaced the heavy Python/Tkinter bundle (~120 MB) with a tiny,
  blazing-fast native Rust binary using Windows WebView2 (~5-10 MB).
- Multi-Segment Parallel HTTP Engine (up to 8x Connections):
  Large direct files download across parallel byte-range streams with
  exact .part.meta.json resume support after pause or interruption.
- Thin Auto-Managed Media Engine:
  Automatically fetches and updates the latest yt-dlp & FFmpeg binaries
  on first run or on demand from Settings -> Update / Reinstall Engine.
- Pure-Rust Image Converter:
  Convert downloaded images to PNG, JPG, WEBP, BMP, ICO, or GIF natively.
- Full v1.0.2 Feature Parity:
  English default + Indonesian/Japanese/Spanish, Light/Dark/System theme,
  Chibi Mascot UI, Download History with search & filters, draggable
  browser button, cookie sync, system tray, and clean prompt dismissal.


----------------------------------------------------------------
4. DISTRIBUTION CONTENTS
----------------------------------------------------------------
- IlhamDownloadManager_Setup_1.0.3.exe : Windows Thin Installer
- browser-extension/                   : Extension for Chrome/Brave/Edge
- README.txt                           : This guide


----------------------------------------------------------------
5. TROUBLESHOOTING
----------------------------------------------------------------
- Extension shows "Server offline":
  Make sure Ilham Download Manager is running (check System Tray).
- YouTube / streaming site needs engine update:
  Open Settings -> Media Engine -> click "Update / Reinstall Engine".
- Uninstall:
  Use Start Menu -> Ilham Download Manager -> Uninstall, or Windows
  Settings -> Apps.
