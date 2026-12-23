"""The klima app: which view is showing, and what the keys and prompt do to it."""

from __future__ import annotations

import logging
from collections.abc import Callable, Coroutine, Sequence
from datetime import UTC, datetime
from enum import Enum, auto
from pathlib import Path
from typing import Any

from rich.text import Text
from textual import events, on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import VerticalScroll
from textual.timer import Timer
from textual.widgets import Input, Static
from textual.worker import Worker

from klima import commands, paths
from klima.api import OpenMeteo, WeatherError, WeatherSource, clear_favourite
from klima.background import in_thread
from klima.commands import Command
from klima.config import Settings, save_setting
from klima.models import Place, Report, clean
from klima.palette import DEFAULT_THEME, KLIMA_THEMES, THEME_CYCLE, Palette
from klima.storage import History, ReportCache, build_report
from klima.units import degrees
from klima.views import (
    Frame,
    render_compare,
    render_dashboard,
    render_help,
    render_home,
    render_hourly,
    render_info,
)
from klima.weather_codes import short_label
from klima.widgets import Menu, MenuItem, Prompt

_log = logging.getLogger(__name__)

MAX_COMPARE = 5
_NOTICE_SECONDS = 8
_TALL = 30  # terminals at least this tall always show the prompt
_SPINNER = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"


class View(Enum):
    HOME = auto()
    CITY = auto()
    COMPARE = auto()
    HOURLY = auto()
    INFO = auto()
    HELP = auto()


_HINTS = {
    View.HOME: "↑↓ choose   enter open   / commands   ctrl+c quit",
    View.CITY: "s search   / commands   h hourly   c compare   i info   ? help   u units   "
    "r refresh   q quit",
    View.COMPARE: "1-{count} open   c edit cities   s search   / commands   ? help   u units   "
    "r refresh   q quit",
    View.HOURLY: "esc back   u units   q quit",
    View.INFO: "esc back   u units   q quit",
    View.HELP: "esc back   q quit",
}
_PROMPT_HINTS = "↑↓ choose   enter open   / commands   esc close"


def _utc_now() -> datetime:
    return datetime.now(UTC)


_FIRST_RUN = (
    MenuItem("Tokyo", "search for any city", "Tokyo"),
    MenuItem("Portland, Maine", "add a region or country to narrow it", "Portland, Maine"),
    MenuItem("/compare paris, tokyo", "cities side by side", "/compare paris, tokyo"),
    MenuItem("/help", "keys and commands", "/help"),
)


class KlimaApp(App[None]):
    TITLE = "klima"
    CSS_PATH = "klima.tcss"
    ENABLE_COMMAND_PALETTE = False
    BINDINGS = [
        Binding("ctrl+c", "copy_or_quit", priority=True),
        Binding("s,n", "open_prompt"),
        Binding("slash", "open_prompt('/')"),
        Binding("escape", "leave"),
        *(Binding(c.key, f"run('{c.name}')") for c in commands.COMMANDS if c.key not in ("", "?")),
        Binding("question_mark", "run('help')"),
        *(Binding(str(n), f"open_compared({n})") for n in range(1, MAX_COMPARE + 1)),
    ]

    def __init__(
        self,
        settings: Settings,
        locations: Sequence[str] = (),
        *,
        source: WeatherSource | None = None,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        super().__init__()
        for theme in KLIMA_THEMES:
            self.register_theme(theme)
        self._settings = settings
        self._locations = list(locations)
        self._source = source or OpenMeteo()
        self._clock = clock
        self._history = History(paths.history_file())
        self._cache = ReportCache(paths.reports_file())

        self._view = View.HOME
        self._reports: tuple[Report, ...] = ()
        self._compared: tuple[Report, ...] = ()  # the comparison Esc returns to
        self._offline = False
        self._overflows = False
        self._matches: tuple[Place, ...] = ()
        self._busy = ""
        self._spin = 0
        self._notice = ""
        self._notice_is_error = False
        self._notice_timer: Timer | None = None
        self._job: Worker[None] | None = None
        self._mounted = False

        self._unknown_theme = settings.theme if settings.theme not in self.available_themes else ""
        self.theme = DEFAULT_THEME if self._unknown_theme else settings.theme

    # ------------------------------------------------------------- lifecycle

    def compose(self) -> ComposeResult:
        with VerticalScroll(id="body"):
            yield Static(id="canvas")
        yield Menu(id="menu")
        yield Static(id="gap")
        yield Prompt()
        yield Static(id="status")

    def on_mount(self) -> None:
        self._mounted = True
        self.theme_changed_signal.subscribe(self, lambda _: self._draw())
        self.set_interval(self._settings.refresh_minutes * 60, self._refresh_quietly)
        self.set_interval(20, self._draw)  # clocks and "updated 3 min ago"
        self.set_interval(0.1, self._tick_spinner)
        if self._unknown_theme:
            self._say(f"unknown theme “{self._unknown_theme}”, using {self.theme}", error=True)
        self._go(View.HOME)
        if len(self._locations) == 1:
            self._look_up(self._locations[0])
        elif self._locations:
            self._start_compare(self._locations)

    def on_resize(self, _: events.Resize) -> None:
        self._draw()

    # --------------------------------------------------------------- drawing

    @property
    def _palette(self) -> Palette:
        return Palette.from_variables(self.get_css_variables(), self.theme)

    @property
    def _roomy(self) -> bool:
        return self.size.height >= _TALL

    def _draw(self) -> None:
        """Redraw everything from state. The only place that touches widgets' content."""
        if not self._mounted:
            return
        palette, width = self._palette, self.size.width
        prompt = self.query_one(Prompt)
        # The dashboard keeps its size when `/` opens the prompt, so nothing jumps.
        chrome = 4 if self._roomy else 1
        frame = Frame(
            width=width,
            height=self.size.height - chrome,
            palette=palette,
            units=self._settings.units,
            now=self._clock(),
            offline=self._offline,
        )
        view = self._render_view(frame)
        self._overflows = view.plain.count("\n") >= frame.height
        self.query_one("#canvas", Static).update(view)

        self.screen.set_class(self._view is View.HOME, "home")
        prompt.set_class(self._roomy or prompt.active or self._view is View.HOME, "open")
        self._fill_menu()
        self.query_one(Menu).draw(palette, width)

        self._draw_status(palette)

    def _render_view(self, frame: Frame) -> Text:
        if self._view is View.HELP:
            return render_help(frame)
        if self._view is View.HOME or not self._reports:
            return render_home(frame)
        if self._view is View.COMPARE:
            return render_compare(self._reports, frame)
        render = {View.HOURLY: render_hourly, View.INFO: render_info}.get(
            self._view, render_dashboard
        )
        return render(self._reports[0], frame)

    def _draw_status(self, palette: Palette) -> None:
        """The bottom line: progress, else a notice, else key hints."""
        if self._busy:
            mark = _SPINNER[self._spin % len(_SPINNER)]
            line = Text.assemble((f"{mark} ", palette.accent), (self._busy, palette.dim))
        elif self._notice:
            line = Text(self._notice, palette.error if self._notice_is_error else palette.fg)
        else:
            hints = self._hints()
            line = _shorten_hints(hints, self.size.width - 4, palette)
        self.query_one("#status", Static).update(line)

    def _hints(self) -> str:
        if self._view is View.HOME:
            return _HINTS[View.HOME]
        if self.query_one(Prompt).active:
            return _PROMPT_HINTS
        hints = _HINTS[self._view].format(count=len(self._reports))
        if self._view is View.CITY and self._compared:
            hints = f"esc back to compare   {hints}"
        return f"↑↓ scroll   {hints}" if self._overflows else hints

    def _tick_spinner(self) -> None:
        if self._busy:
            self._spin += 1
            self._draw_status(self._palette)

    def _say(self, message: str, *, error: bool = False) -> None:
        """Set the notice, or clear it with an empty message. It fades by itself."""
        self._notice, self._notice_is_error = clean(message), error
        if self._notice_timer is not None:
            self._notice_timer.stop()
        self._notice_timer = self.set_timer(_NOTICE_SECONDS, self._fade) if message else None

    def _fade(self) -> None:
        self._say("")
        self._draw()

    def _go(self, view: View) -> None:
        """Switch view and put focus where its keys are."""
        self._view = view
        if view is View.HOME:
            self.query_one(Prompt).input.focus()
        else:
            body = self.query_one("#body", VerticalScroll)
            body.scroll_home(animate=False)
            body.focus()
        self._draw()

    # ------------------------------------------------------------------ menu

    def _fill_menu(self) -> None:
        prompt, menu = self.query_one(Prompt), self.query_one(Menu)
        text = prompt.value
        rows = max(4, min(10, self.size.height - 15))
        if self._busy or not (prompt.active or self._view is View.HOME):
            menu.show("", (), rows=rows)
        elif text.startswith("/theme "):
            wanted = text.removeprefix("/theme ").strip().casefold()
            names = [name for name in THEME_CYCLE if name.startswith(wanted)]
            items = [
                MenuItem(name, "current" if name == self.theme else "", f"/theme {name}")
                for name in names
            ]
            active = names.index(self.theme) if self.theme in names and not wanted else 0
            menu.show("themes", items, rows=rows, select=active)
        elif text.startswith("/"):
            found = commands.matching(text) if " " not in text else []
            items = [MenuItem(c.usage, c.summary, c) for c in found]
            menu.show("commands", items, rows=rows)
        elif self._matches:
            items = [MenuItem(p.name, p.area, p) for p in self._matches]
            menu.show("did you mean", items, rows=rows)
        else:
            typed = text.strip().casefold()
            # The open city is already on screen, so offering it would only refetch it.
            here = {r.place.key for r in self._reports} if self._view is not View.HOME else set()
            places = [
                place
                for place in self._history.places
                if typed in place.label.casefold() and place.key not in here
            ]
            items = [MenuItem(p.label, self._last_known(p), p) for p in places]
            if not self._history.places and not typed:
                menu.show("try", _FIRST_RUN, rows=rows)
                return
            # While typing, Enter must search for the text rather than open a recent.
            menu.show("recent", items, rows=rows, select=None if typed else 0)

    def _last_known(self, place: Place) -> str:
        report = self._cache.get(place, self._clock())
        if report is None:
            return place.region
        current = report.forecast.current
        temperature = degrees(current.temperature, self._settings.units)
        return f"{temperature:>4}  {short_label(current.code)}"

    # ---------------------------------------------------------------- prompt

    @on(Input.Changed)
    def _typed(self) -> None:
        self._matches = ()
        if self.query_one(Prompt).value:
            self._say("")
        self._draw()

    def on_descendant_focus(self) -> None:
        self._draw()

    def on_descendant_blur(self) -> None:
        self._draw()

    @on(Prompt.Steered)
    def _steer(self, event: Prompt.Steered) -> None:
        self.query_one(Menu).move(event.step)
        self._draw()

    @on(Prompt.Completed)
    def _complete(self) -> None:
        item = self.query_one(Menu).highlighted
        if item and isinstance(item.value, Command):
            tail = " " if item.value.argument else ""
            self.query_one(Prompt).fill(f"/{item.value.name}{tail}")
        elif item and isinstance(item.value, str):
            self.query_one(Prompt).fill(item.value)
        self._draw()

    @on(Prompt.Escaped)
    def _escape_prompt(self) -> None:
        prompt = self.query_one(Prompt)
        if self._cancel_job():
            self._draw()
        elif prompt.value or self._matches:
            self._matches = ()
            prompt.fill("")
            self._draw()
        elif self._view is not View.HOME:
            self._go(self._view)
        elif self._reports:
            self._go(self._base_view)

    @on(Input.Submitted)
    def _submit(self) -> None:
        item = self.query_one(Menu).highlighted
        if item:
            self._choose(item)
        else:
            self._enter(self.query_one(Prompt).value.strip())

    def _enter(self, text: str) -> None:
        """Act on text from the prompt: a `/` command or a place to look up."""
        if text.startswith("/"):
            command, argument = commands.parse(text)
            if command is None:
                self._say(f"no command called {text.split()[0]}", error=True)
                self._draw()
                return
            self.query_one(Prompt).fill("")
            self._run(command, argument)
        elif text:
            self._look_up(text)

    @on(Menu.Chosen)
    def _clicked(self, event: Menu.Chosen) -> None:
        self._choose(event.item)

    def _choose(self, item: MenuItem) -> None:
        prompt = self.query_one(Prompt)
        if isinstance(item.value, Place):
            self._matches = ()
            prompt.fill("")
            self._open(item.value)
        elif isinstance(item.value, Command):
            if item.value.needs_argument:
                prompt.fill(f"/{item.value.name} ")
                self._draw()
            else:
                prompt.fill("")
                self._run(item.value)
        else:
            self._enter(item.value)

    # --------------------------------------------------------------- actions

    @property
    def _base_view(self) -> View:
        """Where Esc leads from a detail view."""
        if not self._reports:
            return View.HOME
        return View.COMPARE if len(self._reports) > 1 else View.CITY

    def action_copy_or_quit(self) -> None:
        selected = self.screen.get_selected_text() or self.query_one(Prompt).input.selected_text
        if selected:
            self.copy_to_clipboard(selected)
        else:
            self.exit()

    def action_open_prompt(self, text: str = "") -> None:
        """Open the prompt, starting with `text`: empty to search, "/" for commands."""
        self._say("")
        prompt = self.query_one(Prompt)
        prompt.add_class("open")
        prompt.fill(text)
        prompt.input.focus()
        self._draw()

    def action_leave(self) -> None:
        self._say("")
        if self._cancel_job():
            self._draw()
        elif self._view is View.CITY and self._compared:
            self._show(self._compared)
        else:
            self._go(self._base_view)

    def action_open_compared(self, number: int) -> None:
        if self._view is View.COMPARE and number <= len(self._reports):
            comparison = self._reports
            self._open(comparison[number - 1].place)
            self._compared = comparison

    def action_run(self, name: str) -> None:
        """Run a command from its single key."""
        command, _ = commands.parse(name)
        if command:
            self._run(command)

    def _run(self, command: Command, argument: str = "") -> None:
        self._say("")
        match command.name:
            case "hourly":
                self._toggle(View.HOURLY)
            case "info":
                self._toggle(View.INFO)
            case "help":
                self._toggle(View.HELP)
            case "home":
                self._go(View.HOME)
            case "compare":
                self._compare_command(argument)
            case "units":
                self._toggle_units()
            case "theme":
                self._set_theme(argument or self._next_theme())
            case "refresh":
                self._refresh()
            case "quit":
                self.exit()

    def _toggle(self, view: View) -> None:
        """Open a detail view, or close it if it is already open."""
        if view is self._view:
            self._go(self._base_view)
        elif view is View.HELP or len(self._reports) == 1:
            self._go(view)
        else:
            self._say("open a single city first", error=True)
            self._draw()

    def _toggle_units(self) -> None:
        self._settings.units = "imperial" if self._settings.units == "metric" else "metric"
        self._save("units", self._settings.units)
        self._draw()

    def _next_theme(self) -> str:
        at = THEME_CYCLE.index(self.theme) if self.theme in THEME_CYCLE else -1
        return THEME_CYCLE[(at + 1) % len(THEME_CYCLE)]

    def _set_theme(self, name: str) -> None:
        if name not in self.available_themes:
            self._say(f"unknown theme “{name}”", error=True)
        else:
            self.theme = name
            self._say(f"theme: {name}")
            self._save("theme", name)
        self._draw()

    def _save(self, key: str, value: str) -> None:
        if not save_setting(self._settings.path, key, value):
            self._say(f"changed for now, but could not save {self._settings.path}", error=True)

    def _compare_command(self, argument: str) -> None:
        """Compare the named cities. A single name joins whatever is on screen."""
        names = [name.strip() for name in argument.split(",") if name.strip()]
        shown = [report.place.name for report in self._reports]
        if len(names) == 1:
            names = [*shown, *names]
        if len(names) >= 2:
            self._start_compare(names)
            return
        self.action_open_prompt("/compare " + "".join(f"{name}, " for name in shown))
        self._say("list cities separated by commas, then press enter")
        self._draw()

    # -------------------------------------------------------------- fetching

    def _start(self, job: Coroutine[Any, Any, None], label: str) -> None:
        """Run one fetch at a time; a new one replaces whatever was running."""
        self._cancel_job()
        self._say("")
        self._busy = clean(label)
        self._job = self.run_worker(self._guard(job), group="fetch", exclusive=True)
        self._draw()

    async def _guard(self, job: Coroutine[Any, Any, None]) -> None:
        """Show failures as a notice, leaving whatever is on screen in place."""
        try:
            await job
        except WeatherError as error:
            self._say(str(error), error=True)
        except Exception:
            _log.exception("Unexpected failure while fetching")
            self._say("something went wrong, run with --debug for details", error=True)
        self._busy = ""
        self._draw()

    def _cancel_job(self) -> bool:
        """Stop the running fetch, if any. True if there was one."""
        was_busy = bool(self._busy)
        if self._job is not None:
            self._job.cancel()
            self._job = None
        self._busy = ""
        return was_busy

    def _look_up(self, query: str) -> None:
        self._compared = ()
        self._start(self._search(query), f"looking up {query}")

    def _give_back(self, text: str) -> None:
        """Return failed input to the prompt so it can be corrected, not retyped."""
        prompt = self.query_one(Prompt)
        prompt.fill(clean(text))
        prompt.add_class("open")
        prompt.input.focus()

    async def _search(self, query: str) -> None:
        places = await in_thread(lambda: self._source.search(query))
        if not places:
            self._give_back(query)
            raise WeatherError(f"no place found for “{query}”")
        prompt = self.query_one(Prompt)
        if favourite := clear_favourite(places, query):
            prompt.fill("")
            await self._load(favourite)
            return
        self._busy = ""
        self._matches = tuple(places)
        self._give_back(query)

    def _open(self, place: Place) -> None:
        self._compared = ()
        self._start(self._load(place), f"fetching {place.name}")

    async def _load(self, place: Place) -> None:
        """Show the last known forecast at once, then replace it with a fresh one."""
        if known := self._cache.get(place, self._clock()):
            self._show((known,))
        self._busy = f"fetching {place.name}"
        self._draw()
        try:
            report = await self._fetch(place)
        except WeatherError:
            self._offline = known is not None or self._offline
            raise
        self._history.add(place)
        # If an older forecast was shown, the person may have moved on to another view.
        self._show((report,), stay=known is not None)

    async def _fetch(self, place: Place) -> Report:
        payload = await in_thread(lambda: self._source.fetch(place))
        fetched_at = self._clock()
        report = build_report(place, payload, fetched_at)
        self._cache.put(place, payload, fetched_at)
        return report

    def _show(self, reports: tuple[Report, ...], *, stay: bool = False) -> None:
        """Display reports, switching to their main view unless told to stay."""
        self._reports, self._offline = reports, False
        if len(reports) > 1:
            self._compared = ()
        if stay:
            self._draw()
        else:
            self._go(self._base_view)

    def _start_compare(self, names: Sequence[str]) -> None:
        if len(names) > MAX_COMPARE:
            self._give_back(f"/compare {', '.join(names)}")
            self._say(f"compare holds up to {MAX_COMPARE} cities", error=True)
            self._draw()
            return
        self._start(self._compare(names), f"comparing {', '.join(names)}")

    async def _compare(self, names: Sequence[str]) -> None:
        shown = {r.place.name.casefold(): r.place for r in self._reports}
        reports: dict[str, Report] = {}
        guesses = []
        try:
            for name in names:
                place = shown.get(name.casefold())
                if place is None:
                    found = await in_thread(lambda name=name: self._source.search(name))  # type: ignore[misc]
                    if not found:
                        raise WeatherError(f"no place found for “{name}”")
                    place = clear_favourite(found, name)
                    if place is None:
                        place = found[0]
                        guesses.append(f"{place.name} in {place.region or place.country}")
                if place.key not in reports:
                    reports[place.key] = await self._fetch(place)
        except WeatherError:
            self._give_back(f"/compare {', '.join(names)}")
            raise
        for report in reports.values():
            self._history.add(report.place)
        self._show(tuple(reports.values()))
        if guesses:
            self._say(f"using {', '.join(guesses)}. Open another one first to compare it")

    def _refresh(self) -> None:
        if not self._reports:
            self._say("nothing to refresh yet", error=True)
            self._draw()
            return
        self._start(self._reload(), "refreshing")

    def _refresh_quietly(self) -> None:
        if self._reports and not self._busy:
            self._refresh()

    async def _reload(self) -> None:
        try:
            fresh = [await self._fetch(report.place) for report in self._reports]
        except WeatherError:
            self._offline = True  # keep the old forecast, marked as old
            raise
        self._show(tuple(fresh), stay=True)


def _shorten_hints(hints: str, width: int, palette: Palette) -> Text:
    """Drop whole hints from the end, but always keep the last one: how to leave."""
    *items, last = hints.split("   ")
    while items and len("   ".join([*items, last])) > width:
        items.pop()
    text = Text(no_wrap=True)
    for i, item in enumerate([*items, last]):
        key, _, label = item.partition(" ")
        text.append("   " if i else "").append(key, palette.fg)
        text.append(f" {label}", palette.dim)
    return text


def set_up_logging(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.DEBUG,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        filename=path,
        encoding="utf-8",
        force=True,
    )
