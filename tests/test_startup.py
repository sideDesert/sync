from __future__ import annotations

import unittest
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

from gitsync.cli import build_parser, normalize_legacy_args
from gitsync.startup import build_launchd_plist, build_systemd_unit, list_launchd_entries, list_systemd_entries, service_label


class StartupServiceTests(unittest.TestCase):
    def test_service_label_is_stable_and_repo_specific(self) -> None:
        first = service_label(Path("/Users/me/dotfiles"))
        second = service_label(Path("/Users/me/notes"))

        self.assertTrue(first.startswith("com.gitsync."))
        self.assertNotEqual(first, second)

    def test_launchd_plist_runs_watch_in_repo(self) -> None:
        plist = build_launchd_plist(
            label="com.gitsync.test",
            executable="/usr/local/bin/gitsync",
            repo=Path("/Users/me/dotfiles"),
        )

        self.assertIn("<string>com.gitsync.test</string>", plist)
        self.assertIn("<string>/usr/local/bin/gitsync</string>", plist)
        self.assertIn("<string>watch</string>", plist)
        self.assertIn("<string>/Users/me/dotfiles</string>", plist)
        self.assertIn("<key>RunAtLoad</key>", plist)

    def test_systemd_unit_runs_watch_in_repo(self) -> None:
        unit = build_systemd_unit(
            executable="/usr/local/bin/gitsync",
            repo=Path("/home/me/dotfiles"),
        )

        self.assertIn("ExecStart=/usr/local/bin/gitsync watch", unit)
        self.assertIn("WorkingDirectory=/home/me/dotfiles", unit)
        self.assertIn("Restart=on-failure", unit)

    def test_list_launchd_entries_reads_gitsync_repos(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "com.gitsync.test.plist").write_text(
                build_launchd_plist(
                    label="com.gitsync.test",
                    executable="/usr/local/bin/gitsync",
                    repo=Path("/Users/me/dotfiles"),
                ),
                encoding="utf-8",
            )

            with patch("gitsync.startup.subprocess.run") as run:
                run.return_value = subprocess.CompletedProcess(["launchctl"], 0, "", "")
                entries = list_launchd_entries(root)

        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].repo, Path("/Users/me/dotfiles"))
        self.assertEqual(entries[0].status, "running")

    def test_list_systemd_entries_reads_gitsync_repos(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "gitsync-test.service").write_text(
                build_systemd_unit(
                    executable="/usr/local/bin/gitsync",
                    repo=Path("/home/me/dotfiles"),
                ),
                encoding="utf-8",
            )

            with patch("gitsync.startup.subprocess.run") as run:
                run.return_value = subprocess.CompletedProcess(["systemctl"], 0, "active\n", "")
                entries = list_systemd_entries(root)

        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].repo, Path("/home/me/dotfiles"))
        self.assertEqual(entries[0].status, "active")

    def test_startup_verbs_parse_new_and_legacy_names(self) -> None:
        parser = build_parser()

        for command in ("add", "remove", "status", "stop", "list"):
            with self.subTest(command=command):
                self.assertEqual(parser.parse_args([command]).command, command)

        self.assertEqual(normalize_legacy_args(["install-startup"]), ["add"])
        self.assertEqual(normalize_legacy_args(["uninstall-startup"]), ["remove"])
