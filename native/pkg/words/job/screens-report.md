# Report: screens

**PASS.** Preferences, the forms, Help, Analytics and the messages of the backup can speak another language. In English nothing changed but the new Language row and its entry in Help. Nothing was run on a Mac.

## Left for others

1. **The app has to set the language.** Until it does, the Language row saves `config.language` and the screens stay English. Set `lang` on `preferences.Preferences`, `reports.Reports` and `forms.Form`, for example `words.Lang.chosen(config.language, <language of macOS>)`. Each is read when the screen is drawn, so the next drawing has the new language.
2. **`look.back` and `look.screen` stay English**, because other packages call them. `look.back_in` and `look.screen_in` take the language after `v`. Once all callers use those (`app/draw.blood`, `pkg/online`, `pkg/storage`, `pkg/monitor`), the old two can go.
3. **Dates and numbers of a language are in `look/written.blood`**: `look.number`, `percentage`, `date`, `moment`. Both reports and preferences need them. `look` draws, so a package without a window should not depend on it for this; `words` would be the better home, and I may not edit that.
4. **`store/analytics.blood` names an item `(unnamed)`**, and Analytics shows that in English. It is not in my paths.
5. **The website's panel was not rebuilt.** `look` changed, so `native/web/build.sh` and its comparison have to run on a Mac once all slices are in.

## What was run

Blood 0.0.19 on Linux, clang 18, node 22, on the code that was pushed.

| Run | Result |
|---|---|
| `blood check` | `ok: check` |
| `blood lint` | exit 0, no warnings. My files add none |
| parity of preferences | `22 of 22 special cases, 200 of 200 sessions (12936 steps) agree` |
| parity of forms | `sessions: 500, steps: 10115, failures: 0` |
| parity of reports | `PASS`: 600 sessions in 5 time zones and 11 special cases, 0 failures |
| parity of backup | `sequences: 200, ... mismatches: 0`, `special cases: 126, failed: 0` |

All four also agreed before the change.

I also drew every screen in a copy where `tr` puts «» around each text it translates, and looked for texts without them. Those left were names, keys, paths, numbers, symbols and what the user typed. In the same copy these worked: finding a row by its English words, Left and Right in the Language row, switching the language with an import result on the screen, and translating backup messages.

**Not run:** the app check, the web comparison and the parity of `online`, `monitor`, `storage` and `actions`, which use `look`; `blood check` covers their code. The WebAssembly build fails here, and fails the same way without my change. Real translations have not been drawn, so their widths are untested.

## Changes to the harnesses

- Preferences: the expected screen has the Language row after Theme, and the new kind of change has a name.
- Reports: the expected Help has Language after Theme. The empty Analytics page is now a headline and a sentence, so the harness cuts them back into the same three texts it compared before.
- Forms: the buttons are looked up by place, as their ids are no longer their labels.

## Literals

Counted in the five packages, without `parity/` and `package.blood`. Before the change there were 975.

- Seen: **1026**
- Used as keys: **282**, which are **259** different keys in `keys/screens.tsv`
- Left on purpose: **744**

| Left | Reason |
|---|---|
| 303 | Ids of nodes and commands, SF Symbols, saved codes, names (Google Chrome, Safari), examples of paths and addresses, the key Esc, the unit ms |
| 291 | Backup: arguments of git, commit messages, file names, text written to disk, the name of the git command before what git printed |
| 88 | Empty texts, separators, signs, key caps, digits |
| 42 | Made of values only, such as `"${t.count}"` |
| 19 | The patterns of dates and numbers in `look/written.blood` |
| 1 | `esc to close` in `reports/page.blood`: only the harness reads it. The one on the screen is translated |

Of these, 549 lines match the `grep` of the brief.

The seven signals of the ranking (`bias`, `time_of_day` and so on) are row titles, but they are the ids of the model, so they stay English. So do the keys of learned items.

## Decisions to know about

- **Backup messages stay English on disk.** `last_error` is saved in the settings, so `backup.told(lang, why)` recognises the saved sentence and translates it when it is shown. What git printed stays as it is.
- **Three texts are in tables, not in calls:** `MESSAGES` in `backup/messages.blood`, `THEME_NAMES` in `look/colors.blood` and `help_groups()` in `reports/help.blood`. The first two lines of the key file start with `#` and name them, as in `apple.tsv`.
- **`Delete {1}? Press {2} again to confirm, {3} to cancel.`** is one key. The form draws the name and the keys at the places, in any order.
- **Ages and the two sentences around them** (`last pushed {1}`, `Last training: {1}, ...`) are separate keys. The notes ask for a wording that fits "5m ago" and "just now".
- **Analytics writes the kind of an item small**, except in German.
- **Outside English the filter of Preferences also ignores case in letters such as É.** In English it works as before.

## Copies of helpers outside my paths

"Just now" and "5m ago" are also written in `launcher/text.blood`, `online/json.blood`, `storage/text.blood`, `texttools/time.blood` and `answers/src/date.blood`. Mine is `ago` in `preferences/text.blood`.
