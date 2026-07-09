from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
import signal
import threading
import time


class SyncScheduler:
    """Prevent overlapping syncs and collapse busy-time events into one rerun."""

    def __init__(self) -> None:
        self._syncing = False
        self._pending = False

    def request_sync(self, sync: Callable[[], None]) -> None:
        if self._syncing:
            self._pending = True
            return

        self._syncing = True
        try:
            while True:
                self._pending = False
                sync()
                if not self._pending:
                    return
        finally:
            self._syncing = False


class DebouncedSync:
    def __init__(self, delay: float, sync: Callable[[], None]) -> None:
        self._delay = delay
        self._sync = sync
        self._scheduler = SyncScheduler()
        self._timer: threading.Timer | None = None
        self._lock = threading.Lock()

    def trigger(self) -> None:
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
            self._timer = threading.Timer(self._delay, self._run)
            self._timer.daemon = True
            self._timer.start()

    def cancel(self) -> None:
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None

    def _run(self) -> None:
        self._scheduler.request_sync(self._sync)


def watch_repository(repo: Path, debounce: float, sync: Callable[[], None]) -> None:
    try:
        from watchdog.events import FileSystemEvent, FileSystemEventHandler
        from watchdog.observers import Observer
    except ImportError as error:
        raise RuntimeError("watchdog is required for 'gitsync watch'") from error

    debounced = DebouncedSync(debounce, sync)

    class Handler(FileSystemEventHandler):
        def on_any_event(self, event: FileSystemEvent) -> None:
            if _is_ignored(Path(event.src_path), repo):
                return
            print("Change detected...")
            debounced.trigger()

    observer = Observer()
    observer.schedule(Handler(), str(repo), recursive=True)
    observer.start()
    print("Watching...")

    stop = False

    def handle_stop(_signum: int, _frame: object) -> None:
        nonlocal stop
        stop = True

    previous_sigint = signal.signal(signal.SIGINT, handle_stop)
    try:
        while not stop:
            time.sleep(0.2)
    finally:
        signal.signal(signal.SIGINT, previous_sigint)
        debounced.cancel()
        observer.stop()
        observer.join()
        print("Stopped.")


def _is_ignored(path: Path, repo: Path) -> bool:
    try:
        relative = path.resolve().relative_to(repo.resolve())
    except ValueError:
        return True
    return ".git" in relative.parts
