"""Pictures of every screen. After an intended change: pytest --snapshot-update."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import pytest
from support import NOW, OFFLINE, FakeSource
from textual.pilot import Pilot

from klima.app import KlimaApp
from klima.config import Settings

TRIO = ["Berlin", "Paris", "Tokyo"]
CASES: dict[str, tuple[tuple[int, int], list[str], list[str], dict[str, Any]]] = {
    "home": ((80, 24), [], [], {}),
    "matches": ((80, 24), ["Springfield"], [], {}),
    "dashboard_standard": ((80, 24), ["Berlin"], [], {}),
    "dashboard_large": ((120, 40), ["Berlin"], [], {}),
    "dashboard_narrow": ((40, 36), ["Berlin"], [], {}),
    "dashboard_phosphor": ((80, 24), ["Berlin"], [], {"theme": "phosphor", "units": "imperial"}),
    "dashboard_nord": ((80, 24), ["Berlin"], [], {"theme": "nord"}),
    "offline": ((80, 24), ["Berlin"], ["OFFLINE", "r"], {}),
    "commands": ((80, 24), ["Berlin"], ["slash"], {}),
    "hourly": ((80, 24), ["Berlin"], ["h"], {}),
    "info": ((80, 24), ["Berlin"], ["i"], {}),
    "themes": ((80, 24), ["Berlin"], ["slash", *"theme", "space"], {}),
    "dashboard_light": ((80, 24), ["Berlin"], [], {"theme": "textual-light"}),
    "help": ((80, 24), ["Berlin"], ["question_mark"], {}),
    "compare": ((80, 24), TRIO, [], {}),
    "compare_large": ((120, 40), TRIO, [], {}),
}


@pytest.mark.parametrize("name", CASES)
def test_screen(name: str, snap_compare: Callable[..., bool], source: FakeSource) -> None:
    size, locations, keys, settings = CASES[name]
    app = KlimaApp(Settings(**settings), locations, source=source, clock=lambda: NOW)

    async def settle(pilot: Pilot[None]) -> None:
        for _ in range(200):
            await pilot.pause()
            if not app._busy:
                break
            await asyncio.sleep(0.01)
        await pilot.pause()

    async def prepare(pilot: Pilot[None]) -> None:
        await settle(pilot)
        app.query_one("PromptInput").cursor_blink = False  # type: ignore[attr-defined]
        for key in keys:
            if key == "OFFLINE":
                source.error = OFFLINE
            else:
                await pilot.press(key)
            await settle(pilot)

    run_before: Callable[[Pilot[None]], Awaitable[None]] = prepare
    assert snap_compare(app, terminal_size=size, run_before=run_before)
