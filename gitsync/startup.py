from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import hashlib
import os
import platform
import plistlib
import shlex
import shutil
import subprocess
import sys


@dataclass(frozen=True)
class StartupTarget:
    name: str
    path: Path
    label: str


@dataclass(frozen=True)
class StartupEntry:
    name: str
    path: Path
    label: str
    repo: Path
    status: str


def service_label(repo: Path) -> str:
    digest = hashlib.sha1(_repo_path(repo).encode("utf-8")).hexdigest()[:12]
    return f"com.gitsync.{digest}"


def install_startup(repo: Path, *, dry_run: bool = False) -> StartupTarget:
    system = platform.system()
    if system == "Darwin":
        return _install_launchd(repo, dry_run=dry_run)
    if system == "Linux":
        return _install_systemd(repo, dry_run=dry_run)
    raise RuntimeError(f"startup install is not supported on {system}")


def uninstall_startup(repo: Path, *, dry_run: bool = False) -> StartupTarget:
    system = platform.system()
    if system == "Darwin":
        return _uninstall_launchd(repo, dry_run=dry_run)
    if system == "Linux":
        return _uninstall_systemd(repo, dry_run=dry_run)
    raise RuntimeError(f"startup uninstall is not supported on {system}")


def stop_startup(repo: Path, *, dry_run: bool = False) -> StartupTarget:
    system = platform.system()
    if system == "Darwin":
        return _stop_launchd(repo, dry_run=dry_run)
    if system == "Linux":
        return _stop_systemd(repo, dry_run=dry_run)
    raise RuntimeError(f"startup stop is not supported on {system}")


def startup_status(repo: Path) -> StartupEntry:
    system = platform.system()
    if system == "Darwin":
        return _launchd_entry_for_repo(repo)
    if system == "Linux":
        return _systemd_entry_for_repo(repo)
    raise RuntimeError(f"startup status is not supported on {system}")


def list_startup_entries() -> list[StartupEntry]:
    system = platform.system()
    if system == "Darwin":
        return list_launchd_entries(Path.home() / "Library" / "LaunchAgents")
    if system == "Linux":
        return list_systemd_entries(Path.home() / ".config" / "systemd" / "user")
    raise RuntimeError(f"startup list is not supported on {system}")


def build_launchd_plist(*, label: str, executable: str, repo: Path) -> str:
    repo_path = _repo_path(repo)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>{label}</string>
  <key>ProgramArguments</key>
  <array>
    <string>{executable}</string>
    <string>watch</string>
  </array>
  <key>WorkingDirectory</key>
  <string>{repo_path}</string>
  <key>RunAtLoad</key>
  <true/>
  <key>KeepAlive</key>
  <true/>
  <key>StandardOutPath</key>
  <string>{repo_path}/.gitsync.log</string>
  <key>StandardErrorPath</key>
  <string>{repo_path}/.gitsync.err.log</string>
</dict>
</plist>
"""


def build_systemd_unit(*, executable: str, repo: Path) -> str:
    repo_path = _repo_path(repo)
    return f"""[Unit]
Description=gitsync watcher for {repo_path}

[Service]
Type=simple
WorkingDirectory={repo_path}
ExecStart={shlex.quote(executable)} watch
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
"""


def list_launchd_entries(directory: Path) -> list[StartupEntry]:
    entries: list[StartupEntry] = []
    for path in sorted(directory.glob("com.gitsync.*.plist")):
        entry = _read_launchd_entry(path)
        if entry is not None:
            entries.append(entry)
    return entries


def list_systemd_entries(directory: Path) -> list[StartupEntry]:
    entries: list[StartupEntry] = []
    for path in sorted(directory.glob("gitsync-*.service")):
        entry = _read_systemd_entry(path)
        if entry is not None:
            entries.append(entry)
    return entries


def _install_launchd(repo: Path, *, dry_run: bool) -> StartupTarget:
    label = service_label(repo)
    path = Path.home() / "Library" / "LaunchAgents" / f"{label}.plist"
    plist = build_launchd_plist(label=label, executable=_executable(), repo=repo)
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(plist, encoding="utf-8")
        _run(["launchctl", "load", "-w", str(path)])
    return StartupTarget("launchd", path, label)


def _uninstall_launchd(repo: Path, *, dry_run: bool) -> StartupTarget:
    label = service_label(repo)
    path = Path.home() / "Library" / "LaunchAgents" / f"{label}.plist"
    if not dry_run:
        _run(["launchctl", "unload", "-w", str(path)], check=False)
        path.unlink(missing_ok=True)
    return StartupTarget("launchd", path, label)


def _stop_launchd(repo: Path, *, dry_run: bool) -> StartupTarget:
    label = service_label(repo)
    path = Path.home() / "Library" / "LaunchAgents" / f"{label}.plist"
    if not dry_run:
        _run(["launchctl", "unload", "-w", str(path)], check=False)
    return StartupTarget("launchd", path, label)


def _install_systemd(repo: Path, *, dry_run: bool) -> StartupTarget:
    label = service_label(repo)
    service_name = f"gitsync-{label.removeprefix('com.gitsync.')}.service"
    path = Path.home() / ".config" / "systemd" / "user" / service_name
    unit = build_systemd_unit(executable=_executable(), repo=repo)
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(unit, encoding="utf-8")
        _run(["systemctl", "--user", "daemon-reload"])
        _run(["systemctl", "--user", "enable", "--now", service_name])
    return StartupTarget("systemd", path, service_name)


def _uninstall_systemd(repo: Path, *, dry_run: bool) -> StartupTarget:
    label = service_label(repo)
    service_name = f"gitsync-{label.removeprefix('com.gitsync.')}.service"
    path = Path.home() / ".config" / "systemd" / "user" / service_name
    if not dry_run:
        _run(["systemctl", "--user", "disable", "--now", service_name], check=False)
        path.unlink(missing_ok=True)
        _run(["systemctl", "--user", "daemon-reload"], check=False)
    return StartupTarget("systemd", path, service_name)


def _stop_systemd(repo: Path, *, dry_run: bool) -> StartupTarget:
    label = service_label(repo)
    service_name = f"gitsync-{label.removeprefix('com.gitsync.')}.service"
    path = Path.home() / ".config" / "systemd" / "user" / service_name
    if not dry_run:
        _run(["systemctl", "--user", "stop", service_name], check=False)
    return StartupTarget("systemd", path, service_name)


def _launchd_entry_for_repo(repo: Path) -> StartupEntry:
    label = service_label(repo)
    path = Path.home() / "Library" / "LaunchAgents" / f"{label}.plist"
    status = _launchd_status(label) if path.exists() else "not installed"
    return StartupEntry("launchd", path, label, Path(_repo_path(repo)), status)


def _systemd_entry_for_repo(repo: Path) -> StartupEntry:
    label = service_label(repo)
    service_name = f"gitsync-{label.removeprefix('com.gitsync.')}.service"
    path = Path.home() / ".config" / "systemd" / "user" / service_name
    status = _systemd_status(service_name) if path.exists() else "not installed"
    return StartupEntry("systemd", path, service_name, Path(_repo_path(repo)), status)


def _read_launchd_entry(path: Path) -> StartupEntry | None:
    try:
        data = plistlib.loads(path.read_bytes())
    except (OSError, plistlib.InvalidFileException):
        return None
    label = data.get("Label")
    working_directory = data.get("WorkingDirectory")
    if not isinstance(label, str) or not isinstance(working_directory, str):
        return None
    return StartupEntry("launchd", path, label, Path(working_directory), _launchd_status(label))


def _read_systemd_entry(path: Path) -> StartupEntry | None:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    working_directory = None
    for line in lines:
        if line.startswith("WorkingDirectory="):
            working_directory = line.removeprefix("WorkingDirectory=")
            break
    if working_directory is None:
        return None
    return StartupEntry("systemd", path, path.name, Path(working_directory), _systemd_status(path.name))


def _launchd_status(label: str) -> str:
    user_domain = f"gui/{os.getuid()}/{label}"
    result = subprocess.run(["launchctl", "print", user_domain], check=False, text=True, capture_output=True)
    return "running" if result.returncode == 0 else "stopped"


def _systemd_status(service_name: str) -> str:
    result = subprocess.run(["systemctl", "--user", "is-active", service_name], check=False, text=True, capture_output=True)
    status = result.stdout.strip()
    return status or "stopped"


def _executable() -> str:
    return shutil.which("gitsync") or sys.argv[0]


def _run(command: list[str], *, check: bool = True) -> None:
    result = subprocess.run(command, check=False, text=True, capture_output=True)
    if check and result.returncode != 0:
        message = result.stderr.strip() or result.stdout.strip() or f"exit {result.returncode}"
        raise RuntimeError(f"{' '.join(command)} failed: {message}")


def _repo_path(repo: Path) -> str:
    return str(repo.expanduser().absolute())
