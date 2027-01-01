# Contributing

Bug reports, ideas and pull requests are welcome. For a larger change, open an issue first, so nobody builds something that does not fit.

## Set up

You need a Mac with Apple silicon, macOS 15 or later, and these tools:

- The Xcode command line tools: `xcode-select --install`.
- Blood 0.0.19, exactly this version:

  ```sh
  curl -fsSLO https://raw.githubusercontent.com/anomalyco/blood/v0.0.19/tools/install/install.sh
  sh install.sh --version 0.0.19
  export PATH="$HOME/.blood/bin:$PATH"
  ```

- For the comparisons with the old app: [Rust](https://rustup.rs), [Node.js](https://nodejs.org) 22 or newer, and Python 3.10 or newer. The `python3` that comes with macOS is older.

Then fork the repository on GitHub and get your copy:

```sh
git clone https://github.com/YOUR-NAME/smallcast.git
cd smallcast
```

## Build

```sh
native/app/bundle.sh
```

This downloads the Blood packages that smallcast uses, which the checks need too, and makes `native/app/build/smallcast.app`. [Install](README.md#install) in the README says how to put it in `/Applications`.

## Check your change

| You changed | Run |
|---|---|
| Any Blood code | `(cd native && blood check && blood lint)` |
| Anything in `native/app`, or anything you can see in the app | `native/app/check.sh` |
| A package in `native/pkg` with a `parity` folder | `native/pkg/NAME/parity/run.sh` |
| A text that the app shows | `native/pkg/words/parity/run.sh` |
| `native/pkg/look` | `run.sh` of `forms`, `preferences` and `reports` |
| `native/pkg/shortcuts` | `run.sh` of `launcher`, `preferences` and `reports` |
| Only text | Nothing |

A comparison, `parity/run.sh`, gives the same input to smallcast and to the code it follows, and fails when the answers differ for no known reason. That code is the old Tauri app for some packages and [Switchblade](https://github.com/anomalyco/switchblade) for others; `CLAUDE.md` says which. The first run downloads it: the old app's code from [smallcast-tauri](https://github.com/GambetaClub/smallcast-tauri) into `desktop/`, which git ignores, or Switchblade into a temporary folder. If your change makes smallcast differ on purpose, say so in the pull request.

For `backup`, `live`, `migrate` and `store`, name your Python if `python3` is older than 3.10:

```sh
PYTHON=/opt/homebrew/bin/python3 native/pkg/store/parity/run.sh
```

`native/app/check.sh` starts the real app on invented data and goes through its screens. It takes about a minute after the build. It shows no window and does not touch your own smallcast or its data. The screen has to be on.

## Translations

All texts are in `native/pkg/words/catalog.blood`, one line each: the English text, then Spanish, Dutch, German, French, Italian and Brazilian Portuguese. To correct a translation, change it there and run `native/pkg/words/parity/run.sh`. Use the words that macOS uses in that language, and keep `{1}` and the signs of keys.

`native/app/check.sh languages <folder>` saves a picture of every screen in every language, so you can see whether your text fits.

## Pull requests

1. Make one change per pull request, on its own branch.
2. If a feature changes, change `native/pkg/reports/help.blood` too. The app shows that text as its help.
3. Say what changed, why, and which checks you ran.

GitHub runs all these checks on each pull request. For your first pull request, the owner has to start them. The owner then reads the change and may ask for more. Only the owner merges.

The words this project uses are in [GLOSSARY.md](GLOSSARY.md), and past decisions are in [docs/adr](docs/adr). Your contribution is published under the [MIT license](LICENSE).
