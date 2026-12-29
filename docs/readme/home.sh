#!/bin/sh
# Fills a home folder and a folder of programs with invented data, for the pictures.
set -eu
home=$1 bin=$2 pictures=$3 zoom=$4 theme=$5
data="$home/Library/Application Support/smallcast-blood"
mkdir -p "$data/workspaces/default" "$home/.local/bin" "$home/Documents/Garden" "$home/Documents/Trips" "$home/Screenshots" "$home/Applications"
ln -s "$bin/fsearch" "$home/.local/bin/fsearch"
echo "$zoom" > "$data/zoom.json"
ago() { date -u -v"-$1" +%Y-%m-%dT%H:%M:%SZ; }

at='"created_at":"2026-01-02T03:04:05Z","updated_at":"2026-01-02T03:04:05Z"'
cat > "$data/config.json" <<EOF
{"active_workspace":"default","workspaces":[{"id":"default","name":"Default"}],"screenshot_dirs":[],"theme":"$theme"}
EOF
cat > "$data/workspaces/default/snippets.json" <<EOF
[{"id":"s1","name":"Bug report","keyword":"bug","text":"What happened:\nWhat I expected:\nSteps to see it again:\n1. ",$at},
 {"id":"s2","name":"Call follow-up","keyword":"cfu","text":"Thanks for the call today. Here is what we agreed on:\n\n- \n\nI will write again on Friday.",$at},
 {"id":"s3","name":"Meeting notes","keyword":"mn","text":"Present:\nDecided:\nNext steps:",$at},
 {"id":"s6","name":"Handover notes","keyword":"hn","text":"Done:\nOpen:\nWho to ask:",$at},
 {"id":"s4","name":"Out of office","keyword":"ooo","text":"I am away until Monday and will answer then.",$at},
 {"id":"s5","name":"Wi-Fi password","text":"not a real one",$at,"sensitive":true}]
EOF
cat > "$data/workspaces/default/quicklinks.json" <<EOF
[{"id":"q1","name":"Calendar week","keyword":"cw","url":"https://calendar.example.com/week","open_in":"default_browser",$at},
 {"id":"q2","name":"Search the docs","keyword":"docs","url":"https://docs.example.com/search?q={words}","open_in":"default_browser",$at},
 {"id":"q3","name":"Open an issue","keyword":"i","url":"https://example.com/orbit/issues/{number}","open_in":"default_browser",$at},
 {"id":"q4","name":"Translate","keyword":"tr","url":"https://example.com/translate?to={language}&text={text}","open_in":"safari",$at},
 {"id":"q5","name":"Release notes","url":"https://docs.example.com/release-notes","open_in":"default_browser",$at}]
EOF
copied() { printf '{"id":"%s","text":"%s","copied_at":"%s","char_count":%s}' "$1" "$3" "$(ago "$2")" "${#3}"; }
printf '[%s,%s,%s,%s,%s,%s,%s]' \
  "$(copied c1 40S 'git switch -c fix-empty-list')" "$(copied c2 6M 'https://docs.example.com/keyboard')" \
  "$(copied c3 14M 'The 9:40 train, platform 2')" "$(copied c4 51M '#6b9bf7')" \
  "$(copied c5 2H 'Milk, bread, coffee, two lemons')" "$(copied c6 5H 'SELECT name, size FROM files ORDER BY size DESC')" \
  "$(copied c7 26H 'Could you send me the floor plan?')" > "$data/clipboard.json"

file() { mkfile -n "$2" "$home/$1"; touch -t "$(date -v"-$3" +%Y%m%d%H%M)" "$home/$1"; }
file Documents/call-notes.rtf 6k 5H
file Documents/Trips/packing-notes.pdf 214k 3d
file Documents/Garden/garden-notes.rtf 9k 6d
file Documents/Trips/ferry-notes.pdf 120k 8d
file Documents/Garden/garden-plan.pdf 480k 9d
file Documents/Trips/trip-plan.ics 4k 2d
file Documents/plan-2027.rtf 88k 20H
picture() { cp "$pictures/$1.png" "$home/$2"; touch -t "$(date -v"-$3" +%Y%m%d%H%M)" "$home/$2"; }
picture floor Documents/floor-plan.png 4H
picture map Documents/Trips/map-plan.png 2d
picture weekly "Screenshots/Weekly.png" 12M
picture map "Screenshots/Route.png" 3H
picture night "Screenshots/Night.png" 1d
picture floor "Screenshots/Floor.png" 4d
