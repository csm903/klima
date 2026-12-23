"""Names come from a remote service, so they must never control the terminal."""

from __future__ import annotations

from dataclasses import replace

from support import BERLIN, NOW, FakeSource

from klima.app import KlimaApp
from klima.config import Settings
from klima.models import Forecast, Place

HOSTILE = "Ber\x1b]52;c;aGk=\x1b\\lin\x9b2J\u202e[@click=app.quit]x[/]"


def test_control_characters_are_removed_where_data_enters() -> None:
    raw = {**BERLIN.to_payload(), "name": HOSTILE, "country": "\x1b[2J", "timezone": "\x07UTC"}
    place = Place.from_payload(raw)
    assert place is not None
    text = place.name + place.country + place.timezone
    assert text.isprintable()
    assert place.name.startswith("Ber]52;c;aGk=\\lin")
    assert Forecast.from_payload({"timezone": "U\x1bTC"}).timezone == "UTC"


async def test_markup_and_escapes_in_typed_text_stay_text(source: FakeSource) -> None:
    source.places["x"] = [replace(BERLIN, name="[bold]Berlin[/]")]
    app = KlimaApp(Settings(), [HOSTILE], source=source, clock=lambda: NOW)
    async with app.run_test() as pilot:
        for _ in range(100):
            await pilot.pause(0.01)
            if not app._busy:
                break
        shown = "".join(
            s.text for y in range(24) for s in app.screen._compositor.render_strips()[y]
        )
        assert "\x1b" not in shown and "\x9b" not in shown
        assert "no place found" in shown
