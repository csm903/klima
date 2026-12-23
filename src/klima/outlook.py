"""Turn forecast numbers into one plain-English sentence."""

from __future__ import annotations

from datetime import datetime

from klima.models import Forecast, Hour
from klima.units import Units, degrees
from klima.weather_codes import is_wet, wet_word

LIKELY = 50  # percent chance at which we call rain likely
POSSIBLE = 20  # below this we call it dry
_NOTICEABLE_CHANGE = 4  # degrees Celsius


def _wet(hour: Hour) -> bool:
    if hour.rain_chance is not None:
        return hour.rain_chance >= LIKELY
    return is_wet(hour.code)


def _clock(time: datetime, local: datetime) -> str:
    suffix = " tomorrow" if time.date() > local.date() else ""
    return f"{time:%H:%M}{suffix}"


def outlook(forecast: Forecast, now: datetime, units: Units) -> str:
    """The single most useful thing to know about the next day."""
    local = forecast.local_time(now)
    hours = forecast.upcoming_hours(now, 25)
    if len(hours) < 2:
        return ""
    later = hours[1:]

    if is_wet(forecast.current.code):
        word = wet_word(forecast.current.code)
        for i, hour in enumerate(later):
            # Two dry hours in a row, so a brief lull is not called the end.
            if not any(_wet(h) for h in later[i : i + 2]):
                verb = "ease" if word == "storms" else "easing"
                return f"{word} {verb} by {_clock(hour.time, local)}"
        return f"{word} for the next 24 hours"

    for hour in later:
        if _wet(hour):
            word = wet_word(hour.code)
            return f"{word} likely from {_clock(hour.time, local)}"

    peak = max(later, key=lambda hour: hour.rain_chance or 0)
    if (peak.rain_chance or 0) >= POSSIBLE:
        return f"{peak.rain_chance:.0f}% chance of rain at {_clock(peak.time, local)}"

    days = forecast.upcoming_days(now)
    if len(days) >= 2 and days[0].high is not None and days[1].high is not None:
        change = days[1].high - days[0].high
        if abs(change) >= _NOTICEABLE_CHANGE:
            word = "warmer" if change > 0 else "colder"
            return f"dry, {word} tomorrow at {degrees(days[1].high, units)}"
    return "dry for the next 24 hours"
