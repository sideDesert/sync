from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import hashlib
import os
import platform
import shlex
import shutil
import subprocess
import sys


@dataclass(frozen=True)
class StartupTarget:
    name: str
    path: Path
    label: str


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


def _executable() -> str:
    return shutil.which("gitsync") or sys.argv[0]


def _run(command: list[str], *, check: bool = True) -> None:
    result = subprocess.run(command, check=False, text=True, capture_output=True)
    if check and result.returncode != 0:
        message = result.stderr.strip() or result.stdout.strip() or f"exit {result.returncode}"
        raise RuntimeError(f"{' '.join(command)} failed: {message}")


def _repo_path(repo: Path) -> str:
    return str(repo.expanduser().absolute())
