#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$APP_DIR"

echo "============================================================"
echo "  Ilham Download Manager v1.0.2 (Linux) - Auto Installer"
echo "============================================================"
echo ""

# 1. Check / install OS packages needed for GUI, FFmpeg, desktop integration & tray
echo "[1/5] Checking system packages (Python3, Tk, FFmpeg, xdg-utils, tray)..."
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
        echo "  Installing apt packages: ${MISSING_PKGS[*]}"
        sudo apt-get update
        sudo apt-get install -y "${MISSING_PKGS[@]}"
    fi
elif command -v dnf >/dev/null 2>&1; then
    sudo dnf install -y python3 python3-tkinter python3-gobject libayatana-appindicator-gtk3 ffmpeg xdg-utils || true
elif command -v pacman >/dev/null 2>&1; then
    sudo pacman -S --needed --noconfirm python tk python-gobject libayatana-appindicator ffmpeg xdg-utils || true
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo "  [!] python3 not found. Please install Python 3.10+ first."
    exit 1
fi

python3 - <<'PY'
try:
    import tkinter
    print("  [OK] Python + Tkinter ready.")
except ImportError:
    print("  [!] tkinter module missing (install python3-tk / tk package).")
    raise SystemExit(1)
PY

# 2. Virtual environment (--system-site-packages keeps apt python3-tk & python3-gi accessible)
echo ""
echo "[2/5] Preparing Python virtual environment (.venv)..."
if [ ! -d "$APP_DIR/.venv" ]; then
    python3 -m venv --system-site-packages "$APP_DIR/.venv"
fi

echo ""
echo "[3/5] Installing Python dependencies..."
"$APP_DIR/.venv/bin/python" -m pip install --upgrade pip --quiet
"$APP_DIR/.venv/bin/pip" install -r "$APP_DIR/requirements.txt"

# 3. Generate PNG icons & ensure executable permissions
echo ""
echo "[4/5] Generating application & extension PNG icons..."
"$APP_DIR/.venv/bin/python" "$APP_DIR/generate_icons.py"
chmod +x "$APP_DIR/start.sh" "$APP_DIR/build_linux.sh" "$APP_DIR/build_deb.sh" 2>/dev/null || true

# 4. Desktop menu entry (.desktop)
echo ""
echo "[5/5] Creating desktop application shortcut (.desktop)..."
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$APPS_DIR"
cat > "$APPS_DIR/ilham-download-manager.desktop" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Ilham Download Manager
GenericName=Download Manager
Comment=Universal Media & Video Downloader (v1.0.2)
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
echo "  Installation Complete!"
echo "============================================================"
echo ""
echo "Launch the app:"
echo "  1. Open from Application Menu -> Ilham Download Manager"
echo "  2. Or run: ./start.sh"
echo ""
echo "Install the Browser Extension:"
echo "  1. Open chrome://extensions (or brave://extensions / edge://extensions)"
echo "  2. Enable 'Developer mode'"
echo "  3. Click 'Load unpacked' and select: $APP_DIR/browser-extension"
echo ""
