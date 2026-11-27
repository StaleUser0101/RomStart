"""Game launch failure dialog and diagnostic output viewer."""

from rich.text import Text
from textual import on
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Label, Static

from .game_process import LaunchResult


class LaunchDialog(ModalScreen[bool]):
    BINDINGS = [("escape", "close", "Close")]

    def __init__(self, game: str, core: str, result: LaunchResult) -> None:
        super().__init__()
        self.game = game
        self.core = core
        self.result = result

    def compose(self) -> ComposeResult:
        summary = f"{self.game}\nCore: {self.core}\n\n{self.result.explanation}"
        if self.result.exit_status:
            summary += f"\n{self.result.exit_status}"
        details = f"Log: {self.result.log}\n\n" if self.result.log else ""
        details += self.result.output or "No subprocess diagnostics were captured."
        with Vertical(id="launch-dialog"):
            yield Label("RetroArch launch failed", classes="heading")
            yield Static(summary, markup=False)
            with VerticalScroll(id="launch-diagnostics", classes="hidden"):
                yield Static(Text.from_ansi(details).plain, markup=False)
            with Horizontal(classes="dialog-buttons"):
                if self.result.configure_core:
                    yield Button("Configure Core", id="configure-launch-core")
                yield Button("View Details", id="view-launch-details")
                yield Button("Close", id="close-launch-dialog", variant="primary")

    def on_mount(self) -> None:
        self.query_one("#close-launch-dialog", Button).focus()

    def action_close(self) -> None:
        self.dismiss(False)

    @on(Button.Pressed, "#close-launch-dialog")
    def close_dialog(self) -> None:
        self.action_close()

    @on(Button.Pressed, "#configure-launch-core")
    def configure(self) -> None:
        self.dismiss(True)

    @on(Button.Pressed, "#view-launch-details")
    def view_details(self, event: Button.Pressed) -> None:
        details = self.query_one("#launch-diagnostics", VerticalScroll)
        details.toggle_class("hidden")
        if details.has_class("hidden"):
            event.button.label = "View Details"
        else:
            event.button.label = "Hide Details"
            details.focus()
