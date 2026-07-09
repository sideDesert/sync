from __future__ import annotations

from datetime import datetime
from enum import Enum
from pathlib import Path

from gitsync.git import GitRunner, make_git_runner


class SyncResult(Enum):
    UP_TO_DATE = "up_to_date"
    SYNCED = "synced"


def sync_once(
    repo: Path,
    commit_prefix: str,
    *,
    run_git: GitRunner | None = None,
    verbose: bool = False,
    dry_run: bool = False,
) -> SyncResult:
    """Run one pull-add-commit-push synchronization cycle."""
    git = run_git or make_git_runner(repo, verbose=verbose, dry_run=dry_run)

    git(["pull", "--rebase", "--autostash"])
    git(["add", "-A"])

    status = git(["status", "--porcelain"]).stdout.strip()
    if not status:
        return SyncResult.UP_TO_DATE

    message = f"{commit_prefix}: {datetime.now().astimezone().isoformat(timespec='seconds')}"
    git(["commit", "-m", message])
    git(["push"])
    return SyncResult.SYNCED
