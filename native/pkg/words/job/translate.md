# Translate smallcast into one language

smallcast is a small launcher for macOS, like Spotlight: a panel with a search field, a list, and a menu of actions. It speaks English only. You translate all 616 texts of `native/pkg/words/keys/all.tsv` into ONE language, named in your task. Five colleagues do the others.

Work in `native/pkg/words`. Write one file and change nothing else: `said/<code>.tsv`, one line per key: the English key exactly as it stands in the first column of `keys/all.tsv`, a tab, the translation. Codes: es, nl, de, fr, it, pt.

## What you have

- `keys/all.tsv`: key, tab, notes on where the text stands, how much room it has and what `{1}` is. Read the note of every key; short words mean different things in different places.
- `apple.tsv`: macOS's own words, taken from a Mac. First the panes of System Settings, then common commands with how often each translation is used. Columns: name, English (or a count), Spanish, Dutch, German, French, Italian, Brazilian Portuguese. **A pane, a menu command or a system term must be called what macOS calls it**, because people search for the word they know. Some of its entries hold an invisible soft hyphen (U+00AD) or a space at the end: leave those out.
- The source, where a note leaves a doubt: `grep -rn 'the text' native/pkg native/app`.

## How

1. First settle a list of terms: snippet, quicklink, clipboard, hotkey, alias, pin, favorites, paste stack, palette or panel, list, entry, backup, remote, branch, force push, pull, sync, process, preferences. Use the word developers and Mac users of that language really use. Snippet, and the words of git, usually stay as they are; do not invent words. Each term has one translation everywhere. Where a text names a button or a command of the app, use that button's own translation, to the letter.
2. Translate by meaning, as somebody who writes software in that language would, not word by word. Plain and short, no marketing. Errors say what happened and what to do.
3. Form of address: Spanish tú (neutral, good in Spain and Latin America), Dutch je, German du, French vous, Italian tu, Brazilian Portuguese você. Commands and buttons as macOS has them: Spanish, French, Portuguese and German in the infinitive, Dutch and Italian in the imperative. Capitals as macOS uses them in that language: English Title Case is not copied, except where that language's macOS does so (Brazilian Portuguese menu commands do).
4. Room: the panel has a fixed width. A label, button, hint, tab or chart title gets at most about a third more letters than the English, and never more than its note allows. Shorten the wording rather than abbreviate. Sentences may be longer, within their note.
5. Typography of the language: its own quotation marks for quoted names, French U+202F before ? ! ; and U+00A0 before :, a no-break space before % where the language has one, … as one character.
6. Keep as they are: `{1}`, `{2}` (any order), `{placeholder}`, text in backticks, `\n`, symbols of keys, emoji, and names: smallcast, Raycast, macOS, Finder, git, GitHub, SIGTERM, PID, JSON. An inserted name can have any gender and number: word the sentence so that it is right for all of them.
7. A text that English uses in two places (two notes, parted by ` || `) needs one translation that is right in both. If none is, take the best and name the key in your report.
8. Then go through your file once more as a stranger: say each line back in English without looking at the key, compare, and repair what changed meaning. Check every term of step 1 with grep for stray variants.

## Check

`python3 job/lint.py <code>` must print `ok: 616 texts`. It finds missing keys, lost places and symbols, and wrong ends. Where it is wrong about a good translation, keep the translation and say so in your report.

Commit only `said/<code>.tsv`, with the message `feat(words): <language>`, to your branch and push it. No mention of Claude, Anthropic or an assistant in the commit, and no Co-Authored-By line. Do not open a pull request.

End with a short report: PASS, ISSUES or BLOCKED; the list of terms you settled; keys that are still too long for their room or wrong in one of two places; what you are unsure of. At most 40 lines.
