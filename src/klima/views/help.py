"""Help, generated from the command table so it cannot drift."""

from __future__ import annotations

from rich.text import Text

from klima.commands import COMMANDS
from klima.views.frame import Frame, Sheet, fit

_PROMPT_HELP = (
    ("berlin", "search for a city, then press enter"),
    ("portland, maine", "narrow it by region or country"),
    ("/", "list commands"),
    ("↑ ↓", "choose from the list"),
    ("tab", "complete the highlighted row"),
    ("esc", "clear, or go back"),
)


def render_help(frame: Frame) -> Text:
    palette, sheet = frame.palette, Sheet(frame)
    sheet.heading("in the prompt", "s opens it to search, / to run a command")
    for keys, summary in _PROMPT_HELP:
        sheet.add(fit(keys, 28), (summary, palette.dim))
    sheet.blank()
    sheet.heading("anywhere else")
    for command in COMMANDS:
        sheet.add(
            (fit(command.key, 4), palette.accent),
            fit(command.usage, 24),
            (command.summary, palette.dim),
        )
    sheet.blank()
    sheet.add(("The rain row shows the chance of rain; a full block is 100%.", palette.dim))
    return sheet.text()
