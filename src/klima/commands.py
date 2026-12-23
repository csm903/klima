"""The command table: the one source for keys, `/` commands, hints, and help."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Command:
    name: str
    summary: str
    key: str = ""
    argument: str = ""  # shown in help; the prompt waits for it when non-empty
    optional: bool = False  # the argument may be left out

    @property
    def usage(self) -> str:
        return f"/{self.name} {self.argument}".rstrip()

    @property
    def needs_argument(self) -> bool:
        return bool(self.argument) and not self.optional


COMMANDS = (
    Command("hourly", "next 48 hours, hour by hour", key="h"),
    Command("compare", "compare up to five cities", key="c", argument="paris, tokyo"),
    Command("info", "air quality, UV and place details", key="i"),
    Command("units", "switch between °C and °F", key="u"),
    Command("theme", "next theme, or pick one", key="t", argument="name", optional=True),
    Command("refresh", "fetch the latest forecast", key="r"),
    Command("home", "back to the start screen"),
    Command("help", "keys and commands", key="?"),
    Command("quit", "leave klima", key="q"),
)


def matching(text: str) -> list[Command]:
    """Commands whose name starts with what follows the slash."""
    prefix = text.removeprefix("/").casefold()
    return [command for command in COMMANDS if command.name.startswith(prefix)]


def parse(text: str) -> tuple[Command | None, str]:
    """Split "/theme nord" into its command and argument."""
    name, _, argument = text.removeprefix("/").strip().partition(" ")
    found = next((c for c in COMMANDS if c.name == name.casefold()), None)
    return found, argument.strip()
