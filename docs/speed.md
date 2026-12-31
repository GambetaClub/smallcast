# Speed and memory

Measured on 28 and 29 December 2026 on an Apple M5 (Mac17,2) with 24 GB and macOS 26.6.2, while the Mac was in normal use.

## On the screen

From the key press to the picture on the screen, in ms. The middle value comes first, and 95 of 100 were quicker than the value in brackets.

| | This app | Tauri version |
|---|---|---|
| Opening the panel | 28 (35) | 25 (37) |
| An arrow key, selection moved | 17 (21) | 28 (37) |
| A letter, something changes | 14 (20) | 27 (36) |
| A letter, the final list is there | 27 (101) | 59 (230) |

This app shows the final list about twice as soon while typing. Opening is not faster. In a later test the slowest letters waited mostly for the small pictures in the list. See [The slowest letters](#the-slowest-letters) for that and its fix.

## Without a screen

| | This app | Tauri version |
|---|---|---|
| Processor time per key, all threads, on a short list | 0.85 ms middle value, 1.25 ms at the slowest 5% | 8.2, 9.4 and 9.1 ms average in three runs |
| Work per key, middle value | 0.8 ms, drawing included | 1 to 2 ms, before drawing |
| Work per key, average | not recorded | 2.7 to 2.8 ms, before drawing |
| Work per key, slowest 5% start at | 1.3 ms, drawing included | 8 to 9 ms, before drawing |
| Finding and sorting only, 400 entries | 0.03 ms middle value, 0.07 ms at the slowest 5% | not separated |
| Opening the panel, middle value | 8 ms, 10 ms after a rest | not measured this way |
| Memory while hidden, just started | 56 MB | not measured |
| Memory while hidden, after use | 71 MB and 82 MB in two running copies | about 423 MB in 4 processes |
| App on disk, version 0.5.1 | 8.8 MB: 6.8 MB of program, 1.3 MB of updater and 0.7 MB of icon | 16.4 MB |

"Slowest 5% start at" means that 95 of 100 keys were quicker.

## Next to Switchblade

[Switchblade](https://github.com/anomalyco/switchblade) is another launcher written in Blood, with more features. Both apps ran on the same Mac on 30 December 2026, with 136 letters, 16 arrow keys and 16 openings each. Middle values, with the value that 95 of 100 letters stayed under in brackets.

| | smallcast 0.4.0 | Switchblade 0.1.12 |
|---|---|---|
| A letter, something changes | 15.0 ms (21.2) | 18.0 ms (25.3) |
| A letter, the final list is there | 21.0 ms (112.9) | 18.1 ms (40.0) |
| Opening, the panel appears | 35.7 ms | 33.3 ms |
| Opening, the panel is completely drawn | 35.7 ms | 75.5 ms |
| Processor time for the whole test | 2.6 s | 1.1 s |
| Memory after use | 73 MB | 84 MB |

| | smallcast 0.5.1 | Switchblade 0.1.21 |
|---|---|---|
| Download, disk image | 4.4 MB | 9.7 MB |
| App on disk, all files added up | 8.8 MB | 16.0 MB |

- The keys, the clock and the words typed were those of "On the screen" below.
- The apps searched different sets of files, so the rows about typing and processor time are not an exact comparison.
- Switchblade released nine versions after the one that was timed. Its newer versions were not timed, and neither was smallcast 0.5.1.

## The slowest letters

Measured on 30 December 2026, after the tables above and while the Mac was busy. The app ran hidden, so these times end when the finished frame is handed to macOS. On the screen a letter takes about 14 ms more. The new version has not been timed on the screen yet.

| | Before | After |
|---|---|---|
| A letter, the final list is there | 16 to 18 ms (121 to 150) | 10 ms (34 to 51) |
| Processor time for the whole test, `fsearch` program included, its daemon not | 2.8 to 3.1 s | 1.1 to 1.3 s |

- Pictures caused most of it in this test. Each opening decoded the same files again, and one file often twice. Of 3.0 s, 1.7 s went to 135 decodes of 23 files. Now a small picture is decoded once, up to four at a time, and stays in memory until the file changes. At most 200 stay.
- Each search started the `fsearch` program, which took about 6 ms and passed on up to 5,000 hits. Now the app asks its daemon directly for 1,000 hits, and for all 5,000 only when the first 1,000 cannot settle the list.
- What is left of the slow letters is the first decode of a picture, and `fsearch` itself: 6 ms for the middle value, 20 ms at the slowest 5%, and at times 200 to 400 ms, on a busy Mac.

The keys were those of "On the screen" below, 136 letters and 16 openings in each run, in the order before, after, after, before, done twice. The home folder was made up: 30,000 files, of which 4,500 were pictures of 6 megapixels. More pictures among the results make the difference larger, fewer make it smaller.

## How

**On the screen.** [`e2e.swift`](https://github.com/GambetaClub/smallcast-tauri/blob/9d9e8fd6598ec3c9f9b22de23b176118fed288cd/desktop/bench/e2e.swift), in the repository of the Tauri version, presses the keys and reads the time of each picture from macOS's screen capture. It typed "sy", "terminal", "activity monitor" and "settings". The order was this app, Tauri, Tauri, this app, with 8 rounds each: 136 letters, 16 arrow keys and 16 openings for each app. The two runs of each app agreed. The Tauri version ran on a copy of its data and searched the same files. No keys or clicks by a person got in between.

**This app.** `native/app/check.sh measure` drives the real app while it is hidden. It presses 320 keys, a mix of letters, deletes and arrows, and stops the clock when the finished frame is handed to macOS. The list was short: the apps of a test folder. `launcher.parity.main bench` times finding and sorting alone, over 400 entries and 18,800 typed letters, three times.

**Tauri version.** Its production page ran in a WebKit view that macOS treated as visible, placed outside the screen. The Rust side was replaced by fixed answers: the same 400 entries and five phrases as in the bench above. The clock stops when the list is right and laid out. Processor time is that of the web page's process, less the cost of measuring. 517 letters over three runs.

**Memory** is the footprint that macOS reports, added up over all processes.

## What this does not show

- Processor time in real use. The 0.85 ms is from a short list without file search. On 30 December, with all apps and files of a real Mac, version 0.4.0 used 2.6 s for 136 letters, 16 arrow keys and 16 openings, about 16 ms for each. The Tauri version was not measured that way.
- An exact ratio for the work per key. The lists and the mix of keys differ, and the Tauri numbers leave out its drawing, its Rust side and three of its four processes.
- Other Macs. Everything ran on one, with a screen that refreshes 120 times a second.
