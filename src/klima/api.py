"""Open-Meteo client: geocoding, forecasts, and air quality."""

from __future__ import annotations

import logging
import unicodedata
from collections.abc import Sequence
from typing import Any, Protocol

import requests

from klima.models import Place

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

_TIMEOUT = 6
_ATTEMPTS = 2  # Open-Meteo now and then stalls on one request and answers the next
_CURRENT = (
    "temperature_2m",
    "relative_humidity_2m",
    "apparent_temperature",
    "is_day",
    "weather_code",
    "wind_speed_10m",
    "wind_direction_10m",
    "precipitation",
    "cloud_cover",
)
_HOURLY = (
    "temperature_2m",
    "precipitation_probability",
    "precipitation",
    "weather_code",
    "wind_speed_10m",
)
_DAILY = (
    "weather_code",
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "precipitation_probability_max",
    "sunrise",
    "sunset",
)

_log = logging.getLogger(__name__)

# Letters that Unicode does not treat as a base letter plus an accent.
_UNDECOMPOSED = str.maketrans({"ø": "o", "ł": "l", "đ": "d", "ı": "i", "æ": "ae", "œ": "oe"})


class WeatherError(Exception):
    """A failure worded for the person using the app."""


class WeatherSource(Protocol):
    """What the app needs from a weather provider."""

    def search(self, query: str) -> list[Place]: ...

    def fetch(self, place: Place) -> dict[str, Any]: ...


def _request(url: str, params: dict[str, str]) -> requests.Response:
    for _ in range(_ATTEMPTS - 1):
        try:
            return requests.get(url, params=params, timeout=_TIMEOUT)
        except requests.Timeout:
            _log.info("Timed out, trying again: %s", url)
    return requests.get(url, params=params, timeout=_TIMEOUT)


def _get(url: str, params: dict[str, str]) -> dict[str, Any]:
    try:
        response = _request(url, params)
        response.raise_for_status()
        data = response.json()
    except requests.Timeout as error:
        raise WeatherError("open-meteo took too long to answer") from error
    except requests.HTTPError as error:
        status = error.response.status_code
        if status == 429:
            raise WeatherError("too many requests to open-meteo, try again in a minute") from error
        raise WeatherError(f"open-meteo returned an error ({status})") from error
    except requests.JSONDecodeError as error:
        raise WeatherError("open-meteo sent an unreadable answer") from error
    except requests.RequestException as error:
        raise WeatherError("can't reach open-meteo, check your connection") from error
    if not isinstance(data, dict):
        raise WeatherError("open-meteo sent an unreadable answer")
    return data


class OpenMeteo:
    """Blocking client; the app calls it from background threads."""

    def search(self, query: str) -> list[Place]:
        """Places matching a name. "Portland, Maine" narrows by region or country."""
        name, _, qualifier = (part.strip() for part in query.partition(","))
        if len(name) < 2:
            return []
        raw = _get(GEOCODING_URL, {"name": name, "count": "10"}).get("results")
        hits = raw if isinstance(raw, list) else []
        places = [place for hit in hits if (place := Place.from_payload(hit))]
        if qualifier:
            wanted = qualifier.casefold()
            places = [
                place
                for place in places
                if wanted == place.country_code.casefold() or wanted in place.area.casefold()
            ]
        return places

    def fetch(self, place: Place) -> dict[str, Any]:
        """Raw forecast and air payloads. Air quality is optional and may be None."""
        where = {
            "latitude": str(place.latitude),
            "longitude": str(place.longitude),
            "timezone": place.timezone,
        }
        forecast = _get(
            FORECAST_URL,
            {
                **where,
                "forecast_days": "7",
                "current": ",".join(_CURRENT),
                "hourly": ",".join(_HOURLY),
                "daily": ",".join(_DAILY),
            },
        )
        try:
            air = _get(AIR_QUALITY_URL, {**where, "current": "us_aqi,european_aqi,uv_index"})
        except WeatherError as error:
            _log.warning("No air quality for %s: %s", place.label, error)
            return {"forecast": forecast, "air": None}
        return {"forecast": forecast, "air": air}


def _plain(name: str) -> str:
    """Fold case and accents, so "tromso" matches "Tromsø"."""
    letters = unicodedata.normalize("NFKD", name.casefold().translate(_UNDECOMPOSED))
    return "".join(char for char in letters if not unicodedata.combining(char))


def _same_spot(a: Place, b: Place) -> bool:
    """Geocoders list some cities twice, for example as a city and as a capital."""
    return abs(a.latitude - b.latitude) < 0.3 and abs(a.longitude - b.longitude) < 0.3


def clear_favourite(places: Sequence[Place], query: str) -> Place | None:
    """The match someone almost certainly meant, or None if it is worth asking.

    That is the only match, or an exact name match that dwarfs every other place:
    "Berlin" is the German capital, but "Springfield" could be any of several.
    """
    if len(places) == 1:
        return places[0]
    if not places:
        return None
    first, *others = sorted(places, key=lambda place: place.population or 0, reverse=True)
    name = _plain(query.partition(",")[0].strip())
    rivals = [place.population or 0 for place in others if not _same_spot(place, first)]
    runner_up = max(rivals, default=0)
    if _plain(first.name) == name and first.population and first.population >= 10 * runner_up:
        return first
    return None
