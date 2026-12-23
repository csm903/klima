"""The `❯` input line."""

from __future__ import annotations

from dataclasses import dataclass

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.message import Message
from textual.widgets import Input, Static


class PromptInput(Input):
    BINDINGS = [
        Binding("up", "steer(-1)", show=False),
        Binding("down", "steer(1)", show=False),
        Binding("tab", "complete", show=False),
        Binding("escape", "escape", show=False),
    ]

    def action_steer(self, step: int) -> None:
        self.post_message(Prompt.Steered(step))

    def action_complete(self) -> None:
        self.post_message(Prompt.Completed())

    def action_escape(self) -> None:
        self.post_message(Prompt.Escaped())


class Prompt(Horizontal):
    """Input with messages for the keys that act on the menu rather than the text."""

    @dataclass
    class Steered(Message):
        step: int

    class Completed(Message):
        """Tab: accept the highlighted command."""

    class Escaped(Message):
        pass

    def compose(self) -> ComposeResult:
        yield Static("❯", id="prompt-mark")
        yield PromptInput(
            placeholder="search a city, or / for commands",
            select_on_focus=False,
            compact=True,
        )

    @property
    def input(self) -> Input:
        return self.query_one(PromptInput)

    @property
    def value(self) -> str:
        return self.input.value

    @property
    def active(self) -> bool:
        return self.input.has_focus

    def fill(self, text: str) -> None:
        self.input.value = text
        self.input.cursor_position = len(text)
