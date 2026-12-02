================================================================
  ILHAM DOWNLOAD MANAGER v1.0.2 (LINUX) - INSTALLATION & GUIDE
================================================================

Universal desktop download manager for Linux (YouTube/social
videos up to 4K H.264, Audio, Images, PDF, ZIP, and any file).
Includes an integrated local backend server (Port 5000).


----------------------------------------------------------------
1. INSTALLING ON LINUX
----------------------------------------------------------------
Option A — Debian / Ubuntu Package (.deb):
  sudo apt install ./ilham-download-manager_1.0.2_amd64.deb

Option B — Portable AppImage (Most Linux Distros):
  chmod +x IlhamDownloadManager-1.0.2-x86_64.AppImage
  ./IlhamDownloadManager-1.0.2-x86_64.AppImage

Option C — Auto-Installer from Source:
  chmod +x install.sh start.sh
  ./install.sh
  ./start.sh


----------------------------------------------------------------
2. INSTALLING THE BROWSER EXTENSION (CHROME / BRAVE / EDGE)
----------------------------------------------------------------
1. Open your browser's Extensions page:
   - Google Chrome :  chrome://extensions
   - Brave Browser :  brave://extensions
   - Microsoft Edge:  edge://extensions
   - Chromium      :  chromium://extensions
2. Enable "Developer mode" (top-right toggle).
3. Click "Load unpacked" and choose the "browser-extension" folder
   from your package or right-click the System Tray icon ->
   "Open Extension Folder" (or /opt/ilham-download-manager/browser-extension).
4. Pin the Ilham Download Manager icon in your browser toolbar.


----------------------------------------------------------------
3. WHAT'S NEW & USAGE NOTES (v1.0.2)
----------------------------------------------------------------
- Language & Settings: Defaults to English; open Settings to switch
  to Bahasa Indonesia, Japanese, or Spanish, adjust theme
  (Light/Dark/System), sound effects, history logging, tray close
  behavior, and Linux autostart (~/.config/autostart/).
- Download History: Browse completed downloads in the History tab
  with live search, category filter, Open File, Reveal in Folder,
  Redownload Again, and Clear History.
- Draggable Popup Button: Press and hold on the floating browser
  download button to drag it away from player controls.
- Dismiss Pending Prompts: Unconfirmed "Waiting for save location"
  entries can be removed with [x] or Clear in the extension popup.
- Data & Config Directory:
  ~/.local/share/IlhamDownloadManager/ (settings, history, queue, cookies)
- System Tray & Sound:
  Uses AppIndicator/GTK tray support and non-blocking PipeWire
  (pw-play), PulseAudio (paplay), ALSA (aplay), or FFplay chimes.
