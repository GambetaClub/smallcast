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
  <key>CFBundleDevelopmentRegion</key><string>en</string>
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
  <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
P
blood run --release smallcast.languages.main > build/languages
plutil -insert CFBundleLocalizations -array "$bundle/Contents/Info.plist"
while IFS='	' read -r code purpose; do
  plutil -insert CFBundleLocalizations -string "$code" -append "$bundle/Contents/Info.plist"
  mkdir "$bundle/Contents/Resources/$code.lproj"
  plutil -create xml1 "$bundle/Contents/Resources/$code.lproj/InfoPlist.strings"
  plutil -insert NSAppleEventsUsageDescription -string "$purpose" "$bundle/Contents/Resources/$code.lproj/InfoPlist.strings"
done < build/languages
# The text for every other language.
plutil -insert NSAppleEventsUsageDescription -string "$(sed -n 's/^en	//p' build/languages)" "$bundle/Contents/Info.plist"
plutil -lint "$bundle/Contents/Info.plist"
codesign --force --sign - "$bundle"
codesign --verify --strict "$bundle"
echo "$bundle"
