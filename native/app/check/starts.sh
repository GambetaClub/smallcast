# Part of check.sh. The first starts beside a made-up old app: its data is copied once, and a copy that fails is tried again.
check() { if eval "$2"; then echo "ok    $1"; else echo "FAIL  $1"; failed=1; fi; }
run() { hidden "$old_home" start "$1" || failed=1; }
sum() { (cd "$1" && find . ! -name lock -exec stat -f '%N %p %m %z' {} + | sort && find . -type f ! -name lock -exec shasum {} + | sort); }
utf16() { printf %s "$1" | iconv -f UTF-8 -t UTF-16LE | xxd -p | tr -d '\n'; }

prepare() {
  old_home=$home/starts/$1
  old="$old_home/Library/Application Support/smallcast" new="$old_home/Library/Application Support/smallcast-blood"
  web="$old_home/Library/WebKit/com.smallcast.app/WebsiteData/Default/a/a/LocalStorage"
  mkdir -p "$old/workspaces/default" "$new" "$web"
  touch "$new/lock"
  at='"created_at":"2026-01-02T03:04:05Z","updated_at":"2026-01-02T03:04:05Z"'
  echo '{"active_workspace":"default","workspaces":[{"id":"default","name":"Default"}]}' > "$old/config.json"
  echo "[{\"id\":\"o1\",\"name\":\"Old reply\",\"text\":\"an old body\",$at}]" > "$old/workspaces/default/snippets.json"
  echo "[{\"id\":\"o2\",\"name\":\"Old docs\",\"url\":\"https://example.com/old\",\"open_in\":\"default_browser\",$at}]" > "$old/workspaces/default/quicklinks.json"
  sqlite3 "$web/localstorage.sqlite3" "CREATE TABLE ItemTable (key TEXT UNIQUE ON CONFLICT REPLACE, value BLOB NOT NULL ON CONFLICT FAIL);
    INSERT INTO ItemTable VALUES ('smallcast.recents', x'$(utf16 '{"quicklink:o2":1767323045000}')');"
}

prepare whole
before=$(sum "$old")
chmod 000 "$old"
run unreadable
chmod 755 "$old"
check "unreadable: nothing was saved" '[ "$(ls -A "$new")" = lock ]'
chmod 500 "$new"
run unwritable
chmod 755 "$new"
check "unwritable: nothing was saved" '[ "$(ls -A "$new")" = lock ]'
run copied
check "the old folder is as it was, byte for byte" '[ "$(sum "$old")" = "$before" ]'
sed -i '' 's/Old reply/Changed later/' "$old/workspaces/default/snippets.json"
before=$(sum "$old")
run copied
check "the old folder is as it was after the second start" '[ "$(sum "$old")" = "$before" ]'
echo '{"active' > "$new/config.json"
echo '[{"id' > "$new/clipboard.json"
run damaged
check "the damaged files are kept" '[ "$(cat "$new/config.json.damaged-1" "$new/clipboard.json.damaged-1" | tr -d "\n")" = "{\"active[{\"id" ]'
check "damaged: nothing was saved" '! grep -rq "Not to be saved" "$new"'
run quiet
/usr/bin/git init --quiet --bare --initial-branch=main "$old_home/remote.git"
sed -i '' "s|\"remote\": \"\"|\"remote\": \"$old_home/remote.git\"|" "$new/config.json"
grep -q remote.git "$new/config.json" || { echo "FAIL  the remote is not in the config"; failed=1; }
run spoiled
check "spoiled: nothing was saved" '! grep -rq "Not to be saved" "$new"'
run quiet
check "the settings name no theme" '! grep -q theme "$new/config.json"'
run simple
run picking
run blood
for unknown in '"aurora"' 7; do
  sed -i '' "s/\"theme\": [^,]*/\"theme\": $unknown/" "$new/config.json"
  check "the theme on disk is $unknown" 'grep -q "\"theme\": $unknown" "$new/config.json"'
  run simple
done

prepare partly
echo '[{"id' > "$old/workspaces/default/snippets.json"
run partly
run quiet
run hidden

# A folder of a version that still listed agents, servers, containers and GitHub, and the backup it made.
used() { for _ in $(seq "$3"); do at_ms=$((at_ms + 60000)); echo "{\"ts\":$at_ms,\"session_id\":\"s\",\"kind\":\"execute\",\"data\":{\"kind\":\"$1\",\"name\":\"$2\",\"success\":true,\"q\":\"\"}}"; done; }
stats() { echo "\"$1\":{\"exec_count\":$2,\"last_used_ms\":1767323045000,\"tod_counts\":[$2,0,0,0],\"dow_counts\":[$2,0],\"kind\":\"${1%%:*}\"}"; }
prepare older
cp -R "$old/workspaces" "$new/"
cat > "$new/config.json" <<J
{"active_workspace":"default","workspaces":[{"id":"default","name":"Default"}],"show_vite_inline":true,"show_docker_inline":true,"show_snippets_inline":true,"show_quicklinks_inline":true,
"screenshot_dirs":["/made/up"],"github_repos":["acme/blue","acme/green"],"check_updates_on_launch":false,"enable_recommendations":true,
"backup":{"enabled":false,"remote":"$old_home/remote.git","branch":"main","include_analytics":false,"last_synced_ms":null,"last_error":null,"auto_interval_min":10}}
J
echo '[{"key":"cmd:show.vite","at_ms":1767323045009},{"key":"cmd:show.docker","at_ms":1767323045008},{"key":"cmd:show.agents","at_ms":1767323045007},{"key":"cmd:show.stats","at_ms":1767323045006},{"key":"cmd:github.prs","at_ms":1767323045005},{"key":"docker:c0ffee:logs","at_ms":1767323045004},{"key":"ghpr:acme/blue:7","at_ms":1767323045003},{"key":"quicklink:o2","at_ms":1767323045002}]' > "$new/recents.json"
at_ms=1767323045000
{ used docker "blue-db · shell" 12; used github_pr "Paint it blue" 6; used github_issue "Blue leak" 5; used agent project 4; used vite "project · :5173" 3; used command "Show Vite Ports" 3; used quicklink "Old docs" 2; } > "$new/analytics.jsonl"
echo "{\"weights\":[0.0,1.0,0.5,0.0,0.0,0.0,0.0],\"items\":{$(stats "docker:blue-db · shell" 12),$(stats "github_pr:Paint it blue" 6),$(stats "github_issue:Blue leak" 5),$(stats agent:project 4),$(stats "vite:project · :5173" 3),$(stats "quicklink:Old docs" 2)},\"kind_counts\":{\"docker\":12,\"github_pr\":6,\"github_issue\":5,\"agent\":4,\"vite\":3,\"quicklink\":2},\"train_examples\":32,\"last_event_ms\":1767323045000,\"trained_at_ms\":1767323045000}" > "$new/recommender_state.json"
was=$(cat "$new/analytics.jsonl")
made=$home/starts/restored/made
mkdir -p "$made"
cp -R "$new/workspaces" "$made/"
sed "s|starts/older|starts/restored|" "$new/config.json" > "$made/config.json"
run older
kept() { for name in '"acme/blue"' '"acme/green"' '"show_vite_inline": true' '"show_docker_inline": true' '"/made/up"'; do grep -qF "$name" "$new/config.json" || return 1; done; }
check "older: a changed setting leaves the settings of the removed lists on disk" 'grep -q "\"show_snippets_inline\": false" "$new/config.json" && kept'
check "older: the usage log only grew" '[ "$(head -35 "$new/analytics.jsonl")" = "$was" ]'

prepare restored
rm -r "$old"
/usr/bin/git init --quiet --bare --initial-branch=main "$old_home/remote.git"
echo "{\"active_workspace\":\"default\",\"workspaces\":[{\"id\":\"default\",\"name\":\"Default\"}],\"backup\":{\"remote\":\"$old_home/remote.git\"}}" > "$new/config.json"
run restored
check "restored: the settings of the removed lists came along" kept
