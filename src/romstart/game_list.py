"""Scrollable game list that renders only the rows in view."""

from dataclasses import dataclass

from rich.segment import Segment
from rich.text import Text
from textual import events
from textual.binding import Binding
from textual.geometry import Region, Size
from textual.message import Message
from textual.reactive import reactive
from textual.scroll_view import ScrollView
from textual.strip import Strip
from textual.widgets import Static

from .library import Game
from .system_views import system_label


FAVORITE_WIDTH = 3


def format_columns(title: str, system: str | None, width: int, star: str = " ") -> Text:
    row = Text(f"{star:<{FAVORITE_WIDTH}}{title}", no_wrap=True)
    if system is None:
        row.truncate(width, overflow="ellipsis", pad=True)
    else:
        system_width = min(22, max(1, width // 3))
        title_width = max(0, width - system_width - 2)
        row.truncate(title_width, overflow="ellipsis", pad=True)
        label = Text(system, no_wrap=True)
        label.truncate(system_width, overflow="ellipsis")
        row.append(" " * max(0, width - row.cell_len - label.cell_len))
        row.append_text(label)
        row.truncate(width)
    return row


class GameColumns(Static):
    show_systems = reactive(True)

    def render(self) -> Text:
        return format_columns(
            "Game title", "System" if self.show_systems else None, self.content_size.width,
        )

    def on_resize(self) -> None:
        self.refresh()



class GameList(ScrollView, inherit_bindings=False):
    COMPONENT_CLASSES = {"game-list--highlighted"}
    BINDINGS = [
        Binding("up", "cursor_up", show=False),
        Binding("down", "cursor_down", show=False),
        Binding("pageup", "page_up", show=False),
        Binding("pagedown", "page_down", show=False),
        Binding("home", "first", show=False),
        Binding("end", "last", show=False),
        Binding("enter", "select", "Launch"),
    ]
    highlighted: reactive[int | None] = reactive(None, init=False)

    class Highlighted(Message):
        pass

    @dataclass
    class Activated(Message):
        game: Game

    @dataclass
    class FavoriteRequested(Message):
        game: Game

    def __init__(self, *, id: str) -> None:
        super().__init__(id=id)
        self.show_systems = True
        self.games: list[Game] = []
        self.favorites: set[str] = set()
        self.last_clicked: Game | None = None

    def set_games(
        self, games: list[Game], favorites: set[str], index: int | None, scroll: float = 0,
    ) -> None:
        self.games = games
        self.favorites = favorites
        self.last_clicked = None
        self.virtual_size = Size(0, len(games))
        self.scroll_to(y=scroll, animate=False, immediate=True)
        self.highlighted = index
        self.scroll_to_highlight()
        self.refresh()

    def render_line(self, y: int) -> Strip:
        width = self.scrollable_content_region.width
        index = self.scroll_offset.y + y
        if not 0 <= index < len(self.games):
            return Strip.blank(width, self.visual_style.rich_style)
        game = self.games[index]
        star = "★" if game.key in self.favorites else " "
        row = format_columns(game.name, system_label(game.system) if self.show_systems else None,
                             width, star)
        style = (self.get_visual_style("game-list--highlighted") if index == self.highlighted
                 else self.visual_style)
        return Strip([Segment(row.plain, style.rich_style)], width)

    def watch_highlighted(self) -> None:
        self.scroll_to_highlight()
        self.post_message(self.Highlighted())

    def scroll_to_highlight(self) -> None:
        if self.highlighted is not None:
            self.scroll_to_region(
                Region(0, self.highlighted, 1, 1), animate=False, x_axis=False, immediate=True,
            )

    def _move(self, index: int) -> None:
        if self.games:
            self.highlighted = min(len(self.games) - 1, max(0, index))

    def action_cursor_up(self) -> None:
        self._move((self.highlighted or 0) - 1)

    def action_cursor_down(self) -> None:
        self._move((self.highlighted if self.highlighted is not None else -1) + 1)

    def action_page_up(self) -> None:
        self._move((self.highlighted or 0) - self.scrollable_content_region.height)

    def action_page_down(self) -> None:
        self._move((self.highlighted or 0) + self.scrollable_content_region.height)

    def action_first(self) -> None:
        self._move(0)

    def action_last(self) -> None:
        self._move(len(self.games) - 1)

    def action_select(self) -> None:
        if self.highlighted is not None:
            self.post_message(self.Activated(self.games[self.highlighted]))

    def on_click(self, event: events.Click) -> None:
        viewport = self.scrollable_content_region
        if event.button != 1 or event.screen_offset not in viewport:
            return
        offset = event.screen_offset - viewport.offset
        index = self.scroll_offset.y + offset.y
        if 0 <= index < len(self.games):
            game = self.games[index]
            self.highlighted = index
            if offset.x < FAVORITE_WIDTH - 1:
                self.last_clicked = None
                if event.chain == 1:
                    self.post_message(self.FavoriteRequested(game))
            else:
                if event.chain == 2 and self.last_clicked == game:
                    self.action_select()
                self.last_clicked = game
