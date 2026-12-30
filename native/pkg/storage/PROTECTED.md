# What can never be marked or trashed

One function in `app/mac/storage.m` trashes, `sc_storage_trash`. It asks the guard again, from the disk as it is at
that moment, and then compares device, file number, birth time and kind with what was shown.

**For any reason** (Storage and Uninstall App):

- A path that is not absolute, or has an empty, `.` or `..` part, a trailing slash, a control or line-breaking
  character, or bytes that are not UTF-8.
- A path with a link anywhere in it, the last part included.
- A path not spelled as on the disk, in letter case or Unicode form.
- Anything but a regular file or a folder.
- A mounted volume, and a folder that holds one.
- By identity, so no second name stands in: `/`, `/System`, `/System/Volumes`, `/System/Volumes/Data`, `/Library`,
  `/usr`, `/bin`, `/sbin`, `/private`, `/etc`, `/var`, `/tmp`, `/cores`, `/dev`, `/opt`, `/proc`, `/boot`, `/lib`,
  `/lib64`, `/root`, `/home`, `/Applications`, `/Applications/Utilities`, `/Volumes`, `/Network`, `/Users`,
  `/Users/Shared`; the home folder and everything above it; `Desktop`, `Documents`, `Downloads`, `Movies`, `Music`,
  `Pictures`, `Public`, `Applications`, `Sites` and `Library` in the home folder.

**Storage** allows only what is inside the home folder, on its volume and owned by the person, and never:

- `.` entries at the top of the home folder, and what is in them.
- Anything in `Library` except what lies below `Library/Caches`, `Library/Logs` or `Library/Developer`; not those
  three folders themselves.
- A `.Trash` folder or an `.app` bundle, and what is in one.
- What is inside a `.photoslibrary`, `.photolibrary`, `.aplibrary`, `.musiclibrary`, `.tvlibrary`, `.imovielibrary`
  or `.fcpbundle`.

**Uninstall App** allows only:

- An `.app` folder that is not inside another, not under `/System`, `/usr`, `/bin`, `/sbin`, `/Library/Apple`,
  `/cores`, `/private` or `/dev`, and not smallcast.
- In `~/Library/` `Application Support`, `Caches`, `Preferences`, `Preferences/ByHost`, `Saved Application State`,
  `Containers`, `HTTPStorages`, `WebKit`, `Logs`, `Cookies`, `Application Scripts` and `LaunchAgents`: a direct child
  named after the app's identifier (or, in `Containers`, one whose own record names it).

Homebrew is the exception to the Trash: `brew uninstall --cask` deletes the app, and `--zap` also deletes what the
cask lists. The screen says so before either runs.
