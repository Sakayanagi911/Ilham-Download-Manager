#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$APP_DIR"
VERSION="1.0.2"
ARCH="$(uname -m)"

echo "============================================"
echo "  Ilham Download Manager v$VERSION - Linux Build"
echo "============================================"

if [ -x "$APP_DIR/.venv/bin/python" ]; then
    PY="$APP_DIR/.venv/bin/python"
else
    PY="$(command -v python3)"
fi

echo "[1/5] Generating PNG icons..."
"$PY" "$APP_DIR/generate_icons.py"

echo "[2/5] Verifying PyInstaller & pystray..."
"$PY" -m pip install pyinstaller pystray Pillow --quiet

echo "[3/5] Running PyInstaller..."
rm -rf dist/IlhamDownloadManager build/
"$PY" -m PyInstaller --noconfirm --clean --log-level WARN build_linux.spec

echo "[4/5] Preparing portable bundle (browser-extension, README.txt, bin/)..."
mkdir -p dist/IlhamDownloadManager/bin
if [ -x "$APP_DIR/bin/ffmpeg" ]; then
    cp -a "$APP_DIR/bin/." dist/IlhamDownloadManager/bin/
    echo "  Copied bundled FFmpeg from bin/"
    if [ -d "$APP_DIR/lib" ]; then
        mkdir -p dist/IlhamDownloadManager/lib
        cp -a "$APP_DIR/lib/." dist/IlhamDownloadManager/lib/
        echo "  Copied shared FFmpeg libs from lib/"
    fi
elif command -v ffmpeg >/dev/null 2>&1; then
    echo "  Note: menggunakan FFmpeg sistem di PATH (atau taruh ffmpeg/ffprobe di bin/)."
fi

cp -r "$APP_DIR/browser-extension" dist/IlhamDownloadManager/browser-extension
cp "$APP_DIR/README_INSTALL.txt" dist/IlhamDownloadManager/README.txt
cp "$APP_DIR/app_icon.png" dist/IlhamDownloadManager/app_icon.png
cp "$APP_DIR/app_logo.png" dist/IlhamDownloadManager/app_logo.png
cp "$APP_DIR/app_mascot.png" dist/IlhamDownloadManager/app_mascot.png
cp "$APP_DIR/mascot_badge.png" dist/IlhamDownloadManager/mascot_badge.png

echo "[5/5] Creating shareable packages in installer_output/..."
rm -rf installer_output
mkdir -p installer_output
cp "$APP_DIR/README_INSTALL.txt" installer_output/README.txt
cp -r "$APP_DIR/browser-extension" installer_output/browser-extension

TAR_NAME="IlhamDownloadManager_v${VERSION}_Linux_${ARCH}.tar.gz"
tar -czf "installer_output/$TAR_NAME" -C dist IlhamDownloadManager
echo "  Created installer_output/$TAR_NAME"

# Build .deb if dpkg-deb exists
if command -v dpkg-deb >/dev/null 2>&1; then
    bash "$APP_DIR/build_deb.sh"
fi

# Build AppImage if appimagetool is available
if command -v appimagetool >/dev/null 2>&1; then
    echo "  Building AppImage via appimagetool..."
    rm -rf build_appdir
    mkdir -p build_appdir/usr/bin build_appdir/usr/share/applications build_appdir/usr/share/icons/hicolor/256x256/apps
    cp -a dist/IlhamDownloadManager/. build_appdir/usr/bin/
    cp "$APP_DIR/app_icon.png" build_appdir/ilham-download-manager.png
    cp "$APP_DIR/app_icon.png" build_appdir/usr/share/icons/hicolor/256x256/apps/ilham-download-manager.png
    cat > build_appdir/ilham-download-manager.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=Ilham Download Manager
Comment=Universal Media & Video Downloader
Exec=IlhamDownloadManager
Icon=ilham-download-manager
Categories=Network;Utility;
Terminal=false
EOF
    cp build_appdir/ilham-download-manager.desktop build_appdir/usr/share/applications/
    cat > build_appdir/AppRun <<'EOF'
#!/usr/bin/env bash
HERE="$(dirname "$(readlink -f "${0}")")"
export PATH="$HERE/usr/bin:$HERE/usr/bin/bin:$PATH"
exec "$HERE/usr/bin/IlhamDownloadManager" "$@"
EOF
    chmod +x build_appdir/AppRun
    APPIMAGE_EXTRACT_AND_RUN=1 ARCH=x86_64 appimagetool --no-appstream build_appdir "installer_output/IlhamDownloadManager-${VERSION}-${ARCH}.AppImage"
    chmod +x "installer_output/IlhamDownloadManager-${VERSION}-${ARCH}.AppImage"
    rm -rf build_appdir
fi

rm -rf build __pycache__
echo ""
echo "============================================"
echo "  BUILD COMPLETE!"
echo "  Output: installer_output/"
echo "============================================"
