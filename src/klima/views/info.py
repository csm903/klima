"""Reference details that would crowd the dashboard."""

from __future__ import annotations

from rich.text import Text

from klima import units
from klima.air import aqi_reading, uv_reading
from klima.models import Report
from klima.views.frame import Frame, Sheet, fit, report_header

_LABEL = 14


def _coordinates(latitude: float, longitude: float) -> str:
    north, east = "N" if latitude >= 0 else "S", "E" if longitude >= 0 else "W"
    return f"{abs(latitude):.2f}°{north}, {abs(longitude):.2f}°{east}"


def render_info(report: Report, frame: Frame) -> Text:
    palette, sheet = frame.palette, Sheet(frame)
    place, current = report.place, report.forecast.current

    def row(label: str, value: str, note: str = "") -> None:
        sheet.add((fit(label, _LABEL), palette.dim), value, (f"  {note}", palette.dim))

    report_header(sheet, frame, report)
    sheet.blank()
    sheet.heading("air")
    if reading := aqi_reading(report.air):
        scale, value, label, advice = reading
        row(f"{scale} index", f"{value} {label}", advice)
    else:
        row("index", "no data")
    if uv := uv_reading(report.air):
        row("uv", f"{uv[0]} {uv[1]}", uv[2])
    else:
        row("uv", "no data")
    row("humidity", units.percent(current.humidity))
    row("cloud cover", units.percent(current.cloud_cover))

    sheet.blank()
    sheet.heading("place")
    if place.area:
        row("area", place.area)
    row("timezone", report.forecast.timezone.replace("_", " "))
    row("coordinates", _coordinates(place.latitude, place.longitude))
    if place.elevation is not None:
        row("elevation", units.altitude(place.elevation, frame.units))
    if place.population:
        row("population", f"{place.population:,}")

    sheet.blank()
    sheet.add(("Weather data by Open-Meteo.com (CC BY 4.0)", palette.dim))
    return sheet.text()
