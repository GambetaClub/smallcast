<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.webp">
    <img src="docs/assets/banner-light.webp" alt="The red Return key of the icon, and smallcast: one shortcut for apps, files, snippets and links. Beside it, the panel with the results for the word notes." width="100%">
  </picture>
</p>

<h1 align="center">smallcast</h1>

<p align="center">
  A keyboard launcher for macOS. Press <kbd>⌘</kbd> <kbd>Space</kbd>, type a few letters, press <kbd>↵</kbd>.
</p>

<p align="center">
  <a href="#the-numbers">The numbers</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#features">Features</a> ·
  <a href="#install">Install</a> ·
  <a href="#before-and-after">Before and after</a> ·
  <a href="#shortcuts">Shortcuts</a> ·
  <a href="#privacy-and-storage">Privacy</a> ·
  <a href="#contributing">Contributing</a> ·
  <a href="#credits">Credits</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/macOS-15%2B-3b3b3b?style=flat" alt="macOS 15 or later">
  <img src="https://img.shields.io/badge/written%20in-Blood-3b3b3b?style=flat" alt="Written in Blood">
  <img src="https://img.shields.io/badge/app%20size-9.1%20MB-3b3b3b?style=flat" alt="App size 9.1 MB">
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/demo-dark.gif">
    <img src="docs/assets/demo-light.gif" alt="Typing notes finds an app, files, a quicklink and snippets. Going down to a snippet and pressing Return copies it." width="100%">
  </picture>
</p>

<table>
  <tr>
    <td width="50%" valign="top">
      <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/theme-dark.webp"><img src="docs/assets/theme-light.webp" alt="The results for the word notes in the System theme"></picture>
      <br><b>System</b><br>Follows the light or dark look of macOS.
    </td>
    <td width="50%" valign="top">
      <img src="docs/assets/theme-blood.webp" alt="The same results in the Blood theme: black, with a dark red row and a red cursor">
      <br><b>Blood</b><br>Always dark, with red.
    </td>
  </tr>
</table>

<p align="center">Four themes: System, Light, Dark and Blood. Switch in Preferences (<kbd>⌘</kbd> <kbd>,</kbd>) → Theme.</p>

<p align="center">Seven languages: English, Español, Nederlands, Deutsch, Français, Italiano and Português. smallcast follows macOS, or the one you pick in Preferences → Language.</p>

## The numbers

smallcast used to be a [Tauri](https://tauri.app) app. This is what changed when it was rewritten in Blood.

| | Before (Tauri) | After (Blood) | |
|---|---|---|---|
| Memory while hidden, after use | about 423 MB, 4 processes | 71 to 82 MB, 1 process | 5 to 6 times less |
| App on disk | 16.4 MB | 9.1 MB, updater included | a bit over half |
| Typing a letter: the final list is on the screen | 59 ms | 27 ms | about twice as fast |
| Typing a letter: something changes on the screen | 27 ms | 14 ms | about twice as fast |
| Opening the panel | 25 ms | 28 ms | not faster |

The goal was ten times faster, lighter and smaller. It got to a bit over half the size, twice the speed while typing and a fifth of the memory.

<sub>Measured on 28 and 29 December 2026 on one Mac: Apple M5 (Mac17,2), 24 GB, macOS 26.6.2. The times on the screen are middle values of 136 letters and 16 openings for each app, taken back to back. [All results, and how they were measured](docs/speed.md).</sub>

### Next to Switchblade

[Switchblade](https://github.com/anomalyco/switchblade) is another launcher written in Blood. It does more than smallcast, which is part of why it is larger.

| | smallcast | Switchblade | |
|---|---|---|---|
| Download | 4.5 MB | 10.4 MB | smallcast, less than half |
| App on disk | 9.1 MB | 17.6 MB | smallcast, 48% less |
| Panel completely drawn | 36 ms | 76 ms | smallcast, twice as fast |
| Typing a letter: something changes on the screen | 15 ms | 18 ms | smallcast, by 3 ms |
| Typing a letter: the final list is on the screen | 21 ms | 18 ms | Switchblade, by 3 ms |
| The slowest 5% of letters start at | 113 ms | 40 ms | Switchblade, almost 3 times as fast |
| Processor time for the whole test | 2.6 s | 1.1 s | Switchblade, less than half |
| Memory after use | 73 MB | 84 MB | smallcast, 13% less |

<sub>30 December 2026 to 1 January 2027. Sizes are of smallcast 0.6.0 and Switchblade 0.1.40. Times, processor and memory are of smallcast 0.4.0 and Switchblade 0.1.12, the versions at the time of the test. The two apps searched different sets of files. [How it was measured](docs/speed.md#next-to-switchblade).</sub>

## How it works

1. Press <kbd>⌘</kbd> <kbd>Space</kbd> in any app. The panel opens on the display with the pointer.
2. Type. One search covers apps, commands, System Settings pages, snippets, quicklinks and files.
3. Press <kbd>↵</kbd>. The app opens, the snippet is pasted, the link opens in your browser. The panel hides.

## Features

<table>
  <tr>
    <td width="50%" valign="top">
      <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/files-dark.webp"><img src="docs/assets/files-light.webp" alt="Files found for the word plan, with small pictures of the images"></picture>
      <br><b>Files</b><br>Search your home folder, narrow it with <code>:png</code> or <code>:newest</code>, and drag a row into any app.
    </td>
    <td width="50%" valign="top">
      <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/snippets-dark.webp"><img src="docs/assets/snippets-light.webp" alt="A list of snippets"></picture>
      <br><b>Snippets and quicklinks</b><br>Paste saved text at the cursor, or open a saved address that asks for its <code>{words}</code> first.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/assets/clipboard-blood.webp" alt="The clipboard history with the age of each entry, in the Blood theme">
      <br><b>Clipboard history</b><br><kbd>⌘</kbd> <kbd>⇧</kbd> <kbd>V</kbd> lists the last 200 texts you copied, and <kbd>↵</kbd> pastes one again.
    </td>
    <td width="50%" valign="top">
      <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/screenshots-dark.webp"><img src="docs/assets/screenshots-light.webp" alt="A list of screenshots with a large preview of the selected one"></picture>
      <br><b>Screenshots</b><br>See the newest first with a preview, and press <kbd>↵</kbd> to copy the picture.
    </td>
  </tr>
</table>

**Also built in:** a menu of everything a row can do (<kbd>⌘K</kbd> or a right click): open a file in another app, look at it with Quick Look, move it to the Trash, hide or quit an app, paste a clip in capitals. Then sums (`1280 * 0.75`), Claude Code skills, lock, sleep, restart and empty trash, graphs of what the Mac is doing, a list of processes to search and quit, ranking that learns from your use (off by default), import from Raycast, backup to a git repository, start at login, your apps under the names macOS gives them in your language, and a dark red theme called Blood.

## Install

**[Download smallcast for macOS](https://github.com/GambetaClub/smallcast/releases/latest/download/smallcast.dmg)**, open it and drag smallcast to Applications. You need a Mac with Apple silicon and macOS 15 or later. It is signed and checked by Apple, and it updates itself.

Then:

- **Shortcut.** Spotlight uses <kbd>⌘</kbd> <kbd>Space</kbd> too. Turn it off in System Settings → Keyboard → Keyboard Shortcuts → Spotlight.
- **Accessibility.** Allow smallcast in System Settings → Privacy & Security → Accessibility, so it can paste for you and lock the screen. Without it, snippets still land on the clipboard.
- **File search** needs [fsearch](https://github.com/noahdunnagan/fsearch) at `~/.local/bin/fsearch`.

If you used the Tauri version, the first start copies your snippets, links and settings, and leaves the old folder as it is.

### Build it yourself

You need the Xcode command line tools and [Blood](https://github.com/anomalyco/blood) 0.0.19. [CONTRIBUTING.md](CONTRIBUTING.md#set-up) has the commands to install exactly that version.

```sh
git clone https://github.com/GambetaClub/smallcast.git
cd smallcast
just install
open /Applications/smallcast.app
```

`just install` also replaces an earlier smallcast. Without [`just`](https://just.systems), quit and delete the earlier app first, then use these two lines in place of `just install`:

```sh
native/app/bundle.sh
mv native/app/build/smallcast.app /Applications/
```

A version you build yourself does not update itself, and macOS may ask for Accessibility again after each build, because it is signed without a developer certificate.

## Before and after

Until December 2026 smallcast was a [Tauri](https://tauri.app) app: a web page in a window, with a Rust program behind it. That version is kept in [smallcast-tauri](https://github.com/GambetaClub/smallcast-tauri). smallcast is now one native program written in Blood, with the same panel, shortcuts and data. [The numbers](#the-numbers) are at the top.

**Stack**

| | Before | After |
|---|---|---|
| Languages | Rust, TypeScript, CSS | Blood, and about 500 lines of Objective-C for macOS |
| Window and drawing | React 19 in a WebKit web view | Blood's `ui` package, with no web view |
| Between screen and system | Messages from the web page to Rust | Direct calls in one program, with slow work on background workers |
| Search and ranking | Fuse.js and TypeScript | Blood, with the same order of results |
| Packages from others | 631 entries in `Cargo.lock` and 182 in `pnpm-lock.yaml`, build tools included | None besides the ones that come with Blood. Released versions add [Sparkle](https://sparkle-project.org), for updates |
| Build | Vite, pnpm, Cargo and the Tauri command | `blood build`, called by one script |
| Own code | about 15,700 lines | about 13,900 lines |

**What we did**

1. Rebuilt the app in parts: storage, search, live lists, backup, screens, then the window.
2. Ran each part next to the old code on the same input until the results matched, for example 600 series of file changes and 200 series of backups with no difference.
3. Drove the finished app through its screens while hidden: 689 checks, 0 failed.
4. Made the first start copy the old data once, and only read the old folder.
5. Kept clipboard text, sensitive snippets and the learned ranking out of the git backup. The old app included them.
6. Measured both apps, then moved the new one to this repository. The old code and its history are in [smallcast-tauri](https://github.com/GambetaClub/smallcast-tauri).

**Left behind:** custom theme files, and the lists of coding agents, Vite servers, Docker containers and GitHub, which were [almost never used](docs/adr/0003-fewer-commands.md). [Why Blood, and what was rejected](docs/adr/0001-rewrite-in-blood-beside-the-tauri-app.md).

## Shortcuts

| Keys | What they do |
|---|---|
| <kbd>⌘</kbd> <kbd>Space</kbd> | Open or hide the panel, in any app |
| <kbd>⌘</kbd> <kbd>⇧</kbd> <kbd>V</kbd> | Open the clipboard history, in any app |
| <kbd>↑</kbd> <kbd>↓</kbd> | Move through the list |
| <kbd>↵</kbd> | Run the selected row |
| <kbd>esc</kbd> | Close |

<details>
<summary>All shortcuts</summary>

| Keys | What they do |
|---|---|
| <kbd>⌃N</kbd> <kbd>⌃P</kbd> or <kbd>⌃J</kbd> <kbd>⌃K</kbd> | Move down and up |
| <kbd>⌃U</kbd> | Empty the search field |
| <kbd>⌘N</kbd> | New snippet, starting with the text on the clipboard |
| <kbd>⌘E</kbd> | Edit the selected snippet or quicklink |
| <kbd>⌘⌫</kbd> twice | Delete the selected snippet or quicklink, with the search field empty |
| <kbd>⌘⌫</kbd> | Remove a clipboard entry, or quit a running app, with the search field empty |
| <kbd>⌘K</kbd> or a right click | Everything the selected row can do |
| <kbd>⌘,</kbd> | Preferences |
| <kbd>⌘+</kbd> <kbd>⌘-</kbd> <kbd>⌘0</kbd> | Larger, smaller, normal size |
| <kbd>⌘C</kbd> | Copy the path of a file or skill |
| <kbd>⌘⇧C</kbd> | Copy the picture itself, or the text of a skill |
| <kbd>⌘↵</kbd> | Open the file |
| <kbd>⌘R</kbd> | Show the file in Finder. On a running app: restart it |
| <kbd>⌘Y</kbd> | Look at the file with Quick Look |
| <kbd>⌘O</kbd> | Open the file in an app you choose |
| <kbd>⌘⇧M</kbd> | Copy the name |
| <kbd>/</kbd> as the first letter | Search folders only |
| <kbd>:png</kbd> <kbd>:img</kbd> <kbd>:newest</kbd> | Only that file type, only images, newest first |

</details>

## Privacy and storage

Everything is in `~/Library/Application Support/smallcast-blood`, in plain files that only your user account can read:

- `workspaces/default/snippets.json` and `quicklinks.json`, `config.json`, `recents.json`, `zoom.json`.
- `snippets.private.json`, next to `snippets.json`, has the snippets you mark sensitive. They are hidden on screen, but not encrypted on disk.
- `clipboard.json` has the last 200 texts you copied. Texts over 50,000 bytes and copies that a password manager marks as secret are not kept.
- `analytics.jsonl` is the search log. It can hold what you typed in the search field, and it holds the names of what you ran, snippets included. smallcast writes no clipboard text to it, but lines copied from the Tauri version can have some. Show Analytics reads it and can delete it.
- `recommender_state.json` exists only if you turn on the ranking that learns.

smallcast has no telemetry. It uses the network in two cases:

- **Updates.** A released version looks for a new one once a day at `https://gambetaclub.github.io/smallcast/appcast.xml`, and downloads it if there is one. Switch off "Update automatically" in Preferences, and it looks only when you run Check for Updates. A version you build yourself never looks.
- **Git backup.** Only if you set it up, it pushes this folder to the repository you name. Use a private one. Clipboard history, snippets marked sensitive and the learned ranking are never backed up. The search log, with what you typed, is backed up only if you include it.

## Contributing

[CONTRIBUTING.md](CONTRIBUTING.md) says how to set up, which checks to run and how a pull request is reviewed.

## Credits

Thanks to **[David Broza](https://github.com/davidbroza)**, whose **[davidcast](https://github.com/davidbroza/davidcast)**, his own personal take on Raycast, was the idea smallcast started from. smallcast began as a fork of it and was then rewritten in Blood. The panel, the store, the ranking, the clipboard history, analytics and backup follow David's design. If you want workspaces, window management, your own theme files, or lists of agents, Docker containers and Vite servers, use the original.

File search is [fsearch](https://github.com/noahdunnagan/fsearch) by Noah Dunnagan. Icons are adapted from [Lucide](https://lucide.dev). [THIRD_PARTY_NOTICES](THIRD_PARTY_NOTICES) has the licenses of what smallcast contains.

## License

smallcast is [MIT licensed](LICENSE), © 2026 Mariano Jalif. davidcast, the app it started from, is David Broza's and is not covered by this license.
