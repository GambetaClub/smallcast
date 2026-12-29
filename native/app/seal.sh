#!/bin/sh
# usage: seal.sh <bundle> <feed> <public key> <identity, or - for ad hoc> [keychain]
# Makes a bundle update itself: puts Sparkle and its settings in, and signs everything from the inside out.
set -eu
app=$(cd "$(dirname "$0")" && pwd)
bundle=$1 feed=$2 public_key=$3 identity=$4 keychain=${5:-}
sparkle=$("$app/sparkle.sh")
framework=$bundle/Contents/Frameworks/Sparkle.framework
code=$framework/Versions/B

mkdir -p "$bundle/Contents/Frameworks"
ditto "$sparkle/Sparkle.framework" "$framework"
# The services are for apps in a sandbox, the headers for compilers.
for name in XPCServices Headers PrivateHeaders Modules; do rm -rf "${framework:?}/$name" "${code:?}/$name"; done
for program in "$code/Sparkle" "$code/Autoupdate" "$code/Updater.app/Contents/MacOS/Updater"; do lipo -thin arm64 -output "$program" "$program"; done
cp "$sparkle/LICENSE" "$bundle/Contents/Resources/Sparkle-LICENSE"

plist=$bundle/Contents/Info.plist
plutil -replace SUFeedURL -string "$feed" "$plist"
plutil -replace SUPublicEDKey -string "$public_key" "$plist"
for yes in SUEnableAutomaticChecks SUAutomaticallyUpdate SUAllowsAutomaticUpdates SUVerifyUpdateBeforeExtraction SURequireSignedFeed; do
  plutil -replace "$yes" -bool YES "$plist"
done
plutil -replace SUAllowsPackageUpdates -bool NO "$plist"

sign() {
  if [ "$identity" = - ]; then codesign --force --sign - "$1"; return; fi
  codesign --force --options runtime --timestamp ${keychain:+--keychain "$keychain"} ${2:+--entitlements "$2"} --sign "$identity" "$1"
}
sign "$code/Autoupdate"
sign "$code/Updater.app"
sign "$framework"
sign "$bundle" "$app/release.entitlements"
codesign --verify --strict "$code/Autoupdate" "$code/Updater.app" "$framework" "$bundle"
