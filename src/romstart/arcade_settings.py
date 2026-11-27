"""Arcade reference settings and a paged editor."""

from dataclasses import dataclass, replace
from pathlib import Path
from threading import Thread

from rich.console import Console, ConsoleOptions, RenderResult
from rich.text import Text
from textual import on
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.message import Message
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, OptionList, Static
from textual.widgets.option_list import Option

from .arcade_dat import import_dat
from .arcade_references import (
    KINDS, Reference, bundled_reference, default_reference, load_reference, managed_path,
    reference_path, validate_entry,
)
from .config import Settings

PAGE_SIZE = 200


class ConfirmReference(ModalScreen[bool]):
    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(self, message: str) -> None:
        super().__init__()
        self.message = message

    def compose(self) -> ComposeResult:
        with Vertical(classes="reference-dialog"):
            yield Static(self.message, markup=False)
            with Horizontal(classes="settings-actions"):
                yield Button("Confirm", id="reference-confirm", compact=True, variant="primary")
                yield Button("Cancel", id="reference-decline", compact=True)

    def on_mount(self) -> None:
        self.query_one("#reference-decline").focus()

    @on(Button.Pressed)
    def confirm(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "reference-confirm")

    def action_cancel(self) -> None:
        self.dismiss(False)


class ReferenceEntry(ModalScreen[tuple[str, str] | None]):
    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(self, names: dict[str, str], key: str = "") -> None:
        super().__init__()
        self.names = names
        self.key = key

    def compose(self) -> ComposeResult:
        with Vertical(classes="reference-dialog"):
            yield Label("Edit display name" if self.key else "Add ROM name", classes="heading")
            yield Label("ROM basename")
            yield Input(self.key, disabled=bool(self.key), id="entry-key", compact=True)
            yield Label("Display name")
            yield Input(self.names.get(self.key, ""), id="entry-name", compact=True)
            yield Static(id="entry-error", markup=False)
            with Horizontal(classes="settings-actions"):
                yield Button("Apply", id="apply-entry", compact=True, variant="primary")
                yield Button("Cancel", id="cancel-entry", compact=True)

    def on_mount(self) -> None:
        self.query_one("#entry-name" if self.key else "#entry-key", Input).focus()

    @on(Input.Submitted)
    def submit(self) -> None:
        key = self.query_one("#entry-key", Input).value.strip()
        name = self.query_one("#entry-name", Input).value.strip()
        try:
            key, name = validate_entry(key, name)
            if not self.key and key in self.names:
                raise ValueError("That ROM basename already exists.")
        except ValueError as error:
            self.query_one("#entry-error", Static).update(str(error))
            return
        self.dismiss((key, name))

    @on(Button.Pressed, "#apply-entry")
    def apply(self) -> None:
        self.submit()

    @on(Button.Pressed, "#cancel-entry")
    def cancel(self) -> None:
        self.action_cancel()

    def action_cancel(self) -> None:
        self.dismiss(None)


@dataclass(frozen=True)
class ReferenceRow:
    key: str
    name: str

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> RenderResult:
        width = min(16, max(8, options.max_width - 10))
        row = Text(self.key, no_wrap=True)
        row.truncate(width, overflow="ellipsis", pad=True)
        name = Text(self.name)
        name.truncate(max(0, options.max_width - width - 2), overflow="ellipsis")
        row.append("  ")
        row.append_text(name)
        yield row


class ReferenceEditor(ModalScreen[Reference | None]):
    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(self, kind: str, reference: Reference, baseline: Reference) -> None:
        super().__init__()
        self.kind = kind
        self.reference = reference
        self.names = reference.names.copy()
        self.baseline = baseline.names
        self.page = 0
        self.index = []
        self.matches = []
        self.reindex()

    def compose(self) -> ComposeResult:
        with Vertical(id="reference-editor"):
            yield Label(f"{KINDS[self.kind]} reference editor", classes="heading")
            yield Input(placeholder="Search ROM basename or game name", id="reference-search", compact=True)
            yield Static(ReferenceRow("ROM basename", "Game display name"))
            yield OptionList(id="reference-rows", compact=True)
            with Horizontal(classes="reference-actions"):
                yield Static(id="reference-page", markup=False)
                yield Button("Previous", id="reference-prev", compact=True)
                yield Button("Next", id="reference-next", compact=True)
            with Horizontal(classes="reference-actions"):
                yield Button("Add", id="reference-add", compact=True)
                yield Button("Edit", id="reference-edit", compact=True)
                yield Button("Delete", id="reference-delete", compact=True)
            with Horizontal(classes="settings-actions"):
                yield Button("Use Changes", id="reference-use", compact=True, variant="primary")
                yield Button("Cancel", id="reference-cancel", compact=True)

    def on_mount(self) -> None:
        self.filter_rows()
        self.query_one("#reference-search", Input).focus()

    def reindex(self) -> None:
        self.index = [(key, self.names[key].casefold()) for key in sorted(self.names)]

    @on(Input.Changed, "#reference-search")
    def search_changed(self) -> None:
        self.filter_rows()

    def filter_rows(self, preferred: str | None = None) -> None:
        term = self.query_one("#reference-search", Input).value.strip().casefold()
        self.matches = [key for key, title in self.index if term in key or term in title]
        self.page = self.matches.index(preferred) // PAGE_SIZE if preferred in self.matches else 0
        self.render_page(preferred)

    def render_page(self, preferred: str | None = None) -> None:
        start = self.page * PAGE_SIZE
        ids = self.matches[start:start + PAGE_SIZE]
        options = self.query_one("#reference-rows", OptionList)
        options.set_options(Option(ReferenceRow(key, self.names[key]), id=key) for key in ids)
        if ids:
            options.highlighted = ids.index(preferred) if preferred in ids else 0
            options.scroll_to_highlight()
        self.query_one("#reference-page", Static).update(
            f"{start + 1:,}–{start + len(ids):,} of {len(self.matches):,}" if ids else "No matching entries"
        )
        self.query_one("#reference-prev", Button).disabled = self.page == 0
        self.query_one("#reference-next", Button).disabled = start + PAGE_SIZE >= len(self.matches)
        self.update_actions()

    @on(OptionList.OptionHighlighted, "#reference-rows")
    def update_actions(self) -> None:
        key = self.selected_key()
        self.query_one("#reference-edit", Button).disabled = key is None
        self.query_one("#reference-delete", Button).disabled = key is None or key in self.baseline

    def selected_key(self) -> str | None:
        option = self.query_one("#reference-rows", OptionList).highlighted_option
        return option.id if option is not None else None

    @on(Input.Submitted, "#reference-search")
    def focus_rows(self) -> None:
        self.query_one("#reference-rows", OptionList).focus()

    @on(Button.Pressed, "#reference-prev")
    def previous_page(self) -> None:
        self.page -= 1
        self.render_page()

    @on(Button.Pressed, "#reference-next")
    def next_page(self) -> None:
        self.page += 1
        self.render_page()

    @on(OptionList.OptionSelected, "#reference-rows")
    @on(Button.Pressed, "#reference-edit")
    def edit(self) -> None:
        key = self.selected_key()
        if key is not None:
            self.open_entry(key)

    @on(Button.Pressed, "#reference-add")
    def add(self) -> None:
        self.open_entry("")

    def open_entry(self, key: str) -> None:
        def applied(entry: tuple[str, str] | None) -> None:
            if entry is not None:
                self.names[entry[0]] = entry[1]
                self.reindex()
                self.filter_rows(entry[0])

        self.app.push_screen(ReferenceEntry(self.names, key), applied)

    @on(Button.Pressed, "#reference-delete")
    def delete(self) -> None:
        key = self.selected_key()
        if key is None or key in self.baseline:
            return

        def deleted(approved: bool) -> None:
            if approved:
                self.names.pop(key)
                self.reindex()
                self.filter_rows()

        self.app.push_screen(ConfirmReference(f"Delete the custom entry {key}?"), deleted)

    @on(Button.Pressed, "#reference-use")
    def use_changes(self) -> None:
        self.dismiss(Reference(self.names, self.reference.comments))

    @on(Button.Pressed, "#reference-cancel")
    def cancel(self) -> None:
        self.action_cancel()

    def action_cancel(self) -> None:
        self.dismiss(None)


@dataclass
class DatImported(Message):
    kind: str
    reference: Reference | None = None
    error: str = ""


class ArcadeSettings(Vertical):
    def __init__(self, settings: Settings, config: Path, references: dict[str, Reference]) -> None:
        super().__init__(id="arcade-settings")
        self.settings = settings
        self.config = config
        self.references = references.copy()
        self.changes: dict[str, Reference] = {}
        self.path_timers = {}
        self.importing: str | None = None
        self.import_messages: dict[str, str] = {}

    def compose(self) -> ComposeResult:
        for kind, label in KINDS.items():
            with Vertical(classes="reference-section"):
                yield Label(label, classes="heading")
                try:
                    path = str(reference_path(self.settings, self.config, kind))
                except (RuntimeError, ValueError):
                    path = getattr(self.settings, f"{kind}_reference")
                yield Input(path, id=f"{kind}-path", compact=True, tooltip=f"{label} reference file path")
                yield Static(id=f"{kind}-status", markup=False)
                with Vertical(classes="reference-tools"):
                    with Horizontal(classes="reference-actions"):
                        yield Button("Import DAT", id=f"{kind}-import", compact=True)
                        yield Button("Browse", id=f"{kind}-browse", compact=True)
                    with Horizontal(classes="reference-actions"):
                        yield Button("Edit", id=f"{kind}-edit", compact=True)
                        yield Button("Clear Reference", id=f"{kind}-clear", compact=True)

    def on_mount(self) -> None:
        self.refresh_status("fbneo")
        self.refresh_status("mame")

    def refresh_status(self, kind: str) -> None:
        reference = self.references[kind]
        count = len(reference.names)
        notice = self.import_messages.get(kind, "")
        prefix = "Imported " if notice == "Imported" else ""
        message = f"{prefix}{count:,} {'entry' if count == 1 else 'entries'}"
        if reference.problem:
            message += f" · {reference.problem}"
        elif reference.issues:
            message += f" · {reference.issues:,} malformed or duplicate lines skipped"
        elif not reference.names:
            message = "No reference imported. See README for DAT import instructions."
        elif not self.chosen_path(kind) and not managed_path(self.config, kind).exists():
            message += " · Default reference"
        if kind in self.changes:
            message += " · Pending Save"
        if self.importing == kind:
            message += " · Validating DAT…"
        elif notice and not prefix:
            message += f" · {notice}"
        self.query_one(f"#{kind}-status", Static).update(message)

    def chosen_path(self, kind: str) -> str:
        value = self.query_one(f"#{kind}-path", Input).value.strip()
        return "" if value == str(managed_path(self.config, kind)) else value

    def load_path(self, kind: str) -> None:
        if kind in self.changes and not self.chosen_path(kind):
            self.refresh_status(kind)
            return
        self.changes.pop(kind, None)
        self.references[kind] = load_reference(
            replace(self.settings, **{f"{kind}_reference": self.chosen_path(kind)}), self.config, kind
        )
        self.refresh_status(kind)

    @on(Input.Changed)
    def path_changed(self, event: Input.Changed) -> None:
        kind = event.input.id.removesuffix("-path")
        if kind in self.path_timers:
            self.path_timers[kind].stop()
        self.path_timers[kind] = self.set_timer(0.25, lambda: self.load_path(kind))

    @on(Input.Submitted)
    def path_submitted(self, event: Input.Submitted) -> None:
        self.load_path(event.input.id.removesuffix("-path"))

    @on(Button.Pressed, ".reference-actions Button")
    def action_button(self, event: Button.Pressed) -> None:
        kind, action = event.button.id.split("-")
        if action == "browse":
            field = self.query_one(f"#{kind}-path", Input)
            self.screen.browse_path(f"{KINDS[kind]} reference file", field.value, False,
                                    lambda path: self.use_path(kind, path))
        elif action == "import":
            self.screen.browse_path(f"Import {KINDS[kind]} DAT", str(Path.home()), False,
                                    lambda path: self.start_import(kind, path))
        elif action == "edit":
            self.edit(kind)
        else:
            self.clear_reference(kind)

    def use_path(self, kind: str, path: Path | None) -> None:
        if path is not None:
            self.import_messages.pop(kind, None)
            self.query_one(f"#{kind}-path", Input).value = str(path)
            self.load_path(kind)

    def stage(self, kind: str, reference: Reference) -> None:
        self.import_messages.pop(kind, None)
        self.changes[kind] = reference
        self.references[kind] = reference
        self.query_one(f"#{kind}-path", Input).value = str(managed_path(self.config, kind))
        self.refresh_status(kind)

    def start_import(self, kind: str, path: Path | None) -> None:
        if path is None or self.importing is not None:
            return
        destination = managed_path(self.config, kind)
        self.set_importing(kind)
        self.import_messages.pop(kind, None)
        self.refresh_status(kind)

        def convert() -> None:
            try:
                _, reference = import_dat(path, kind, destination)
            except ValueError as error:
                self.post_message(DatImported(kind, error=str(error)))
            else:
                self.post_message(DatImported(kind, reference=reference))

        Thread(target=convert, daemon=True, name="romstart-dat-import").start()

    def set_importing(self, kind: str | None) -> None:
        self.importing = kind
        for name in KINDS:
            self.query_one(f"#{name}-import", Button).disabled = kind is not None
        self.screen.query_one("#save", Button).disabled = kind is not None

    @on(DatImported)
    def finish_import(self, event: DatImported) -> None:
        kind = event.kind
        self.set_importing(None)
        if event.reference is None:
            self.import_messages[kind] = f"Import failed: {event.error}"
            self.refresh_status(kind)
            return
        reference = event.reference
        count = len(reference.names)
        count_label = f"{count:,} {'entry' if count == 1 else 'entries'}"

        def accepted(approved: bool) -> None:
            if approved:
                self.stage(kind, reference)
                self.import_messages[kind] = "Imported"
            else:
                self.import_messages[kind] = "Import canceled"
            self.refresh_status(kind)

        if kind in self.changes or managed_path(self.config, kind).exists() or self.chosen_path(kind):
            self.app.push_screen(ConfirmReference(
                f"Import {count_label} and replace the active {KINDS[kind]} reference on Save? "
                "The source file stays untouched."
            ), accepted)
        else:
            accepted(True)

    def edit(self, kind: str) -> None:
        self.load_path(kind)
        reference = self.references[kind]
        baseline = default_reference(self.config, kind)

        def edited(result: Reference | None) -> None:
            if result is None:
                return
            if self.chosen_path(kind) and managed_path(self.config, kind).exists():
                self.app.push_screen(ConfirmReference(
                    "Use these changes to replace RomStart’s existing local copy? "
                    "The external reference stays untouched."
                ), lambda approved: self.stage(kind, result) if approved else None)
            else:
                self.stage(kind, result)

        self.app.push_screen(ReferenceEditor(kind, reference, baseline), edited)

    def clear_reference(self, kind: str) -> None:
        self.load_path(kind)
        empty = bundled_reference(kind)

        def cleared(approved: bool) -> None:
            if approved:
                self.stage(kind, empty)

        if self.references[kind].names or managed_path(self.config, kind).exists():
            self.app.push_screen(ConfirmReference(
                f"Clear the {KINDS[kind]} reference? This empties RomStart’s local copy on Save. "
                "External files stay untouched."
            ), cleared)
        else:
            cleared(True)
