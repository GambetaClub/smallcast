#!/bin/sh
# Another machine that shares the remote of the backup, and the clock.
set -eu
PATH=/usr/bin:/bin
what=$1 home=$2
other=$home/elsewhere state="$home/Library/Application Support/smallcast-blood/backup_state.json"
g() { git -c user.name=sam -c user.email=sam@example.com -C "$other" "$@" > /dev/null 2>&1; }
get() { rm -rf "$other"; git clone --quiet --branch main "$home/remote.git" "$other" 2> /dev/null; }
case $what in
count) git --git-dir "$home/remote.git" rev-list --count main ;;
"no quicklinks")
  get
  sed -i '' 's/"show_quicklinks_inline": true/"show_quicklinks_inline": false/; s/"theme": "simple"/"theme": "blood"/' "$other/config.json"
  grep -q '"show_quicklinks_inline": false' "$other/config.json"; grep -q '"theme": "blood"' "$other/config.json"
  g commit --all -m "from elsewhere"; g push; echo done ;;
"older version")
  get
  cp -R "$home/made/" "$other"
  g add . ; g commit -m "from an older version"; g push; echo done ;;
overwrite)
  get
  g checkout --orphan fresh; g commit --all -m "a new beginning"; g push --force origin fresh:main; echo done ;;
"long ago") sed -i '' 's/"last_synced_ms": [0-9]*/"last_synced_ms": 1000/' "$state"; grep -q '"last_synced_ms": 1000,' "$state"; echo done ;;
esac
