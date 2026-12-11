================================================================
  ILHAM DOWNLOAD MANAGER v1.0.5 - WINDOWS RUST EDITION GUIDE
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
     IlhamDownloadManager_Setup_1.0.5.exe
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
5. (Optional - Incognito Support) Click "Details" on the extension and
   turn ON "Allow in Incognito" (or use the Enable button in the popup).


----------------------------------------------------------------
3. WHAT'S NEW IN v1.0.5 (WINDOWS RUST EDITION)
----------------------------------------------------------------
- Fixed 0% / Stalled Downloads (Direct HTTP & YouTube):
  Dedicated HTTP/1.1 parallel segment client with read/chunk timeouts,
  smart size-based segment scaling, immediate sibling-worker abort +
  clean single-stream fallback, per-host redirect header rebuilding,
  slim ~450 KB pre-probe info JSON, seamless in-flight pre-probe join,
  ephemeral yt-dlp cookie snapshots, PYTHONUNBUFFERED=1, dual stdout+
  stderr progress parsing, live UI safety sync, and clean Chromium
  onDeterminingFilename release.
- Includes all v1.0.4 features: non-obstructive YouTube/video hover
  controls, zero-duplicate browser interception, exact completed
  filenames + auto-close on Open, frozen elapsed timers, and full
  Incognito / Private Window download support.


----------------------------------------------------------------
4. DISTRIBUTION CONTENTS
----------------------------------------------------------------
- IlhamDownloadManager_Setup_1.0.5.exe : Windows Thin Installer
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
