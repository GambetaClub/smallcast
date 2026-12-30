# Keys

From `src/input` and `src/views/view_popover.blood` of Switchblade 63addd1. `parity/run.sh` presses these on both.

"Passes" means the package leaves the key: the app gives it to its text field or acts on it itself. It never moves the list behind.

## Menu closed

| Key | Does |
|---|---|
| ⌘K | Opens the menu for the selected row (the app's) |
| An action's shortcut | Runs it, if the row's menu has it (`shortcut`) |
| ↵, ⌘1 to ⌘9 | Run a row: the list's, not the menu's |
| ⌘C, ⌘⇧C | Copy by the row's kind, also where the menu shows another chord (`copy_action`) |
| ⌘⌫, ⌥⌘⌫ | Only with an empty search field. In the first list only Quit and Force Quit; in the other lists Delete, also with ⇧ |
| ⌃⌫ | Hides or excludes the row |
| A held ⌫ chord | Does nothing |
| ⌃X, ⌃⇧X | Reset Ranking. With ⌥: Reset for the typed text |

## Menu open (rows shown), also while it is still opening

Checked in this order.

| Key | Does |
|---|---|
| ⌘Q, ⌘W, ⌘, and ⌘⇧ with V E M W S A B P | Passes: quit, hide, change view. ⌘⇧M stays in the clipboard list |
| ⌘K | Closes |
| Esc, with any modifier | Clears the filter; with an empty filter, closes |
| ⌘A with a filter, ⌘V, ⌘C with filter text selected | Passes to the filter field |
| ⌘C, ⌘⇧C | Runs the row's copy, whatever the filter |
| ⌘Y; in the first list also ⌘T ⌘O ⌘P ⌃X ⌃⌥X ⌘⇧H; in the clipboard list ⌘O | Closes, and runs the row's action for it if it has one, shown or filtered out |
| ⌘⌫, ⌥⌘⌫, ⌃⌫ with an empty filter | Runs the shown action with that chord. A held key does nothing |
| ⌘⇧↑, ⌘⇧↓ | Moves the favorite, if offered; otherwise to the first or last action |
| Tab, ⇧Tab, ⌘ or ⌘⇧ with a letter or digit | Runs the shown action with that chord; otherwise nothing |
| ⌫ with a filter | Passes: the field deletes a character, a word with ⌥, all with ⌘ |
| ↑ ↓, ⌃P ⌃N, ⌃K ⌃J | One action |
| ⌥↑ ⌥↓, Page Up, Page Down | Six actions |
| ⌘↑ ⌘↓, Home, End | First, last |
| ↵ | Runs the selected action; with no match, closes |
| ↵ with ⌘, ⌘⇧, ⇧, ⌥ or ⌥⇧ | Runs the shown action with that chord; otherwise nothing |
| Text | Passes to the filter field |
| Anything else (← →, other chords) | Nothing |

## Menu closing, or closed

`Menu.press` passes everything, and `Menu.update` ignores what the fading popover still sends.

## Pointer and wheel

| Input | Does |
|---|---|
| Click on an action | Runs it |
| Click elsewhere in the popover | Nothing |
| Click outside | Closes |
| Wheel, more than six actions | One action per 30 points; the selection stays in view |
| Pointer moving over an action | Nothing, as in Switchblade |

## Alias editor

| Key | Does |
|---|---|
| ⌘Q | Passes |
| Esc, ⌘K | Closes |
| ↵ | `SaveAlias` with the draft |
| ⌘⌫ | `RemoveAlias` if one is saved, else clears the draft |
| ↑ ↓ Page Up Page Down Tab, ⌘ with another letter | Nothing |
| Anything else | Passes to the field |

## Shortcut recorder

Every key passes: the rules for shortcuts read key codes. Theirs does this with them, and ignores held keys:

| Key | Result |
|---|---|
| Esc alone | Cancelled: back to the menu's rows, or closed if opened without them |
| ↵ alone | Confirms a waiting chord; otherwise Closed |
| ⌫ alone | Removed, or a note that there is none |
| Modifiers held | Listening, with them |
| A chord | Saved, or Note, or Pending |

## Open In

| Key | Does |
|---|---|
| ⌘Q | Passes |
| Esc | Closes |
| ↑ ↓, ⌃P ⌃N, ⌃K ⌃J | One app, around the ends |
| ↵ | Opens in the selected app; the card stays until the app closes it |
| ⌘⌫ | Clears the filter |
| ⌫, ⌘V, text | Passes to the filter field |
| Anything else | Nothing |

# What the lists need from outside

Building a list reads no disk and asks macOS nothing. The app passes:

| Fact | For |
|---|---|
| Running or not: `app` or `running_app` | Hide, Restart, Quit, Force Quit |
| `App.own`, `App.protected` | No Quit or Uninstall on smallcast; no Uninstall of macOS apps |
| `Known.pinned`, `up`, `down` | Pin or Unpin, Move Up and Down |
| `Known.used`, `learned` | Reset Ranking, Reset for "…" |
| `Known.alias`, `hotkey` | Set or Edit Alias, Configure, Change or Delete Hotkey |
| Another app's open panel (`Dialog`), a screenshot, grid or list | Use or Copy for Open Dialog, Move to Trash, Switch View |
| A command's label, whether it asks, a paired audio device | Run's title, `asks`, Switch Output & Input |
| A clipboard entry's kind, pin, JSON, lines, read text, stack size, last import | Its actions |
| Spotlight holds ⌘Space, a shortcut was chosen | The summon rows |

"Exists" is not needed: no list changes when a file is gone. A hidden row is not in the list, so it has no menu.

# Left out

- Run as Administrator, and the Windows and Linux names of Reveal and Quick Look: Windows and Linux only.
- The menus of screens that are not in the list of kinds: paste deck, "Quit Safari" rows, search fallbacks, widgets, and each tool's own view.
