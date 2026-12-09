#!/bin/sh
# Turn the PyInstaller folder (dist/biolaunch) into a single-file AppImage that
# runs on most Linux desktops without installation or administrator rights.
#
#   packaging/linux/make_appimage.sh 1.2.3
# Needs appimagetool on PATH (the Installers workflow downloads it).
set -eu
version=${1:?version}
appdir=build/biolaunch.AppDir
rm -rf "$appdir"
mkdir -p "$appdir/usr/bin"
cp -R dist/biolaunch/. "$appdir/usr/bin/"
cp packaging/linux/biolaunch.desktop "$appdir/"
cp build/icons/biolaunch.png "$appdir/biolaunch.png"
cat > "$appdir/AppRun" <<'EOF'
#!/bin/sh
# Run the desktop app, or the command line if arguments are given
# (e.g. ./biolaunch.AppImage doctor).
here=$(dirname "$(readlink -f "$0")")
if [ $# -gt 0 ]; then exec "$here/usr/bin/biolaunch" "$@"; fi
exec "$here/usr/bin/biolaunch-gui"
EOF
chmod +x "$appdir/AppRun"
ARCH=$(uname -m) appimagetool "$appdir" "dist/biolaunch-${version}-linux-$(uname -m).AppImage"
