#!/bin/sh
# Wrap dist/biolaunch.app in a disk image, signing and notarising it when the
# maintainers' Apple credentials are available (otherwise macOS warns that the
# app is from an unidentified developer; see the install guide).
#
#   packaging/macos/make_dmg.sh 1.2.3 arm64
#
# Optional environment (set as GitHub secrets in the Installers workflow):
#   MACOS_SIGN_IDENTITY   "Developer ID Application: Name (TEAMID)"
#   MACOS_NOTARY_PROFILE  keychain profile made with `xcrun notarytool store-credentials`
set -eu
version=${1:?version}
arch=${2:-$(uname -m)}
app=dist/biolaunch.app
dmg=dist/biolaunch-${version}-macos-${arch}.dmg

if [ -n "${MACOS_SIGN_IDENTITY:-}" ]; then
    codesign --deep --force --options runtime --timestamp --sign "$MACOS_SIGN_IDENTITY" "$app"
fi
rm -f "$dmg"
staging=$(mktemp -d)
cp -R "$app" "$staging/"
ln -s /Applications "$staging/Applications"   # drag-to-install
hdiutil create -volname "biolaunch $version" -srcfolder "$staging" -ov -format UDZO "$dmg"
rm -rf "$staging"
if [ -n "${MACOS_SIGN_IDENTITY:-}" ] && [ -n "${MACOS_NOTARY_PROFILE:-}" ]; then
    codesign --sign "$MACOS_SIGN_IDENTITY" --timestamp "$dmg"
    xcrun notarytool submit "$dmg" --keychain-profile "$MACOS_NOTARY_PROFILE" --wait
    xcrun stapler staple "$dmg"
fi
echo "$dmg"
