"""A list driven from the prompt: recent places, matches, or commands."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from rich.text import Text
from textual import events
from textual.message import Message
from textual.widgets import Static

from klima.commands import Command
from klima.models import Place
from klima.palette import Palette
from klima.views.frame import MARGIN, fit


@dataclass(frozen=True, slots=True)
class MenuItem:
    label: str
    detail: str
    value: Place | Command | str  # a string is entered as if typed


class Menu(Static):
    """Never takes focus, so typing continues while a row is highlighted."""

    @dataclass
    class Chosen(Message):
        """A row was clicked."""

        item: MenuItem

    def __init__(self, **kwargs: str) -> None:
        super().__init__("", **kwargs)  # type: ignore[arg-type]
        self.items: tuple[MenuItem, ...] = ()
        self.index: int | None = None
        self._title = ""
        self._contents: object = None
        self._rows = 8
        self._first = 0

    @property
    def highlighted(self) -> MenuItem | None:
        return None if self.index is None else self.items[self.index]

    def show(
        self, title: str, items: Sequence[MenuItem], *, rows: int, select: int | None = 0
    ) -> None:
        """Replace the list, keeping the highlight if nothing about it changed."""
        new = tuple(items)
        contents = (title, select, [item.value for item in new])
        if contents != self._contents:
            self.index = select if new else None
            self._contents = contents
        self.items, self._title, self._rows = new, title, max(1, rows)
        self.display = bool(new)

    def move(self, step: int) -> None:
        if not self.items:
            return
        if self.index is None:
            self.index = 0 if step > 0 else len(self.items) - 1
        else:
            self.index = (self.index + step) % len(self.items)

    def draw(self, palette: Palette, width: int) -> None:
        """Render the visible window of rows around the highlight."""
        index = self.index or 0
        self._first = max(0, min(index - self._rows + 1, len(self.items) - self._rows))
        visible = self.items[self._first : self._first + self._rows]
        inner = max(0, width - 2 * MARGIN)
        label_width = min(30, inner // 2) if inner >= 46 else inner - 2
        text = Text(" " * MARGIN, no_wrap=True)
        text.append(self._title, f"bold {palette.accent}")
        if hidden := len(self.items) - len(visible):
            text.append(f"  {hidden} more, use ↑↓", palette.dim)
        for i, item in enumerate(visible, self._first):
            chosen = i == self.index
            line = Text("❯ " if chosen else "  ", palette.accent)
            line.append(fit(item.label, label_width), palette.accent if chosen else palette.fg)
            if inner >= 46:
                line.append(f"  {item.detail}", palette.dim)
            line.truncate(inner, overflow="ellipsis")
            text.append("\n" + " " * MARGIN).append_text(line)
        self.update(text)

    def on_click(self, event: events.Click) -> None:
        row = self._first + event.y - 1  # the first line is the title
        if event.y >= 1 and row < len(self.items):
            self.index = row
            self.post_message(self.Chosen(self.items[row]))
