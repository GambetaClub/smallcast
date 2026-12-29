# Part of check.sh. macOS asks an app to quit with an event, and takes an error in the answer for a refusal.
quit() {
  its=$home/quits/$1 data="$home/quits/$1/Library/Application Support/smallcast-blood"
  sh check/home.sh "$its" "$build/pictures" "$build/bin"
  (
    for _ in $(seq 400); do [ -s "$its/ready" ] && break; sleep 0.1; done
    "$build/other" quit "$(cat "$its/ready")"
  ) > "$its/answer" 2>&1 &
  asker=$!
  hidden "$its" start "quit $1" || failed=1
  wait $asker || failed=1
  check "$1: macOS hears no error and the app ends within a second: $(tr '\n' ' ' < "$its/answer")" '[ "$(cat "$its/answer")" = "answer 0
ended in time" ]'
  check "$1: the last change is on disk" "$2"
}
quit typing 'grep -q /Late "$data/config.json"'
quit asking 'grep -q "^1.1" "$data/zoom.json"'
quit choosing 'grep -q "^1.1" "$data/zoom.json"'
quit backing "grep -q '\"show_snippets_inline\": false' \"\$data/config.json\""
