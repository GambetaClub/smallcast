#!/bin/sh
# Downloads Sparkle once, and prints the folder it is in.
set -eu
version=2.11.1
sum=d1ab0b72bb04127d1bc3c530a65521a69399149c772d18937e4b5a18a73ade98
# Not in app/build: blood builds no package that has a link in it, and a framework is full of them.
build=$(cd "$(dirname "$0")/.." && pwd)/build
folder=$build/sparkle-$version
if [ ! -d "$folder" ]; then
  mkdir -p "$build"
  new=$(mktemp -d "$build/sparkle.XXXXXX")
  trap 'rm -rf "$new"' EXIT
  curl -fsSL -o "$new/sparkle.tar.xz" "https://github.com/sparkle-project/Sparkle/releases/download/$version/Sparkle-$version.tar.xz"
  echo "$sum  $new/sparkle.tar.xz" | shasum -a 256 -c - >&2
  mkdir "$new/out"
  tar -xJf "$new/sparkle.tar.xz" -C "$new/out"
  mv "$new/out" "$folder"
fi
echo "$folder"
