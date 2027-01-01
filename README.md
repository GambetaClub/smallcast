# smallcast

<a href="https://gambetaclub.github.io/smallcast/">
  <picture>
    <source media="(max-width: 600px)" srcset="docs/assets/hero-narrow.webp">
    <img src="docs/assets/hero.webp" alt="A small, fast launcher. One shortcut opens your apps, finds files, pastes snippets and brings back what you copied. Written in Blood for macOS. Below, the smallcast panel with a search field above a list of apps, links and snippets." width="100%">
  </picture>
</a>

<br>

<a href="https://github.com/GambetaClub/smallcast/releases/latest/download/smallcast.dmg"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/download-dark.webp"><img src="docs/assets/download-light.webp" alt="Download for macOS" height="48"></picture></a>

4.5 MB · Apple silicon · Updates itself<br>
Free and open source

[Try it in your browser](https://gambetaclub.github.io/smallcast/) · [Answers](#answers-as-you-type) · [The numbers](#the-numbers) · [Also inside](#also-inside) · [Install](#install) · [Shortcuts](#shortcuts) · [Privacy](#privacy-and-storage) · [Contributing](#contributing) · [Credits](#credits)

## How it works

1. Press <kbd>⌘</kbd> <kbd>Space</kbd> in any app. The panel opens on the display with the pointer.
2. Type. Apps, files, snippets, links and System Settings are in one list, and small typing mistakes are fine.
3. Press <kbd>↵</kbd>. The app opens, the snippet is pasted, the link opens in your browser. The panel hides.

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="site/pictures/view-2.webp" alt="The Actions menu over the list: what can be done with the chosen file, and a field to filter that">
      <br><b>Actions</b><br><kbd>⌘</kbd><kbd>K</kbd> or a right click shows everything a row can do. Type to find an entry, and press Return.
    </td>
    <td width="50%" valign="top">
      <img src="site/pictures/view-3.webp" alt="The clipboard history: copied texts, each with its length and age">
      <br><b>Clipboard</b><br><kbd>⌘</kbd><kbd>⇧</kbd><kbd>V</kbd> lists the last 200 texts you copied. Return pastes one again.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="site/pictures/view-4.webp" alt="Files found by name, with their folder, size and age">
      <br><b>Files</b><br>Add <code>:pdf</code> for one kind or <code>:newest</code> for the latest, and drag a row into any app.
    </td>
    <td width="50%" valign="top">
      <img src="site/pictures/view-5.webp" alt="A list of snippets, most with a short keyword">
      <br><b>Snippets</b><br>Save a text you write often, and paste it at the cursor by its name or keyword.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="site/pictures/view-6.webp" alt="Graphs of the processor, memory and network">
      <br><b>System Monitor</b><br>Processor, memory and network of the last minute, with free disk space and the battery.
    </td>
    <td width="50%" valign="top">
      <img src="site/pictures/view-7.webp" alt="The panel in the Blood theme: black, with a dark red row">
      <br><b>Themes</b><br>System follows the look of macOS. Light and Dark stay that way, and Blood is dark with red.
    </td>
  </tr>
</table>

## Answers as you type

Return copies the answer to a sum. On a file or a folder, it opens it.

<img src="docs/assets/answers.webp" alt="Typing 18% of 240 shows 43.2. Typing plan :pdf finds garden-plan.pdf. Typing /trips finds the folder Trips." width="100%">

## The numbers

### Next to Switchblade

smallcast has the smaller download, takes less disk space, uses less memory, finishes opening sooner and reacts to a letter sooner, while [Switchblade](https://github.com/anomalyco/switchblade) shows the final list sooner, is quicker on the slowest letters and uses less processor time.

<picture>
  <source media="(max-width: 600px)" srcset="docs/assets/versus-narrow.webp">
  <img src="docs/assets/versus.webp" alt="Bars and blocks that compare smallcast and Switchblade on speed, memory and size. The same numbers are in the table below." width="100%">
</picture>

<details>
<summary>The same numbers in a table</summary>

| | smallcast | Switchblade | Better |
|---|---|---|---|
| Panel completely drawn | 35.7 ms | 75.5 ms | smallcast, more than twice as fast |
| A letter, to the first change | 15.0 ms | 18.0 ms | smallcast, 3.0 ms sooner |
| A letter, to the final list | 21.0 ms | 18.1 ms | Switchblade, 2.9 ms sooner |
| Slowest 5% of letters start at | 112.9 ms | 40.0 ms | Switchblade, almost 3 times as fast |
| Processor time, whole test | 2.6 s | 1.1 s | Switchblade, less than half |
| Memory after use | 73 MB | 84 MB | smallcast, 13% less |
| Download | 4.5 MB | 10.4 MB | smallcast, less than half |
| App on disk | 9.1 MB | 17.6 MB | smallcast, about half |

</details>

<sub>Measured on one Mac, an Apple M5 with 24 GB and macOS 26.6.2. Sizes: smallcast 0.6.0 and Switchblade 0.1.40, on 1 January 2027. Times, processor time and memory: smallcast 0.4.0 and Switchblade 0.1.12, on 30 December 2026, the version at the time of the test. Newer versions were not timed. Switchblade does more than smallcast, and the two apps searched different sets of files, so typing and processor time are not an exact comparison. [How it was measured](docs/speed.md#next-to-switchblade).</sub>

### What the rewrite changed

smallcast used to be a [Tauri app](https://github.com/GambetaClub/smallcast-tauri): a web page in a window, with a Rust program behind it. Then it was rewritten in [Blood](https://github.com/anomalyco/blood). It got better in four of five rows. Opening the panel got worse: 3 ms slower.

| | Before (Tauri) | After (Blood) | Change |
|---|---|---|---|
| **Memory while hidden, after use**<br>4 processes before, 1 after | about 423 MB | 71 to 82 MB | about 5 to 6 times less |
| **App on disk**<br>after, with the updater | 16.4 MB | 9.1 MB | 44% less |
| **A letter, to the final list** | 59 ms | 27 ms | more than twice as fast |
| **A letter, to the first change** | 27 ms | 14 ms | almost twice as fast |
| **Opening the panel** | 25 ms | 28 ms | 3 ms slower |

<sub>Measured on the same Mac on 28 and 29 December 2026, in another test than the one above, so the numbers differ. [All results](docs/speed.md).</sub>

<details>
<summary>The stack before and after, and how the rewrite was done</summary>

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

</details>

## Also inside

<table>
  <tr><td width="22%" valign="top"><b>Actions</b></td><td>Look into a file, copy its path, open it in another app or move it to the Trash. For an app that runs: hide, restart or quit it.</td></tr>
  <tr><td width="22%" valign="top"><b>Quicklinks</b></td><td>Open a saved address by its name or keyword. One with <code>{words}</code> in it asks for them first.</td></tr>
  <tr><td width="22%" valign="top"><b>Screenshots</b></td><td>The newest come first, with a large preview. Return copies the picture.</td></tr>
  <tr><td width="22%" valign="top"><b>Processes</b></td><td>Find one by its name, its PID or a port such as <code>:3000</code>, and quit it.</td></tr>
  <tr><td width="22%" valign="top"><b>Mac commands</b></td><td>Lock, sleep, restart, shut down, log out and empty the Trash. The ones that close or delete something ask you first.</td></tr>
  <tr><td width="22%" valign="top"><b>Skills</b></td><td>Search the Claude Code skills on this Mac, and copy the path or the text of one.</td></tr>
  <tr><td width="22%" valign="top"><b>Ranking</b></td><td>smallcast can learn on your Mac what you open and when, and put that first. It is off until you turn it on.</td></tr>
  <tr><td width="22%" valign="top"><b>Languages</b></td><td>English, Spanish, Dutch, German, French, Italian and Brazilian Portuguese. smallcast follows your Mac, or the one you pick in Preferences → Language.</td></tr>
  <tr><td width="22%" valign="top"><b>From Raycast</b></td><td>Bring your snippets and quicklinks along, from the JSON files that Raycast exports.</td></tr>
  <tr><td width="22%" valign="top"><b>Git backup</b></td><td>A copy of your snippets, quicklinks and settings in your own private repository, if you set it up.</td></tr>
</table>

## Native and private

<table>
  <tr><td width="22%" valign="top"><b>One program</b></td><td>smallcast is written in <a href="https://github.com/anomalyco/blood">Blood</a> and draws its own window. No browser runs inside it.</td></tr>
  <tr><td width="22%" valign="top"><b>9.1 MB</b></td><td>The size of the app on disk, updater included.</td></tr>
  <tr><td width="22%" valign="top"><b>Plain files</b></td><td>History, snippets and settings are files that only your user account can read. Copies that a password manager marks as secret are not kept.</td></tr>
  <tr><td width="22%" valign="top"><b>No telemetry</b></td><td>smallcast goes online to look for updates, and to back up to your own repository if you set that up.</td></tr>
</table>

## Install

**[Download smallcast for macOS](https://github.com/GambetaClub/smallcast/releases/latest/download/smallcast.dmg)**, open it and drag smallcast to Applications. You need a Mac with Apple silicon and macOS 15 or later. It is signed and checked by Apple. It looks for a new version once a day, and installs it while you are away from the Mac or when you quit.

### The first time you open it

<table>
  <tr><td width="22%" valign="top"><b>Free the shortcut</b></td><td>Spotlight uses <kbd>⌘</kbd><kbd>Space</kbd> too. Turn it off in System Settings → Keyboard → Keyboard Shortcuts → Spotlight.</td></tr>
  <tr><td width="22%" valign="top"><b>Allow Accessibility</b></td><td>In System Settings → Privacy &amp; Security → Accessibility, so smallcast can paste for you and lock the screen. Without it, snippets still land on the clipboard.</td></tr>
  <tr><td width="22%" valign="top"><b>Add file search</b></td><td>It needs <a href="https://github.com/noahdunnagan/fsearch">fsearch</a>, a separate program, at <code>~/.local/bin/fsearch</code>.</td></tr>
</table>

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

The look of smallcast, its website and this page follow [Switchblade](https://github.com/anomalyco/switchblade) by Anomaly, which is MIT licensed.

File search is [fsearch](https://github.com/noahdunnagan/fsearch) by Noah Dunnagan. Icons are adapted from [Lucide](https://lucide.dev). [THIRD_PARTY_NOTICES](THIRD_PARTY_NOTICES) has the licenses of what smallcast contains.

## License

smallcast is [MIT licensed](LICENSE), © 2026 Mariano Jalif. davidcast, the app it started from, is David Broza's and is not covered by this license.
