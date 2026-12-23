from __future__ import annotations

import pytest

from klima import draw
from klima.weather_codes import WMO_CODES, Kind, describe, glyph, short_label


def test_big_number_rows_line_up() -> None:
    rows = draw.big_number("-12")
    assert len(rows) == draw.BIG_HEIGHT
    assert len({len(row) for row in rows}) == 1
    assert draw.big_number("7") == ["▀▀▀▀██", "    ██", "    ▀▀"]


def test_resample_keeps_the_ends() -> None:
    points = draw.resample([0, 10, 4], 9)
    assert (points[0], points[4], points[-1]) == (0, 10, 4)
    assert draw.resample([], 5) == []
    assert draw.resample([3], 3) == [3, 3, 3]


def test_line_chart_rises_from_bottom_left_to_top_right() -> None:
    rows = draw.line_chart([0, 10], 20, 4)
    assert [len(row) for row in rows] == [20] * 4
    assert rows[-1][0] != " " and rows[-1][-1] == " "
    assert rows[0][-1] != " " and rows[0][0] == " "


def test_line_chart_has_no_gaps_on_steep_changes() -> None:
    rows = draw.line_chart([0, 50, 0, 50], 6, 5)
    assert all(any(row[x] != " " for row in rows) for x in range(6))


def test_flat_and_empty_line_charts() -> None:
    assert sum(bool(row.strip()) for row in draw.line_chart([5, 5, 5], 10, 3)) == 1
    assert draw.line_chart([], 10, 3) == []


def test_columns_scale_and_hide_nothing_to_report() -> None:
    assert draw.columns([0, 50, 100], 0, 100) == "▁▅█"
    assert draw.columns([0, 100], 0, 100, blank_low=True) == " █"
    assert draw.columns([5, 5], 5, 5) == "▁▁"


def test_span_covers_the_right_cells() -> None:
    assert draw.span(0, 10, (0, 20), 21) == (0, 10)
    assert draw.span(5, 5, (5, 5), 10) == (0, 9)


@pytest.mark.parametrize("kind", Kind)
@pytest.mark.parametrize("daytime", [True, False])
def test_art_always_fills_its_box(kind: Kind, daytime: bool) -> None:
    art = draw.weather_art(kind, daytime=daytime)
    assert len(art) == draw.ART_HEIGHT
    assert {sum(len(text) for text, _ in line) for line in art} == {draw.ART_WIDTH}


def test_weather_codes() -> None:
    assert describe(0) == "Clear sky"
    assert describe(1234) == "No condition data"
    assert glyph(0) == "☀" and glyph(0, daytime=False) == "☾"
    assert all(len(short_label(code)) <= 13 for code in WMO_CODES)
    assert all(len(glyph(code)) == 1 for code in WMO_CODES)


def test_widen_only_stretches_small_ranges() -> None:
    assert draw.widen(10, 12, 8) == (7, 15)
    assert draw.widen(0, 20, 8) == (0, 20)
