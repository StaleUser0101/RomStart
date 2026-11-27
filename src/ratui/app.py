"""Textual interface for browsing and launching the library."""

from collections import Counter
from collections.abc import Callable
from contextlib import ExitStack
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
from threading import Thread

from rich.text import Text
from textual import on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.message import Message
from textual.containers import Horizontal, Vertical
from textual.content import Content
from textual.screen import ModalScreen
from textual.widgets import Footer, Input, Label, OptionList, Static
from textual.widgets.option_list import Option

from .arcade_references import (
    Reference, load_references, managed_path, resolve_arcade_names, write_reference,
)
from .config import Settings, Store, atomic_write, read_toml
from .game_process import LaunchResult, run_game
from .launch_dialog import LaunchDialog
from .library import SYSTEMS, Game, ScanResult, scan
from .retroarch import Core, game_core, installed_cores
from .settings import SettingsDialog
from .system_views import SystemHeading, SystemList, SystemRow, system_label
from .theme import omarchy_theme

def application_version() -> str:
    project = read_toml(Path(__file__).resolve().parents[2] / "pyproject.toml").get("project")
    if isinstance(project, dict) and project.get("name") == "ratui":
        return project["version"]
    return version("ratui")


class Brand(Static):
    COMPONENT_CLASSES = {"brand--version"}


@dataclass
class LibraryScanned(Message):
    generation: int
    result: ScanResult
    cores: dict[str, Core]


class GameStarted(Message):
    pass


@dataclass
class GameFinished(Message):
    game: Game
    core_name: str
    result: LaunchResult


class RATui(App[None]):
    TITLE = "RATui"
    CSS_PATH = "ratui.tcss"
    BINDINGS = [
        Binding("left,right", "switch_panel", show=False),
        Binding("/", "search", "Search"),
        Binding("f", "favorite", "Favorite"),
        Binding("f2", "settings", "Settings"),
        Binding("f5", "rescan", "Rescan"),
        Binding("escape", "back", show=False),
        Binding("q", "quit", "Quit"),
    ]

    def __init__(self, store: Store | None = None) -> None:
        super().__init__()
        self.store = store or Store()
        self.settings = self.store.load_settings()
        self.references = load_references(self.settings, self.store.config)
        self.favorites = set(self.store.load_state("favorites.json"))
        self.recent = self.store.load_state("recent.json")
        self.remembered = self.store.load_state("selection.json") if self.settings.remember_selection else []
        self.category = self.remembered[0] if self.remembered else "@all"
        self.games: list[Game] = []
        self.visible_games: list[Game] = []
        self.cores: dict[str, Core] = {}
        self.core_preferences = self.store.load_core_preferences()
        self.scanning = False
        self.scan_generation = 0
        self.palette = None
        self.library_status = ""
        self.game_status = ""

    def compose(self) -> ComposeResult:
        brand = Content.assemble("RATui ", (f"v{application_version()}", ".brand--version"))
        yield Brand(brand, id="brand", classes="heading")
        with Horizontal(id="library"):
            with Vertical(id="sidebar"):
                yield Label("Library", classes="heading")
                yield SystemList(id="systems")
            with Vertical(id="main"):
                yield SystemHeading(id="title", classes="heading", markup=False)
                yield Input(placeholder="Search games", id="search")
                yield OptionList(id="games")
                yield Static(id="detail", markup=False)
        yield Static(id="status", markup=False)
        yield Footer()

    def on_mount(self) -> None:
        self.refresh_palette()
        self.set_interval(2, self.refresh_palette)
        self.query_one("#games", OptionList).focus()
        self.populate()
        if self.settings.scan_on_startup:
            self.action_rescan()
        else:
            self.update_cores(installed_cores(self.settings))

    def refresh_palette(self) -> None:
        palette = omarchy_theme()
        if palette != self.palette or self.theme == "textual-dark":
            self.palette = palette
            if palette is not None:
                self.register_theme(palette)
            target = palette.name if palette else "ansi-dark"
            # Reapply variables when the palette changes under the same name.
            if self.theme == target and palette is not None:
                self.theme = "ansi-dark"
            self.theme = target

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if isinstance(self.screen, ModalScreen):
            return False
        if isinstance(self.focused, Input) and action in {"switch_panel", "search", "favorite", "quit"}:
            return False
        return True

    def status(self, message: str) -> None:
        self.library_status = message
        self.refresh_status()

    def refresh_status(self) -> None:
        self.query_one("#status", Static).update(self.game_status or self.library_status)

    def persist(self, filename: str, values: list[str]) -> None:
        try:
            self.store.save_state(filename, values)
        except OSError as error:
            self.notify(f"Could not save RATui state: {error}", severity="error")

    def action_rescan(self) -> None:
        self.status("Scanning ROM library…")
        self.scanning = True
        self.scan_generation += 1
        settings = self.settings
        generation = self.scan_generation

        def discover() -> None:
            result = scan(Path(settings.rom_directory))
            cores = installed_cores(settings)
            self.post_message(LibraryScanned(generation, result, cores))

        Thread(target=discover, daemon=True, name="ratui-library-scan").start()

    @on(LibraryScanned)
    def accept_scan(self, event: LibraryScanned) -> None:
        if event.generation != self.scan_generation:
            return
        result = event.result
        self.scanning = False
        selected = self.selected
        self.cores = event.cores
        self.games = resolve_arcade_names(result.games, self.cores, self.core_preferences, self.references)
        self.populate(selected.key if selected else None)
        message = f"{len(self.games):,} games scanned"
        if result.inaccessible:
            message += f"  ·  {result.inaccessible} location(s) unavailable"
        self.status(message)

    @property
    def selected(self) -> Game | None:
        index = self.query_one("#games", OptionList).highlighted
        return self.visible_games[index] if index is not None and index < len(self.visible_games) else None

    def populate(self, preferred: str | None = None) -> None:
        counts = Counter(game.system for game in self.games)
        keys = {game.key for game in self.games}
        self.categories = {
            "@all": ("All Games", len(self.games)),
            "@favorites": ("Favorites", len(keys & self.favorites)),
            "@recent": ("Recently Played", len(keys.intersection(self.recent))),
        }
        for key in sorted(SYSTEMS, key=lambda key: (system_label(key).casefold(), key)):
            if counts[key] or not self.settings.hide_empty:
                self.categories[key] = (system_label(key), counts[key])
        active = self.category if self.category in self.categories else "@all"
        options = self.query_one("#systems", OptionList)
        count_width = max(5, len(f"{len(self.games):,}"))
        with options.prevent(OptionList.OptionHighlighted):
            options.set_options(
                Option(SystemRow(name, f"{count:,}", count_width), id=key)
                for key, (name, count) in self.categories.items()
            )
            options.highlighted = list(self.categories).index(active)
            options.scroll_to_highlight()
        self.show_games(preferred, active)

    def show_games(self, preferred: str | None = None, category: str | None = None) -> None:
        category = category or (self.category if self.category in self.categories else "@all")
        term = self.query_one("#search", Input).value.strip().casefold()
        games = self.games
        if category == "@favorites":
            games = [game for game in games if game.key in self.favorites]
        elif category == "@recent":
            games = [game for game in games if game.key in self.recent]
        elif category != "@all":
            games = [game for game in games if game.system == category]
        self.visible_games = [game for game in games if term in game.name.casefold()]
        name, total = self.categories[category]
        count = f"{len(self.visible_games):,} / {total:,}" if term else f"{total:,}"
        full_name = SYSTEMS[category].name if category in SYSTEMS else name
        self.query_one("#title", SystemHeading).update_system(name, count, full_name)
        options = self.query_one("#games", OptionList)
        options.set_options(
            Option(Text(("★  " if game.key in self.favorites else "   ") + game.name))
            for game in self.visible_games
        )
        if self.visible_games:
            if preferred is None and len(self.remembered) == 2:
                preferred = self.remembered[1]
            options.highlighted = next(
                (index for index, game in enumerate(self.visible_games) if game.key == preferred), 0
            )
            options.scroll_to_highlight()
        self.show_detail()

    def show_detail(self) -> None:
        game = self.selected
        detail = "No games to display"
        if game:
            core = game_core(game.system, self.cores, self.core_preferences)
            if core:
                name = core.name
            elif game.system in self.core_preferences:
                name = "Configured core unavailable"
            else:
                name = "No compatible core"
            detail = f"{game.path.name}  ·  {name}"
        self.query_one("#detail", Static).update(detail)

    @on(OptionList.OptionHighlighted, "#systems")
    def system_highlighted(self, event: OptionList.OptionHighlighted) -> None:
        if (
            event.option_list.has_focus and event.option_id is not None
            and event.option_id != self.category
        ):
            self.remembered = []
            self.category = event.option_id
            self.show_games()

    @on(OptionList.OptionSelected, "#systems")
    def system_selected(self, event: OptionList.OptionSelected) -> None:
        self.remembered = []
        self.category = event.option_id or "@all"
        self.show_games()
        self.query_one("#games", OptionList).focus()

    @on(OptionList.OptionHighlighted, "#games")
    def game_highlighted(self) -> None:
        self.show_detail()

    @on(Input.Changed, "#search")
    def search_changed(self) -> None:
        selected = self.selected
        self.show_games(selected.key if selected else None)

    @on(Input.Submitted, "#search")
    def search_submitted(self) -> None:
        self.query_one("#games", OptionList).focus()

    def run_in_terminal(self, process: Callable[[], int]) -> int:
        if self.game_status:
            raise OSError("Close RetroArch before installing cores.")
        failure: OSError | KeyboardInterrupt
        with self.suspend():
            try:
                return process()
            except (OSError, KeyboardInterrupt) as error:
                # Exit the suspension normally so Textual restores the terminal.
                failure = error
        raise failure

    @on(OptionList.OptionSelected, "#games")
    def launch_selected(self) -> None:
        game = self.selected
        if game is None or self.scanning or self.game_status:
            return
        settings = self.settings
        core = game_core(game.system, self.cores, self.core_preferences)
        core_name = core.name if core else self.core_preferences.get(game.system, "No compatible core")
        self.game_status = "Launching RetroArch…"
        self.refresh_status()

        def launch() -> None:
            result = run_game(settings, game, core, lambda: self.post_message(GameStarted()))
            self.post_message(GameFinished(game, core_name, result))

        Thread(target=launch, daemon=True, name="ratui-retroarch").start()

    @on(GameStarted)
    def game_started(self) -> None:
        self.game_status = "Game running in RetroArch"
        self.refresh_status()

    @on(GameFinished)
    def game_finished(self, event: GameFinished) -> None:
        self.game_status = ""
        self.refresh_status()
        game = event.game
        if event.result.explanation:
            def on_close(configure: bool) -> None:
                if configure:
                    self.open_core_settings(game.system)

            self.push_screen(LaunchDialog(game.name, event.core_name, event.result), on_close)
            return
        previous_recent = set(self.recent)
        self.recent = [game.key] + [key for key in self.recent if key != game.key][:99]
        self.persist("recent.json", self.recent)
        name, previous = self.categories["@recent"]
        count = len({item.key for item in self.games}.intersection(self.recent))
        if count != previous:
            self.categories["@recent"] = (name, count)
            width = max(5, len(f"{len(self.games):,}"))
            self.query_one("#systems", OptionList).replace_option_prompt(
                "@recent", SystemRow(name, f"{count:,}", width)
            )
        if self.category == "@recent" and set(self.recent) != previous_recent:
            options = self.query_one("#games", OptionList)
            selected, scroll = self.selected, options.scroll_y
            self.show_games(selected.key if selected else None)
            self.call_after_refresh(options.scroll_to, y=scroll, animate=False, immediate=True)

    def action_switch_panel(self) -> None:
        target = "#systems" if getattr(self.focused, "id", None) == "games" else "#games"
        self.query_one(target, OptionList).focus()

    def action_search(self) -> None:
        self.query_one("#search", Input).focus()

    def action_back(self) -> None:
        search = self.query_one("#search", Input)
        if search.value:
            search.value = ""
        self.query_one("#games", OptionList).focus()

    def action_favorite(self) -> None:
        game = self.selected
        if game:
            self.favorites.symmetric_difference_update({game.key})
            self.persist("favorites.json", sorted(self.favorites))
            self.populate(game.key)

    def update_cores(self, cores: dict[str, Core]) -> None:
        self.cores = cores
        resolved = resolve_arcade_names(self.games, self.cores, self.core_preferences, self.references)
        if resolved != self.games:
            selected = self.selected
            self.games = resolved
            self.populate(selected.key if selected else None)
        else:
            self.show_detail()

    def open_settings(self, initial: str, system: str | None = None) -> None:
        self.references = load_references(self.settings, self.store.config)
        self.update_cores(installed_cores(self.settings))
        self.push_screen(SettingsDialog(
            self.settings, Counter(game.system for game in self.games), self.cores,
            self.core_preferences, self.store.config, self.references, initial=initial, system=system,
        ))

    def open_core_settings(self, system: str | None = None) -> None:
        self.open_settings("systems-cores", system)

    def action_settings(self) -> None:
        self.open_settings("general")

    def save_settings(
        self, settings: Settings, preferences: dict[str, str], changes: dict[str, Reference],
    ) -> str | None:
        try:
            with ExitStack() as undo:
                for kind, reference in changes.items():
                    path = managed_path(self.store.config, kind)
                    try:
                        previous = path.read_bytes()
                    except FileNotFoundError:
                        previous = None
                    write_reference(path, reference)
                    if previous is None:
                        undo.callback(path.unlink, missing_ok=True)
                    else:
                        undo.callback(atomic_write, path, previous)
                if preferences != self.core_preferences:
                    self.store.save_core_preferences(preferences)
                    undo.callback(self.store.save_core_preferences, self.core_preferences)
                if settings != self.settings:
                    self.store.save_settings(settings)
                undo.pop_all()
        except OSError as error:
            return f"Could not save settings: {error}"
        rescan = (settings.rom_directory, settings.core_directory) != (
            self.settings.rom_directory, self.settings.core_directory
        )
        clear_selection = self.settings.remember_selection and not settings.remember_selection
        self.settings = settings
        self.core_preferences = preferences
        if clear_selection:
            self.remembered = []
            self.persist("selection.json", [])
        selected = self.selected
        self.references = load_references(settings, self.store.config)
        if rescan:
            self.cores = installed_cores(settings)
        self.games = resolve_arcade_names(self.games, self.cores, self.core_preferences, self.references)
        self.populate(selected.key if selected else None)
        if rescan:
            self.action_rescan()
        return None

    def action_quit(self) -> None:
        if self.game_status:
            self.notify("Close RetroArch before quitting RATui.")
            return
        if self.settings.remember_selection:
            game = self.selected
            selection = [self.category, game.key] if game else self.remembered
            self.persist("selection.json", selection)
        self.exit()


def main() -> None:
    RATui().run()
