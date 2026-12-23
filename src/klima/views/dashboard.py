"""One city at a glance: now, the next 24 hours, and the week."""

from __future__ import annotations

from rich.text import Text

from klima import draw, units
from klima.air import aqi_reading, uv_reading
from klima.models import Hour, Report
from klima.outlook import outlook
from klima.views.frame import Frame, Part, Sheet, condition, fit, report_header
from klima.weather_codes import describe, is_wet, kind_of, short_label, wet_word

_FULL = 72  # inner width that fits art, headline, and stats side by side
_STATS_WIDTH = 28
_LABEL = 10
_GUTTER = 6  # room for chart labels
_HERO_HEIGHT = 5
# Header, hero, chart captions, seven days, and the blank lines between them.
_FIXED_ROWS = 20
_WORTH_MENTIONING_UV = 3
MIN_SPAN = 8  # degrees Celsius a chart covers at least, so mild days look mild


def render_dashboard(report: Report, frame: Frame) -> Text:
    sheet = Sheet(frame)
    report_header(sheet, frame, report)
    sheet.blank()
    _hero(sheet, frame, report)
    sheet.blank()
    spare = frame.height - _FIXED_ROWS
    if frame.inner < _FULL:
        spare -= 6  # stats sit below the headline instead of beside it
    chart_height = max(3, min(9, spare))
    _next_day(sheet, frame, report, chart_height)
    sheet.blank()
    _week(sheet, frame, report, airy=spare - chart_height >= 6)
    return sheet.text()


def _stats(report: Report, frame: Frame) -> list[tuple[str, str]]:
    current = report.forecast.current
    wind = units.speed(current.wind_speed, frame.units)
    if point := units.compass(current.wind_direction):
        wind += f" from {point}"
    wet = is_wet(current.code) or bool(current.precipitation)
    fallen = f"{units.depth(current.precipitation, frame.units)} now" if wet else "none now"
    word = wet_word(current.code)

    air = "no data"
    if reading := aqi_reading(report.air):
        air = f"{reading[1]} {reading[2]}"
    uv = uv_reading(report.air)
    if uv and int(uv[0]) >= _WORTH_MENTIONING_UV:
        combined = f"{air} · uv {uv[0]}"
        air = combined if len(combined) <= _STATS_WIDTH - _LABEL else air

    today = report.forecast.local_time(frame.now).date()
    sun = units.MISSING
    for day in report.forecast.days:
        if day.date == today and day.sunrise and day.sunset:
            sun = f"{day.sunrise:%H:%M} → {day.sunset:%H:%M}"
    return [
        ("wind", wind),
        ("rain" if word == "storms" else word, fallen),
        ("humidity", units.percent(current.humidity)),
        ("air", air),
        ("sun", sun),
    ]


def _headline(report: Report, frame: Frame) -> list[list[Part]]:
    """Five lines: big temperature with its context, condition, and outlook."""
    palette, current = frame.palette, report.forecast.current
    days = report.forecast.upcoming_days(frame.now)
    context = ["", f"feels {units.degrees(current.feels_like, frame.units)}", ""]
    if days:
        high, low = (units.degrees(t, frame.units) for t in (days[0].high, days[0].low))
        context[2] = f"{low} to {high}"
    if current.temperature is None:
        digits, colour = ["", units.MISSING, ""], palette.dim
    else:
        digits = draw.big_number(str(units.whole_degrees(current.temperature, frame.units)))
        colour = palette.temperature(current.temperature)
        context[0] = f"°{units.unit_letter(frame.units)}"
    lines: list[list[Part]] = [
        [(row, colour), (f"  {note}", palette.dim)]
        for row, note in zip(digits, context, strict=True)
    ]
    lines.append([(describe(current.code), f"bold {palette.fg}")])
    lines.append([outlook(report.forecast, frame.now, frame.units)])
    return lines


def _hero(sheet: Sheet, frame: Frame, report: Report) -> None:
    palette = frame.palette
    headline = _headline(report, frame)
    stats: list[list[Part]] = [
        [(fit(label, _LABEL), palette.dim), value] for label, value in _stats(report, frame)
    ]
    if frame.inner < _FULL:
        for line in headline:
            sheet.add(*line)
        sheet.blank()
        for stat in stats:
            sheet.add(*stat)
        return
    daytime = report.forecast.is_daytime(frame.now)
    art = draw.weather_art(kind_of(report.forecast.current.code), daytime=daytime)
    middle = frame.inner - draw.ART_WIDTH - 2 - _STATS_WIDTH
    for i in range(_HERO_HEIGHT):
        used = sum(len(p) if isinstance(p, str) else len(p[0]) for p in headline[i])
        sheet.add(
            *((text, palette.role(role)) for text, role in art[i]),
            "  ",
            *headline[i],
            " " * max(2, middle - used),
            *stats[i],
        )


def hour_axis(hours: tuple[Hour, ...], width: int) -> str:
    """Clock labels every three hours, placed under the point they describe."""
    cells = [" "] * (width + 2)
    for i in range(0, len(hours) - 1, 3):
        label = "now" if i == 0 else f"{hours[i].time:%H}"
        x = round(i / (len(hours) - 1) * (width - 1))
        # On narrow charts, drop labels that would touch the previous one.
        if x + len(label) <= width and all(c == " " for c in cells[max(0, x - 1) : x + 2]):
            cells[x : x + len(label)] = label
    return "".join(cells).rstrip()


def _next_day(sheet: Sheet, frame: Frame, report: Report, height: int) -> None:
    palette = frame.palette
    hours = tuple(
        hour
        for hour in report.forecast.upcoming_hours(frame.now, 25)
        if hour.temperature is not None
    )
    sheet.heading("next 24 hours")
    if len(hours) < 2:
        sheet.add(("no hourly data for this place", palette.dim))
        return
    temperatures = [hour.temperature or 0.0 for hour in hours]
    width = frame.inner - _GUTTER
    colours = [palette.temperature(t) for t in draw.resample(temperatures, width)]
    scale = draw.widen(min(temperatures), max(temperatures), MIN_SPAN)
    rows = draw.line_chart(temperatures, width, height, scale)
    for i, row in enumerate(rows):
        label = ""
        if i in (0, height - 1):
            label = units.degrees(scale[1] if i == 0 else scale[0], frame.units)
        cells = zip(row, colours, strict=True)
        sheet.add((fit(label, _GUTTER - 1, right=True) + " ", palette.dim), *cells)
    chances = draw.resample([hour.rain_chance or 0.0 for hour in hours], width)
    rain = draw.columns(chances, 0, 100, blank_low=True)
    sheet.add((fit("rain%", _GUTTER), palette.dim), (rain, palette.rain))
    sheet.add(" " * _GUTTER, (hour_axis(hours, width), palette.dim))


def _week(sheet: Sheet, frame: Frame, report: Report, *, airy: bool) -> None:
    palette = frame.palette
    days = [
        day
        for day in report.forecast.upcoming_days(frame.now)
        if day.high is not None and day.low is not None
    ]
    if not days:
        sheet.heading("this week")
        sheet.add(("no daily data for this place", palette.dim))
        return
    today = report.forecast.local_time(frame.now).date()
    lows, highs = [day.low or 0.0 for day in days], [day.high or 0.0 for day in days]
    scale = (min(lows), max(highs))
    wordy = frame.inner >= 60
    width = max(4, frame.inner - (42 if wordy else 27))
    title = f"{len(days)} days" if len(days) > 1 else "today"
    labels = fit("low", 5, right=True) + " " * (width + 1) + fit("high", 5, right=True)
    sheet.add(
        (fit(title, 23 if wordy else 8), f"bold {palette.accent}"),
        (labels + fit("rain", 6, right=True), palette.dim),
    )
    ticks = [palette.temperature(t) for t in draw.resample(scale, width)]
    for i, (day, low, high) in enumerate(zip(days, lows, highs, strict=True)):
        first, last = draw.span(low, high, scale, width)
        bar = [("━", ticks[x]) if first <= x <= last else ("─", palette.line) for x in range(width)]
        is_today = day.date == today
        rainy = (day.rain_chance or 0) >= 30
        sheet.add(
            (
                fit("today" if is_today else f"{day.date:%a}".lower(), 7),
                f"bold {palette.fg}" if is_today else palette.fg,
            ),
            condition(day.code, palette),
            (fit(f" {short_label(day.code)}", 15) if wordy else "", palette.dim),
            (fit(units.degrees(low, frame.units), 5, right=True) + " ", palette.dim),
            *bar,
            fit(units.degrees(high, frame.units), 5, right=True),
            (
                fit(units.percent(day.rain_chance), 6, right=True),
                palette.rain if rainy else palette.dim,
            ),
        )
        if airy and i < len(days) - 1:
            sheet.blank()
