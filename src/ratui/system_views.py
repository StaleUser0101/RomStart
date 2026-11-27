"""Display names and shared rendering for the system navigation lists."""

from dataclasses import dataclass

from rich.cells import cell_len
from rich.console import Console, ConsoleOptions, RenderResult
from rich.text import Text
from textual import events
from textual.widgets import OptionList, Static

from .library import SYSTEMS

SHORT_NAMES = {
    "3do": "3DO",
    "arduboy": "Arduboy",
    "atari7800": "Atari 7800",
    "atomiswave": "Sammy Atomiswave",
    "bbcmicro": "BBC Micro",
    "colecovision": "ColecoVision",
    "daphne": "Daphne",
    "famicom": "Famicom",
    "fds": "Famicom Disk System",
    "gamecom": "Tiger Game.com",
    "gb": "Game Boy",
    "gba": "Game Boy Advance",
    "gbc": "Game Boy Color",
    "intellivision": "Intellivision",
    "j2me": "Java ME (J2ME)",
    "lowresnx": "LowRes NX",
    "mame": "MAME",
    "mess": "MESS",
    "nes": "NES",
    "ngpc": "Neo Geo Pocket Color",
    "pico8": "PICO-8",
    "psp": "PlayStation Portable",
    "scv": "Super Cassette Vision",
    "sfc": "Super Famicom",
    "snes": "SNES",
    "snesna": "SNES (North America)",
    "stv": "Sega ST-V",
    "tic80": "TIC-80",
    "triforce": "Triforce",
    "uzebox": "Uzebox",
    "vircon32": "Vircon32",
    "wasm4": "WASM-4",
}


def system_label(key: str) -> str:
    return SHORT_NAMES.get(key, SYSTEMS[key].name)


@dataclass(frozen=True)
class SystemRow:
    name: str
    count: str
    count_width: int

    def name_width(self, width: int) -> int:
        return max(0, width - self.count_width - 2)

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> RenderResult:
        row = Text(self.name, no_wrap=True)
        row.truncate(self.name_width(options.max_width), overflow="ellipsis", pad=True)
        row.append(self.count.rjust(options.max_width - row.cell_len))
        yield row


class SystemList(OptionList):
    def on_mouse_move(self, event: events.MouseMove) -> None:
        index = event.style.meta.get("option")
        tooltip = None
        if index is not None and 0 <= index < self.option_count:
            option = self.get_option_at_index(index)
            row = option.prompt
            padding = self.get_component_styles("option-list--option").padding
            width = self.scrollable_content_region.width - padding.left - padding.right
            if isinstance(row, SystemRow) and cell_len(row.name) > row.name_width(width):
                system = SYSTEMS.get(option.id)
                tooltip = Text(system.name if system else row.name)
        self.tooltip = tooltip

    def on_resize(self) -> None:
        self.tooltip = None


class SystemHeading(Static):
    system_title: tuple[str, str, str] | None = None

    def update_system(self, name: str, count: str, full_name: str) -> None:
        self.system_title = name, count, full_name
        self.fit_title()

    def on_resize(self) -> None:
        self.fit_title()

    def fit_title(self) -> None:
        if self.system_title is None:
            return
        name, count, full_name = self.system_title
        suffix = f"  ·  {count}"
        width = self.content_size.width - cell_len(suffix)
        label = Text(name)
        label.truncate(max(0, width), overflow="ellipsis")
        self.update(f"{label}{suffix}" if label else count, layout=False)
        self.tooltip = Text(full_name) if cell_len(name) > width else None
