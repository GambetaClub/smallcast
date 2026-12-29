# 2. Private data has its own files, never in the backup

Accepted, December 2026.

## Decision

The clipboard history, sensitive snippets and the learned ranking are never backed up. Each is in a file of its own, and the backup leaves those files out by name. Marking a snippet sensitive moves it from the shared file to the private one.

The search log is different: it is left out unless the user includes it.

## Why

The backup is a git repository on somebody else's server. What is pushed once stays in its history, so a mistake cannot be taken back by the next sync. The clipboard can hold anything. A sensitive snippet is one the user told us to hide. The learned ranking names every item that was used.

## Rejected

- **Back up everything and advise a private repository.** That was the old behaviour. One wrong setting on the server shows it all.
- **Keep sensitive snippets in the shared file and filter them at each commit.** Git works on whole files, so the file on disk and the one in the backup would always differ, and every merge would have to get it right.
- **Encrypt them in the backup.** The user would have a key to keep and to move between machines, and losing it would lose the snippets.

## What follows

- Sensitive snippets and the clipboard history do not move to another machine with the backup.
- If a private file is damaged, nothing is backed up until it is repaired or moved away, as there is no telling what is private.
- Commits that are not pushed yet are cleaned of private data. What an older version already pushed stays in the history on the server.
- The files are not encrypted on disk. Only the user's account can read them.
