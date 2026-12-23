"""Colour: klima's own themes, plus a palette derived from whichever is active."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from textual.color import Color
from textual.theme import Theme

DEFAULT_THEME = "amber"

AMBER = Theme(
    name="amber",
    primary="#ffb000",
    secondary="#6cb6d9",
    accent="#ffb000",
    foreground="#e9e1d1",
    background="#171512",
    surface="#1f1c18",
    panel="#2a2621",
    success="#a9c77d",
    warning="#ffb000",
    error="#ff7a5c",
    dark=True,
)
PHOSPHOR = Theme(
    name="phosphor",
    primary="#5dff8f",
    secondary="#36c46a",
    accent="#5dff8f",
    foreground="#b6f5c8",
    background="#0a120c",
    surface="#0f1a12",
    panel="#16251a",
    success="#5dff8f",
    warning="#d8ff7a",
    error="#ff8f6b",
    dark=True,
)
KLIMA_THEMES = (AMBER, PHOSPHOR)
THEME_CYCLE = (
    "amber",
    "phosphor",
    "nord",
    "catppuccin-mocha",
    "gruvbox",
    "solarized-dark",
    "tokyo-night",
    "textual-dark",
    "rose-pine",
)

# Upper bound in °C of each temperature colour except the last.
_STEPS = (0, 5, 11, 17, 24, 31)
_THERMAL = ("#8fd0ff", "#7cc4c9", "#a9c77d", "#e3c363", "#ffb000", "#ff8a45", "#ff5f4a")
_GREENS = ("#2f8f52", "#36a35d", "#3fb96a", "#48cf77", "#52e684", "#7dffa6", "#d0ffdf")


@dataclass(frozen=True, slots=True)
class Palette:
    """The few colours views are allowed to use, each with one meaning."""

    fg: str
    dim: str
    line: str
    accent: str
    rain: str
    error: str
    ramp: tuple[str, ...] = _THERMAL

    @classmethod
    def from_variables(cls, variables: Mapping[str, str], theme: str) -> Palette:
        """Derive from Textual's resolved theme variables, so every theme works."""
        names = ("foreground", "background", "primary", "secondary", "error")
        if not all(variables[name].startswith("#") for name in names):
            # `textual-ansi` names terminal colours, which cannot be blended.
            variables = {name: getattr(AMBER, name) for name in names}
        foreground = Color.parse(variables["foreground"])
        background = Color.parse(variables["background"])
        ramp: tuple[str, ...] = _GREENS if theme == PHOSPHOR.name else _THERMAL
        if background.brightness > 0.5:
            ramp = tuple(Color.parse(c).darken(0.25).hex for c in ramp)
        return cls(
            fg=foreground.hex,
            dim=background.blend(foreground, 0.58).hex,
            line=background.blend(foreground, 0.25).hex,
            accent=variables["primary"],
            rain=variables["secondary"],
            error=variables["error"],
            ramp=ramp,
        )

    def temperature(self, celsius: float) -> str:
        for limit, colour in zip(_STEPS, self.ramp, strict=False):
            if celsius <= limit:
                return colour
        return self.ramp[-1]

    def role(self, name: str) -> str:
        """Resolve a role used by weather art."""
        return {"sun": self.accent, "rain": self.rain}.get(name, self.dim)
