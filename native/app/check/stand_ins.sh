#!/bin/sh
# Programs that only write down how they were called, and give made-up answers.
set -eu
bin=$1
mkdir -p "$bin"

stand_in() {
  { printf '#!/bin/sh\nPATH=/usr/bin:/bin\necho "%s $*" >> "$HOME/ran.log"\n' "$(basename "$1")"; cat; } > "$1"
  chmod +x "$1"
}
for name in osascript pmset; do stand_in "$bin/$name" < /dev/null; done
echo '[ ! -e "$HOME/refuse" ]' | stand_in "$bin/open"
echo 'exit 1' | stand_in "$bin/defaults"
# The backup talks to a remote in the same home folder, so it gets the real git.
stand_in "$bin/git" <<'EOF'
case "$*" in *" fetch "*) if [ -e "$HOME/hang" ]; then echo $$ >> "$HOME/hung"; exec sleep 30; fi ;; esac
case "$*" in *" add "*) if [ -e "$HOME/hang-add" ]; then echo $$ >> "$HOME/hung"; exec sleep 30; fi ;; esac
exec git "$@"
EOF
stand_in "$bin/fsearch" <<'EOF'
case $1 in *" ext:"*) if [ -e "$HOME/hang" ]; then echo $$ >> "$HOME/hung"; exec sleep 30; fi ;; esac
kind=f root= term=
for word in $1; do
  case $word in
  kind:dir) kind=d ;;
  in:*) root=$(echo "$word" | cut -d'"' -f2) ;;
  *:*) ;;
  *) term=$word ;;
  esac
done
find "$root" -path '*/Library' -prune -o -name '.*' -prune -o -type $kind -iname "*$term*" -print | {
  printf '{"hits":['
  comma=
  while read -r path; do
    printf '%s{"path":"%s","score":1.0,"mtime":%s}' "$comma" "$path" "$(stat -f %m "$path")"
    comma=,
  done
  printf ']}'
}
EOF

# macOS inspects a new program the first time it runs, which can take seconds on a busy Mac.
HOME=$(mktemp -d)
export HOME
for name in open osascript pmset git; do "$bin/$name" > /dev/null & done
"$bin/fsearch" "in:\"$HOME\"" > /dev/null
wait
rm -r "$HOME"
