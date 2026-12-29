#!/bin/sh
# usage: updates.sh [case...]
# Lets copies of the app update themselves from a feed on this Mac, and refuse what they must. check.sh has to run first.
set -eu
app=$(cd "$(dirname "$0")/.." && pwd)
build=$app/build
id=com.smallcast.update-check
[ -x "$build/check" ] || { echo "updates: run native/app/check.sh first" >&2; exit 69; }
sparkle=$("$app/sparkle.sh")
clang -O2 -fobjc-arc -Wall -Werror -framework AppKit -o "$build/updater" "$app/check/updater.m" "$app/mac/updates.m"
work=$(cd "$(mktemp -d)" && pwd -P)
home=$work/home
served=$work/served
failed=0
server=

forget() { defaults delete "$id" > /dev/null 2>&1 || true; rm -rf "$HOME/Library/Caches/$id"; }
clean() {
  for pid in $server $(pgrep -f "$work/" || true); do kill "$pid" 2> /dev/null || true; done
  wait 2> /dev/null
  forget
  rm -rf "$work"
}
trap clean EXIT
check() { if eval "$2"; then echo "ok    $1"; else echo "FAIL  $1"; failed=1; fi; }
soon() { for _ in $(seq 300); do eval "$1" && return; sleep 0.1; done; return 1; }

# Never the user's key: these live in files that go away.
new_key() {
  swift - <<'S'
import CryptoKit
let key = Curve25519.Signing.PrivateKey()
print(key.rawRepresentation.base64EncodedString(), key.publicKey.rawRepresentation.base64EncodedString())
S
}
new_key > "$work/keys"
new_key > "$work/other-keys"
cut -d' ' -f1 "$work/keys" > "$work/key"
cut -d' ' -f1 "$work/other-keys" > "$work/other-key"
public_key=$(cut -d' ' -f2 "$work/keys")

mkdir "$served"
/usr/bin/python3 -u -m http.server --bind 127.0.0.1 --directory "$served" 0 >> "$work/log" 2>&1 &
server=$!
soon 'grep -q "port [0-9]" "$work/log"'
port=$(sed -n 's/.* port \([0-9]*\) .*/\1/p' "$work/log" | head -1)

# make <folder> <program> <version> <feed>
make() {
  bundle=$1/smallcast.app program=$2 version=$3 feed=$4
  mkdir -p "$bundle/Contents/MacOS" "$bundle/Contents/Resources"
  cp "$build/$program" "$bundle/Contents/MacOS/"
  cat > "$bundle/Contents/Info.plist" <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleExecutable</key><string>$program</string>
  <key>CFBundleIdentifier</key><string>$id</string>
  <key>CFBundleName</key><string>smallcast</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>$version</string>
  <key>CFBundleVersion</key><string>$version</string>
  <key>LSBackgroundOnly</key><true/>
  <key>LSMinimumSystemVersion</key><string>15.0</string>
  <key>NSAppTransportSecurity</key><dict><key>NSAllowsArbitraryLoads</key><true/></dict>
  <key>LSEnvironment</key>
  <dict>
    <key>CFFIXED_USER_HOME</key><string>$home</string>
    <key>HOME</key><string>$home</string>
  </dict>
</dict>
</plist>
P
  "$app/seal.sh" "$bundle" "$feed" "$public_key" - 2> /dev/null
}

# A feed with one version, signed with the key in a file.
offer() {
  mkdir -p "$work/made/$1" "$served/$1"
  make "$work/made/$1" updater "$2" "http://127.0.0.1:$port/$1/appcast.xml"
  ditto -c -k --sequesterRsrc --keepParent "$work/made/$1/smallcast.app" "$served/$1/smallcast.zip"
  rm -rf "$work/made/$1"
  "$sparkle/bin/generate_appcast" --ed-key-file "$3" --download-url-prefix "http://127.0.0.1:$port/$1/" "$served/$1" > "$work/feed.log" 2>&1 || { cat "$work/feed.log"; exit 1; }
}
offer good 9.0.2 "$work/key"
offer older 9.0.0 "$work/key"
offer stranger 9.0.2 "$work/other-key"
cp -R "$served/good" "$served/damaged"
sed -i '' "s|/good/|/damaged/|" "$served/damaged/appcast.xml"
"$sparkle/bin/sign_update" --ed-key-file "$work/key" "$served/damaged/appcast.xml" > /dev/null
printf X | dd of="$served/damaged/smallcast.zip" bs=1 seek=300000 conv=notrunc 2> /dev/null

installed() { plutil -extract CFBundleVersion raw "$work/apps/smallcast.app/Contents/Info.plist"; }
# start <case> <program> <feed>
start() {
  forget
  rm -rf "$home" "$work/apps"
  mkdir "$home"
  make "$work/apps" "$2" 9.0.1 "$3"
  : > "$work/log"
}
panel() {
  start "$1" check "$2"
  rm -rf "$home"
  sh "$app/check/home.sh" "$home" "$build/pictures" "$build/bin"
  sed -i '' "s/\"check_updates_on_launch\":false/\"check_updates_on_launch\":$3/" "$home/Library/Application Support/smallcast-blood/config.json"
  "$build/hidden-proof" /usr/bin/env HOME="$home" PATH="$build/bin:/bin" DYLD_INSERT_LIBRARIES="$build/hidden.dylib" \
    "$work/apps/smallcast.app/Contents/MacOS/check" start "update $1" || failed=1
}
updater() {
  start "$1" updater "$2"
  HOME=$home CFFIXED_USER_HOME=$home "$work/apps/smallcast.app/Contents/MacOS/updater" "$1" || failed=1
}
at() { echo "http://127.0.0.1:$port/$1/appcast.xml"; }
ended() { soon '! pgrep -f "$work/apps/" > /dev/null'; }
whole() { codesign --verify --strict "$work/apps/smallcast.app"; }
said() { grep -q "$1" "$home/said" 2> /dev/null; }

run() {
  this=$1
  case $this in
  waiting) panel waiting "$(at good)" false ;;
  off)
    panel off "$(at good)" false
    check "off: nothing was asked of the feed" '! grep -q GET "$work/log"' ;;
  older)
    panel older "$(at older)" false
    check "older: the feed was read" 'grep -q "GET /older/appcast.xml" "$work/log"' ;;
  offline) panel offline http://127.0.0.1:1/appcast.xml true ;;
  alone | asked)
    updater "$this" "$(at good)"
    check "$this: the new version starts by itself and finds nothing newer" 'soon "said \"^0 9.0.2\""' ;;
  quit)
    updater quit "$(at good)"
    check "quit: version 9.0.2 is there after the app has quit" 'soon "[ \"\$(installed)\" = 9.0.2 ]"'
    ended || true
    check "quit: and it does not start by itself" '[ ! -e "$home/said" ]' ;;
  damaged | stranger)
    updater "$this" "$(at "$this")"
    check "$this: it was refused: $(cat "$home/said")" 'said "^[34] .*sign"' ;;
  *) echo "updates: no case $this" >&2; exit 64 ;;
  esac
  case $this in alone | asked | quit) want=9.0.2 ;; *) want=9.0.1 ;; esac
  check "$this: everything has ended, and version $want is there with its signature whole" 'ended && [ "$(installed)" = $want ] && whole'
}
[ $# -gt 0 ] || set -- waiting off older offline alone asked quit damaged stranger
for each; do run "$each"; done
exit $failed
