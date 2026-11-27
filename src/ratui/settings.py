"""Tabbed Settings and read-only filesystem browsing."""

import os
import shutil
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from threading import Thread

from rich.text import Text
from textual import events, on
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.message import Message
from textual.screen import ModalScreen
from textual.widgets import Button, Checkbox, Input, Label, OptionList, Select, Static, TabbedContent, TabPane, Tabs
from textual.widgets.option_list import Option

from .arcade_references import KINDS, Reference
from .arcade_settings import ArcadeSettings
from .config import Settings
from .core_settings import SystemsSettings
from .retroarch import Core, installed_cores
from .theme import THEME_CHOICES, theme_choice

PATH_FIELDS = {
    "rom_directory": "ROM directory",
    "executable": "RetroArch executable",
    "core_directory": "RetroArch core directory",
}
CHECK_FIELDS = {
    "fullscreen": "Launch games in fullscreen",
    "scan_on_startup": "Scan for games on startup",
    "remember_selection": "Remember last selected game",
    "hide_empty": "Hide empty systems",
}


@dataclass
class DirectoryListed(Message):
    directory: Path
    entries: list[tuple[Path, bool]]
    error: str = ""


class PathBrowser(ModalScreen[Path | None]):
    BINDINGS = [("escape", "cancel", "Cancel"), ("backspace", "parent", "Parent directory")]

    def __init__(self, label: str, value: str, directory_only: bool) -> None:
        super().__init__()
        self.label = label
        self.directory_only = directory_only
        if "\x00" in value:
            value = ""
        try:
            start = Path(value or "~").expanduser()
        except RuntimeError:
            start = Path.home()
        if self.label == PATH_FIELDS["executable"] and value and "/" not in value and not value.startswith("~"):
            start = Path(shutil.which(value) or value)
        self.initial = Path(os.path.abspath(start))
        self.directory = self.initial
        self.entries: list[tuple[Path, bool]] = []

    def compose(self) -> ComposeResult:
        with Vertical(id="path-browser"):
            yield Label(self.label, classes="heading")
            yield Static(id="browse-location", markup=False)
            yield OptionList(id="browse-entries")
            yield Static(id="browse-status", markup=False)
            with Horizontal(classes="settings-actions"):
                yield Button("Up", id="browse-up", compact=True)
                yield Button("Cancel", id="browse-cancel", compact=True)
                if self.directory_only:
                    yield Button("Use Folder", id="browse-use", compact=True, variant="primary")

    def on_mount(self) -> None:
        self.query_one("#browse-entries", OptionList).focus()
        self.list_directory(self.initial, initial=True)

    def list_directory(self, directory: Path, *, initial: bool = False) -> None:
        self.directory = directory
        self.entries = []
        self.query_one("#browse-location", Static).update(str(directory))
        self.query_one("#browse-entries", OptionList).clear_options()
        self.query_one("#browse-status", Static).update("Reading directory…")
        if self.directory_only:
            self.query_one("#browse-use", Button).disabled = True
        self.query_one("#browse-up", Button).disabled = True

        def read_directory() -> None:
            resolved = directory
            try:
                if initial:
                    while not resolved.is_dir() and resolved != resolved.parent:
                        resolved = resolved.parent
                entries = []
                for path in resolved.iterdir():
                    try:
                        is_directory = path.is_dir()
                        if is_directory or (not self.directory_only and path.is_file()):
                            entries.append((path, is_directory))
                    except OSError:
                        continue
                entries.sort(key=lambda item: (not item[1], item[0].name.casefold(), item[0].name))
            except OSError as error:
                self.post_message(DirectoryListed(resolved, [], f"Unable to read directory: {error.strerror}"))
            else:
                self.post_message(DirectoryListed(resolved, entries))

        Thread(target=read_directory, daemon=True, name="ratui-path-browser").start()

    @on(DirectoryListed)
    def show_directory(self, event: DirectoryListed) -> None:
        self.directory = event.directory
        self.entries = event.entries
        self.query_one("#browse-location", Static).update(str(self.directory))
        options = self.query_one("#browse-entries", OptionList)
        options.set_options(Option(Text(path.name + ("/" if is_directory else ""), no_wrap=True,
                                       overflow="ellipsis"))
                            for path, is_directory in self.entries)
        if self.entries:
            options.highlighted = next(
                (index for index, (path, _) in enumerate(self.entries) if path == self.initial), 0
            )
            options.scroll_to_highlight()
        self.query_one("#browse-status", Static).update(
            event.error or ("" if self.entries else "No matching entries")
        )
        self.query_one("#browse-up", Button).disabled = self.directory == self.directory.parent
        if self.directory_only:
            use = self.query_one("#browse-use", Button)
            use.disabled = bool(event.error)
            if not self.entries and not use.disabled:
                use.focus()

    @on(OptionList.OptionSelected, "#browse-entries")
    def select_entry(self, event: OptionList.OptionSelected) -> None:
        if not 0 <= event.option_index < len(self.entries):
            return
        path, is_directory = self.entries[event.option_index]
        if is_directory:
            self.list_directory(path)
        else:
            self.dismiss(path)

    @on(Button.Pressed, "#browse-up")
    def go_up(self) -> None:
        self.action_parent()

    def action_parent(self) -> None:
        if not self.query_one("#browse-up", Button).disabled:
            self.list_directory(self.directory.parent)
            self.query_one("#browse-entries", OptionList).focus()

    @on(Button.Pressed, "#browse-use")
    def use_folder(self) -> None:
        self.dismiss(self.directory)

    @on(Button.Pressed, "#browse-cancel")
    def cancel(self) -> None:
        self.action_cancel()

    def action_cancel(self) -> None:
        self.dismiss(None)


class SettingsDialog(ModalScreen[None]):
    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(
        self, settings: Settings, counts: dict[str, int], cores: dict[str, Core],
        preferences: dict[str, str], config: Path, references: dict[str, Reference],
        *, initial: str = "general", system: str | None = None,
    ) -> None:
        super().__init__()
        self.settings = settings
        self.initial = initial
        self.systems = SystemsSettings(settings, counts, cores, preferences, system)
        self.arcade = ArcadeSettings(settings, config, references)

    def compose(self) -> ComposeResult:
        with Vertical(id="settings"):
            yield Label("Settings", classes="heading")
            with TabbedContent(initial=self.initial, id="settings-tabs"):
                with TabPane("General", id="general"), VerticalScroll(id="general-settings"):
                    yield Label("Directories & Paths", classes="heading")
                    for key, label in PATH_FIELDS.items():
                        with Vertical(classes="path-setting"):
                            yield Label(label, classes="path-label")
                            with Horizontal(classes="path-controls"):
                                yield Input(getattr(self.settings, key), id=key, compact=True, tooltip=label)
                                yield Button("Browse", id=f"browse-{key}", compact=True)
                    yield Label("Preferences", classes="heading", id="preferences-heading")
                    for key, label in CHECK_FIELDS.items():
                        yield Checkbox(label, getattr(self.settings, key), id=key, compact=True)
                with TabPane("Systems & Cores", id="systems-cores"):
                    yield self.systems
                with TabPane("Arcade", id="arcade"), VerticalScroll(id="arcade-scroll"):
                    yield self.arcade
                with TabPane("Appearance", id="appearance"), VerticalScroll(id="appearance-settings"):
                    yield Label("Theme", classes="heading")
                    yield Select(
                        [(label, key) for key, label in THEME_CHOICES.items()],
                        value=theme_choice(self.settings.theme), allow_blank=False,
                        compact=True, id="appearance-theme",
                    )
            yield Static(id="settings-error", markup=False)
            with Horizontal(classes="settings-actions"):
                yield Button("Save", variant="primary", id="save", compact=True)
                yield Button("Cancel", id="cancel", compact=True)

    def on_mount(self) -> None:
        self.query_one(Tabs).focus()

    def on_resize(self, event: events.Resize) -> None:
        self.set_class(event.size.width >= 60, "wide-paths")
        self.set_class(event.size.width >= 64, "wide-reference-tools")
        self.set_class(event.size.width >= 82, "wide")

    @on(TabbedContent.TabActivated)
    def sync_cores(self, event: TabbedContent.TabActivated) -> None:
        if event.pane.id != "systems-cores":
            return
        directory = self.query_one("#core_directory", Input).value.strip()
        if directory and "\x00" not in directory and directory != self.systems.settings.core_directory:
            self.systems.settings = replace(self.settings, core_directory=directory)
            self.systems.cores = installed_cores(self.systems.settings)
            self.systems.populate_cores()

    @on(Select.Changed, "#appearance-theme")
    def preview_theme(self, event: Select.Changed) -> None:
        if isinstance(event.value, str):
            self.app.preview_theme(event.value)

    @on(Button.Pressed, ".path-controls Button")
    def browse(self, event: Button.Pressed) -> None:
        field = event.button.id.removeprefix("browse-")
        form_input = self.query_one(f"#{field}", Input)

        def selected(path: Path | None) -> None:
            if path is not None:
                form_input.value = str(path)

        self.browse_path(PATH_FIELDS[field], form_input.value, field != "executable", selected)

    def browse_path(
        self, label: str, value: str, directory_only: bool, selected: Callable[[Path | None], None],
    ) -> None:
        self.app.push_screen(PathBrowser(label, value, directory_only), selected)

    @on(Button.Pressed, "#save")
    def save(self) -> None:
        paths = {key: self.query_one(f"#{key}", Input).value.strip() for key in PATH_FIELDS}
        for key, value in paths.items():
            if not value or "\x00" in value:
                self.query_one("#settings-tabs", TabbedContent).active = "general"
                self.query_one("#settings-error", Static).update(f"Enter a valid {PATH_FIELDS[key].lower()}.")
                self.call_after_refresh(self.query_one(f"#{key}", Input).focus)
                return
        flags = {key: self.query_one(f"#{key}", Checkbox).value for key in CHECK_FIELDS}
        reference_paths = {kind: self.arcade.chosen_path(kind) for kind in KINDS}
        if any("\x00" in path for path in reference_paths.values()):
            self.query_one("#settings-tabs", TabbedContent).active = "arcade"
            self.query_one("#settings-error", Static).update("Enter a valid arcade reference path.")
            return
        reference_settings = {f"{kind}_reference": path for kind, path in reference_paths.items()}
        changes = {kind: reference for kind, reference in self.arcade.changes.items()
                   if not reference_paths[kind]}
        theme = self.query_one("#appearance-theme", Select).value
        settings = replace(self.settings, **paths, **flags, **reference_settings, theme=theme)
        message = self.app.save_settings(settings, self.systems.preferences, changes)
        if message:
            self.query_one("#settings-error", Static).update(message)
        else:
            self.dismiss(None)

    @on(Button.Pressed, "#cancel")
    def cancel(self) -> None:
        self.action_cancel()

    def action_cancel(self) -> None:
        self.dismiss(None)
