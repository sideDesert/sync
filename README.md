# gitsync

Tiny event-driven Git sync for small text repositories: dotfiles, Org files,
Markdown notes, and config directories.

This is not a Dropbox or Syncthing replacement. It just runs a careful Git for my configs sync
when files change.

## Install

Requires Python 3.12+.

```sh
./install.sh
```

For development:

```sh
python3 -m gitsync --help
```

## Setup

Run inside an existing Git repository with an `origin` remote:

```sh
gitsync init
```

This creates `.gitsync.toml` if it does not already exist:

```toml
debounce = 3
commit_prefix = "sync"
```

## Commands

Run one sync:

```sh
gitsync sync
```

Watch for changes and sync automatically:

```sh
gitsync watch
```

`watch` watches the current Git repository root recursively. There is no folder
list in `.gitsync.toml`; use one repo per thing you want synced.

Useful flags:

```sh
gitsync sync --dry-run
gitsync watch --verbose
```

## Run on Startup

Install the watcher for the current repository:

```sh
cd ~/dotfiles
gitsync add
```

On macOS this installs a `launchd` LaunchAgent. On Linux it installs a user
`systemd` service.

Remove it:

```sh
cd ~/dotfiles
gitsync remove
```

For multiple folders, make each folder its own Git repository and run
`gitsync add` inside each one.

Check whether the current repository daemon is running:

```sh
gitsync status
```

Stop the current repository daemon without deleting its startup file:

```sh
gitsync stop
```

List all installed gitsync directories:

```sh
gitsync list
```

## Sync Behavior

Each sync runs:

```text
git pull --rebase --autostash
git add -A
git status --porcelain
git commit -m "<prefix>: <timestamp>"
git push
```

If there are no local changes after `git add -A`, it exits successfully.

`watch` ignores `.git/`, debounces file events, prevents overlapping syncs, and
runs exactly one extra sync if files change while a sync is already running.

## Tests

```sh
python3 -B -m unittest discover -s tests
```
