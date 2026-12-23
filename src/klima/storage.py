"""Recent places and the last known forecasts, kept as JSON on disk.

Both are conveniences: unreadable files count as empty and failed writes are logged.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from klima.models import AirQuality, Forecast, Place, Report

_log = logging.getLogger(__name__)
_LIMIT = 20


def _read(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as error:
        _log.warning("Ignoring unreadable %s: %s", path, error)
        return None


def _write(path: Path, data: Any) -> None:
    """Replace the file in one step, so a crash cannot leave half of it behind."""
    temporary = path.with_name(path.name + ".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        temporary.replace(path)
    except OSError as error:
        _log.warning("Could not write %s: %s", path, error)


class History:
    """Recently opened places, newest first."""

    def __init__(self, path: Path) -> None:
        self._path = path
        raw = _read(path)
        entries = raw if isinstance(raw, list) else []
        self.places = [place for entry in entries if (place := Place.from_payload(entry))]

    def add(self, place: Place) -> None:
        others = [known for known in self.places if known.key != place.key]
        self.places = [place, *others][:_LIMIT]
        _write(self._path, [known.to_payload() for known in self.places])


def build_report(place: Place, payload: dict[str, Any], fetched_at: datetime) -> Report:
    return Report(
        place=place,
        forecast=Forecast.from_payload(payload["forecast"]),
        air=AirQuality.from_payload(payload.get("air")),
        fetched_at=fetched_at,
    )


class ReportCache:
    """The last forecast for each place, for instant starts and offline use."""

    MAX_AGE = timedelta(hours=24)

    def __init__(self, path: Path) -> None:
        self._path = path
        raw = _read(path)
        self._entries: dict[str, Any] = raw if isinstance(raw, dict) else {}

    def put(self, place: Place, payload: dict[str, Any], fetched_at: datetime) -> None:
        self._entries.pop(place.key, None)
        self._entries[place.key] = {"fetched_at": fetched_at.isoformat(), **payload}
        for key in list(self._entries)[:-_LIMIT]:
            del self._entries[key]
        _write(self._path, self._entries)

    def get(self, place: Place, now: datetime) -> Report | None:
        entry: Any = self._entries.get(place.key)
        try:
            fetched_at = datetime.fromisoformat(entry["fetched_at"])
            if now - fetched_at > self.MAX_AGE:
                return None
            return build_report(place, entry, fetched_at)
        except (TypeError, KeyError, ValueError, AttributeError):
            return None
