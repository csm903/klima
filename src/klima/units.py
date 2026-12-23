"""Metric and imperial formatting. Data stays metric; only labels convert."""

from __future__ import annotations

from typing import Literal

Units = Literal["metric", "imperial"]

MISSING = "—"
_COMPASS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")


def whole_degrees(celsius: float, units: Units) -> int:
    value = celsius * 9 / 5 + 32 if units == "imperial" else celsius
    return round(value)  # an int, so there is never a "-0°"


def degrees(celsius: float | None, units: Units) -> str:
    return MISSING if celsius is None else f"{whole_degrees(celsius, units)}°"


def unit_letter(units: Units) -> str:
    return "F" if units == "imperial" else "C"


def speed(kmh: float | None, units: Units) -> str:
    if kmh is None:
        return MISSING
    return f"{kmh * 0.621371:.0f} mph" if units == "imperial" else f"{kmh:.0f} km/h"


def depth(mm: float | None, units: Units) -> str:
    if mm is None:
        return MISSING
    return f"{mm / 25.4:.2f} in" if units == "imperial" else f"{mm:.1f} mm"


def altitude(metres: float | None, units: Units) -> str:
    if metres is None:
        return MISSING
    return f"{metres * 3.28084:,.0f} ft" if units == "imperial" else f"{metres:,.0f} m"


def percent(value: float | None) -> str:
    return MISSING if value is None else f"{value:.0f}%"


def compass(bearing: float | None) -> str:
    """Compass point the wind blows from (meteorological convention)."""
    return "" if bearing is None else _COMPASS[int((bearing % 360 + 22.5) // 45) % 8]
