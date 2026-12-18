#!/usr/bin/env bash
# Packs the PyInstaller output (dist/Ghosted) into an AppImage and a tar.gz.
# Usage: packaging/linux/build_appimage.sh <version>
set -euo pipefail
VERSION=${1:-1.0.0}
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT"
APPDIR=build/Ghosted.AppDir
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/lib"
cp -r dist/Ghosted "$APPDIR/usr/lib/ghosted"
cp packaging/linux/ghosted.desktop "$APPDIR/ghosted.desktop"
cp assets/logo.png "$APPDIR/ghosted.png"
cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/lib/ghosted/Ghosted" "$@"
EOF
chmod +x "$APPDIR/AppRun"

TOOL=build/appimagetool
if [ ! -x "$TOOL" ]; then
  curl -fsSL --retry 5 --retry-delay 5 --retry-all-errors -o "$TOOL" https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
  chmod +x "$TOOL"
fi
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 "$TOOL" "$APPDIR" "dist/Ghosted-$VERSION-Linux-x86_64.AppImage"
tar -C dist -czf "dist/Ghosted-$VERSION-Linux-x86_64.tar.gz" Ghosted
ls -lh dist
