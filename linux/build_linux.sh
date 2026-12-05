#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$APP_DIR"
VERSION="1.0.3"
ARCH="$(uname -m)"

echo "==================================================================="
echo "  Ilham Download Manager v$VERSION - Linux Rust + Tauri 2 Build"
echo "==================================================================="

if ! command -v cargo >/dev/null 2>&1; then
    echo "ERROR: Rust/Cargo not found. Install from https://rustup.rs/"
    exit 1
fi

echo "[1/4] Running Rust unit & HTTP API tests..."
(cd src-tauri && cargo test --verbose)

echo "[2/4] Building Rust + Tauri 2 release binary..."
(cd src-tauri && cargo build --release)

echo "[3/4] Staging portable Linux distribution..."
rm -rf dist/IlhamDownloadManager
mkdir -p dist/IlhamDownloadManager
cp "src-tauri/target/release/IlhamDownloadManager" dist/IlhamDownloadManager/IlhamDownloadManager
chmod 755 dist/IlhamDownloadManager/IlhamDownloadManager
cp -r "$APP_DIR/browser-extension" dist/IlhamDownloadManager/browser-extension
cp "$APP_DIR/README_INSTALL.txt" dist/IlhamDownloadManager/README.txt
cp "$APP_DIR/app_icon.png" dist/IlhamDownloadManager/app_icon.png
ls -lh dist/IlhamDownloadManager/IlhamDownloadManager

echo "[4/4] Creating Linux packages (.tar.gz, .deb, .AppImage) in installer_output/..."
rm -rf installer_output
mkdir -p installer_output
cp "$APP_DIR/README_INSTALL.txt" installer_output/README.txt
cp -r "$APP_DIR/browser-extension" installer_output/browser-extension

TAR_NAME="IlhamDownloadManager_v${VERSION}_Linux_${ARCH}.tar.gz"
tar -czf "installer_output/$TAR_NAME" -C dist IlhamDownloadManager
echo "  Created installer_output/$TAR_NAME"

if command -v dpkg-deb >/dev/null 2>&1; then
    bash "$APP_DIR/build_deb.sh"
fi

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
Comment=Lightweight Rust + Tauri 2 Media & Multi-Segment Downloader
Exec=IlhamDownloadManager
Icon=ilham-download-manager
Categories=Network;Utility;AudioVideo;
Terminal=false
EOF
    cp build_appdir/ilham-download-manager.desktop build_appdir/usr/share/applications/
    cat > build_appdir/AppRun <<'EOF'
#!/usr/bin/env bash
HERE="$(dirname "$(readlink -f "${0}")")"
export PATH="$HERE/usr/bin:$PATH"
exec "$HERE/usr/bin/IlhamDownloadManager" "$@"
EOF
    chmod +x build_appdir/AppRun
    APPIMAGE_EXTRACT_AND_RUN=1 ARCH=x86_64 appimagetool --no-appstream build_appdir "installer_output/IlhamDownloadManager-${VERSION}-${ARCH}.AppImage"
    chmod +x "installer_output/IlhamDownloadManager-${VERSION}-${ARCH}.AppImage"
    rm -rf build_appdir
fi

echo ""
echo "==================================================================="
echo "  BUILD COMPLETE! Outputs in installer_output/:"
ls -lh installer_output/
echo "==================================================================="
