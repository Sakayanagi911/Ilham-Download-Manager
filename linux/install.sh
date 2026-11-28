#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$APP_DIR"

echo "============================================================"
echo "  Ilham Download Manager v1.0.1 (Linux) - Auto Installer"
echo "============================================================"
echo ""

# 1. Check / install OS packages needed for GUI, FFmpeg, desktop integration & tray
echo "[1/5] Memeriksa paket sistem (Python3, Tk, FFmpeg, xdg-utils, tray)..."
if command -v apt-get >/dev/null 2>&1; then
    MISSING_PKGS=()
    dpkg -s python3 >/dev/null 2>&1 || MISSING_PKGS+=(python3)
    dpkg -s python3-venv >/dev/null 2>&1 || MISSING_PKGS+=(python3-venv)
    dpkg -s python3-tk >/dev/null 2>&1 || MISSING_PKGS+=(python3-tk)
    dpkg -s python3-pil.imagetk >/dev/null 2>&1 || MISSING_PKGS+=(python3-pil.imagetk)
    dpkg -s python3-gi >/dev/null 2>&1 || MISSING_PKGS+=(python3-gi)
    dpkg -s gir1.2-ayatanaappindicator3-0.1 >/dev/null 2>&1 || MISSING_PKGS+=(gir1.2-ayatanaappindicator3-0.1)
    command -v ffmpeg >/dev/null 2>&1 || MISSING_PKGS+=(ffmpeg)
    command -v xdg-open >/dev/null 2>&1 || MISSING_PKGS+=(xdg-utils)

    if [ ${#MISSING_PKGS[@]} -gt 0 ]; then
        echo "  Menginstal paket apt: ${MISSING_PKGS[*]}"
        sudo apt-get update
        sudo apt-get install -y "${MISSING_PKGS[@]}"
    fi
elif command -v dnf >/dev/null 2>&1; then
    sudo dnf install -y python3 python3-tkinter python3-gobject libayatana-appindicator-gtk3 ffmpeg xdg-utils || true
elif command -v pacman >/dev/null 2>&1; then
    sudo pacman -S --needed --noconfirm python tk python-gobject libayatana-appindicator ffmpeg xdg-utils || true
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo "  [!] python3 tidak ditemukan. Silakan instal Python 3.10+ terlebih dahulu."
    exit 1
fi

python3 - <<'PY'
try:
    import tkinter
    print("  [OK] Python + Tkinter siap.")
except ImportError:
    print("  [!] Modul tkinter belum terpasang (install paket python3-tk / tk).")
    raise SystemExit(1)
PY

# 2. Virtual environment (--system-site-packages keeps apt python3-tk & python3-gi accessible)
echo ""
echo "[2/5] Menyiapkan Python virtual environment (.venv)..."
if [ ! -d "$APP_DIR/.venv" ]; then
    python3 -m venv --system-site-packages "$APP_DIR/.venv"
fi

echo ""
echo "[3/5] Menginstal dependensi Python..."
"$APP_DIR/.venv/bin/python" -m pip install --upgrade pip --quiet
"$APP_DIR/.venv/bin/pip" install -r "$APP_DIR/requirements.txt"

# 3. Generate PNG icons & ensure executable permissions
echo ""
echo "[4/5] Membuat ikon aplikasi & ekstensi..."
"$APP_DIR/.venv/bin/python" "$APP_DIR/generate_icons.py"
chmod +x "$APP_DIR/start.sh" "$APP_DIR/build_linux.sh" "$APP_DIR/build_deb.sh" 2>/dev/null || true

# 4. Desktop menu entry (.desktop)
echo ""
echo "[5/5] Membuat shortcut menu aplikasi (.desktop)..."
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$APPS_DIR"
cat > "$APPS_DIR/ilham-download-manager.desktop" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Ilham Download Manager
GenericName=Download Manager
Comment=Universal Media & Video Downloader (v1.0.1)
Exec="$APP_DIR/start.sh" --tray-on-close
Icon=$APP_DIR/app_icon.png
Terminal=false
Categories=Network;Utility;AudioVideo;
StartupWMClass=Ilham Download Manager
EOF
chmod +x "$APPS_DIR/ilham-download-manager.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true

echo ""
echo "============================================================"
echo "  Instalasi Selesai!"
echo "============================================================"
echo ""
echo "Cara menjalankan:"
echo "  1. Buka lewat Menu Aplikasi -> Ilham Download Manager"
echo "  2. Atau jalankan: ./start.sh"
echo ""
echo "Pasang Browser Extension:"
echo "  1. Buka chrome://extensions (atau brave://extensions / edge://extensions)"
echo "  2. Aktifkan 'Developer mode'"
echo "  3. Klik 'Load unpacked' dan pilih: $APP_DIR/browser-extension"
echo ""
