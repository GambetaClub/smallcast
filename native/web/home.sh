#!/bin/sh
# Makes the invented home folder of the README pictures in $1, with the pictures as home.sh wants them.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
readme=$here/../../docs/readme
mkdir -p "$1/home" "$1/bin" "$1/pictures"
for picture in "$readme"/pictures/*.svg; do sips -s format png "$picture" --out "$1/pictures/$(basename "$picture" .svg).png" > /dev/null; done
sh "$readme/home.sh" "$1/home" "$1/bin" "$1/pictures" 1.0 simple
# home.sh gives no time to the folders, which would all be from this second.
find "$1/home/Documents" "$1/home/Screenshots" -depth -type d | while read -r folder; do touch -r "$folder/$(ls -t "$folder" | head -1)" "$folder"; done
