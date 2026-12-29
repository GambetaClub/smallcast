# 3. Fewer commands

Accepted, December 2026.

## Decision

Seven commands are gone, with everything only they used: Show Running Agents, Show Vite Ports, Show Docker Containers, Show System Stats, Show GitHub PRs, Search GitHub Issues and GitHub Issues Assigned to Me. Their rows, icons, lanes, settings and stand-ins in the checks went with them.

## Why

The search log of daily use showed that they were almost never run. Each one still cost code, a program to call, a setting or a lane, and a comparison with the old app.

## What stayed

- Snippets, quicklinks, clipboard history, screenshots, files, skills, analytics, updates, backup, and the commands that lock, sleep, restart, shut down and log out.
- `git`, because the backup runs it.
- The kinds `agent`, `vite`, `docker`, `github_pr` and `github_issue` in search logs written before. Show Analytics still counts them.

## Rejected

- **Hide them behind a setting.** The code and its checks would stay, for something nobody runs.
- **Delete the old settings from `config.json`.** The backup can be shared with a Mac that has an older version, which would lose its repository list.

## What follows

- `github_repos`, `show_vite_inline` and `show_docker_inline` stay in `config.json` untouched. smallcast no longer reads them.
- A recent item or a learned item of a removed kind loads and is never shown. No file is changed only to take it out.
- The comparisons with the old app name what was removed in one place per harness, `REMOVED`. Everything else is compared as before.
- `gh` and `docker` are no longer called, so smallcast needs no login of theirs.
