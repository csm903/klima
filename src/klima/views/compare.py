"""Several cities as aligned rows, so differences line up vertically."""

from __future__ import annotations

from collections.abc import Sequence

from rich.text import Text

from klima import draw, units
from klima.models import Report
from klima.palette import Palette
from klima.views.frame import Frame, Part, Sheet, condition, fit, freshness
from klima.weather_codes import short_label

_NAME = 18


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


def _name(report: Report, number: int, palette: Palette) -> list[Part]:
    return [(f"{number} ", palette.accent), fit(report.place.name, _NAME - 3) + " "]


def _now(sheet: Sheet, frame: Frame, reports: Sequence[Report]) -> None:
    palette = frame.palette
    wide = frame.inner >= 72
    sheet.heading("now")
    head = fit("", _NAME) + fit("temp", 5, right=True) + fit("feels", 7, right=True) + "   "
    if wide:
        head += fit("", 15) + fit("wind", 8, right=True)
    sheet.add((head + fit("rain", 6, right=True) + fit("time", 8, right=True), palette.dim))
    for number, report in enumerate(reports, 1):
        forecast, current = report.forecast, report.forecast.current
        days = forecast.upcoming_days(frame.now)
        chance = days[0].rain_chance if days else None
        temperature = current.temperature
        colour = palette.dim if temperature is None else palette.temperature(temperature)
        extra: list[Part] = []
        if wide:
            extra = [
                (fit(f" {short_label(current.code)}", 15), ""),
                (fit(units.speed(current.wind_speed, frame.units), 8, right=True), palette.dim),
            ]
        sheet.add(
            *_name(report, number, palette),
            (fit(units.degrees(temperature, frame.units), 5, right=True), f"bold {colour}"),
            (fit(units.degrees(current.feels_like, frame.units), 7, right=True), palette.dim),
            "  ",
            condition(current.code, palette, daytime=forecast.is_daytime(frame.now)),
            *extra,
            (
                fit(units.percent(chance), 6, right=True),
                palette.rain if (chance or 0) >= 30 else palette.dim,
            ),
            (fit(f"{forecast.local_time(frame.now):%H:%M}", 8, right=True), palette.dim),
        )


def _next_day(sheet: Sheet, frame: Frame, reports: Sequence[Report]) -> None:
    palette = frame.palette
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
    width = max(1, frame.inner - _NAME - 10)
    for number, (report, temperatures) in enumerate(zip(reports, series, strict=True), 1):
        points = draw.resample(temperatures, width)
        blocks = draw.columns(points, min(known), max(known))
        extremes = units.MISSING
        if temperatures:
            low, high = (
                units.degrees(edge(temperatures), frame.units).rstrip("°") for edge in (min, max)
            )
            extremes = f"{low}..{high}°"
        sheet.add(
            *_name(report, number, palette),
            *((b, palette.temperature(t)) for b, t in zip(blocks, points, strict=True)),
            " " * (width - len(blocks)),
            (fit(extremes, 10, right=True), palette.dim),
        )


def _week(sheet: Sheet, frame: Frame, reports: Sequence[Report]) -> None:
    palette = frame.palette
    # Cities can be on different calendar days, so columns are dates, not positions.
    dates = sorted({d.date for r in reports for d in r.forecast.upcoming_days(frame.now)})
    cell = 8 if frame.inner >= _NAME + 56 else 6
    dates = dates[: max(1, min(7, (frame.inner - _NAME) // cell))]
    sheet.heading("daily highs")
    head = "".join(fit(f"{date:%a}".lower(), cell, right=True) for date in dates)
    sheet.add((" " * _NAME + head, palette.dim))
    for number, report in enumerate(reports, 1):
        by_date = {day.date: day for day in report.forecast.days}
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
        sheet.add(*_name(report, number, palette), *cells)
