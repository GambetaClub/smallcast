# 1. Rewrite in Blood beside the Tauri app

Accepted, December 2026.

## Decision

smallcast is written again as a native macOS app in Blood, in `native/`. The Tauri app stays in `desktop/` and is not changed. Each part of the new app that decides something runs next to the old code on the same input, and the results must match.

The new app has its own data folder and its own bundle id. At the first start it copies the old data once and leaves the old folder as it is.

## Why

The Tauri app runs a web page in its own processes. Hidden, it took about 423 MB in 4 processes. The new app takes 71 to 82 MB in one, after use. On disk it is 6.6 MB against 16.4 MB. It uses about a tenth of the processor time per key; while typing, the final list is on the screen about twice as soon ([speed](../speed.md)).

## Rejected

- **Make the Tauri app smaller.** Most of the memory belongs to the web view, which Tauri cannot do without.
- **Replace it part by part inside `desktop/`.** Both runtimes would ship together until the last part, and the web view would stay until then.
- **Delete the old app first and write from memory.** Nothing would show where the new app behaves differently.
- **Share one data folder.** The two apps would write the same files, and going back to the old app would not be safe.

## What follows

- The repository held two apps until the speed comparison was done, at the end of December 2026. Only the native one was installed.
- Since then the Tauri app and the history of both are in [smallcast-tauri](https://github.com/GambetaClub/smallcast-tauri), and this repository started again with one commit. The harnesses still compare with the old code: `native/old-app.sh` downloads it at a [fixed commit](https://github.com/GambetaClub/smallcast-tauri/tree/9d9e8fd6598ec3c9f9b22de23b176118fed288cd/desktop). The icons that `bundle.sh` uses moved to `native/app/resources`.
- Custom theme files did not come along. The update check came later: `native/release.sh` makes releases, and released versions update themselves with Sparkle. This fork had already dropped switching workspaces and window management.
