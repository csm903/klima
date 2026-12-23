"""The start screen's logo. Recent places are drawn by the menu below it."""

from __future__ import annotations

from rich.text import Text

from klima.draw import weather_art
from klima.views.frame import Frame, Sheet
from klima.weather_codes import Kind


def render_home(frame: Frame) -> Text:
    palette, sheet = frame.palette, Sheet(frame)
    words = {
        1: ("klima", f"bold {palette.fg}"),
        2: ("weather for your terminal", palette.dim),
    }
    sheet.blank(2 if frame.height >= 22 else 1)
    for i, line in enumerate(weather_art(Kind.CLEAR)):
        art = [(text, palette.role(role)) for text, role in line]
        sheet.add(*art, "   ", words.get(i, ""))
    sheet.blank()
    return sheet.text()
