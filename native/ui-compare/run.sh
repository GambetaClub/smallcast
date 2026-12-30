#!/bin/sh
# Pictures of smallcast and of Switchblade, taken the same way and compared. Everything is drawn offscreen, so no window opens.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
repo=$here/../..
native=$repo/native
work=${UI_COMPARE_WORK:-${TMPDIR:-/tmp}/smallcast-ui-compare}
out=${1:-$work/out}
commit=63addd12b6861b5e75c6711b297fe5cae9e29952
archive=blood-0.0.28-macos-arm64.tar.gz
sum=67037f4b13d6e8eacfd9f320dac2a02f9f6fe393263bed06d02ba281db2d9ee1
[ "$(uname -s)" = Darwin ] || { echo "run.sh: smallcast builds only on macOS" >&2; exit 1; }
rm -rf "$out" "$work/work" "$work/switchblade" "$work/shots" "$work/theirs" "$work/again" "$work/mutants"
mkdir -p "$out" "$work/work/shots" "$work/bin" "$work/pictures" "$work/blood28" "$work/home28"

# smallcast, built with its own Blood, which is the one on the PATH.
cp -R "$native/app" "$native/pkg" "$work/work/"
find "$work/work" -type d \( -name build -o -name check -o -name parity \) -prune -exec rm -rf {} +
cp "$here"/capture/* "$native/app/check/system.m" "$work/work/shots/"
sed 's#"app/check", #"shots", #; s#"pkg/rank/tools", ##; s#, "web", "web/parity"##' "$native/workspace.blood" > "$work/work/workspace.blood"
cp "$native/package.lock" "$work/work/"
(cd "$work/work" && blood --db "$work/store19" build --release smallcast.shots.main -o "$work/smallcast-shots") &
ours=$!

# Switchblade and its own Blood, in folders of their own.
[ -f "$work/$archive" ] || curl -fsSL --retry 3 -o "$work/$archive" "https://github.com/anomalyco/blood/releases/download/v0.0.28/$archive"
echo "$sum  $work/$archive" | shasum -a 256 -c -
tar -xzf "$work/$archive" -C "$work/blood28"
git init -q "$work/switchblade"
git -C "$work/switchblade" fetch -q --depth 1 https://github.com/anomalyco/switchblade "$commit"
git -C "$work/switchblade" checkout -q FETCH_HEAD
[ "$(git -C "$work/switchblade" rev-parse HEAD)" = "$commit" ]
wait $ours

# The apps of this Mac must not be in a picture, so smallcast may not list /Applications.
clang -O2 -fobjc-arc -dynamiclib -framework AppKit -o "$work/hidden.dylib" "$native/app/check/hidden.m" \
  '-DALSO_REFUSED="(literal \"/x\"))(deny file-read-data (literal \"/Applications\"))(deny process-exec "'
for picture in "$repo"/docs/readme/pictures/*.svg; do sips -s format png "$picture" --out "$work/pictures/$(basename "$picture" .svg).png" > /dev/null; done
sh "$native/app/check/stand_ins.sh" "$work/bin"

failed=0
shots() {
  home=$(mktemp -d)
  mkdir -p "$work/shots/$1"
  sh "$repo/docs/readme/home.sh" "$home" "$work/bin" "$work/pictures" 1.0 simple
  [ "$2" != error ] || echo '{"active' > "$home/Library/Application Support/smallcast-blood/config.json"
  # Without /usr/bin in PATH the real osascript and open cannot be reached.
  perl -e 'alarm 240; exec @ARGV' env HOME="$home" PATH="$work/bin:/bin" DYLD_INSERT_LIBRARIES="$work/hidden.dylib" "$work/smallcast-shots" "$1" "$work/shots/$1" "$2" --headless-daemon || failed=1
  rm -rf "$home"
}
for look in dark light; do
  shots $look all
  shots $look error
done

python3 "$here/reference.py" "$work/shots/dark" "$work/switchblade"
reference() {
  (cd "$work/switchblade" && HOME="$work/home28" MACOSX_DEPLOYMENT_TARGET=15.0 "$work/blood28/blood" --db "$work/store28" build switchblade.main -o "$1")
}
reference "$work/reference"
python3 "$here/render.py" "$work/reference" "$work/shots" "$work/theirs"

python3 "$here/compare.py" report "$work/shots" "$work/theirs" "$out" || failed=1

echo "## Proofs" > "$out/proofs.txt"
prove() { python3 "$here/compare.py" proof "$@" >> "$out/proofs.txt" || failed=1; }
python3 "$here/render.py" "$work/reference" "$work/shots" "$work/again"
prove "Switchblade against itself" "$work/theirs" "$work/again"
for change in row colour type; do
  cp -R "$work/switchblade/src" "$work/src.kept"
  python3 "$here/mutate.py" $change "$work/switchblade"
  reference "$work/mutant"
  rm -rf "$work/switchblade/src"
  mv "$work/src.kept" "$work/switchblade/src"
  python3 "$here/render.py" "$work/mutant" "$work/shots" "$work/mutants/$change"
  case $change in
    row) what="One row one pixel lower" ;;
    colour) what="One text colour two steps of 255 away" ;;
    type) what="One type size half a point larger" ;;
  esac
  prove "$what" "$work/theirs" "$work/mutants/$change" --differs
done
cat "$out/proofs.txt"
exit $failed
