"""Where klima keeps its files. Resolved on each call so tests can move HOME."""

from __future__ import annotations

from pathlib import Path


def config_file() -> Path:
    return Path.home() / ".config" / "klima" / "config.toml"


def history_file() -> Path:
    return Path.home() / ".config" / "klima" / "history.json"


def reports_file() -> Path:
    return Path.home() / ".cache" / "klima" / "reports.json"


def log_file() -> Path:
    return Path.home() / ".cache" / "klima" / "klima.log"
