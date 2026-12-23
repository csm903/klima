"""Settings from ~/.config/klima/config.toml, changed without disturbing the file."""

from __future__ import annotations

import logging
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import tomlkit
from tomlkit.exceptions import TOMLKitError

from klima import paths
from klima.palette import DEFAULT_THEME
from klima.units import Units

_log = logging.getLogger(__name__)


def clamp_refresh(minutes: int) -> int:
    return max(1, min(720, minutes))


@dataclass
class Settings:
    theme: str = DEFAULT_THEME
    units: Units = "metric"
    refresh_minutes: int = 30
    locations: list[str] = field(default_factory=list)
    path: Path = field(default_factory=paths.config_file)


def load_settings(path: Path | None = None) -> Settings:
    """Read settings, skipping anything missing or invalid."""
    settings = Settings(path=path or paths.config_file())
    try:
        data = tomllib.loads(settings.path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return settings
    except (OSError, ValueError) as error:
        _log.warning("Ignoring config %s: %s", settings.path, error)
        return settings
    if isinstance(theme := data.get("theme"), str):
        settings.theme = theme
    if (units := data.get("units")) in ("metric", "imperial"):
        settings.units = units
    minutes = data.get("refresh_minutes")
    if isinstance(minutes, int) and not isinstance(minutes, bool):
        settings.refresh_minutes = clamp_refresh(minutes)
    if isinstance(locations := data.get("locations"), list):
        settings.locations = [
            name.strip() for name in locations if isinstance(name, str) and name.strip()
        ]
    return settings


def save_setting(path: Path, key: str, value: Any) -> bool:
    """Change one key, keeping comments and everything else. False if not saved."""
    try:
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        document = tomlkit.parse(text)
        document[key] = value
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(tomlkit.dumps(document), encoding="utf-8")
    except (OSError, ValueError, TOMLKitError) as error:
        _log.warning("Could not save %s to %s: %s", key, path, error)
        return False
    return True
