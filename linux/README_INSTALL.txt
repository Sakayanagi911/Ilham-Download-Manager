================================================================
  ILHAM DOWNLOAD MANAGER v1.0.1 (LINUX) - PANDUAN PEMAKAIAN
================================================================

Aplikasi download manager serbaguna untuk Linux (Video YouTube/
sosmed hingga 4K H.264, Audio, Gambar, PDF, ZIP, dan file lainnya).
Sudah terintegrasi dengan Backend Server (Port 5000).


----------------------------------------------------------------
1. CARA INSTALASI DI LINUX
----------------------------------------------------------------
Opsi A — Paket .deb (Ubuntu / Debian / Linux Mint):
  sudo apt install ./ilham-download-manager_1.0.1_amd64.deb

Opsi B — AppImage (Hampir Semua Distro Linux):
  chmod +x IlhamDownloadManager-1.0.1-x86_64.AppImage
  ./IlhamDownloadManager-1.0.1-x86_64.AppImage

Opsi C — Source Code / Script Otomatis:
  chmod +x install.sh start.sh
  ./install.sh
  ./start.sh


----------------------------------------------------------------
2. CARA PASANG BROWSER EXTENSION (CHROME / BRAVE / EDGE)
----------------------------------------------------------------
1. Buka browser Anda, lalu masuk ke halaman Extensions:
   - Google Chrome : ketik  chrome://extensions   di address bar
   - Brave Browser : ketik  brave://extensions    di address bar
   - Microsoft Edge: ketik  edge://extensions     di address bar
   - Chromium      : ketik  chromium://extensions di address bar
2. Aktifkan toggle "Developer mode" / "Mode pengembang".
3. Klik tombol "Load unpacked" / "Muat yang belum dibuka paketnya".
4. Pilih folder "browser-extension" yang ada di folder installer
   atau di folder aplikasi (klik kanan ikon System Tray ->
   "Buka Folder Extension", atau di /opt/ilham-download-manager/browser-extension).


----------------------------------------------------------------
3. CARA PENGGUNAAN & CATATAN LINUX
----------------------------------------------------------------
- Dari Browser: klik tombol "Download with Ilham Download Manager" di
  player video, klik kanan media/link, atau aktifkan "Alihkan semua
  unduhan ke Ilham DM" di popup ekstensi.
- Dari Desktop App: tempel URL ke kolom tautan, pilih kualitas/format,
  lalu klik Download.
- Lokasi Data & Pengaturan:
  ~/.local/share/IlhamDownloadManager/ (settings, queue, cookies, lock)
- System Tray:
  Menutup jendela utama akan memperkecil aplikasi ke System Tray bila
  AppIndicator didukung desktop environment Anda (Ubuntu/KDE/XFCE).
- Efek Suara UI:
  Memakai PipeWire (pw-play), PulseAudio (paplay), ALSA (aplay), atau
  FFplay secara otomatis di latar belakang.
