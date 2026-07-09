from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import tomllib

CONFIG_FILE = ".gitsync.toml"
DEFAULT_DEBOUNCE = 3.0
DEFAULT_COMMIT_PREFIX = "sync"


@dataclass(frozen=True)
class Config:
    debounce: float = DEFAULT_DEBOUNCE
    commit_prefix: str = DEFAULT_COMMIT_PREFIX


def config_path(repo: Path) -> Path:
    return repo / CONFIG_FILE


def create_default_config(repo: Path) -> bool:
    """Create the default config file. Return False if it already exists."""
    path = config_path(repo)
    if path.exists():
        return False
    path.write_text(
        f'debounce = {int(DEFAULT_DEBOUNCE)}\ncommit_prefix = "{DEFAULT_COMMIT_PREFIX}"\n',
        encoding="utf-8",
    )
    return True


def load_config(repo: Path) -> Config:
    path = config_path(repo)
    if not path.exists():
        return Config()

    data = tomllib.loads(path.read_text(encoding="utf-8"))
    debounce = data.get("debounce", DEFAULT_DEBOUNCE)
    commit_prefix = data.get("commit_prefix", DEFAULT_COMMIT_PREFIX)

    if not isinstance(debounce, int | float) or debounce <= 0:
        raise ValueError("debounce must be a positive number")
    if not isinstance(commit_prefix, str) or not commit_prefix.strip():
        raise ValueError("commit_prefix must be a non-empty string")

    return Config(debounce=float(debounce), commit_prefix=commit_prefix.strip())
