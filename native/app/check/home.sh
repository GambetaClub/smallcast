#!/bin/sh
# Fills a home folder with made-up data.
set -eu
home=$1 pictures=$2
data="$home/Library/Application Support/smallcast-blood"
bin=$3
mkdir -p "$data/workspaces/default" "$home/.local/bin" "$home/Documents/Blue folder" "$home/Screenshots" "$home/Applications/Blue Thing.app" "$home/Applications/Green Thing.app" \
  "$home/.claude/skills/paint" "$home/Greenshots"
# An app that was renamed: its file has another name than the one it was made with.
renamed="$home/Applications/Green Thing.app/Contents"
mkdir -p "$renamed/Resources/pt-BR.lproj"
printf '<?xml version="1.0" encoding="UTF-8"?><plist version="1.0"><dict><key>CFBundleName</key><string>Red Thing</string></dict></plist>' > "$renamed/Info.plist"
echo '"CFBundleName" = "Coisa";' > "$renamed/Resources/pt-BR.lproj/InfoPlist.strings"
at='"created_at":"2026-01-02T03:04:05Z","updated_at":"2026-01-02T03:04:05Z"'
cat > "$data/config.json" <<EOF
{"active_workspace":"default","workspaces":[{"id":"default","name":"Default"}],"github_repos":["acme/blue"],"screenshot_dirs":[],"enable_recommendations":true,
"show_vite_inline":false,"show_docker_inline":false,"check_updates_on_launch":false}
EOF
cat > "$data/workspaces/default/snippets.json" <<EOF
[{"id":"s1","name":"Blue reply","keyword":"br","text":"the body of the blue reply",$at},
 {"id":"s2","name":"Door code","text":"4711",$at,"sensitive":true}]
EOF
cat > "$data/workspaces/default/quicklinks.json" <<EOF
[{"id":"q1","name":"Blue docs","url":"https://example.com/blue","open_in":"default_browser",$at},
 {"id":"q2","name":"Word finder","url":"https://example.com/{word}?in={language}","open_in":"chrome",$at}]
EOF
echo "blue" > "$home/Documents/blue-plan.txt"
echo "red" > "$home/Documents/red-plan.txt"
cp "$pictures/one.png" "$home/Screenshots/shot one.png"
cp "$pictures/one.png" "$home/Greenshots/green.png"
/usr/bin/git init --quiet --bare --initial-branch=main "$home/remote.git"
printf -- '---\nname: paint\ndescription: Paints a wall\n---\nUse a wide brush.\n' > "$home/.claude/skills/paint/SKILL.md"

ln -s "$bin/fsearch" "$home/.local/bin/fsearch"
