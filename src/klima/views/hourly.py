"""The next 48 hours as a table, starting with the current hour."""

from __future__ import annotations

from rich.text import Text

from klima import units
from klima.draw import span
from klima.models import Report
from klima.views.frame import Frame, Sheet, condition, fit, report_header
from klima.weather_codes import describe

_HOURS = 48


def render_hourly(report: Report, frame: Frame) -> Text:
    palette, sheet = frame.palette, Sheet(frame)
    report_header(sheet, frame, report)
    hours = report.forecast.upcoming_hours(frame.now, _HOURS)
    sheet.blank()
    if not hours:
        sheet.add(("no hourly data for this place", palette.dim))
        return sheet.text()

    known = [hour.temperature for hour in hours if hour.temperature is not None]
    scale = (min(known), max(known)) if known else (0.0, 0.0)
    roomy = frame.inner >= 70
    track = max(8, min(24, frame.inner - 60)) if roomy else 0
    previous = None
    for i, hour in enumerate(hours):
        if hour.time.date() != previous:
            if previous is not None:
                sheet.blank()
            date = f"{hour.time:%A} {hour.time.day} {hour.time:%B}"
            if not roomy:
                date = f"{hour.time:%a} {hour.time.day} {hour.time:%b}"
            labels = fit("rain", 6, right=True) + (fit("wind", 10, right=True) if roomy else "")
            sheet.add(
                (fit(date.lower(), 14 + track), f"bold {palette.accent}"), (labels, palette.dim)
            )
            previous = hour.time.date()
        colour = palette.dim if hour.temperature is None else palette.temperature(hour.temperature)
        dot = -1 if hour.temperature is None else span(hour.temperature, scale[1], scale, track)[0]
        chance = hour.rain_chance or 0
        daytime = any(
            day.sunrise and day.sunset and day.sunrise <= hour.time < day.sunset
            for day in report.forecast.days
            if day.date == hour.time.date()
        )
        sheet.add(
            (fit("now" if i == 0 else f"{hour.time:%H:%M}", 7), palette.accent if i == 0 else ""),
            (fit(units.degrees(hour.temperature, frame.units), 5, right=True) + "  ", colour),
            *(("●", colour) if x == dot else ("─", palette.line) for x in range(track)),
            (
                fit(units.percent(hour.rain_chance), 6, right=True),
                palette.rain if chance >= 30 else palette.dim,
            ),
            (fit(units.speed(hour.wind_speed, frame.units), 10, right=True), palette.dim)
            if roomy
            else "",
            "   ",
            condition(hour.code, palette, daytime=daytime),
            f" {describe(hour.code).lower()}",
        )
    return sheet.text()
