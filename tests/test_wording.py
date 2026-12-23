"""Units, air bands, palette, and the one-line outlook."""

from __future__ import annotations

import pytest
from support import NOW, payload, report
from textual.app import App
from textual.color import Color

from klima import units
from klima.air import aqi_reading, uv_reading
from klima.models import AirQuality, Forecast
from klima.outlook import outlook
from klima.palette import AMBER, KLIMA_THEMES, PHOSPHOR, Palette, contrast


def say(code: int, chances: list[int], **options: float) -> str:
    raw = payload(code=code, chances=chances, **options)["forecast"]  # type: ignore[arg-type]
    return outlook(Forecast.from_payload(raw), NOW, "metric")


def test_rain_that_stops() -> None:
    assert say(61, [90] * 18 + [10] * 150) == "rain easing by 18:00"


def test_a_short_lull_is_not_the_end_of_the_rain() -> None:
    assert say(61, [90] * 16 + [10] + [90] * 3 + [10] * 148) == "rain easing by 20:00"


def test_rain_that_does_not_stop() -> None:
    assert say(63, [95] * 168) == "rain for the next 24 hours"
    assert say(73, [95] * 168) == "snow for the next 24 hours"


def test_rain_on_the_way() -> None:
    assert say(2, [0] * 17 + [80] * 151) == "rain likely from 17:00"
    assert say(2, [0] * 27 + [80] * 141) == "rain likely from 03:00 tomorrow"


def test_dry_day_mentions_a_big_temperature_change() -> None:
    raw = payload(code=0, chances=[0] * 168)["forecast"]
    assert outlook(Forecast.from_payload(raw), NOW, "metric") == "dry for the next 24 hours"
    raw["daily"]["temperature_2m_max"][1] = raw["daily"]["temperature_2m_max"][0] - 9
    assert "colder tomorrow" in outlook(Forecast.from_payload(raw), NOW, "metric")


def test_a_modest_chance_is_not_called_dry() -> None:
    assert say(2, [10] * 16 + [45] + [10] * 151) == "45% chance of rain at 16:00"
    assert say(2, [19] * 168).startswith("dry")


def test_no_hours_means_no_claim() -> None:
    assert outlook(Forecast.from_payload({}), NOW, "metric") == ""


def test_temperatures_never_show_negative_zero() -> None:
    assert units.degrees(-0.3, "metric") == "0°"
    assert units.degrees(-40, "imperial") == "-40°"


def test_conversions() -> None:
    assert units.speed(100, "metric") == "100 km/h"
    assert units.speed(100, "imperial") == "62 mph"
    assert units.depth(25.4, "imperial") == "1.00 in"
    assert units.altitude(1000, "imperial") == "3,281 ft"


def test_missing_values_are_dashes() -> None:
    for text in (
        units.degrees(None, "metric"),
        units.speed(None, "metric"),
        units.depth(None, "metric"),
        units.altitude(None, "metric"),
        units.percent(None),
    ):
        assert text == units.MISSING


@pytest.mark.parametrize(
    ("bearing", "point"), [(0, "N"), (22.4, "N"), (22.5, "NE"), (230, "SW"), (359, "N"), (None, "")]
)
def test_compass(bearing: float | None, point: str) -> None:
    assert units.compass(bearing) == point


def test_air_prefers_the_us_index() -> None:
    both = aqi_reading(AirQuality(us_aqi=50, european_aqi=90))
    assert both is not None and both[:3] == ("US", "50", "good")
    europe = aqi_reading(AirQuality(european_aqi=101))
    assert europe is not None and europe[:3] == ("EU", "101", "extreme")
    assert aqi_reading(AirQuality()) is None


def test_uv_bands() -> None:
    assert uv_reading(AirQuality(uv_index=2.6)) == (
        "3",
        "moderate",
        "Wear sunscreen and a hat around midday.",
    )
    assert uv_reading(AirQuality()) is None


def test_every_installed_theme_gives_usable_colours() -> None:
    app: App[None] = App()
    for theme in KLIMA_THEMES:
        app.register_theme(theme)
    for name in app.available_themes:
        app.theme = name
        palette = Palette.from_variables(app.get_css_variables(), name)
        background = app.get_css_variables()["background"]
        if not background.startswith("#"):
            background = AMBER.background or ""
        text = (palette.fg, palette.dim, palette.accent, palette.rain, palette.sun, palette.error)
        for colour in (*text, *palette.ramp):
            ratio = contrast(Color.parse(colour), Color.parse(background))
            assert ratio >= 4.45, f"{colour} is hard to read in {name}"


def test_temperature_colours_run_cold_to_hot() -> None:
    app: App[None] = App()
    for theme in KLIMA_THEMES:
        app.register_theme(theme)
        app.theme = theme.name
        palette = Palette.from_variables(app.get_css_variables(), theme.name)
        assert palette.temperature(-20) == palette.ramp[0]
        assert palette.temperature(45) == palette.ramp[-1]
        assert palette.role("sun") == palette.sun
    assert AMBER.name != PHOSPHOR.name


def test_report_fixture_is_consistent() -> None:
    assert report().forecast.current.temperature is not None
