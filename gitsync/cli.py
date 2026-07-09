from __future__ import annotations

import argparse
from pathlib import Path
import sys

from gitsync.config import create_default_config, load_config
from gitsync.git import GitError, has_origin, is_git_repository, make_git_runner
from gitsync.startup import install_startup, uninstall_startup
from gitsync.sync import SyncResult, sync_once
from gitsync.watcher import watch_repository


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    repo = Path.cwd()

    try:
        if args.command == "init":
            run_init(repo, verbose=args.verbose)
        elif args.command == "sync":
            run_sync(repo, verbose=args.verbose, dry_run=args.dry_run)
        elif args.command == "watch":
            run_watch(repo, verbose=args.verbose, dry_run=args.dry_run)
        elif args.command == "install-startup":
            run_install_startup(repo, dry_run=args.dry_run)
        elif args.command == "uninstall-startup":
            run_uninstall_startup(repo, dry_run=args.dry_run)
        else:
            parser.print_help()
            raise SystemExit(2)
    except (GitError, RuntimeError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        raise SystemExit(1) from error


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gitsync")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    subparsers = parser.add_subparsers(dest="command")
    init_parser = subparsers.add_parser("init")
    sync_parser = subparsers.add_parser("sync")
    watch_parser = subparsers.add_parser("watch")
    install_parser = subparsers.add_parser("install-startup")
    uninstall_parser = subparsers.add_parser("uninstall-startup")
    for command_parser in (init_parser, sync_parser, watch_parser, install_parser, uninstall_parser):
        command_parser.add_argument("--verbose", action="store_true", default=argparse.SUPPRESS)
        command_parser.add_argument("--dry-run", action="store_true", default=argparse.SUPPRESS)
    return parser


# Just make sure that the config .toml file is there and the current path is a repo
def run_init(repo: Path, *, verbose: bool = False) -> None:
    git = make_git_runner(repo, verbose=verbose)
    if not is_git_repository(git):
        raise RuntimeError("current directory is not a Git repository")
    if not has_origin(git):
        raise RuntimeError("remote 'origin' does not exist")

    created = create_default_config(repo)
    if created:
        print("Created .gitsync.toml")
    else:
        print(".gitsync.toml already exists")


def run_sync(repo: Path, *, verbose: bool = False, dry_run: bool = False) -> None:
    config = load_config(repo)
    print("Syncing...")
    result = sync_once(repo, config.commit_prefix, verbose=verbose, dry_run=dry_run)
    if result is SyncResult.UP_TO_DATE:
        print("Up to date.")
    else:
        print("Synced.")


def run_watch(repo: Path, *, verbose: bool = False, dry_run: bool = False) -> None:
    config = load_config(repo)

    def sync() -> None:
        run_sync(repo, verbose=verbose, dry_run=dry_run)

    watch_repository(repo, config.debounce, sync)


def run_install_startup(repo: Path, *, dry_run: bool = False) -> None:
    target = install_startup(repo, dry_run=dry_run)
    action = "Would install" if dry_run else "Installed"
    print(f"{action} {target.name} service: {target.path}")


def run_uninstall_startup(repo: Path, *, dry_run: bool = False) -> None:
    target = uninstall_startup(repo, dry_run=dry_run)
    action = "Would uninstall" if dry_run else "Uninstalled"
    print(f"{action} {target.name} service: {target.path}")
