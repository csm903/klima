"""What a person does, end to end, against a fake weather source."""

from __future__ import annotations

import asyncio
import threading
import tomllib
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Any

import pytest
from support import BERLIN, NOW, OFFLINE, PARIS, FakeSource, payload
from textual.pilot import Pilot
from textual.widgets import Static

from klima import paths
from klima.app import KlimaApp, View
from klima.background import in_thread
from klima.config import Settings
from klima.storage import History, ReportCache
from klima.widgets import Menu, Prompt


class Driver:
    """Short names for the things tests do and look at."""

    def __init__(self, app: KlimaApp, pilot: Pilot[None]) -> None:
        self.app, self.pilot = app, pilot

    async def settle(self) -> None:
        for _ in range(200):
            await self.pilot.pause()
            if not self.app._busy:
                break
            await asyncio.sleep(0.01)
        await self.pilot.pause()

    async def press(self, *keys: str) -> None:
        await self.pilot.press(*keys)
        await self.settle()

    async def type(self, text: str, *then: str) -> None:
        names = {" ": "space", "/": "slash", ",": "comma"}
        await self.press(*(names.get(char, char) for char in text), *then)

    def _text(self, selector: str) -> str:
        return str(self.app.query_one(selector, Static).render())

    @property
    def screen(self) -> str:
        return self._text("#canvas")

    @property
    def status(self) -> str:
        return self._text("#status")

    @property
    def menu(self) -> list[str]:
        menu = self.app.query_one(Menu)
        return [item.label for item in menu.items] if menu.display else []

    @property
    def prompt(self) -> Prompt:
        return self.app.query_one(Prompt)

    @property
    def view(self) -> View:
        return self.app._view


@asynccontextmanager
async def running(
    source: FakeSource,
    locations: Sequence[str] = (),
    *,
    size: tuple[int, int] = (80, 24),
    **settings: Any,
) -> AsyncIterator[Driver]:
    app = KlimaApp(Settings(**settings), locations, source=source, clock=lambda: NOW)
    async with app.run_test(size=size) as pilot:
        driver = Driver(app, pilot)
        await driver.settle()
        yield driver


# ---------------------------------------------------------------- start screen


async def test_typing_a_city_starting_with_q_does_not_quit(source: FakeSource) -> None:
    async with running(source) as d:
        await d.type("quebec")
        assert d.app.is_running
        assert d.prompt.value == "quebec"


async def test_search_opens_the_city(source: FakeSource) -> None:
    async with running(source) as d:
        await d.type("berlin", "enter")
        assert d.view is View.CITY
        assert "Berlin  Germany" in d.screen
        assert not d.prompt.display, "the forecast needs the whole of a small terminal"
        assert History(paths.history_file()).places == [BERLIN]


async def test_ambiguous_search_asks_and_remembers_the_choice(source: FakeSource) -> None:
    async with running(source) as d:
        await d.type("springfield", "enter")
        assert d.menu == ["Springfield", "Springfield"]
        await d.press("down", "enter")
        assert d.view is View.CITY
        assert History(paths.history_file()).places[0].region == "Massachusetts"


async def test_editing_the_text_withdraws_the_suggestions(source: FakeSource) -> None:
    async with running(source, ["springfield"]) as d:
        assert d.menu == ["Springfield", "Springfield"]
        await d.press("backspace")
        assert d.menu == []


async def test_unknown_city_keeps_the_text_for_correction(source: FakeSource) -> None:
    async with running(source) as d:
        await d.type("berlinn", "enter")
        assert "no place found" in d.status
        assert d.prompt.value == "berlinn"
        await d.press("backspace", "enter")
        assert d.view is View.CITY


async def test_recents_open_with_the_keyboard(source: FakeSource) -> None:
    for place in (PARIS, BERLIN):
        History(paths.history_file()).add(place)
    async with running(source) as d:
        assert d.menu == ["Berlin, Germany", "Paris, France"]
        await d.press("down", "enter")
        assert "Paris" in d.screen


async def test_typing_filters_recents_but_enter_still_searches(source: FakeSource) -> None:
    History(paths.history_file()).add(PARIS)
    async with running(source) as d:
        await d.type("par")
        assert d.menu == ["Paris, France"]
        await d.press("enter")
        assert source.searched == ["par"]


async def test_recents_open_with_the_mouse(source: FakeSource) -> None:
    for place in (PARIS, BERLIN):
        History(paths.history_file()).add(place)
    async with running(source) as d:
        await d.pilot.click(Menu, offset=(6, 2))
        await d.settle()
        assert "Paris" in d.screen


# ------------------------------------------------------------------- dashboard


async def test_detail_views_toggle_and_escape(source: FakeSource) -> None:
    async with running(source, ["Berlin"]) as d:
        for key, view in (("h", View.HOURLY), ("i", View.INFO), ("question_mark", View.HELP)):
            await d.press(key)
            assert d.view is view
            await d.press(key)
            assert d.view is View.CITY
            await d.press(key, "escape")
            assert d.view is View.CITY


async def test_long_views_scroll(source: FakeSource) -> None:
    async with running(source, ["Berlin"]) as d:
        await d.press("h", "pagedown")
        await asyncio.sleep(0.3)
        assert d.app.query_one("#body").scroll_y > 0


async def test_s_opens_an_empty_prompt_and_escape_closes_it(source: FakeSource) -> None:
    async with running(source, ["Berlin"]) as d:
        await d.press("s")
        assert d.prompt.display and d.prompt.active
        assert d.menu == [], "the open city is not offered again"
        await d.type("pa", "escape")
        assert d.prompt.value == "" and d.prompt.active
        await d.press("escape")
        assert not d.prompt.display
        assert "Berlin" in d.screen


async def test_tall_terminals_always_show_the_prompt(source: FakeSource) -> None:
    async with running(source, ["Berlin"], size=(120, 40)) as d:
        assert d.prompt.display and not d.prompt.active
        await d.press("h")
        assert d.view is View.HOURLY, "single keys work while the prompt is idle"


async def test_failed_refresh_keeps_the_forecast(source: FakeSource) -> None:
    async with running(source, ["Berlin"]) as d:
        source.error = OFFLINE
        await d.press("r")
        assert "next 24 hours" in d.screen
        assert "offline" in d.screen
        assert "check your connection" in d.status
        source.error = None
        await d.press("r")
        assert "offline" not in d.screen


async def test_refresh_shows_new_data_in_the_same_view(source: FakeSource) -> None:
    async with running(source, ["Berlin"]) as d:
        await d.press("h")
        before = d.screen
        source.base = 30
        await d.press("r")
        assert d.view is View.HOURLY
        assert d.screen != before


async def test_automatic_refresh_waits_for_other_work(source: FakeSource) -> None:
    async with running(source, ["Berlin"]) as d:
        d.app._refresh_quietly()
        await d.settle()
        assert source.fetched == ["Berlin", "Berlin"]
        d.app._busy = "looking up Paris"
        d.app._refresh_quietly()
        assert source.fetched == ["Berlin", "Berlin"]


async def test_offline_start_uses_the_last_forecast(source: FakeSource) -> None:
    History(paths.history_file()).add(BERLIN)
    ReportCache(paths.reports_file()).put(BERLIN, payload(), NOW - timedelta(hours=2))
    source.error = OFFLINE
    async with running(source) as d:
        await d.press("enter")
        assert "offline · updated 2 h ago" in d.screen


async def test_opening_an_unreachable_city_does_not_mark_the_current_one(
    source: FakeSource,
) -> None:
    async with running(source, ["Berlin"]) as d:
        source.error = OFFLINE
        await d.type("sparis", "enter")
        assert "Berlin" in d.screen
        assert "check your connection" in d.status


async def test_unexpected_errors_do_not_crash(source: FakeSource) -> None:
    source.error = RuntimeError("[bold]boom")
    async with running(source, ["Berlin"]) as d:
        assert d.app.is_running
        assert "something went wrong" in d.status


# -------------------------------------------------------------------- settings


async def test_units_and_theme_are_saved(source: FakeSource) -> None:
    async with running(source, ["Berlin"]) as d:
        await d.press("u", "t")
        assert "°F" in d.screen
        assert d.app.theme == "phosphor"
    saved = tomllib.loads(paths.config_file().read_text())
    assert saved == {"units": "imperial", "theme": "phosphor"}


async def test_unknown_theme_falls_back_with_a_notice(source: FakeSource) -> None:
    async with running(source, theme="nope") as d:
        assert d.app.theme == "amber"
        assert "unknown theme" in d.status
        d.app._fade()
        assert "unknown theme" not in d.status


async def test_unsaveable_settings_still_apply(source: FakeSource) -> None:
    paths.config_file().parent.mkdir(parents=True)
    paths.config_file().write_text("broken = ")
    async with running(source, ["Berlin"]) as d:
        await d.press("u")
        assert "°F" in d.screen
        assert "could not save" in d.status


# -------------------------------------------------------------------- commands


async def test_commands_filter_and_run(source: FakeSource) -> None:
    async with running(source, ["Berlin"]) as d:
        await d.press("slash")
        assert len(d.menu) == 9
        await d.type("ho", "down", "enter")
        assert d.view is View.HOME
        await d.press("escape")
        assert d.view is View.CITY, "escape returns to the open city"


async def test_theme_command_suggests_names(source: FakeSource) -> None:
    async with running(source) as d:
        await d.type("/th", "tab")
        assert d.prompt.value == "/theme "
        await d.type("gr")
        assert d.menu == ["gruvbox"]
        await d.press("tab")
        assert d.prompt.value == "/theme gruvbox"
        await d.press("enter")
        assert d.app.theme == "gruvbox"


async def test_unknown_commands_and_themes_are_explained(source: FakeSource) -> None:
    async with running(source) as d:
        await d.type("/dance", "enter")
        assert "no command called /dance" in d.status
        await d.press("escape")
        await d.type("/theme zzz", "enter")
        assert "unknown theme" in d.status


async def test_commands_that_need_a_city_say_so(source: FakeSource) -> None:
    async with running(source) as d:
        await d.type("/hourly", "enter")
        assert "open a single city first" in d.status
        await d.type("/refresh", "enter")
        assert "nothing to refresh" in d.status


@pytest.mark.parametrize("keys", [["q"], ["ctrl+c"], ["slash", *"quit", "enter"]])
async def test_ways_to_quit(source: FakeSource, keys: list[str]) -> None:
    async with running(source, ["Berlin"]) as d:
        await d.pilot.press(*keys)
        await d.pilot.pause()
        assert not d.app.is_running


async def test_ctrl_c_copies_when_text_is_selected(source: FakeSource) -> None:
    async with running(source) as d:
        await d.type("paris", "shift+home", "ctrl+c")
        assert d.app.is_running
        assert d.app.clipboard == "paris"


# --------------------------------------------------------------------- compare


async def test_compare_from_the_command_line(source: FakeSource) -> None:
    async with running(source, ["Berlin", "Paris", "Tokyo"]) as d:
        assert d.view is View.COMPARE
        assert "3 cities" in d.screen
        await d.press("2")
        assert d.view is View.CITY and "Paris" in d.screen


async def test_compare_key_starts_with_the_open_city(source: FakeSource) -> None:
    async with running(source, ["Berlin"]) as d:
        await d.press("c")
        assert d.prompt.value == "/compare Berlin, "
        await d.type("tokyo", "enter")
        assert d.view is View.COMPARE
        assert "Berlin" in d.screen and "Tokyo" in d.screen
        assert source.searched == ["Berlin", "tokyo"], "an open city is not looked up again"
        await d.press("r")
        assert d.view is View.COMPARE
        await d.press("h")
        assert "open a single city first" in d.status


async def test_compare_adds_one_name_to_the_open_city(source: FakeSource) -> None:
    async with running(source, ["Berlin"]) as d:
        await d.type("/compare paris", "enter")
        assert "2 cities" in d.screen


async def test_compare_reports_the_missing_city(source: FakeSource) -> None:
    async with running(source, ["Berlin", "Atlantis"]) as d:
        assert d.prompt.value == "/compare Berlin, Atlantis", "nothing has to be retyped"
        assert "no place found for “Atlantis”" in d.status


async def test_escape_returns_to_the_comparison(source: FakeSource) -> None:
    async with running(source, ["Berlin", "Paris"]) as d:
        await d.press("2")
        assert d.view is View.CITY and "esc back to compare" in d.status
        await d.press("h", "escape")
        assert d.view is View.CITY
        await d.press("escape")
        assert d.view is View.COMPARE and "2 cities" in d.screen


async def test_cities_can_be_added_to_a_comparison(source: FakeSource) -> None:
    async with running(source, ["Berlin", "Paris"]) as d:
        await d.press("c")
        assert d.prompt.value == "/compare Berlin, Paris, "
        await d.type("tokyo", "enter")
        assert "3 cities" in d.screen
        await d.type("/compare springfield", "enter")
        assert "4 cities" in d.screen
        assert "using Springfield in Missouri" in d.status


async def test_compare_has_a_limit(source: FakeSource) -> None:
    async with running(source) as d:
        await d.type("/compare a, b, c, d, e, f", "enter")
        assert "up to 5" in d.status
        assert d.prompt.value.endswith("e, f")


# ----------------------------------------------------------- prompt behaviour


async def test_an_idle_prompt_says_which_key_opens_it(source: FakeSource) -> None:
    async with running(source, ["Berlin"], size=(100, 40)) as d:
        assert d.prompt.input.placeholder == "press s to search, / for commands"
        await d.press("s")
        assert d.prompt.input.placeholder == "search a city, or / for commands"


async def test_slash_commands_work_as_printed_from_any_view(source: FakeSource) -> None:
    async with running(source, ["Berlin"]) as d:
        await d.type("/theme nord", "enter")
        assert d.app.theme == "nord"
        await d.press("escape")
        await d.type("/info", "enter")
        assert d.view is View.INFO


async def test_searching_for_the_open_city_closes_the_prompt(source: FakeSource) -> None:
    async with running(source, ["Berlin"]) as d:
        await d.type("sberlin", "enter")
        assert d.view is View.CITY and not d.prompt.display


async def test_background_refresh_does_not_interrupt_typing(source: FakeSource) -> None:
    async with running(source, ["Berlin"]) as d:
        await d.type("spar")
        d.app._refresh_quietly()
        await d.settle()
        assert d.prompt.active and d.prompt.value == "par"


async def test_first_run_offers_things_to_try(source: FakeSource) -> None:
    async with running(source) as d:
        assert d.menu[0] == "Tokyo"
        await d.press("enter")
        assert d.view is View.CITY and "Tokyo" in d.screen


async def test_theme_menu_starts_at_the_active_theme(source: FakeSource) -> None:
    async with running(source, theme="nord") as d:
        await d.type("/theme ")
        chosen = d.app.query_one(Menu).highlighted
        assert chosen is not None and (chosen.label, chosen.detail) == ("nord", "current")


async def test_hidden_rows_are_announced(source: FakeSource) -> None:
    async with running(source, ["Berlin"], size=(80, 18)) as d:
        assert d.status.startswith("↑↓ scroll")


# ------------------------------------------------------------------ slow calls


class SlowSource(FakeSource):
    def __init__(self) -> None:
        super().__init__()
        self.release = threading.Event()

    def fetch(self, place: Any) -> dict[str, Any]:
        self.release.wait(5)
        return super().fetch(place)


async def test_escape_cancels_a_slow_fetch() -> None:
    source = SlowSource()
    app = KlimaApp(Settings(), ["Berlin"], source=source, clock=lambda: NOW)
    async with app.run_test() as pilot:
        d = Driver(app, pilot)
        for _ in range(50):
            await pilot.pause(0.01)
            if "fetching Berlin" in d.status:
                break
        assert "fetching Berlin" in d.status
        await pilot.press("escape")
        source.release.set()
        await pilot.pause(0.05)
        assert d.view is View.HOME
        assert "fetching" not in d.status


async def test_in_thread_returns_and_raises() -> None:
    assert await in_thread(lambda: 7) == 7
    with pytest.raises(ZeroDivisionError):
        await in_thread(lambda: 1 // 0)
