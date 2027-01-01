# 5. The app speaks seven languages, from one catalogue

Accepted, January 2027.

## Decision

smallcast follows the language of macOS, and Preferences can pick another one. It speaks English, Spanish, Dutch, German, French, Italian and Brazilian Portuguese. For any other language of macOS it speaks English.

The English text stays in the code and is the key. `words.tr(lang, "Empty Trash")` looks it up in `native/pkg/words/catalog.blood`, where each text has one line with its six translations. A missing translation does not compile. `native/pkg/words/parity/run.sh` fails when a text of the code is not in the catalogue, when one of the catalogue is no longer used, and when a translation lost a value such as `{1}` or the sign of a key.

Apps are shown with the name that macOS gives them in the chosen language. The English name finds them too, and so does the name without its accents. An app whose file was renamed keeps the name of the file.

## Why not the way of macOS

macOS has `.strings` files and picks the language at the start of an app. Then a change needs a restart, the texts are far from the code, and the WebAssembly panel of the website cannot read them. The catalogue is compiled in.

## What follows

- What is saved stays English: ids, the names in the search log, the errors in that log, and why a backup failed. It is translated when it is shown. An error is a `words.Said`: its English text and its values. So the learned ranking survives a change of language.
- A sentence is one text with places in it, never parts that are joined, because the order of words differs.
- macOS writes some errors itself. They come in the language of macOS, also when smallcast speaks another.
- The question macOS asks before smallcast may control another app comes from the bundle, so it follows macOS and not the setting.
- The search words of System Settings pages are English only. The name of each page is translated.
