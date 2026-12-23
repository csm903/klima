"""WMO weather interpretation codes: wording, family, and one-cell glyphs."""

from __future__ import annotations

from enum import Enum, auto


class Kind(Enum):
    """Families of weather that share a glyph, art, and wording."""

    CLEAR = auto()
    PARTLY = auto()
    CLOUDY = auto()
    FOG = auto()
    DRIZZLE = auto()
    RAIN = auto()
    SNOW = auto()
    STORM = auto()
    UNKNOWN = auto()


# code: (full description, short label of at most 13 characters, family)
WMO_CODES: dict[int, tuple[str, str, Kind]] = {
    0: ("Clear sky", "clear", Kind.CLEAR),
    1: ("Mainly clear", "mostly clear", Kind.CLEAR),
    2: ("Partly cloudy", "partly cloudy", Kind.PARTLY),
    3: ("Overcast", "overcast", Kind.CLOUDY),
    45: ("Fog", "fog", Kind.FOG),
    48: ("Freezing fog", "freezing fog", Kind.FOG),
    51: ("Light drizzle", "light drizzle", Kind.DRIZZLE),
    53: ("Drizzle", "drizzle", Kind.DRIZZLE),
    55: ("Heavy drizzle", "heavy drizzle", Kind.DRIZZLE),
    56: ("Light freezing drizzle", "icy drizzle", Kind.DRIZZLE),
    57: ("Freezing drizzle", "icy drizzle", Kind.DRIZZLE),
    61: ("Light rain", "light rain", Kind.RAIN),
    63: ("Rain", "rain", Kind.RAIN),
    65: ("Heavy rain", "heavy rain", Kind.RAIN),
    66: ("Light freezing rain", "freezing rain", Kind.RAIN),
    67: ("Freezing rain", "freezing rain", Kind.RAIN),
    71: ("Light snow", "light snow", Kind.SNOW),
    73: ("Snow", "snow", Kind.SNOW),
    75: ("Heavy snow", "heavy snow", Kind.SNOW),
    77: ("Snow grains", "snow grains", Kind.SNOW),
    80: ("Light showers", "light showers", Kind.RAIN),
    81: ("Showers", "showers", Kind.RAIN),
    82: ("Violent showers", "heavy showers", Kind.RAIN),
    85: ("Light snow showers", "snow showers", Kind.SNOW),
    86: ("Heavy snow showers", "snow showers", Kind.SNOW),
    95: ("Thunderstorm", "thunderstorm", Kind.STORM),
    96: ("Thunderstorm, light hail", "thunderstorm", Kind.STORM),
    99: ("Thunderstorm, heavy hail", "thunderstorm", Kind.STORM),
}
_UNKNOWN = ("No condition data", "no data", Kind.UNKNOWN)

# Single-cell text symbols, not emoji: emoji widths differ between terminals.
_GLYPHS = {
    Kind.CLEAR: "☀",
    Kind.PARTLY: "◐",
    Kind.CLOUDY: "☁",
    Kind.FOG: "≡",
    Kind.DRIZZLE: "☂",
    Kind.RAIN: "☂",
    Kind.SNOW: "❄",
    Kind.STORM: "ϟ",
    Kind.UNKNOWN: "·",
}
_WET = {Kind.DRIZZLE, Kind.RAIN, Kind.SNOW, Kind.STORM}


def describe(code: int) -> str:
    return WMO_CODES.get(code, _UNKNOWN)[0]


def short_label(code: int) -> str:
    return WMO_CODES.get(code, _UNKNOWN)[1]


def kind_of(code: int) -> Kind:
    return WMO_CODES.get(code, _UNKNOWN)[2]


def glyph(code: int, *, daytime: bool = True) -> str:
    kind = kind_of(code)
    return "☾" if kind is Kind.CLEAR and not daytime else _GLYPHS[kind]


def is_wet(code: int) -> bool:
    return kind_of(code) in _WET


def wet_word(code: int) -> str:
    """What is falling, as one lowercase word."""
    return {Kind.SNOW: "snow", Kind.STORM: "storms"}.get(kind_of(code), "rain")
