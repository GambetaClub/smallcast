# 4. System stats return as System Monitor and Processes

Accepted, December 2026. It changes one line of [0003](0003-fewer-commands.md): Show System Stats was one of the seven commands that went.

## Decision

smallcast gets every feature of Switchblade. System Monitor and Processes are the first of them with a screen in the app. They are new code in `native/pkg/monitor`, with new command ids, `show.monitor` and `show.processes`. Nothing of the old command comes back.

## Why

0003 counted how often the old commands were run. The user has since asked for all that Switchblade can do, and that outweighs the count. The costs that 0003 names are smaller this time:

- It calls no other program. macOS answers directly, in well under a millisecond for the readings and a few for the list.
- It has no setting.
- It costs nothing while it is closed. Readings and timers end when the screen or the panel closes.

## What stays gone

Show Running Agents, Show Vite Ports, Show Docker Containers, Show GitHub PRs, Search GitHub Issues and GitHub Issues Assigned to Me, with their settings. Processes finds a dev server by its port, for any server and not only Vite. The old name Show System Stats finds nothing, and `REMOVED` in the comparisons keeps it.

## What follows

- The readings and the processes have a lane each, because the disk can be slow to answer.
- A process is quit by its number and the moment it began. A number that macOS has given to another process since is left alone.
- Only a process that listens on a port is asked about, as in Switchblade.
- The checks put `Machine.MadeUp` in the place of `Machine.Real`, so they never read or quit a real process.
