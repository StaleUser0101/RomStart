import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from textual.widgets import Input, Select, TabbedContent

from ratui.app import RATui
from ratui.config import Settings, Store
from ratui.game_list import GameList
from ratui.library import Game
from ratui.settings import SettingsDialog
from ratui.theme import PRESETS, THEME_CHOICES, contrast_ratio, omarchy_theme, terminal_theme

DARK = '''mode = "dark"
background = "#202020"
foreground = "#eeeeee"
accent = "#aaccff"
muted = "#bbbbbb"
selection = "#383838"
'''
LIGHT = '''mode = "light"
background = "#f0f0f0"
foreground = "#303030"
accent = "#333399"
lighter_background = "#eaeaea"
muted = "#c0c0c0"
light_foreground = "#5c5f77"
selection = "#444444"
'''


def isolated_paths(test):
    root = Path(test.enterContext(tempfile.TemporaryDirectory()))
    test.enterContext(patch.dict(os.environ, {
        "XDG_CONFIG_HOME": str(root / "config"),
        "XDG_DATA_HOME": str(root / "data"),
        "XDG_STATE_HOME": str(root / "state"),
        "COLORFGBG": "",
    }))
    return root


def palette_path(root: Path, base: str = "state") -> Path:
    path = root / base / "omarchy/current/theme/colors.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


class ThemeSourceTests(unittest.TestCase):
    def test_detects_state_palette_then_falls_back_to_legacy_path(self):
        root = isolated_paths(self)
        state = palette_path(root)
        legacy = palette_path(root, "config")
        self.assertIsNone(omarchy_theme())
        legacy.write_text(DARK)
        state.write_text(LIGHT)
        theme = omarchy_theme()
        self.assertFalse(theme.dark)
        self.assertEqual(theme.accent, "#333399")
        self.assertEqual(theme.variables["text-muted"], "#5c5f77")
        self.assertEqual(theme.panel, theme.surface)
        state.write_text("invalid [")
        self.assertEqual(omarchy_theme().accent, "#aaccff")
        legacy.write_text(DARK.replace("#aaccff", "invalid color"))
        self.assertIsNone(omarchy_theme())
        self.assertEqual(terminal_theme(), "ansi-dark")
        with patch.dict(os.environ, {"COLORFGBG": "0;15"}):
            self.assertEqual(terminal_theme(), "ansi-light")

    def test_preset_roles_have_readable_contrast(self):
        self.assertEqual(len(THEME_CHOICES), 8)
        self.assertEqual({name for name, theme in PRESETS.items() if not theme.dark},
                         {"catppuccin-latte"})
        for key, theme in PRESETS.items():
            with self.subTest(theme=key):
                for background in (theme.background, theme.surface):
                    self.assertGreaterEqual(contrast_ratio(theme.foreground, background), 4.5)
                    self.assertGreaterEqual(contrast_ratio(theme.variables["text-muted"], background), 4.5)
                    self.assertGreaterEqual(contrast_ratio(theme.accent, background), 4.5)
                self.assertGreaterEqual(contrast_ratio(theme.foreground, theme.panel), 4.5)
                self.assertGreaterEqual(
                    contrast_ratio(theme.variables["button-color-foreground"], theme.accent), 4.5,
                )


class AppearanceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.root = isolated_paths(self)
        self.path = palette_path(self.root)
        self.path.write_text(DARK)
        self.store = Store()
        self.store.save_settings(Settings(scan_on_startup=False))
        self.enterContext(patch("ratui.app.installed_cores", return_value={}))

    async def test_automatic_reacts_to_live_replacement_and_terminal_fallback(self):
        app = RATui(self.store)
        async with app.run_test() as pilot:
            self.assertEqual(app.theme, "omarchy")
            self.assertTrue(app.current_theme.dark)
            self.path.write_text(LIGHT)
            await pilot.pause(2.2)
            self.assertFalse(app.current_theme.dark)
            self.assertEqual(app.current_theme.accent, "#333399")
            self.assertEqual(app.query_one("#brand").styles.color.hex.lower(), "#333399")
            self.path.write_text("invalid TOML")
            app.refresh_palette()
            await pilot.pause()
            self.assertEqual(app.theme, "ansi-dark")
            self.assertTrue(app.current_theme.ansi)

    async def test_preview_cancel_commit_and_restart_with_manual_override(self):
        app = RATui(self.store)
        app.games = [Game("nes", Path("/synthetic/Example.nes"), "Example")]
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.press("f2")
            tabs = app.screen.query_one("#settings-tabs", TabbedContent)
            await pilot.press("right", "right", "right")
            self.assertEqual(tabs.active, "appearance")
            select = app.screen.query_one("#appearance-theme", Select)
            self.assertEqual(select.value, "automatic")
            select.value = "catppuccin-latte"
            await pilot.pause()
            self.assertEqual(app.theme, "ratui-catppuccin-latte")
            self.assertFalse(app.current_theme.dark)
            self.assertEqual(self.store.load_settings().theme, "automatic")
            self.path.write_text(LIGHT)
            with patch("ratui.app.omarchy_theme", side_effect=AssertionError("manual mode reads Omarchy")):
                app.refresh_palette()
            self.assertEqual(app.theme, "ratui-catppuccin-latte")
            await pilot.click("#cancel")
            self.assertEqual(app.theme, "omarchy")
            self.assertEqual(app.current_theme.accent, "#333399")
            self.assertTrue(app.query_one("#games", GameList).has_focus)

            await pilot.press("f2")
            await pilot.click("#--content-tab-appearance")
            select = app.screen.query_one("#appearance-theme", Select)
            select.value = "nord"
            await pilot.pause()
            await pilot.click("#save")
            self.assertNotIsInstance(app.screen, SettingsDialog)
            self.assertEqual(self.store.load_settings().theme, "nord")
            self.assertEqual(app.theme, "ratui-nord")
            self.assertEqual(self.path.read_text(), LIGHT)

        restarted = RATui(self.store)
        async with restarted.run_test() as pilot:
            self.assertEqual(restarted.theme, "ratui-nord")
            restarted.open_settings("appearance")
            await pilot.pause()
            restarted.screen.query_one("#appearance-theme", Select).value = "terminal"
            await pilot.pause()
            self.assertEqual(restarted.theme, "ansi-dark")
            await pilot.press("escape")
            self.assertEqual(restarted.theme, "ratui-nord")

    async def test_small_terminal_keeps_appearance_and_save_visible(self):
        app = RATui(self.store)
        async with app.run_test(size=(48, 14)) as pilot:
            await pilot.press("f2")
            await pilot.click("#--content-tab-appearance")
            select = app.screen.query_one("#appearance-theme", Select)
            source = app.screen.query_one("#settings")
            self.assertLessEqual(select.region.right, source.region.right)
            self.assertLess(app.screen.query_one("#save").region.bottom, 15)
            self.assertLess(select.region.bottom, app.screen.query_one("#save").region.y)
            select.value = "catppuccin-latte"
            await pilot.pause()
            search = app.query_one("#search", Input)
            self.assertGreaterEqual(
                contrast_ratio(search.styles.color.hex, search.styles.background.hex), 4.5,
            )
