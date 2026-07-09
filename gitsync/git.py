from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
import subprocess

GitRunner = Callable[[list[str]], subprocess.CompletedProcess[str]]


class GitError(RuntimeError):
    def __init__(self, args: list[str], returncode: int, message: str) -> None:
        command = "git " + " ".join(args)
        super().__init__(f"{command} failed: {message.strip() or f'exit {returncode}'}")
        self.args_list = args
        self.returncode = returncode
        self.message = message


def make_git_runner(repo: Path, *, verbose: bool = False, dry_run: bool = False) -> GitRunner:
    def run_git(args: list[str]) -> subprocess.CompletedProcess[str]:
        command = ["git", *args]
        if verbose or dry_run:
            print("$ " + " ".join(command))
        if dry_run and args[0] not in {"status", "rev-parse", "remote"}:
            return subprocess.CompletedProcess(command, 0, stdout="")

        result = subprocess.run(
            command,
            cwd=repo,
            check=False,
            text=True,
            capture_output=True,
        )
        if result.returncode != 0:
            raise GitError(args, result.returncode, result.stderr or result.stdout)
        return result

    return run_git


def is_git_repository(run_git: GitRunner) -> bool:
    try:
        run_git(["rev-parse", "--is-inside-work-tree"])
    except GitError:
        return False
    return True


def has_origin(run_git: GitRunner) -> bool:
    try:
        result = run_git(["remote", "get-url", "origin"])
    except GitError:
        return False
    return bool(result.stdout.strip())
