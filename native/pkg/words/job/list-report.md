# Report: slice `list`

**PASS.** `launcher`, `actions` and the messages of `live` speak the language they are given. In English nothing changed. What needs macOS was not run; see below.

## What the app has to do

The slice compiles with the app as it is, and stays English until the app passes the language on:

- Send `launcher.Input.Spoken { lang }` at the start and when the language changes. It sets `Launcher.lang` and `Launcher.open_in.lang`, rebuilds the commands, and keeps the query and the selected row.
- Set `palette.menu.lang`, which the Actions menu, the alias editor and the shortcut recorder are drawn from.
- Call `mode.label(lang)` and `mode.placeholder(lang)` in `app/palette.blood` and `web/state.blood`. Without an argument they stay English.
- Call `live.perform(step, lang)`. `live.ask(program, args, seconds, lang)` is there for the backup.

These four take `lang` last, with English as its default, so that callers outside this slice go on compiling. Everywhere else it is the first ordinary parameter.

## Worth knowing

- **Learned use would have been lost, and is not.** The brief says that the keys of `rank` are ids. That holds for the recents (`Entry.key`), but the learned scores and the analytics go by name (`Entry.usage_key`). So `Command` has a new field `english`: the analytics record that name, and the scores are looked up through it.
- **The filter of the Actions menu did not match capitals with an accent**, so "öffnen" would not have found "Öffnen". `folded` in `actions/match.blood` now lowers À to Þ.
- **Errors reach the analytics as they are shown.** `Launcher.fail` records the `why` that the app sends. Once the app sends translated errors, the field `error` of the analytics holds them too. Keeping that field in English needs a second text in `Input.Failed`, which the app would fill.
- **The analytics screen shows command names in English**, as the log has them (slice `screens`).
- **Search words of settings panes are English only**: "brightness" finds Displays in every language, its translation does not. They are not shown, so they are no keys.
- **Results of sums** keep the decimal point; they come from `rank`.
- "{1} chars" has one form, because English says "1 chars" today and must not change. The key file tells the translator.
- Sizes need no number writing of their own: the decimal mark is part of the keys `{1}.{2} MB` and `{1}.{2} GB`.
- `monitor/monitor.blood` has its own `add`, which builds an `actions.Action`. The new `actions.action` does that, with the title in both languages.

## Counts

- Literals seen, before the change: 1118 (`launcher` 426, `actions` 554, `live` 138), without `package.blood` and `parity/`.
- Keys: 288, each once in `keys/list.tsv`. They stand in 244 calls and in 83 cells of the tables `BUILT_IN` and `PANES` of `launcher/commands.blood`, which are read in `commands()`. A script compared the keys of the source with the file: none missing, none extra, none twice.
- Literals left on purpose: 818.
  - `actions`, 417: names of SF Symbols, key caps, ids of views, words for the filter (never shown), empty texts.
  - `launcher/commands.blood`, 127: ids, and search words that are never shown.
  - The rest of `launcher`, 136: command ids, fields of the analytics, key caps, SF Symbols, the app name Terminal, addresses, texts that only join translated parts with " · ".
  - `live`, 138: programs and their arguments, scripts for `osascript`, paths, file endings, questions to fsearch, the product name iCloud Drive.

## What ran

On Linux x86-64 with Blood 0.0.19, on the final source:

| Command | Result |
|---|---|
| `blood check` | `ok: check` |
| `blood lint` | exit 0, advice only. One new advice, `swappable_str_params` on `launcher.command`; the one on `Rows.words` is gone |
| `launcher/parity/run.sh` | `mismatches: 0` |
| `actions/parity/run.sh` | 0 differ in all nine groups, among them 1125 lists, 103381 filters and 46607 keys |
| `live/parity/run.sh` | `mismatches: 0`, `special cases: 31, failed: 0` |
| `backup/parity/run.sh`, as it calls `live` | `mismatches: 0`, `special cases: 126, failed: 0` |

One run of `actions/parity` failed: Switchblade's own side reached its limit of 30 seconds while two other harnesses ran. Alone it passed. The harnesses got `.English` where a signature changed; what they compare did not change.

A throwaway program with a made-up German catalogue, not committed, showed: "empty trash", "papierkorb" and "brightness" find their rows; the log says `"name":"Empty Trash"` after a run in German; learned scores order the list the same in both languages; "öffnen" and "open" both find "Öffnen"; `1,5 MB`; and a selected row stays selected where the other language still lists it. The empty search shows only the first 24 rows by name, so a row can drop out of it there.

## What did not run

- `native/app/check.sh` and `bundle.sh`: they need macOS. Nothing was seen on a screen, so whether long translations fit is open.
- `native/web/build.sh` and `native/web/parity/run.sh`: `build.sh` writes `site/demo`, which is not in this slice. Both are due once the slices are together.
