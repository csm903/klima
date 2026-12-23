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
    "textual-light",
)

# Upper bound in °C of each temperature colour except the last.
_STEPS = (0, 5, 11, 17, 24, 31)
_THERMAL = ("#8fd0ff", "#7cc4c9", "#a9c77d", "#e3c363", "#ffb000", "#ff8a45", "#ff5f4a")
_GREENS = ("#2f8f52", "#36a35d", "#3fb96a", "#48cf77", "#52e684", "#7dffa6", "#d0ffdf")


_READABLE = 4.5  # WCAG AA contrast for text


def _luminance(colour: Color) -> float:
    channels = (
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in colour.normalized
    )
    return sum(w * c for w, c in zip((0.2126, 0.7152, 0.0722), channels, strict=True))


def contrast(a: Color, b: Color) -> float:
    dark, light = sorted((_luminance(a), _luminance(b)))
    return (light + 0.05) / (dark + 0.05)


def _readable(colour: Color, background: Color) -> str:
    """Move a colour away from the background just far enough to read as text."""
    away = Color.parse("#ffffff" if _luminance(background) < 0.18 else "#000000")
    for step in range(21):
        candidate = colour.blend(away, step / 20)
        if contrast(candidate, background) >= _READABLE:
            return candidate.hex
    return away.hex


@dataclass(frozen=True, slots=True)
class Palette:
    """The few colours views are allowed to use, each with one meaning."""

    fg: str
    dim: str
    line: str
    accent: str
    rain: str
    sun: str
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
        green = theme == PHOSPHOR.name

        def text(colour: str) -> str:
            return _readable(Color.parse(colour), background)

        ramp = tuple(text(colour) for colour in (_GREENS if green else _THERMAL))
        return cls(
            fg=text(foreground.hex),
            dim=_readable(background.blend(foreground, 0.58), background),
            line=background.blend(foreground, 0.25).hex,
            accent=text(variables["primary"]),
            rain=text(variables["secondary"]),
            sun=text(variables["primary"] if green else AMBER.primary),
            error=text(variables["error"]),
            ramp=ramp,
        )

    def temperature(self, celsius: float) -> str:
        for limit, colour in zip(_STEPS, self.ramp, strict=False):
            if celsius <= limit:
                return colour
        return self.ramp[-1]

    def role(self, name: str) -> str:
        """Resolve a role used by weather art."""
        return {"sun": self.sun, "rain": self.rain}.get(name, self.dim)
