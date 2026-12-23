"""Deterministic weather for tests: no network, no real clock."""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from klima.api import WeatherError
from klima.models import Place, Report
from klima.storage import build_report

NOW = datetime(2026, 5, 4, 12, 27, tzinfo=UTC)  # a Monday, 14:27 in Berlin

BERLIN = Place(
    "Berlin", 52.52, 13.41, "Germany", "DE", "Land Berlin", "Europe/Berlin", 74.0, 3426354
)
PARIS = Place("Paris", 48.85, 2.35, "France", "FR", "Île-de-France", "Europe/Paris", 42.0, 2138551)
TOKYO = Place("Tokyo", 35.69, 139.69, "Japan", "JP", "Tokyo", "Asia/Tokyo", 44.0, 9733276)
SPRINGFIELDS = [
    Place(
        "Springfield",
        37.2,
        -93.3,
        "United States",
        "US",
        "Missouri",
        "America/Chicago",
        396.0,
        166810,
    ),
    Place(
        "Springfield",
        42.1,
        -72.6,
        "United States",
        "US",
        "Massachusetts",
        "America/New_York",
        21.0,
        154341,
    ),
]


def payload(
    timezone: str = "Europe/Berlin",
    *,
    now: datetime = NOW,
    base: float = 12.0,
    code: int = 61,
    chances: list[int] | None = None,
) -> dict[str, Any]:
    """An Open-Meteo style answer: seven days from local midnight."""
    local = now.astimezone(ZoneInfo(timezone))
    midnight = local.replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)
    hours = [midnight + timedelta(hours=i) for i in range(168)]
    days = [midnight + timedelta(days=i) for i in range(7)]
    temps = [
        round(base + 5 * math.sin((i % 24 - 9) / 24 * math.tau) + 2 * math.sin(i / 30), 1)
        for i in range(168)
    ]
    if chances is None:
        chances = [max(0, min(100, round(45 + 55 * math.sin(i / 7)))) for i in range(168)]
    chances = (chances * 168)[:168]
    by_day = [slice(i * 24, i * 24 + 24) for i in range(7)]
    offset = local.utcoffset() or timedelta()
    return {
        "forecast": {
            "timezone": timezone,
            "utc_offset_seconds": int(offset.total_seconds()),
            "current": {
                "temperature_2m": temps[local.hour],
                "apparent_temperature": temps[local.hour] - 3,
                "relative_humidity_2m": 81,
                "is_day": 1,
                "weather_code": code,
                "wind_speed_10m": 18.4,
                "wind_direction_10m": 230,
                "precipitation": 0.6 if code >= 51 else 0.0,
                "cloud_cover": 88,
            },
            "hourly": {
                "time": [f"{h:%Y-%m-%dT%H:%M}" for h in hours],
                "temperature_2m": temps,
                "precipitation_probability": chances,
                "precipitation": [0.0] * 168,
                "weather_code": [63 if c >= 50 else 2 for c in chances],
                "wind_speed_10m": [12.0] * 168,
            },
            "daily": {
                "time": [f"{d:%Y-%m-%d}" for d in days],
                "weather_code": [63, 3, 2, 0, 71, 95, 80],
                "temperature_2m_max": [max(temps[s]) for s in by_day],
                "temperature_2m_min": [min(temps[s]) for s in by_day],
                "precipitation_sum": [2.0] * 7,
                "precipitation_probability_max": [max(chances[s]) for s in by_day],
                "sunrise": [f"{d:%Y-%m-%d}T05:28" for d in days],
                "sunset": [f"{d:%Y-%m-%d}T20:39" for d in days],
            },
        },
        "air": {"current": {"us_aqi": 42, "european_aqi": 25, "uv_index": 4.2}},
    }


def report(place: Place = BERLIN, *, now: datetime = NOW, **options: Any) -> Report:
    return build_report(place, payload(place.timezone, now=now, **options), now)


class FakeSource:
    """Stands in for Open-Meteo; set `error` to make every call fail."""

    def __init__(self) -> None:
        self.places = {
            "berlin": [BERLIN],
            "paris": [PARIS],
            "tokyo": [TOKYO],
            "springfield": SPRINGFIELDS,
        }
        self.error: Exception | None = None
        self.searched: list[str] = []
        self.fetched: list[str] = []
        self.base = 12.0

    def search(self, query: str) -> list[Place]:
        self.searched.append(query)
        if self.error:
            raise self.error
        return self.places.get(query.casefold(), [])

    def fetch(self, place: Place) -> dict[str, Any]:
        self.fetched.append(place.name)
        if self.error:
            raise self.error
        return payload(place.timezone, base=self.base)


OFFLINE = WeatherError("can't reach open-meteo, check your connection")
