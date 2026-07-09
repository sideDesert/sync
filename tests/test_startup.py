from __future__ import annotations

import unittest
from pathlib import Path

from gitsync.startup import build_launchd_plist, build_systemd_unit, service_label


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
