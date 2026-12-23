"""Shared layout helpers for views."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from rich.cells import cell_len, set_cell_size
from rich.text import Text

from klima.models import Report
from klima.palette import Palette
from klima.units import Units
from klima.weather_codes import Kind, glyph, is_wet, kind_of

MARGIN = 2
MAX_INNER = 100  # wider than this, related things drift too far apart to compare
Part = str | tuple[str, str]


@dataclass(frozen=True, slots=True)
class Frame:
    """Everything a view needs besides its data."""

    width: int
    height: int
    palette: Palette
    units: Units
    now: datetime  # timezone-aware
    offline: bool = False

    @property
    def inner(self) -> int:
        return min(MAX_INNER, max(0, self.width - 2 * MARGIN))


def fit(text: str, width: int, *, right: bool = False) -> str:
    """Pad or shorten to exactly `width` cells, counting wide characters properly."""
    if width <= 0:
        return ""
    if cell_len(text) > width:
        return set_cell_size(text, width - 1).rstrip().ljust(1) + "…" if width > 1 else "…"
    padding = " " * (width - cell_len(text))
    return padding + text if right else text + padding


class Sheet:
    """Lines of styled text that can never be wider than the frame."""

    def __init__(self, frame: Frame) -> None:
        self._frame = frame
        self._lines: list[Text] = []

    def __len__(self) -> int:
        return len(self._lines)

    def _build(self, parts: Iterable[Part]) -> Text:
        line = Text(style=self._frame.palette.fg)
        for part in parts:
            if isinstance(part, tuple):
                line.append(*part)
            else:
                line.append(part)
        return line

    def add(self, *parts: Part) -> None:
        line = self._build(parts)
        line.truncate(self._frame.inner)
        line.rstrip()
        self._lines.append(Text(" " * MARGIN) + line if line.plain else Text())

    def split(self, left: list[Part], right: list[Part]) -> None:
        """Left- and right-aligned halves; the left gives way when space is short."""
        a, b = self._build(left), self._build(right)
        room = max(0, self._frame.inner - b.cell_len - 2)
        if a.cell_len > room:
            a.truncate(room, overflow="ellipsis")
        gap = self._frame.inner - a.cell_len - b.cell_len
        self.add(*_parts(a), " " * max(0, gap), *_parts(b))

    def heading(self, title: str, note: str = "") -> None:
        palette = self._frame.palette
        self.add((title, f"bold {palette.accent}"), (f"  {note}" if note else "", palette.dim))

    def blank(self, count: int = 1) -> None:
        self._lines.extend(Text() for _ in range(count))

    def text(self) -> Text:
        return Text("\n", no_wrap=True).join(self._lines)


def _parts(text: Text) -> list[Part]:
    """Break styled text back into parts so it can be re-laid out."""
    offsets = sorted({0, len(text), *(edge for s in text.spans for edge in (s.start, s.end))})
    pieces: list[Part] = []
    for start, end in zip(offsets, offsets[1:], strict=False):
        style = next((str(s.style) for s in text.spans if s.start <= start < s.end), "")
        pieces.append((text.plain[start:end], style))
    return pieces


def age(report: Report, now: datetime) -> str:
    minutes = int((now - report.fetched_at).total_seconds() // 60)
    if minutes < 1:
        return "just now"
    if minutes < 60:
        return f"{minutes} min ago"
    return f"{minutes // 60} h ago"


def freshness(report: Report, frame: Frame) -> Part:
    updated = f"updated {age(report, frame.now)}"
    if frame.offline:
        return (f"offline · {updated}", frame.palette.error)
    return (updated, frame.palette.dim)


def condition(code: int, palette: Palette, *, daytime: bool = True) -> Part:
    """The weather glyph in the colour of its meaning."""
    kind = kind_of(code)
    if is_wet(code):
        colour = palette.rain
    elif kind is Kind.CLEAR or (kind is Kind.PARTLY and daytime):
        colour = palette.sun
    else:
        colour = palette.dim
    return (glyph(code, daytime=daytime), colour)


def report_header(sheet: Sheet, frame: Frame, report: Report) -> None:
    """The line shared by every single-city view: place, local time, freshness."""
    palette = frame.palette
    local = report.forecast.local_time(frame.now)
    left: list[Part] = [
        ("✦ ", palette.accent),
        (report.place.name, f"bold {palette.fg}"),
        (f"  {report.place.country}", palette.dim),
    ]
    if frame.inner >= 64:
        right: list[Part] = [
            (f"{local:%a %H:%M} local · ", palette.dim),
            freshness(report, frame),
        ]
    else:
        right = [("offline " if frame.offline else "", palette.error), (f"{local:%H:%M}", "")]
    sheet.split(left, right)
