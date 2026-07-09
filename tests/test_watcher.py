from __future__ import annotations

import unittest

from gitsync.watcher import SyncScheduler


class SyncSchedulerTests(unittest.TestCase):
    def test_scheduler_runs_one_extra_sync_after_event_during_sync(self) -> None:
        scheduler = SyncScheduler()
        calls = 0

        def sync() -> None:
            nonlocal calls
            calls += 1
            if calls == 1:
                scheduler.request_sync(sync)
                scheduler.request_sync(sync)

        scheduler.request_sync(sync)

        self.assertEqual(calls, 2)
