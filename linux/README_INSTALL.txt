================================================================
  ILHAM DOWNLOAD MANAGER v1.0.4 - LINUX RUST EDITION GUIDE
================================================================

Ultra-lightweight Rust + Tauri 2 desktop download manager for
Linux x86_64 / amd64 (YouTube & social videos up to 4K H.264,
1x-16x multi-segment parallel direct HTTP files, instant pre-probe,
Incognito privacy downloads, pure-Rust image conversion, audio,
documents, archives, and any web file).

Includes an integrated native Rust local API server (Port 5000)
and automatic first-run setup for yt-dlp & FFmpeg — no Python,
virtual environment, or manual terminal setup required.


----------------------------------------------------------------
1. INSTALLING ON LINUX
----------------------------------------------------------------
A. Ubuntu / Debian / Linux Mint / Pop!_OS (.deb):
   sudo apt install ./ilham-download-manager_1.0.4_amd64.deb
   Then launch "Ilham Download Manager" from your Applications menu
   or run: ilham-download-manager

B. Universal Distros — Fedora, Arch, Ubuntu, openSUSE (.AppImage):
   chmod +x IlhamDownloadManager-1.0.4-x86_64.AppImage
   ./IlhamDownloadManager-1.0.4-x86_64.AppImage

C. Portable Archive (.tar.gz):
   tar -xzf IlhamDownloadManager_v1.0.4_Linux_x86_64.tar.gz
   cd IlhamDownloadManager
   ./IlhamDownloadManager

On first launch, yt-dlp and FFmpeg (if not already installed on your
system) are downloaded automatically into:
  ~/.local/share/IlhamDownloadManager/bin/
Direct HTTP file and image downloads work immediately!


----------------------------------------------------------------
2. INSTALLING THE BROWSER EXTENSION (CHROME / BRAVE / EDGE / CHROMIUM)
----------------------------------------------------------------
1. Open your browser's Extensions page:
   - Google Chrome :  chrome://extensions
   - Brave Browser :  brave://extensions
   - Microsoft Edge:  edge://extensions
   - Chromium      :  chromium://extensions
2. Turn ON "Developer mode" (top-right toggle).
3. Click "Load unpacked" and choose the "browser-extension" folder:
   - Debian/Ubuntu .deb: /opt/ilham-download-manager/browser-extension
   - Or click "Extension" in the app header / System Tray -> "Open Extension Folder".
4. Pin the Ilham Download Manager icon in your browser toolbar.
5. (Optional - Incognito Support) Click "Details" on the extension and
   turn ON "Allow in Incognito" (or use the Enable button in the popup).


----------------------------------------------------------------
3. WHAT'S NEW IN v1.0.4 (LINUX RUST EDITION)
----------------------------------------------------------------
- Instant-Start Pre-Probing & Speed Boost (up to 16x Parallel):
  File & video metadata finishes probing BEFORE you click Start Download,
  so transfers launch immediately using cached HTTP metadata or
  yt-dlp --load-info-json, 8x default (up to 16x) parallel segments,
  pooled HTTP/2 keep-alive, and 256 KB write buffers.
- Strict Browser Download Redirection (No Duplicates):
  Synchronous pause + filename commit hold + URL deduplication +
  completed-file purge guarantee downloads route cleanly to Ilham DM.
- Non-Obstructive YouTube & Video Hover Controls:
  Skips YouTube feed hover-preview thumbnails (never blocks Mute/CC),
  anchors universal video buttons top-left with hover-grace stability
  and a 1-click hide (x) button, and places Shorts button top-left.
- Exact Completed Filenames, Auto-Close on Open & Frozen Timer:
  Displays exact saved disk filenames everywhere, auto-closes the
  finished progress popup on clicking Open, and freezes elapsed time
  immediately upon completion, pause, cancellation, or error.
- Incognito / Private Window Support:
  Full Manifest V3 spanning Incognito mode with isolated Incognito
  cookie reading and strict zero-persistence privacy (never writes
  Incognito cookies, queue entries, or history to disk).


----------------------------------------------------------------
4. TROUBLESHOOTING
----------------------------------------------------------------
- Extension shows "Server offline":
  Make sure Ilham Download Manager is running (check System Tray).
- AppImage won't start on Ubuntu 24.04+:
  Install FUSE 2: sudo apt install libfuse2t64
  (or use the native .deb package instead).
- Uninstall (.deb):
  sudo apt remove ilham-download-manager
