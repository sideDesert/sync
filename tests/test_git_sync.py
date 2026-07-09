from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

from gitsync.git import GitError
from gitsync.sync import SyncResult, sync_once


class SyncOnceTests(unittest.TestCase):
    def test_sync_exits_when_worktree_has_no_changes(self) -> None:
        commands: list[list[str]] = []

        def run_git(args: list[str]) -> subprocess.CompletedProcess[str]:
            commands.append(args)
            if args == ["status", "--porcelain"]:
                return subprocess.CompletedProcess(args, 0, stdout="")
            return subprocess.CompletedProcess(args, 0, stdout="")

        result = sync_once(Path("repo"), "sync", run_git=run_git)

        self.assertIs(result, SyncResult.UP_TO_DATE)
        self.assertEqual(
            commands,
            [
                ["pull", "--rebase", "--autostash"],
                ["add", "-A"],
                ["status", "--porcelain"],
            ],
        )

    def test_sync_commits_and_pushes_changes(self) -> None:
        commands: list[list[str]] = []

        def run_git(args: list[str]) -> subprocess.CompletedProcess[str]:
            commands.append(args)
            if args == ["status", "--porcelain"]:
                return subprocess.CompletedProcess(args, 0, stdout="M notes.md\n")
            return subprocess.CompletedProcess(args, 0, stdout="")

        result = sync_once(Path("repo"), "sync", run_git=run_git)

        self.assertIs(result, SyncResult.SYNCED)
        self.assertEqual(
            commands[:4],
            [
                ["pull", "--rebase", "--autostash"],
                ["add", "-A"],
                ["status", "--porcelain"],
                ["commit", "-m", commands[3][2]],
            ],
        )
        self.assertTrue(commands[3][2].startswith("sync: "))
        self.assertEqual(commands[4], ["push"])

    def test_sync_stops_on_first_git_failure(self) -> None:
        commands: list[list[str]] = []

        def run_git(args: list[str]) -> subprocess.CompletedProcess[str]:
            commands.append(args)
            if args[0] == "pull":
                raise GitError(args, 1, "boom")
            return subprocess.CompletedProcess(args, 0, stdout="")

        with self.assertRaises(GitError):
            sync_once(Path("repo"), "sync", run_git=run_git)

        self.assertEqual(commands, [["pull", "--rebase", "--autostash"]])
