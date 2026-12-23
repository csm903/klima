"""Air-quality and UV bands: a short label and a sentence of advice."""

from __future__ import annotations

from klima.models import AirQuality

Band = tuple[float, str, str]  # exclusive upper limit, label, advice
_INF = float("inf")

_US: tuple[Band, ...] = (
    (51, "good", "Healthy for almost everyone."),
    (101, "moderate", "Unusually sensitive people may notice it."),
    (151, "sensitive", "Limit long exertion outdoors if you are at risk."),
    (201, "unhealthy", "Cut back on long exertion outdoors."),
    (301, "very poor", "Avoid extended time outdoors."),
    (_INF, "hazardous", "Stay indoors if you can."),
)
_EUROPE: tuple[Band, ...] = (
    (21, "good", "Healthy for almost everyone."),
    (41, "fair", "Generally fine for most people."),
    (61, "moderate", "Shorten long outdoor effort if you are sensitive."),
    (81, "poor", "Noticeable for most people."),
    (101, "very poor", "Reduce time outdoors."),
    (_INF, "extreme", "Avoid outdoor activity."),
)
_UV: tuple[Band, ...] = (
    (3, "low", "Little risk."),
    (6, "moderate", "Wear sunscreen and a hat around midday."),
    (8, "high", "Seek shade and limit midday sun."),
    (11, "very high", "Skin burns quickly. Avoid sun from 10:00 to 16:00."),
    (_INF, "extreme", "Avoid midday sun."),
)


def _band(value: float, bands: tuple[Band, ...]) -> tuple[str, str]:
    return next((label, advice) for limit, label, advice in bands if value < limit)


def aqi_reading(air: AirQuality) -> tuple[str, str, str, str] | None:
    """(scale, value, label, advice), preferring the US index when both exist."""
    for scale, value, bands in (("US", air.us_aqi, _US), ("EU", air.european_aqi, _EUROPE)):
        if value is not None:
            return (scale, f"{value:.0f}", *_band(round(value), bands))
    return None


def uv_reading(air: AirQuality) -> tuple[str, str, str] | None:
    """(value, label, advice)."""
    if air.uv_index is None:
        return None
    value = round(air.uv_index)  # the published index is a whole number
    return (str(value), *_band(value, _UV))
