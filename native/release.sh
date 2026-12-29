#!/bin/sh
# usage: release.sh <version>            build, sign, notarize and pack smallcast into app/build/release
#        release.sh <version> --publish  put what is there on GitHub, and then into the feed, with the website
#        release.sh --site               put only the website of the last commit online
set -eu
# Printed by: $(native/app/sparkle.sh)/bin/generate_keys --account smallcast. With -x <file> it writes the private half to SMALLCAST_UPDATE_KEY.
public_key=VQwRx65mTZjxspx8C58O4oa6imm218FICOUmi3Odjvw=
repo=GambetaClub/smallcast
pages=https://gambetaclub.github.io/smallcast
feed=$pages/appcast.xml

native=$(cd "$(dirname "$0")" && pwd)
app=$native/app
out=$app/build/release
version=${1:-}
zip=smallcast-$version.zip dmg=smallcast.dmg
downloads=https://github.com/$repo/releases/download/v$version

die() { echo "release: $*" >&2; exit 1; }

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

may_push() {
  [ "$(gh api "repos/$repo" --jq .permissions.push)" = true ] || die "the active gh account may not push to $repo; see gh auth status"
}

# usage: put_online <message> [appcast.xml]
put_online() {
  origin=https://github.com/$repo.git
  if git ls-remote --exit-code --heads "$origin" gh-pages > /dev/null; then
    git clone --quiet --depth 1 --branch gh-pages "$origin" "$work/pages"
  else
    git init --quiet --initial-branch=gh-pages "$work/pages"
    git -C "$work/pages" remote add origin "$origin"
  fi
  git -C "$native/.." archive -o "$work/site.tar" HEAD site
  # Pages the website no longer has go away. The feed is not part of the website, and stays.
  find "$work/pages" -mindepth 1 -maxdepth 1 ! -name .git ! -name appcast.xml -exec rm -rf {} +
  tar -xf "$work/site.tar" -C "$work/pages" --strip-components 1
  if [ -n "${2:-}" ]; then cp "$2" "$work/pages/appcast.xml"; fi
  for key in user.name user.email; do git -C "$work/pages" config "$key" "$(git -C "$native" config "$key")"; done
  git -C "$work/pages" add --all
  git -C "$work/pages" diff --cached --quiet || git -C "$work/pages" commit --quiet -m "$1"
  git -C "$work/pages" push --quiet origin gh-pages
}

publish_site() {
  may_push
  put_online "website"
  wait_for "$pages/" "$work/pages/index.html" || die "$pages/ does not show the new website yet; look at the Pages settings of $repo"
  echo "the website is out"
}

publish() {
  for file in "$zip" "$dmg" appcast.xml commit; do [ -f "$out/$file" ] || die "$file is missing; run release.sh $version first"; done
  commit=$(cat "$out/commit")
  may_push
  gh api "repos/$repo/commits/$commit" --silent || die "commit $commit is not on GitHub; push it first"
  if ! gh release view "v$version" --repo "$repo" > /dev/null 2>&1; then
    gh release create "v$version" "$out/$dmg" "$out/$zip" --repo "$repo" --target "$commit" --title "smallcast $version" --generate-notes
  fi

  wait_for "$downloads/$zip" "$out/$zip" || die "$downloads/$zip is not the archive that was made; the feed is unchanged"
  put_online "smallcast $version" "$out/appcast.xml"
  wait_for "$feed" "$out/appcast.xml" || die "$feed does not show $version yet; look at the Pages settings of $repo"
  echo "smallcast $version is out"
}

wait_for() {
  for _ in $(seq 40); do
    curl -fsSL -o "$work/got" "$1" 2> /dev/null && cmp -s "$work/got" "$2" && return
    sleep 15
  done
  return 1
}

if [ "$version" = --site ]; then publish_site; exit; fi

case ${2:-} in ''|--publish) ;; *) die "unknown option $2" ;; esac
expr "$version" : '[0-9][0-9]*\.[0-9][0-9]*\.[0-9][0-9]*$' > /dev/null || die "give the version, such as 1.2.3"
written=$("$app/version.sh")
[ "$version" = "$written" ] || die "native/app/package.blood says $written; write $version there and commit it first"

if [ "${2:-}" = --publish ]; then publish; exit; fi

about() {
  case $1 in
  SIGN_KEYCHAIN) echo "the keychain with the \"Developer ID Application\" certificate and its key" ;;
  SIGN_PASSWORD_FILE) echo "the file with the password of that keychain" ;;
  NOTARY_KEY) echo "the .p8 key from App Store Connect, for notarytool" ;;
  UPDATE_KEY) echo "the private update key, the other half of public_key in native/release.sh" ;;
  esac
}

missing=
need() { missing="$missing
  - $1"; }
for name in SIGN_KEYCHAIN SIGN_PASSWORD_FILE NOTARY_KEY UPDATE_KEY; do
  eval "file=\${SMALLCAST_$name:-}"
  [ -n "$file" ] || { need "SMALLCAST_$name: the path of $(about $name)"; continue; }
  [ -f "$file" ] && [ -r "$file" ] || need "a file that can be read at the path in SMALLCAST_$name: $(about $name)"
done
[ -n "${SMALLCAST_NOTARY_KEY_ID:-}" ] || need "SMALLCAST_NOTARY_KEY_ID: the id App Store Connect shows beside that key"
[ -n "${SMALLCAST_NOTARY_ISSUER:-}" ] || need "SMALLCAST_NOTARY_ISSUER: the issuer id App Store Connect shows above the keys"
[ -z "$missing" ] || die "nothing was built, because this is missing:$missing"

[ -z "$(git -C "$native" status --porcelain)" ] || die "there are changes that are not committed"
git -C "$native" ls-remote --exit-code --tags origin "refs/tags/v$version" > /dev/null && die "the tag v$version is taken"
sparkle=$("$app/sparkle.sh")
# The feed would be signed all the same, and no copy of smallcast would accept it.
half=$(swift -e 'import CryptoKit; import Foundation; print(try! Curve25519.Signing.PrivateKey(rawRepresentation: Data(base64Encoded: readLine()!)!).publicKey.rawRepresentation.base64EncodedString())' < "$SMALLCAST_UPDATE_KEY") || half=
[ "$half" = "$public_key" ] || die "the key in SMALLCAST_UPDATE_KEY is not the other half of public_key in native/release.sh"

notary() { xcrun notarytool "$@" --key "$SMALLCAST_NOTARY_KEY" --key-id "$SMALLCAST_NOTARY_KEY_ID" --issuer "$SMALLCAST_NOTARY_ISSUER"; }
notary history > /dev/null 2>&1 || die "Apple does not accept the notary key, its id and its issuer together, or cannot be reached"

# Through standard input, where no list of processes shows the password. Again before each use, as a keychain locks itself after a while.
unlock() {
  password=$(sed 's/[\\"]/\\&/g' "$SMALLCAST_SIGN_PASSWORD_FILE")
  printf 'unlock-keychain -p "%s" "%s"\n' "$password" "$SMALLCAST_SIGN_KEYCHAIN" | security -i > /dev/null 2>&1 ||
    die "the password in SMALLCAST_SIGN_PASSWORD_FILE does not open SMALLCAST_SIGN_KEYCHAIN"
}
lists=$(security list-keychains -d user)
restore() {
  echo "$lists" | xargs security list-keychains -d user -s
  security lock-keychain "$SMALLCAST_SIGN_KEYCHAIN" 2> /dev/null || true
  rm -rf "$work"
}
unlock
trap restore EXIT
# codesign finds a certificate only in a keychain on this list.
printf '%s\n"%s"\n' "$lists" "$SMALLCAST_SIGN_KEYCHAIN" | xargs security list-keychains -d user -s
identity=$(security find-identity -v -p codesigning "$SMALLCAST_SIGN_KEYCHAIN" | awk '/"Developer ID Application: / { print $2; exit }')
[ -n "$identity" ] || die "SMALLCAST_SIGN_KEYCHAIN has no valid \"Developer ID Application\" certificate"

notarize() {
  notary submit "$1" --wait --output-format json > "$work/notary.json" 2> /dev/null || true
  [ "$(plutil -extract status raw "$work/notary.json" 2> /dev/null)" = Accepted ] && return
  id=$(plutil -extract id raw "$work/notary.json" 2> /dev/null) && notary log "$id" >&2
  die "Apple did not accept $(basename "$1")"
}

rm -rf "$out"
mkdir -p "$out"
"$app/bundle.sh"
# In a folder that goes away: macOS must not find two smallcasts.
bundle=$work/smallcast.app
mv "$app/build/smallcast.app" "$bundle"
"$app/seal.sh" "$bundle" "$feed" "$public_key" "$identity" "$SMALLCAST_SIGN_KEYCHAIN"
ditto -c -k --sequesterRsrc --keepParent "$bundle" "$work/$zip"
notarize "$work/$zip"
xcrun stapler staple "$bundle"
codesign --verify --strict "$bundle"
spctl --assess --type execute --verbose=2 "$bundle"

ditto -c -k --sequesterRsrc --keepParent "$bundle" "$out/$zip"
mkdir "$work/disk"
ditto "$bundle" "$work/disk/smallcast.app"
ln -s /Applications "$work/disk/Applications"
hdiutil create -quiet -fs APFS -format ULFO -volname smallcast -srcfolder "$work/disk" "$out/$dmg"
unlock
codesign --force --timestamp --keychain "$SMALLCAST_SIGN_KEYCHAIN" --sign "$identity" "$out/$dmg"
notarize "$out/$dmg"
xcrun stapler staple "$out/$dmg"
codesign --verify --strict "$out/$dmg"
spctl --assess --type open --context context:primary-signature --verbose=2 "$out/$dmg"

mkdir "$work/feed"
cp "$out/$zip" "$work/feed/"
# The new entry goes on top of the ones that are out. No feed at all is right only before the first release.
status=$(curl -sSL -o "$work/old.xml" -w '%{http_code}' "$feed")
case $status in
200) mv "$work/old.xml" "$work/feed/appcast.xml" ;;
404) ;;
*) die "$feed answered $status" ;;
esac
"$sparkle/bin/generate_appcast" --ed-key-file "$SMALLCAST_UPDATE_KEY" --download-url-prefix "$downloads/" --link "https://github.com/$repo" "$work/feed"
"$sparkle/bin/sign_update" --ed-key-file "$SMALLCAST_UPDATE_KEY" --verify "$work/feed/appcast.xml"
cp "$work/feed/appcast.xml" "$out/"
git -C "$native" rev-parse HEAD > "$out/commit"
echo "smallcast $version is in $out"
echo "Try it, then: native/release.sh $version --publish"
