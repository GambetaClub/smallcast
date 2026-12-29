#!/bin/sh
set -eu
: "${OLD_APP_REPO:=https://github.com/GambetaClub/smallcast-tauri}"
root=$(cd "$(dirname "$0")/.." && pwd)
commit=9d9e8fd6598ec3c9f9b22de23b176118fed288cd
old=$root/desktop
if [ ! -e "$old" ]; then
  part=$(mktemp -d "$root/desktop.XXXXXX")
  trap 'rm -rf "$part"' EXIT
  git init --quiet --bare "$part/git"
  git -C "$part/git" fetch --quiet --depth 1 "$OLD_APP_REPO" "$commit" || {
    echo "old-app: cannot get commit $commit from $OLD_APP_REPO. The first run of a comparison needs the network." >&2
    exit 1
  }
  git -C "$part/git" archive -o "$part/old.tar" "$commit" desktop
  tar -xf "$part/old.tar" -C "$part"
  # Not mv: when another harness was quicker, mv would put this copy inside that one.
  perl -e 'rename $ARGV[0], $ARGV[1] or $!{ENOTEMPTY} or $!{EEXIST} or die "old-app: $ARGV[1]: $!\n"' "$part/desktop" "$old"
fi
[ -f "$old/src-tauri/src/lib.rs" ] || {
  echo "old-app: $old is there without the old app's code. Delete that folder and run this again." >&2
  exit 1
}
