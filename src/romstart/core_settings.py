"""Per-system core preferences and package confirmation screens."""

from dataclasses import dataclass
from threading import Thread

from textual import on
from textual.app import ComposeResult, SuspendNotSupported
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.message import Message
from textual.screen import ModalScreen
from textual.widgets import Button, Checkbox, Label, OptionList, Select, Static
from textual.widgets.option_list import Option

from .config import Settings
from .core_install import Package, available_packages
from .library import SYSTEMS
from .retroarch import Core, compatible_cores, installed_cores
from .system_views import SystemList, SystemRow, system_label


class InstallConfirmation(ModalScreen[Package | None]):
    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(self, packages: list[Package]) -> None:
        super().__init__()
        self.packages = {package.target: package for package in packages}

    def compose(self) -> ComposeResult:
        with Vertical(id="install-dialog"):
            yield Label("Install a RetroArch core", classes="heading")
            yield Select(
                [(target, target) for target in self.packages],
                value=next(iter(self.packages)), allow_blank=False, id="install-package",
            )
            yield Static("Installation opens the terminal for sudo and pacman prompts.")
            with Horizontal(classes="dialog-buttons"):
                yield Button("Cancel", id="cancel-install")
                yield Button("Install", id="confirm-install", variant="primary")

    def on_mount(self) -> None:
        self.query_one("#cancel-install", Button).focus()

    def action_cancel(self) -> None:
        self.dismiss(None)

    @on(Button.Pressed, "#cancel-install")
    def cancel_install(self) -> None:
        self.action_cancel()

    @on(Button.Pressed, "#confirm-install")
    def confirm_install(self) -> None:
        target = self.query_one("#install-package", Select).value
        self.dismiss(self.packages.get(target))


@dataclass
class PackagesFound(Message):
    system: str
    directory: str
    packages: list[Package]


class SystemsSettings(Vertical):

    def __init__(
        self, settings: Settings, counts: dict[str, int], cores: dict[str, Core],
        preferences: dict[str, str], system: str | None = None,
    ) -> None:
        super().__init__(id="core-settings")
        self.settings = settings
        self.counts = counts
        self.cores = cores
        self.preferences = preferences.copy()
        self.system = system
        self.lookup_pending = False

    def compose(self) -> ComposeResult:
        yield Checkbox("Show all systems", id="show-all", compact=True,
                       value=self.system is not None and not self.counts.get(self.system))
        with Vertical(id="core-columns"):
            yield SystemList(id="core-systems")
            with VerticalScroll(id="core-controls", can_focus=False):
                yield Label("Default core", classes="heading")
                yield Select([], id="default-core", prompt="No compatible core installed", compact=True)
                yield Static(id="core-note", markup=False)
                yield Static(id="install-status", markup=False)
                yield Button("Install core…", id="find-packages", compact=True)

    def on_mount(self) -> None:
        self.populate_systems()

    def populate_systems(self) -> None:
        show_all = self.query_one("#show-all", Checkbox).value
        systems = [
            key for key in sorted(SYSTEMS, key=lambda key: (system_label(key).casefold(), key))
            if show_all or self.counts.get(key)
        ]
        options = self.query_one("#core-systems", OptionList)
        count_width = max(5, len(f"{max(self.counts.values(), default=0):,}"))
        with options.prevent(OptionList.OptionHighlighted):
            options.set_options(
                Option(SystemRow(system_label(key), f"{self.counts.get(key, 0):,}", count_width), id=key)
                for key in systems
            )
            self.system = self.system if self.system in systems else next(iter(systems), None)
            if self.system:
                options.highlighted = systems.index(self.system)
                options.scroll_to_highlight()
        self.populate_cores()

    def populate_cores(self) -> None:
        choices = compatible_cores(self.system, self.cores) if self.system else []
        dropdown = self.query_one("#default-core", Select)
        configured = self.preferences.get(self.system)
        installed = {core.id: core for core in choices}
        note = self.query_one("#core-note", Static)
        with dropdown.prevent(Select.Changed):
            dropdown.prompt = "Choose a default core" if choices else "No compatible core installed"
            dropdown.set_options([("Automatic", ""), *((core.name, core.id) for core in choices)] if choices else [])
            dropdown.disabled = not choices
            dropdown.value = configured if configured in installed else ("" if choices and not configured else Select.NULL)
        active = installed.get(configured) if configured else next(iter(choices), None)
        if configured and configured not in installed:
            note.update(f"Saved core {configured} is unavailable. Choose another or reinstall it.")
        elif active and active.extensions:
            note.update("Formats: " + ", ".join(active.extensions))
        elif not self.system:
            note.update("Enable Show all systems to configure a system.")
        else:
            note.update("")
        missing = self.system and any(core not in installed for core in SYSTEMS[self.system].cores)
        self.query_one("#find-packages", Button).disabled = not missing or self.lookup_pending

    @on(Checkbox.Changed, "#show-all")
    def toggle_systems(self) -> None:
        self.populate_systems()

    @on(OptionList.OptionHighlighted, "#core-systems")
    def choose_system(self, event: OptionList.OptionHighlighted) -> None:
        self.system = event.option_id
        if not self.lookup_pending:
            self.query_one("#install-status", Static).update("")
        self.populate_cores()

    @on(OptionList.OptionSelected, "#core-systems")
    def focus_core(self) -> None:
        dropdown = self.query_one("#default-core", Select)
        if dropdown.disabled:
            self.query_one("#find-packages", Button).focus()
        else:
            dropdown.focus()

    @on(Select.Changed, "#default-core")
    def choose_core(self, event: Select.Changed) -> None:
        if self.system is None or event.value is Select.NULL or event.value != event.select.value:
            return
        if event.value == "":
            self.preferences.pop(self.system, None)
        else:
            self.preferences[self.system] = event.value
        self.populate_cores()

    @on(Button.Pressed, "#find-packages")
    def find_packages(self) -> None:
        system = self.system
        if system is None or self.lookup_pending:
            return
        missing = [key for key in SYSTEMS[system].cores if key not in self.cores]
        self.lookup_pending = True
        self.populate_cores()
        self.query_one("#install-status", Static).update("Checking repositories…")
        directory = self.settings.core_directory

        def lookup() -> None:
            packages = available_packages(missing, directory)
            self.post_message(PackagesFound(system, directory, packages))

        Thread(target=lookup, name="romstart-package-lookup", daemon=True).start()

    @on(PackagesFound)
    def show_packages(self, event: PackagesFound) -> None:
        self.lookup_pending = False
        self.populate_cores()
        status = self.query_one("#install-status", Static)
        if (event.system != self.system or event.directory != self.settings.core_directory
                or not self.is_on_screen):
            status.update("")
            return
        if event.packages:
            status.update("")
            self.app.push_screen(InstallConfirmation(event.packages), self.install_package)
        else:
            status.update(
                "No verified native package. Use your package manager or RetroArch’s "
                "Core Downloader, then set the core directory in General."
            )

    def install_package(self, package: Package | None) -> None:
        status = self.query_one("#install-status", Static)
        if package is None:
            status.update("Installation canceled.")
            return
        try:
            returncode = self.app.run_in_terminal(package.install)
        except KeyboardInterrupt:
            status.update("Installation interrupted.")
            return
        except (OSError, SuspendNotSupported) as error:
            status.update(f"Could not start installation: {error}")
            return
        if returncode:
            status.update(f"Installation canceled or failed for {package.target} (exit {returncode}).")
            return
        self.cores = installed_cores(self.settings)
        if self.settings.core_directory == self.app.settings.core_directory:
            self.app.update_cores(self.cores)
        self.populate_cores()
        status.update(f"Installed {package.target}." if package.core in self.cores else
                      f"{package.target} completed, but its core library was not found.")
