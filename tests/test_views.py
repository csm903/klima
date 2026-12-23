from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest
from rich.cells import cell_len
from support import BERLIN, NOW, PARIS, TOKYO, report

from klima.commands import COMMANDS, matching, parse
from klima.models import AirQuality, Forecast, Report
from klima.palette import AMBER, Palette
from klima.views import (
    Frame,
    render_compare,
    render_dashboard,
    render_help,
    render_home,
    render_hourly,
    render_info,
)
from klima.views.dashboard import hour_axis
from klima.views.frame import MARGIN, MAX_INNER, fit

PALETTE = Palette("#ffffff", "#888888", "#444444", "#ffb000", "#6cb6d9", "#ffb000", "#ff0000")
SIZES = [(80, 23), (120, 36), (50, 36), (30, 20), (12, 8), (1, 1), (200, 60)]
EMPTY = Report(BERLIN, Forecast.from_payload({}), AirQuality(), NOW)


def frame(width: int = 80, height: int = 23, **options: object) -> Frame:
    base = Frame(width, height, PALETTE, "metric", NOW)
    return replace(base, **options)  # type: ignore[arg-type]


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("units", ["metric", "imperial"])
@pytest.mark.parametrize("data", [report(), report(base=-20), report(base=45), EMPTY])
def test_no_view_is_wider_than_the_terminal(
    size: tuple[int, int], units: str, data: Report
) -> None:
    f = frame(*size, units=units)
    long_name = replace(data, place=replace(BERLIN, name="東京都" * 20))
    for text in (
        render_dashboard(data, f),
        render_dashboard(long_name, f),
        render_hourly(data, f),
        render_info(data, f),
        render_compare([data, long_name], f),
        render_help(f),
        render_home(f),
    ):
        for line in text.plain.splitlines():
            assert cell_len(line) <= max(size[0], 2)
            assert cell_len(line) <= MAX_INNER + MARGIN


def test_dashboard_fits_a_standard_terminal_without_scrolling() -> None:
    assert len(render_dashboard(report(), frame(80, 23)).plain.splitlines()) == 23


def test_dashboard_fills_but_does_not_overflow_taller_terminals() -> None:
    for height in range(23, 60):
        assert len(render_dashboard(report(), frame(100, height)).plain.splitlines()) <= height


def test_dashboard_says_what_matters() -> None:
    text = render_dashboard(report(), frame()).plain
    for expected in (
        "Berlin  Germany", "Mon 14:27 local", "updated just now", "Light rain",
        "rain easing by", "18 km/h from SW", "42 good · uv 4", "05:28 → 20:39",
        "next 24 hours", "now", "today", "thunderstorm",
    ):  # fmt: skip
        assert expected in text


def test_stats_stay_aligned_for_long_temperatures() -> None:
    lines = render_dashboard(report(base=-20), frame()).plain.splitlines()
    starts = {
        line.index(label)
        for label, line in zip(("wind", "rain", "humidity"), lines[2:5], strict=True)
    }
    assert len(starts) == 1


def test_empty_forecast_is_explained() -> None:
    text = render_dashboard(EMPTY, frame()).plain
    assert "no hourly data" in text and "no daily data" in text
    assert "no hourly data" in render_hourly(EMPTY, frame()).plain
    assert "no data" in render_info(EMPTY, frame()).plain


def test_offline_forecast_shows_its_age() -> None:
    later = frame(now=NOW + timedelta(minutes=14), offline=True)
    assert "offline · updated 14 min ago" in render_dashboard(report(), later).plain
    assert "offline · updated 14 min ago" in render_compare([report()] * 2, later).plain
    assert "updated 3 h ago" in render_info(report(), frame(now=NOW + timedelta(hours=3))).plain


def test_hour_axis_marks_the_hour_it_sits_under() -> None:
    hours = report().forecast.upcoming_hours(NOW, 25)
    axis = hour_axis(hours, 73)
    assert axis.startswith("now")
    assert axis[9:11] == "17"  # three hours of 24 across 73 cells


def test_hourly_starts_now_and_names_the_days() -> None:
    lines = render_hourly(report(), frame()).plain.splitlines()
    assert lines[2].split() == ["monday", "4", "may", "rain", "wind"]
    assert lines[3].split()[0] == "now"
    assert lines[4].split()[0] == "15:00"
    assert any("tuesday 5 may" in line for line in lines)


def test_info_has_the_details() -> None:
    text = render_info(report(), frame()).plain
    for expected in ("US index", "moderate", "52.52°N, 13.41°E", "74 m", "3,426,354", "Open-Meteo"):
        assert expected in text


def test_compare_uses_each_citys_own_clock_and_date() -> None:
    late = NOW.replace(hour=16)  # already Tuesday in Tokyo
    places = (BERLIN, PARIS, TOKYO)
    text = render_compare([report(p, now=late) for p in places], frame(now=late)).plain
    assert "3 cities" in text and "18:27" in text and "01:27" in text
    tokyo = [line for line in text.splitlines() if "Tokyo" in line][-1]
    assert tokyo.split()[2] == "·", "Monday is over in Tokyo, so it must not shift the row"


@pytest.mark.parametrize("width", [50, 79, 80, 100, 160])
def test_compare_tables_share_a_right_edge(width: int) -> None:
    text = render_compare([report(BERLIN), report(TOKYO)], frame(width)).plain
    rows = [line for line in text.splitlines() if "Berlin" in line]
    assert len(rows) == 3
    assert {cell_len(row) for row in rows} == {min(width - 2, MAX_INNER + MARGIN)}


def test_help_lists_every_command() -> None:
    text = render_help(frame()).plain
    assert all(command.usage in text for command in COMMANDS)


def test_fit_counts_wide_characters() -> None:
    assert cell_len(fit("東京都庁", 5)) == 5
    assert fit("abc", 5, right=True) == "  abc"
    assert fit("abc", 0) == ""


def test_command_parsing() -> None:
    command, argument = parse("/Theme  nord ")
    assert command is not None and (command.name, argument) == ("theme", "nord")
    assert parse("/nope")[0] is None
    assert [c.name for c in matching("/h")] == ["hourly", "home", "help"]
    keys = [c.key for c in COMMANDS if c.key]
    assert len(keys) == len(set(keys))


def test_default_theme_is_registered_by_name() -> None:
    assert AMBER.name == "amber"
