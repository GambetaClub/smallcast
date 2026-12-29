#!/bin/sh
set -eu
app=$(cd "$(dirname "$0")" && pwd)
bundle="$app/build/smallcast.app"
PATH=$HOME/.blood/bin:$PATH
cd "$app"
version=$(./version.sh)
(cd .. && blood pkg fetch)
rm -rf "$bundle"
mkdir -p "$bundle/Contents/MacOS" "$bundle/Contents/Resources"
blood build --release smallcast.main -o "$bundle/Contents/MacOS/smallcast-blood"
cp resources/tray.png resources/icon.icns ../../THIRD_PARTY_NOTICES "$bundle/Contents/Resources/"
cat > "$bundle/Contents/Info.plist" <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleExecutable</key><string>smallcast-blood</string>
  <key>CFBundleIdentifier</key><string>com.smallcast.blood</string>
  <key>CFBundleName</key><string>smallcast</string>
  <key>CFBundleDisplayName</key><string>smallcast</string>
  <key>CFBundleIconFile</key><string>icon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>$version</string>
  <key>CFBundleVersion</key><string>$version</string>
  <key>LSMinimumSystemVersion</key><string>15.0</string>
  <key>LSUIElement</key><true/>
  <key>NSAppleEventsUsageDescription</key><string>smallcast asks other apps to come to the front, and macOS to sleep, lock, restart or log out.</string>
  <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
P
plutil -lint "$bundle/Contents/Info.plist"
codesign --force --sign - "$bundle"
codesign --verify --strict "$bundle"
echo "$bundle"
