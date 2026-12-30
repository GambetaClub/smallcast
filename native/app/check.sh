#!/bin/sh
set -eu
app=$(cd "$(dirname "$0")" && pwd)
build=$app/build
PATH=$HOME/.blood/bin:$PATH
mkdir -p "$build"
cd "$app"
blood build --release smallcast.main -o build/smallcast-blood &
# A store of its own: of two builds in one store, the later stops the earlier.
blood --db "$build/store" build --release smallcast.check.main -o build/check
wait $!
clang -O2 -fobjc-arc -Wall -Werror -dynamiclib -framework AppKit -o "$build/hidden.dylib" check/hidden.m
[ "$build/hidden-proof" -nt check/hidden_proof.swift ] || swiftc -suppress-warnings -O -o "$build/hidden-proof" check/hidden_proof.swift
[ "$build/bin/fsearch" -nt check/stand_ins.sh ] || sh check/stand_ins.sh "$build/bin"
if [ ! "$build/other" -nt check/other.swift ]; then
  swiftc -O -o "$build/other" check/other.swift
  mkdir -p "$build/pictures"
  "$build/other" pictures "$build/pictures"
fi

home=$(mktemp -d)
trap '[ -n "${KEEP_HOME:-}" ] && echo "$home" || rm -rf "$home"' EXIT
support="$home/Library/Application Support/smallcast-blood"
mkdir -p "$support"
if said=$(lockf -k "$support/lock" perl -e 'alarm 5; exec @ARGV' env HOME="$home" DYLD_INSERT_LIBRARIES="$build/hidden.dylib" "$build/smallcast-blood" 2>&1); then
  echo "FAIL  a second copy started" >&2; exit 1
fi
case $said in
*"already running"*) echo "ok    a second copy is refused" ;;
*) echo "FAIL  a second copy ended for another reason: $said" >&2; exit 1 ;;
esac
sh check/home.sh "$home" "$build/pictures" "$build/bin"
# Without /usr/bin in PATH the real osascript, open and pmset cannot be reached, whatever goes wrong.
proof=$build/hidden-proof
# The virtual display of a hosted runner stops drawing a window that is off the screen, and pictures of it stay old.
[ -z "${CHECK_SHOWN:-}" ] || proof=/usr/bin/env
hidden() {
  its_home=$1; shift
  "$proof" /usr/bin/env HOME="$its_home" PATH="$build/bin:/bin" CHECK_OTHER="$build/other" CHECK_FILES="$build/pictures" CHECK_ELSEWHERE="$app/check/elsewhere.sh" DYLD_INSERT_LIBRARIES="$build/hidden.dylib" "$build/check" "$@"
}
failed=0
hidden "$home" "$@" || failed=1
[ $# -gt 0 ] || { . check/starts.sh; . check/quits.sh; }
exit $failed
