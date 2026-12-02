#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$APP_DIR"
VERSION="1.0.2"
ARCH="$(dpkg --print-architecture 2>/dev/null || echo amd64)"
PKG_ROOT="$APP_DIR/build_deb"
OUT_DIR="$APP_DIR/installer_output"

if [ ! -d "$APP_DIR/dist/IlhamDownloadManager" ]; then
    echo "ERROR: dist/IlhamDownloadManager not found. Run build_linux.sh first."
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
# .deb declares ffmpeg as an apt dependency so avoid duplicating bundled bin/lib
rm -rf "$PKG_ROOT/opt/ilham-download-manager/bin" "$PKG_ROOT/opt/ilham-download-manager/lib"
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
Comment=Universal Media & Video Downloader (v1.0.2)
Exec=/opt/ilham-download-manager/IlhamDownloadManager
Icon=ilham-download-manager
Terminal=false
Categories=Network;Utility;AudioVideo;
StartupWMClass=Ilham Download Manager
EOF

cat > "$PKG_ROOT/DEBIAN/control" <<EOF
Package: ilham-download-manager
Version: $VERSION
Section: net
Priority: optional
Architecture: $ARCH
Depends: ffmpeg, xdg-utils, libx11-6
Recommends: libgtk-3-0t64 | libgtk-3-0, libayatana-appindicator3-1 | libappindicator3-1
Maintainer: Sakayanagi911 <ilhamgenshin911@gmail.com>
Description: Universal Desktop Download Manager & Browser Extension for Linux
 Download videos up to 4K (H.264 anti-AV1), audio, images, documents, and archives
 with integrated Port 5000 backend server and Chromium/Firefox browser extension.
EOF

chmod 755 "$PKG_ROOT/DEBIAN"
DEB_FILE="$OUT_DIR/ilham-download-manager_${VERSION}_${ARCH}.deb"
dpkg-deb --build --root-owner-group "$PKG_ROOT" "$DEB_FILE"
rm -rf "$PKG_ROOT"

echo "  Created $DEB_FILE"
