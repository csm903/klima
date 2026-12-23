"""Character-cell drawing: big digits, braille lines, block columns, weather art.

Everything here is pure and colour-free; views decide how to paint the result.
"""

from __future__ import annotations

from collections.abc import Sequence

from klima.weather_codes import Kind

BIG_HEIGHT = 3
ART_WIDTH = 12
ART_HEIGHT = 5

# Five-pixel-tall bitmaps; two pixel rows share one text row through half blocks.
_GLYPHS = {
    "0": ("111", "101", "101", "101", "111"),
    "1": ("010", "110", "010", "010", "111"),
    "2": ("111", "001", "111", "100", "111"),
    "3": ("111", "001", "111", "001", "111"),
    "4": ("101", "101", "111", "001", "001"),
    "5": ("111", "100", "111", "001", "111"),
    "6": ("111", "100", "111", "101", "111"),
    "7": ("111", "001", "001", "001", "001"),
    "8": ("111", "101", "111", "101", "111"),
    "9": ("111", "101", "111", "001", "111"),
    "-": ("00", "00", "11", "00", "00"),
}
_HALF_BLOCKS = " ▀▄█"
_BLOCKS = "▁▂▃▄▅▆▇█"
_BRAILLE_DOTS = ((0x01, 0x08), (0x02, 0x10), (0x04, 0x20), (0x40, 0x80))

# Each line is a sequence of (text, role); roles are resolved by the palette.
ArtLine = tuple[tuple[str, str], ...]


def big_number(text: str) -> list[str]:
    """Render digits and minus signs three text rows tall."""
    rows = []
    for top in range(0, 6, 2):
        cells = []
        for char in text:
            glyph = _GLYPHS[char]
            blank = "0" * len(glyph[0])
            lower = glyph[top + 1] if top + 1 < len(glyph) else blank
            pairs = zip(glyph[top], lower, strict=True)
            cells.append("".join(_HALF_BLOCKS[int(a) + 2 * int(b)] * 2 for a, b in pairs))
        rows.append(" ".join(cells))
    return rows


def resample(values: Sequence[float], width: int) -> list[float]:
    """Stretch or squeeze a series to `width` points by linear interpolation."""
    if not values or width <= 0:
        return []
    if len(values) == 1 or width == 1:
        return [values[0]] * width
    result = []
    for x in range(width):
        position = x / (width - 1) * (len(values) - 1)
        i = min(int(position), len(values) - 2)
        result.append(values[i] + (values[i + 1] - values[i]) * (position - i))
    return result


def widen(low: float, high: float, minimum: float) -> tuple[float, float]:
    """Stretch a range to at least `minimum`, so small changes look small."""
    extra = max(0.0, minimum - (high - low)) / 2
    return low - extra, high + extra


def line_chart(
    values: Sequence[float], width: int, height: int, scale: tuple[float, float] | None = None
) -> list[str]:
    """Draw a continuous braille line, `width` by `height` cells."""
    if not values or width <= 0 or height <= 0:
        return []
    low, high = scale or (min(values), max(values))
    grid = [[0] * width for _ in range(height)]
    dots = height * 4
    previous: int | None = None
    for x, value in enumerate(resample(values, width * 2)):
        share = (high - value) / (high - low) if high > low else 0.5
        y = round(share * (dots - 1))
        start = y if previous is None else previous
        for dot in range(min(start, y), max(start, y) + 1):
            grid[dot // 4][x // 2] |= _BRAILLE_DOTS[dot % 4][x % 2]
        previous = y
    return ["".join(chr(0x2800 + cell) if cell else " " for cell in row) for row in grid]


def columns(values: Sequence[float], low: float, high: float, *, blank_low: bool = False) -> str:
    """One block column per value. With `blank_low`, near-minimum values stay empty."""
    span = high - low
    out = []
    for value in values:
        share = min(1.0, max(0.0, (value - low) / span)) if span > 0 else 0.0
        if blank_low and share < 0.05:
            out.append(" ")
        else:
            out.append(_BLOCKS[min(7, int(share * 8))])
    return "".join(out)


def span(low: float, high: float, scale: tuple[float, float], width: int) -> tuple[int, int]:
    """First and last cell covered by low..high on a shared scale."""
    bottom, top = scale
    if top <= bottom or width <= 1:
        return 0, max(0, width - 1)
    unit = (width - 1) / (top - bottom)
    return round((low - bottom) * unit), round((high - bottom) * unit)


_SUN: tuple[ArtLine, ...] = (
    (("  \\  |  /  ", "sun"),),
    (("   .---.   ", "sun"),),
    (("-- (   ) --", "sun"),),
    (("   `---'   ", "sun"),),
    (("  /  |  \\  ", "sun"),),
)
_CLOUD: tuple[ArtLine, ...] = (
    (("    .--.    ", "dim"),),
    ((" .-(    ).  ", "dim"),),
    (("(___.__)__) ", "dim"),),
)


def _falling(first: str, second: str, role: str) -> tuple[ArtLine, ...]:
    return (*_CLOUD, ((first, role),), ((second, role),))


_ART: dict[Kind, tuple[ArtLine, ...]] = {
    Kind.CLEAR: _SUN,
    Kind.PARTLY: (
        (("  \\ | /     ", "sun"),),
        (("   .-", "sun"), (".--.   ", "dim")),
        (("-- (", "sun"), ("    ).  ", "dim")),
        ((" .-(    ).  ", "dim"),),
        ((" (___.__)__)", "dim"),),
    ),
    Kind.CLOUDY: (((" ", "dim"),), *_CLOUD),
    Kind.FOG: (
        (("  _ - _ -   ", "dim"),),
        ((" - _ - _ -  ", "dim"),),
        (("_ - _ - _ - ", "dim"),),
        ((" - _ - _ -  ", "dim"),),
        (("  _ - _ -   ", "dim"),),
    ),
    Kind.DRIZZLE: _falling("   .  .  .  ", "  .  .  .   ", "rain"),
    Kind.RAIN: _falling("  ' ' ' '   ", " ' ' ' '    ", "rain"),
    Kind.SNOW: _falling("  *  *  *   ", "   *  *  *  ", "rain"),
    Kind.STORM: (
        *_CLOUD,
        (("  ' ", "rain"), ("/_", "sun"), (" ' '  ", "rain")),
        ((" ' ' ", "rain"), ("/", "sun"), (" '   ", "rain")),
    ),
    Kind.UNKNOWN: (((" ", "dim"),), *_CLOUD),
}
_MOON: tuple[ArtLine, ...] = (
    (("     _.._  ", "sun"), ("*", "dim")),
    (("   .' .-'  ", "sun"),),
    ((" * ", "dim"), ("|  |    ", "sun")),
    (("   '. '-.  ", "sun"),),
    (("  *  ", "dim"), ("`''`  ", "sun")),
)


_MOON_AND_CLOUD: tuple[ArtLine, ...] = (
    (("   _..      ", "sun"),),
    ((" .' ", "sun"), ("  .--.  ", "dim")),
    ((" | ", "sun"), (".-(    ).", "dim")),
    ((" '.", "sun"), ("(___.__)_", "dim")),
    (("   `''     ", "sun"),),
)
_NIGHT = {Kind.CLEAR: _MOON, Kind.PARTLY: _MOON_AND_CLOUD}


def weather_art(kind: Kind, *, daytime: bool = True) -> list[ArtLine]:
    """ASCII art, always ART_HEIGHT lines of exactly ART_WIDTH cells."""
    lines = list(_ART[kind] if daytime else _NIGHT.get(kind, _ART[kind]))
    lines += [()] * (ART_HEIGHT - len(lines))
    return [(*line, (" " * (ART_WIDTH - sum(len(t) for t, _ in line)), "dim")) for line in lines]
