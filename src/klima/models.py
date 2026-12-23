"""Typed weather models, parsed defensively from Open-Meteo payloads."""

from __future__ import annotations

import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

Payload = Mapping[str, Any]


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def clean(value: Any) -> str:
    """Text safe to print: control and direction-changing characters are dropped.

    Names come from a remote service, and a terminal obeys escape codes it is sent.
    """
    text = str(value or "")
    return "".join(c for c in text if unicodedata.category(c) not in ("Cc", "Cf")).strip()


def _code(value: Any) -> int:
    number = _number(value)
    return -1 if number is None else int(number)


def _moment(value: Any) -> datetime | None:
    """Parse an ISO string as wall-clock time at the location (always naive)."""
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value).replace(tzinfo=None)
    except ValueError:
        return None


def _rows(block: Any) -> list[dict[str, Any]]:
    """Turn Open-Meteo's parallel arrays into one dict per time step."""
    if not isinstance(block, Mapping) or not isinstance(block.get("time"), list):
        return []
    return [
        {
            key: values[i]
            for key, values in block.items()
            if isinstance(values, list) and i < len(values)
        }
        for i in range(len(block["time"]))
    ]


@dataclass(frozen=True, slots=True)
class Place:
    """A geocoded location."""

    name: str
    latitude: float
    longitude: float
    country: str = ""
    country_code: str = ""
    region: str = ""
    timezone: str = "auto"
    elevation: float | None = None
    population: int | None = None

    @classmethod
    def from_payload(cls, raw: Any) -> Place | None:
        """Build from a geocoding hit or history entry; None if it has no coordinates."""
        if not isinstance(raw, Mapping):
            return None
        latitude, longitude = _number(raw.get("latitude")), _number(raw.get("longitude"))
        if latitude is None or longitude is None:
            return None
        population = _number(raw.get("population"))
        return cls(
            name=clean(raw.get("name")) or clean(raw.get("label")) or "Unknown",
            latitude=latitude,
            longitude=longitude,
            country=clean(raw.get("country")),
            country_code=clean(raw.get("country_code")).upper(),
            region=clean(raw.get("admin1")),
            timezone=clean(raw.get("timezone")) or "auto",
            elevation=_number(raw.get("elevation")),
            population=int(population) if population else None,
        )

    def to_payload(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "label": self.label,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "country": self.country,
            "country_code": self.country_code,
            "admin1": self.region,
            "timezone": self.timezone,
            "elevation": self.elevation,
            "population": self.population,
        }

    @property
    def key(self) -> str:
        """Stable identity: the same coordinates are the same place."""
        return f"{self.latitude:.4f},{self.longitude:.4f}"

    @property
    def label(self) -> str:
        return f"{self.name}, {self.country}" if self.country else self.name

    @property
    def area(self) -> str:
        """Region and country, used to tell apart places that share a name."""
        region = "" if self.region == self.name else self.region
        return ", ".join(part for part in (region, self.country) if part)


@dataclass(frozen=True, slots=True)
class Current:
    temperature: float | None = None
    feels_like: float | None = None
    humidity: float | None = None
    code: int = -1
    wind_speed: float | None = None
    wind_direction: float | None = None
    precipitation: float | None = None
    cloud_cover: float | None = None
    is_day: bool | None = None


@dataclass(frozen=True, slots=True)
class Hour:
    time: datetime
    temperature: float | None = None
    rain_chance: float | None = None
    precipitation: float | None = None
    code: int = -1
    wind_speed: float | None = None


@dataclass(frozen=True, slots=True)
class Day:
    date: date
    code: int = -1
    high: float | None = None
    low: float | None = None
    rain_chance: float | None = None
    precipitation: float | None = None
    sunrise: datetime | None = None
    sunset: datetime | None = None


@dataclass(frozen=True, slots=True)
class Forecast:
    """A forecast whose times are wall-clock times at the location."""

    current: Current
    hours: tuple[Hour, ...] = ()
    days: tuple[Day, ...] = ()
    timezone: str = "UTC"
    utc_offset: timedelta = timedelta()

    @classmethod
    def from_payload(cls, raw: Payload) -> Forecast:
        current = raw.get("current")
        now: Payload = current if isinstance(current, Mapping) else {}
        is_day = _number(now.get("is_day"))
        return cls(
            current=Current(
                temperature=_number(now.get("temperature_2m")),
                feels_like=_number(now.get("apparent_temperature")),
                humidity=_number(now.get("relative_humidity_2m")),
                code=_code(now.get("weather_code")),
                wind_speed=_number(now.get("wind_speed_10m")),
                wind_direction=_number(now.get("wind_direction_10m")),
                precipitation=_number(now.get("precipitation")),
                cloud_cover=_number(now.get("cloud_cover")),
                is_day=None if is_day is None else bool(is_day),
            ),
            hours=tuple(
                Hour(
                    time=time,
                    temperature=_number(row.get("temperature_2m")),
                    rain_chance=_number(row.get("precipitation_probability")),
                    precipitation=_number(row.get("precipitation")),
                    code=_code(row.get("weather_code")),
                    wind_speed=_number(row.get("wind_speed_10m")),
                )
                for row in _rows(raw.get("hourly"))
                if (time := _moment(row.get("time")))
            ),
            days=tuple(
                Day(
                    date=day.date(),
                    code=_code(row.get("weather_code")),
                    high=_number(row.get("temperature_2m_max")),
                    low=_number(row.get("temperature_2m_min")),
                    rain_chance=_number(row.get("precipitation_probability_max")),
                    precipitation=_number(row.get("precipitation_sum")),
                    sunrise=_moment(row.get("sunrise")),
                    sunset=_moment(row.get("sunset")),
                )
                for row in _rows(raw.get("daily"))
                if (day := _moment(row.get("time")))
            ),
            timezone=clean(raw.get("timezone")) or "UTC",
            utc_offset=timedelta(seconds=_number(raw.get("utc_offset_seconds")) or 0),
        )

    def local_time(self, now: datetime) -> datetime:
        """Wall-clock time at the location for an aware `now`, never the machine's own."""
        try:
            return now.astimezone(ZoneInfo(self.timezone)).replace(tzinfo=None)
        except (ValueError, OSError, LookupError):
            return now.astimezone(UTC).replace(tzinfo=None) + self.utc_offset

    def upcoming_hours(self, now: datetime, count: int) -> tuple[Hour, ...]:
        """Up to `count` hours, starting with the one in progress."""
        start = self.local_time(now).replace(minute=0, second=0, microsecond=0)
        return tuple(hour for hour in self.hours if hour.time >= start)[:count]

    def upcoming_days(self, now: datetime) -> tuple[Day, ...]:
        """Days from today on. Today's rain and weather cover only what is left of it."""
        today = self.local_time(now).date()
        days = tuple(day for day in self.days if day.date >= today)
        rest = [hour for hour in self.upcoming_hours(now, 24) if hour.time.date() == today]
        chances = [hour.rain_chance for hour in rest if hour.rain_chance is not None]
        if not days or days[0].date != today or not chances:
            return days
        # WMO codes grow with severity, so the largest is the day's headline.
        code = max(hour.code for hour in rest)
        return (replace(days[0], rain_chance=max(chances), code=code), *days[1:])

    def is_daytime(self, now: datetime) -> bool:
        local = self.local_time(now)
        for day in self.days:
            if day.date == local.date() and day.sunrise and day.sunset:
                if day.sunrise < day.sunset:
                    return day.sunrise <= local < day.sunset
        # Polar day and night have no usable sunrise, so trust the API's own flag.
        return True if self.current.is_day is None else self.current.is_day


@dataclass(frozen=True, slots=True)
class AirQuality:
    us_aqi: float | None = None
    european_aqi: float | None = None
    uv_index: float | None = None

    @classmethod
    def from_payload(cls, raw: Any) -> AirQuality:
        current = raw.get("current") if isinstance(raw, Mapping) else None
        if not isinstance(current, Mapping):
            return cls()
        return cls(
            us_aqi=_number(current.get("us_aqi")),
            european_aqi=_number(current.get("european_aqi")),
            uv_index=_number(current.get("uv_index")),
        )


@dataclass(frozen=True, slots=True)
class Report:
    """Everything known about one place at one moment."""

    place: Place
    forecast: Forecast
    air: AirQuality
    fetched_at: datetime
