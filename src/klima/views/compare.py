"""Several cities as aligned rows, so differences line up vertically."""

from __future__ import annotations

from collections.abc import Sequence

from rich.text import Text

from klima import draw, units
from klima.models import Report
from klima.views.dashboard import MIN_SPAN
from klima.views.frame import Frame, Part, Sheet, condition, fit, freshness
from klima.weather_codes import short_label

_WIDE = 75  # inner width that fits every column of the first table


def render_compare(reports: Sequence[Report], frame: Frame) -> Text:
    palette, sheet = frame.palette, Sheet(frame)
    oldest = min(reports, key=lambda report: report.fetched_at)
    sheet.split(
        [("✦ ", palette.accent), (f"{len(reports)} cities", f"bold {palette.fg}")],
        [freshness(oldest, frame)],
    )
    sheet.blank()
    _now(sheet, frame, reports)
    sheet.blank()
    _next_day(sheet, frame, reports)
    sheet.blank()
    _week(sheet, frame, reports)
    return sheet.text()


def _name_width(frame: Frame) -> int:
    return 18 if frame.inner >= 60 else 14


def _name(report: Report, number: int, frame: Frame) -> list[Part]:
    width = _name_width(frame) - 3
    return [(f"{number} ", frame.palette.accent), fit(report.place.name, width) + " "]


def _now(sheet: Sheet, frame: Frame, reports: Sequence[Report]) -> None:
    palette, name = frame.palette, _name_width(frame)
    wide = frame.inner >= _WIDE
    feels = 7 if frame.inner >= 43 else 0
    # Every table ends at the same right edge, so spare cells go between the columns.
    words, wind, rain = (15, 8, 11) if wide else (0, 0, 6)
    slack = frame.inner - (name + 5 + feels + 3 + words + wind + rain + 7)
    if wide:
        gap = slack // 4
        words, wind, rain = words + gap, wind + gap, rain + gap
        slack -= 3 * gap
    clock = 7 + max(0, slack)

    sheet.heading("now")
    head = " " * name + fit("temp", 5, right=True) + fit("feels", feels, right=True)
    head += " " * (3 + words) + fit("wind", wind, right=True)
    head += fit("rain today" if wide else "rain", rain, right=True)
    sheet.add((head + fit("time", clock, right=True), palette.dim))
    for number, report in enumerate(reports, 1):
        forecast, current = report.forecast, report.forecast.current
        days = forecast.upcoming_days(frame.now)
        chance = days[0].rain_chance if days else None
        temperature = current.temperature
        colour = palette.dim if temperature is None else palette.temperature(temperature)
        feels_like = units.degrees(current.feels_like, frame.units)
        sheet.add(
            *_name(report, number, frame),
            (fit(units.degrees(temperature, frame.units), 5, right=True), f"bold {colour}"),
            (fit(feels_like, feels, right=True), palette.dim),
            "  ",
            condition(current.code, palette, daytime=forecast.is_daytime(frame.now)),
            fit(f" {short_label(current.code)}", words),
            (fit(units.speed(current.wind_speed, frame.units), wind, right=True), palette.dim),
            (
                fit(units.percent(chance), rain, right=True),
                palette.rain if (chance or 0) >= 30 else palette.dim,
            ),
            (fit(f"{forecast.local_time(frame.now):%H:%M}", clock, right=True), palette.dim),
        )


def _next_day(sheet: Sheet, frame: Frame, reports: Sequence[Report]) -> None:
    palette, name = frame.palette, _name_width(frame)
    series = [
        [
            hour.temperature
            for hour in report.forecast.upcoming_hours(frame.now, 25)
            if hour.temperature is not None
        ]
        for report in reports
    ]
    known = [t for temperatures in series for t in temperatures]
    sheet.heading("next 24 hours", "same scale for every city")
    if not known:
        sheet.add(("no hourly data", palette.dim))
        return
    scale = draw.widen(min(known), max(known), MIN_SPAN)
    width = max(1, frame.inner - name - 10)
    for number, (report, temperatures) in enumerate(zip(reports, series, strict=True), 1):
        points = draw.resample(temperatures, width)
        blocks = draw.columns(points, *scale)
        extremes = units.MISSING
        if temperatures:
            low, high = (
                units.degrees(edge(temperatures), frame.units).rstrip("°") for edge in (min, max)
            )
            extremes = f"{low}..{high}°"
        sheet.add(
            *_name(report, number, frame),
            *((b, palette.temperature(t)) for b, t in zip(blocks, points, strict=True)),
            " " * (width - len(blocks)),
            (fit(extremes, 10, right=True), palette.dim),
        )
    # Hours from now, because the cities' clocks differ.
    marks = "".join(fit(mark, width // 4) for mark in ("now", "+6h", "+12h", "+18h"))
    sheet.add((" " * name + marks, palette.dim))


def _week(sheet: Sheet, frame: Frame, reports: Sequence[Report]) -> None:
    palette, name = frame.palette, _name_width(frame)
    days = [{d.date: d for d in r.forecast.upcoming_days(frame.now)} for r in reports]
    # Cities can be on different calendar days, so columns are dates, not positions.
    room = max(1, min(7, (frame.inner - name) // 6))
    dates = sorted({date for by_date in days for date in by_date})[:room]
    sheet.heading("daily highs")
    if not dates:
        sheet.add(("no daily data", palette.dim))
        return
    cell = (frame.inner - name) // len(dates)
    lead = " " * ((frame.inner - name) % len(dates))
    head = "".join(fit(f"{date:%a}".lower(), cell, right=True) for date in dates)
    sheet.add((" " * name + lead + head, palette.dim))
    for number, (report, by_date) in enumerate(zip(reports, days, strict=True), 1):
        cells: list[Part] = []
        for date in dates:
            day = by_date.get(date)
            if day is None or day.high is None:
                cells.append((fit("·", cell, right=True), palette.dim))
                continue
            label = units.degrees(day.high, frame.units)
            cells += [
                " " * (cell - 5),
                condition(day.code, palette),
                (fit(label, 4, right=True), palette.temperature(day.high)),
            ]
        sheet.add(*_name(report, number, frame), lead, *cells)
