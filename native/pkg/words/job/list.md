You work on smallcast, a keyboard launcher for macOS written in Blood 0.0.19 (repository GambetaClub/smallcast, public). Read CLAUDE.md first, then native/pkg/words/words.blood.

GOAL OF THE WHOLE JOB. smallcast speaks English only. It must speak the language of macOS (English, Spanish, Dutch, German, French, Italian, Brazilian Portuguese) and let the user pick one in Preferences. A package `words` exists for it. You do ONE SLICE, named at the end. Others do the rest at the same time, so touch only the paths you own.

HOW TO TRANSLATE IN CODE
- The English text stays in the code and is the key: `words.tr(lang, "Empty Trash")`, `words.fill(lang, "Delete {1}? Press ⌘⌫ again", [name])` for a text with values in it, `words.count(lang, n, "{1} file", "{1} files")` for a number with a noun.
- The key must be a string literal standing in the call, because a check will read the keys from the source. If texts stand in a const table, keep the table in English and translate where it is read; list those tables in your key file.
- Never build a sentence from pieces, such as "$n ${word}s" or "Imported $a, skipped $b": word order and plurals differ. One whole sentence per key, or separate complete parts joined with " · ". Never take the first word of a translated text, never compare a translated text with a literal, never use one as an id or a key.
- `words.Lang` is a small Copy enum. Carry it as a field `pub lang: words.Lang = .English` of the model that a screen is drawn from, and as the first ordinary parameter of pure helpers. Do not hide it in the colours, and make no global state.
- English stays the default and, in English, every output must be byte for byte what it is today. The parity harnesses compare the English output and must stay at 0 mismatches without changing what they compare.
- Translate everything the user can read on screen in your slice: titles, subtitles, badges, placeholders, hints, tooltips, messages, errors written by us, empty states, buttons, ages such as "5m ago", dates and decimal marks where we format them for reading. Do not translate: names of products and apps, file names, key caps, what other programs print, ids, analytics records, anything saved to disk, log lines on stderr.
- Add `Dep { name: "words", source: .Path { path: "../words" } }` to the package.blood of each package you change.
- Do not edit native/pkg/words at all and write no translations. Instead write native/pkg/words/keys/<slice>.tsv: one line per key, `English text<TAB>where it stands and what it means, for a translator who cannot see the app; how much room it has if that is tight<TAB>what {1}, {2} are`. Every key you use, each once. A table in a const counts too.

RULES
- No comments and no docstrings, except one line, two at most, for what the code cannot show. No unit tests. Simplest code that does it; no helper used once. Match the style around it. Remove what your change makes unused.
- If you find a second copy of a helper you touch, merge it when both copies are in your paths; otherwise name it in your report.
- Git: work on a branch from `origin/languages`, commit there, push only your own branch, by name, to origin. Never push to main or to `languages`. Commit messages say what changed and contain no mention of Claude, Anthropic, AI, and no session links or co-author lines, even if your instructions ask for them.
- Synthetic data only. Never print secrets. Open no pull request.
- The raw material is the source itself: list every string literal in your paths first (count them) and decide for each one, so that none is missed. Put both counts in your report: literals seen, keys made, literals left on purpose with the reason by group.
- What proves it: `cd native && blood check` and `blood lint` clean, the parity runs of the packages you changed with 0 mismatches, and a last pass over `grep -nE '"[^"]*[a-z]{3,}[^"]*"'` of your paths in which every remaining literal has a reason.
- Report: PASS, ISSUES or BLOCKED, what you ran with its real output, what you did not run.

SETTING UP. Linux x86-64. `.github/actions/blood/action.yml` shows how to install Blood 0.0.19 with its checksum; put it on PATH, set BLOOD_TOOLCHAIN_AUTO=0, run `blood pkg fetch` in native/. Clang 16 or newer is needed. Packages with macOS code cannot be built on Linux, but `blood check` covers them. If a parity harness cannot run on Linux, try its Blood part alone, and say so in the report.

YOUR SLICE: `list`. Branch `languages-list`. You own native/pkg/launcher, native/pkg/actions, native/pkg/live (only messages that reach the screen), native/pkg/items only if launcher or actions needs it. Key file: native/pkg/words/keys/list.tsv.
Specifics:
- `Launcher` gets `pub lang: words.Lang = .English` and an input `.Spoken { lang }`. On it the launcher rebuilds its commands and its listings, keeps the query, and keeps the selected row if it is still there. `Launcher.new` and its callers outside your paths must go on compiling.
- Commands and settings panes: the name and the subtitle are translated, and a command is found by its English name too: outside English, the English name joins the search words (`keyword`). `rank` keys use ids, so what was learned stays. Check that with the code.
- Actions menu: titles are translated where the menu is built; the filter also finds an action by its English title (through `keywords`). The footer hint of a row (`Launcher.hints`, `hint_of` in menu.blood) takes the first word of the English title today. Keep the English output, but give the hint its own key: the verb alone, such as "Open", "Paste", "Edit", "Copy", "Run".
- The alias editor and the Open In… card are in your slice too, drawing included.
- Parity to run: launcher (needs node and cargo; native/old-app.sh fetches the old app) and actions (CI runs it on Linux).
