================================================================
  ILHAM DOWNLOAD MANAGER v1.0.0 - PANDUAN INSTALASI & PEMAKAIAN
================================================================

Aplikasi download manager serbaguna untuk Windows (Video YouTube/
sosmed hingga 4K H.264, Audio, Gambar, PDF, ZIP, dan file lainnya).
Sudah terintegrasi dengan Backend Server (Port 5000) & FFmpeg bawaan.
Tidak perlu install Python, terminal, atau setting manual!


----------------------------------------------------------------
1. CARA INSTALASI APLIKASI (WINDOWS)
----------------------------------------------------------------
1. Klik 2 kali file:
     IlhamDownloadManager_Setup_1.0.0.exe
2. Ikuti langkah instalasi hingga selesai (Next -> Install -> Finish).
3. Aplikasi akan otomatis terbuka dan siap digunakan.


----------------------------------------------------------------
2. CARA PASANG BROWSER EXTENSION (CHROME / BRAVE / EDGE)
----------------------------------------------------------------
Agar tombol download otomatis muncul di browser dan semua unduhan
bisa dialihkan langsung ke Ilham Download Manager:

1. Buka browser Anda, lalu masuk ke halaman Extensions:
   - Google Chrome : ketik  chrome://extensions   di address bar
   - Brave Browser : ketik  brave://extensions    di address bar
   - Microsoft Edge: ketik  edge://extensions     di address bar
2. Aktifkan toggle "Developer mode" / "Mode pengembang"
   (di pojok kanan atas).
3. Klik tombol "Load unpacked" / "Muat yang belum dibuka paketnya".
4. Pilih folder "browser-extension" yang ada di:
   - Folder installer ini (sebelum/sesudah install), ATAU
   - Folder instalasi aplikasi (bisa dibuka cepat lewat Start Menu ->
     "Folder Browser Extension", atau klik kanan ikon aplikasi di
     System Tray pojok kanan bawah -> "Buka Folder Extension").
5. Disarankan PIN ikon extension Ilham Download Manager di toolbar
   browser agar mudah diakses.


----------------------------------------------------------------
3. CARA PENGGUNAAN
----------------------------------------------------------------
A. Dari Browser (Otomatis & Praktis):
   - Buka YouTube atau situs video lain -> tombol melayang
     "Download with Ilham Download Manager" akan muncul di player.
   - Klik ikon extension di toolbar -> atur opsi:
     * Aktifkan "Alihkan semua unduhan ke Ilham DM" untuk menangkap
       klik tombol Download / Save As langsung dari browser.
     * Klik kanan pada gambar/audio/dokumen/tautan -> pilih
       "Download with Ilham Download Manager".
   - Jendela konfirmasi (pilih lokasi simpan, nama file, kualitas,
     dan format) akan muncul secara otomatis.

B. Dari Aplikasi Desktop:
   - Tempel (Paste) URL ke kolom tautan, pilih folder/kualitas/format,
     lalu klik Download.
   - Video Membership: Pastikan akun browser sudah login dan extension
     terpasang. Cookies akan tersinkron otomatis ke aplikasi.

C. System Tray (Tetap Aktif di Background):
   - Menutup jendela utama (tombol X) akan memperkecil aplikasi ke
     System Tray (pojok kanan bawah taskbar sebelah jam Windows) agar
     server tetap siap menerima permintaan dari browser.
   - Klik ganda ikon tray untuk membuka kembali jendela utama, atau
     klik kanan -> "Keluar" untuk menutup aplikasi sepenuhnya.


----------------------------------------------------------------
4. ISI FOLDER DISTRIBUSI (SIAP KIRIM KE TEMAN)
----------------------------------------------------------------
- IlhamDownloadManager_Setup_1.0.0.exe : Installer utama Windows
- browser-extension/                   : Extension untuk Chrome/Brave/Edge
- README.txt                           : File panduan ini


----------------------------------------------------------------
5. TROUBLESHOOTING SINGKAT
----------------------------------------------------------------
- Extension bertuliskan "Server offline":
  Pastikan Ilham Download Manager sudah berjalan (cek ikon biru di
  System Tray pojok kanan bawah Windows).
- Gagal menggabungkan video 1080p/4K:
  Aplikasi sudah membawa FFmpeg di folder "bin\". Jangan hapus folder
  "bin\" di dalam folder instalasi.
- Uninstall aplikasi:
  Buka Start Menu -> Ilham Download Manager -> Uninstall, atau melalui
  Windows Settings -> Apps -> Installed Apps.
