# CLAUDE.md

smallcast is a keyboard launcher for macOS, written in Blood. The app is in `native/`.

The old Tauri app and the history before this repository are in [smallcast-tauri](https://github.com/GambetaClub/smallcast-tauri). The comparison harnesses still run its code. `native/old-app.sh` downloads it once, at a fixed commit, and puts it in `desktop/`, which git ignores. Each harness calls it first. Set `OLD_APP_REPO` to take it from another address or a local clone. Never install the old app, and never commit `desktop/`. `.github/workflows/check.yml` runs the checks below on pull requests and `main`. Releases are made by hand with `native/release.sh`, not by a workflow.

Words are in `GLOSSARY.md`, decisions in `docs/adr/`. What the app can do is listed once, in `native/pkg/reports/help.blood`, which Show Help draws. Change it in the same commit as the feature. `README.md` is the public page. `CONTRIBUTING.md` tells others how to set up, check and send a change.

## What lives where

| Folder | What it does |
|---|---|
| `native/app` | The program: window, drawing, workers, files. `mac/` is the Objective-C, `check/` the app check, `languages/` prints for `bundle.sh` the text with which macOS asks the user for permission, in each language |
| `native/old-app.sh` | Downloads the old app's code for the harnesses |
| `native/parity/reference.py` | Gets Switchblade and Blood 0.0.28 for the harnesses that compare with it |
| `native/pkg/launcher` | Lists, search, keys and actions, without a window |
| `native/pkg/actions` | The Actions menu of a row, Open With and the alias editor, with their keys |
| `native/pkg/answers` | Colours, dates, time zones, sums and unit conversions worked out from what is typed |
| `native/pkg/clips` | Clipboard history: entries, what is kept, search, changes to an entry, the paste queue |
| `native/pkg/emoji` | Emoji and symbols: the catalogue, search, skin tones, favourites and recents |
| `native/pkg/items` | What the user sets for a row: alias, shortcut, pin, hidden, fallback |
| `native/pkg/monitor` | The system monitor: CPU, memory, disk, network, battery, processes and ports |
| `native/pkg/online` | What asks the internet: weather, currency and coin rates, stock quotes, translation |
| `native/pkg/storage` | What takes up the disk, and uninstalling an app |
| `native/pkg/templates` | The words in braces in snippets and quicklinks |
| `native/pkg/texttools` | Base64, URL, JSON, JWT, cron, CIDR and colour answers, and changes to selected text |
| `native/pkg/timers` | Timers, alarms, reminders and stopwatches |
| `native/pkg/words` | The languages: the catalogue with every text of the app, and which language to speak |
| `native/pkg/windows` | Moving and sizing the windows of other apps |
| `native/pkg/rank` | Search order, sums, the model that learns |
| `native/pkg/store` | Every file in the data folder: format, lock, atomic write |
| `native/pkg/live` | Other programs: `fsearch`, `git`, and those of macOS |
| `native/pkg/backup` | The git backup |
| `native/pkg/preferences`, `forms`, `reports` | Preferences; the snippet and quicklink forms; help and analytics |
| `native/pkg/look` | Colours and controls that those screens share |
| `native/pkg/shortcuts` | The two global shortcuts and their labels |
| `native/pkg/migrate` | The one copy of the old app's data, at the first start |
| `docs/readme` | `render.mjs <address>` takes the pictures of the README from the website, so run it after a change to `site`, on a Mac. `home.sh` and `pictures` are the made-up data that the website and `ui-compare` show |
| `native/web` | The live panel of the website: the launcher as WebAssembly. `build.sh` writes `site/demo`, `parity/run.sh` compares it with the native launcher. Run both after a change to `pkg/launcher`, `pkg/rank` or `pkg/look`. `stills.mjs <address>` then takes the seven pictures that stand there until the panel has loaded; run it on a Mac |
| `site` | The website with the download button, in the design of Switchblade's. The comparison is written into `index.html` by `node site/versus.mjs` from `versus.json`. Its numbers are those of the README and `docs/speed.md`; change all three |

## Commands

Blood is pinned to 0.0.19 in `native/workspace.blood`. Do not upgrade it.

```sh
export PATH="$HOME/.blood/bin:$PATH"
native/app/bundle.sh                                       # fetch packages, build, sign and verify native/app/build/smallcast.app. First in a new clone
cd native && blood check                                   # types, ownership and lints
native/app/check.sh                                        # the app check: the real app, hidden, on made-up data
PYTHON=/opt/homebrew/bin/python3 native/pkg/store/parity/run.sh
native/app/check/updates.sh                                # updates, from a feed on this Mac. check.sh has to run first
just install                                               # bundle.sh, then replace /Applications/smallcast.app
```

- `check.sh languages <folder>` saves a picture of every screen in every language, for a look at long words.
- `check.sh` never shows a window: `check/hidden.m` keeps the app off the screen, and `check/hidden_proof.swift` fails the run if a window shows or the app comes to the front. Only with `CHECK_SHOWN=1` does it show one, for the virtual display of GitHub, which stops drawing windows off the screen. Never set that on a Mac someone uses.
- `actions`, `answers`, `backup`, `emoji`, `forms`, `launcher`, `live`, `migrate`, `monitor`, `online`, `preferences`, `rank`, `reports`, `store`, `texttools` and `timers` each have a `parity/run.sh`. Run the one of each package you change.
- `backup`, `forms`, `launcher`, `live`, `migrate`, `preferences`, `rank`, `reports` and `store` compare with the old app. Of these, `backup`, `launcher`, `live`, `migrate`, `rank` and `store` need cargo, and `forms`, `launcher`, `preferences`, `rank` and `reports` need node.
- `words/parity/run.sh` fails when a text is not in the catalogue or is no longer used. Run it after any change to a text. It needs only Python and Blood.
- `actions`, `answers`, `emoji`, `monitor`, `online`, `texttools` and `timers` compare with Switchblade, through `native/parity/reference.py`. They need git and clang. `SWITCHBLADE` is a clone or another address of it, `BLOOD28` is Blood 0.0.28, which Switchblade needs; without it a pinned copy is downloaded into the temporary folder. Never install 0.0.28 into `~/.blood`. CI runs `answers` on macOS and the other six on Linux.
- Set `PYTHON` to Python 3.10 or newer, which the harnesses of `backup`, `live`, `migrate` and `store` need; the `python3` of macOS is 3.9.
- `native/release.sh <version>` builds, signs, notarizes and packs a release, and with `--publish` puts it on GitHub, in the update feed and on the website. It stops while its update key or certificates are missing. `native/release.sh --site` publishes only the website, which is `site/` as last committed. `app/sparkle.sh` downloads Sparkle, and `app/seal.sh` puts it in the bundle. A bundle from `bundle.sh` has no Sparkle and never looks for updates.
- `just` may be missing. Then follow the `install` recipe in `justfile` by hand, in its order.

## Rules that are easy to break

- **One keeper owns the saved files.** Only `app/keeper.blood` writes snippets, settings, history and the search log. Send it a `Chore`. The copy of the old data runs before it starts, and the backup writes under the store's lock.
- **The main thread never waits.** Programs, the network and the disk go to a lane in `app/desk.blood`. Each kind of work has its own, so a hung `git` holds up only its own lane.
- **Private data never reaches the backup.** A new private file goes into `PRIVATE` in `pkg/backup/private.blood`. Sensitive snippets are in `snippets.private.json`, never in `snippets.json`. See `docs/adr/0002-private-data-in-its-own-files.md`.
- **The search log gets no clipboard text and no snippet text.** It does hold what was typed and the names of what was run.
- **Every text the user reads goes through `words`.** Write the English text in the call, `words.tr(lang, "…")`, and add its line to `native/pkg/words/catalog.blood`. Never join a sentence from parts, and save English only. See `docs/adr/0005-languages-in-a-catalogue-of-their-own.md`.
- **Labels of the global shortcuts come from `pkg/shortcuts`.** Do not write `⌘ Space` in app code.
- **The check never touches the user's things.** It has its own key chords, its own pasteboard, a made-up home, and stand-ins for `open`, `osascript`, `git` and the rest. Keep `/usr/bin` out of its `PATH`.
- **The data folder is `~/Library/Application Support/smallcast-blood`.** The old app's `smallcast` folder is only read.
- **The bundle id is `com.smallcast.blood`, and the signature is ad hoc.** Changing the id loses the Accessibility permission and the login item. macOS may ask for Accessibility again after a rebuild.

## Installing

Claude may build and install without asking. Replace `/Applications/smallcast.app` only once the new bundle exists and verifies. Keep exactly one copy: delete `native/app/build/smallcast.app` afterwards. Then this must list only the one in `/Applications` (Spotlight does not list the app, so `mdfind` proves nothing). A path that is gone from the disk does not count:

```sh
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -dump | grep '^path:.*/smallcast\.app'
```

## Git

- Push only to `origin`, by name: `git push origin <branch>`. Never push to davidcast, which is someone else's repository.
- Commit messages never mention Claude Code as the tool.
