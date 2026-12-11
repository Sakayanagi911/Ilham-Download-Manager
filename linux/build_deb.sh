#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$APP_DIR"
VERSION="1.0.4"
ARCH="$(dpkg --print-architecture 2>/dev/null || echo amd64)"
PKG_ROOT="$APP_DIR/build_deb"
OUT_DIR="$APP_DIR/installer_output"

if [ ! -x "$APP_DIR/dist/IlhamDownloadManager/IlhamDownloadManager" ]; then
    echo "ERROR: dist/IlhamDownloadManager/IlhamDownloadManager not found. Run build_linux.sh first."
    exit 1
fi

rm -rf "$PKG_ROOT"
mkdir -p \
    "$PKG_ROOT/DEBIAN" \
    "$PKG_ROOT/opt/ilham-download-manager" \
    "$PKG_ROOT/usr/local/bin" \
    "$PKG_ROOT/usr/share/applications" \
    "$PKG_ROOT/usr/share/icons/hicolor/256x256/apps" \
    "$OUT_DIR"

cp -a "$APP_DIR/dist/IlhamDownloadManager/." "$PKG_ROOT/opt/ilham-download-manager/"
cp "$APP_DIR/app_icon.png" "$PKG_ROOT/usr/share/icons/hicolor/256x256/apps/ilham-download-manager.png"

cat > "$PKG_ROOT/usr/local/bin/ilham-download-manager" <<'EOF'
#!/usr/bin/env bash
exec /opt/ilham-download-manager/IlhamDownloadManager "$@"
EOF
chmod 755 "$PKG_ROOT/usr/local/bin/ilham-download-manager"

cat > "$PKG_ROOT/usr/share/applications/ilham-download-manager.desktop" <<'EOF'
[Desktop Entry]
Version=1.0
Type=Application
Name=Ilham Download Manager
GenericName=Download Manager
Comment=Lightweight Rust + Tauri 2 Media & Multi-Segment Downloader (v1.0.4)
Exec=/opt/ilham-download-manager/IlhamDownloadManager
Icon=ilham-download-manager
Terminal=false
Categories=Network;Utility;AudioVideo;
StartupWMClass=ilham-download-manager
EOF

cat > "$PKG_ROOT/DEBIAN/control" <<EOF
Package: ilham-download-manager
Version: $VERSION
Section: net
Priority: optional
Architecture: $ARCH
Depends: libwebkit2gtk-4.1-0 | libwebkit2gtk-4.0-37, libgtk-3-0t64 | libgtk-3-0, libayatana-appindicator3-1 | libappindicator3-1, xdg-utils
Recommends: ffmpeg
Maintainer: Sakayanagi911 <ilhamgenshin911@gmail.com>
Description: Ultra-Lightweight Rust + Tauri 2 Download Manager for Linux
 Native Rust + Tauri 2 desktop download manager supporting 4K H.264 video,
 1x-16x multi-segment parallel HTTP downloads, instant pre-probing, Incognito
 privacy downloads, pure-Rust image conversion, auto-managed yt-dlp & FFmpeg
 engine, integrated Port 5000 server, and Chrome/Brave/Edge/Chromium extension.
EOF

chmod 755 "$PKG_ROOT/DEBIAN"
DEB_FILE="$OUT_DIR/ilham-download-manager_${VERSION}_${ARCH}.deb"
dpkg-deb --build --root-owner-group "$PKG_ROOT" "$DEB_FILE"
rm -rf "$PKG_ROOT"

echo "  Created $DEB_FILE"
