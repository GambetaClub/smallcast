# What smallcast's interface has to match

Pictures of [Switchblade](https://github.com/anomalyco/switchblade) 0.1.21 (MIT, see `LICENSE`), drawn by its own demo mode on made-up data, without a window. smallcast is made to look the same and to be smaller and faster. This branch is only for reference and never goes into `main`.

- `screens/<name>-dark.webp` and `-light.webp`: 1500 x 920 pixels, which is 750 x 460 points at 2x.
- `screens/flags.json`: the options that draw each picture, after `switchblade --demo`, with `--dark` or `--light` and `--headless-render out.png`.
- `timings.txt`: Switchblade's own test of every view, from `switchblade --bench-screens` on an M5 Mac.

## How each feature is built

**Goal.** The same look, features and results as Switchblade, with less processor time, less memory and fewer bytes added to the app. What stays smallcast's own: its name, app icon, menu bar icon, saved data, and the Blood theme's colours on the new layout. Never show Switchblade's name or logo.

**Where truth comes from.** Switchblade's source at commit 63addd1, cloned outside this repository, for every number, rule and text. The pictures here show the result. Where they disagree, say so.

**Your files.** Only the new package named in your task, its entry in `native/workspace.blood`, a new file in `native/app/mac` if your task names one, and `THIRD_PARTY_NOTICES`. Changes needed elsewhere go in your final message, with exact lines.

**Look.** Merge `origin/claude/ui-look` for colours, sizes, controls and movement, and again before you finish. Never make a second copy of one. The drawing functions take data and give messages, like `native/pkg/reports`: no clock, disk, network or program calls in them.

**Tools.** Blood exactly v0.0.19 for this machine from https://github.com/anomalyco/blood/releases, checked against SHA256SUMS.txt, with `blood` and `std-store` kept together; it needs Clang 16+. Read `blood guide`, then `std`, `ui`, `traps` and `packages`. Never change the pin. Switchblade needs v0.0.28: unpack it in a separate folder, call it by full path with its own HOME. When 0.0.19 lacks something, prove it with a small example and report it.

**Rules.**
- Read `CLAUDE.md`, `GLOSSARY.md` and `docs/adr` on `main` first.
- The main thread never waits. Work that reads the system, disk or network runs in its own lane, and only while its screen is open.
- Private data is named in your final message, so it can be kept out of the backup.
- Anything that deletes, quits or sends asks first, exactly where Switchblade does.
- No comments, except one line for what code cannot show. No unit test files. No unused code. No workarounds: report a fault instead.
- No attribution to an assistant, no session links and no co-author lines in commits or text. Commit under the name and email of the last commit on `main`.
- Made-up data only. No personal names or paths.
- Write your own code. Where you adapt theirs closely, add its notice to `THIRD_PARTY_NOTICES`.
- No pull request, no merge, no subagents, and no connected services.

**Proof.** Run their real functions and yours on their test cases and on thousands of generated ones. List every difference. Break your copy on purpose in five ways and show that each is caught. Time both sides in turns: middle value, slowest 5%, allocations. Aim for ten times less processor time; report what you measured and claim no more. State the bytes added to a built program. If the interface can be drawn on this machine, compare it with the pictures.

**End.** Push after the first finished piece and before you stop. Run `blood check` as far as this machine allows and `blood lint` on your files. The final message starts with PASS, ISSUES or BLOCKED, then: commit, public functions, how the app must call them, differences with reasons, measurements with method, bytes added, private data, and what was not checked.
