import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from textual.widgets import Button, Input, Select, TabbedContent

from romstart.app import RomStart
from romstart.config import Settings, Store
from romstart.theme import contrast_ratio, omarchy_theme, terminal_theme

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

    def test_live_palette_roles_have_readable_contrast(self):
        path = palette_path(isolated_paths(self))
        for palette in (DARK, LIGHT):
            path.write_text(palette)
            theme = omarchy_theme()
            with self.subTest(dark=theme.dark):
                for background in (theme.background, theme.surface):
                    self.assertGreaterEqual(contrast_ratio(theme.foreground, background), 4.5)
                    self.assertGreaterEqual(contrast_ratio(theme.variables["text-muted"], background), 4.5)
                    self.assertGreaterEqual(contrast_ratio(theme.accent, background), 4.5)
                self.assertGreaterEqual(contrast_ratio(theme.foreground, theme.panel), 4.5)
                self.assertGreaterEqual(
                    contrast_ratio(theme.variables["button-color-foreground"], theme.accent), 4.5,
                )


class AutomaticThemeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.root = isolated_paths(self)
        self.path = palette_path(self.root)
        self.path.write_text(DARK)
        self.store = Store()
        self.store.save_settings(Settings(scan_on_startup=False))
        self.enterContext(patch("romstart.app.installed_cores", return_value={}))

    async def test_automatic_reacts_to_live_replacement_and_terminal_fallback(self):
        app = RomStart(self.store)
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

    async def test_settings_controls_follow_light_and_dark_palettes(self):
        app = RomStart(self.store)
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.press("f2")
            screen = app.screen
            save = screen.query_one("#save", Button)
            cancel = screen.query_one("#cancel", Button)
            field = screen.query_one("#rom_directory", Input)
            tab = screen.query_one("#--content-tab-general")
            inactive = screen.query_one("#--content-tab-arcade")
            self.assertFalse(screen.query_one("#settings-tabs Underline").display)
            for palette in (DARK, LIGHT):
                self.path.write_text(palette)
                app.refresh_palette()
                await pilot.pause()
                self.assertGreaterEqual(
                    contrast_ratio(save.styles.color.hex, save.styles.background.hex), 4.5,
                )
                self.assertNotEqual(save.styles.background, cancel.styles.background)
                self.assertEqual(tab.styles.background.hex.lower(), app.current_theme.accent)
                self.assertNotEqual(tab.styles.background, inactive.styles.background)
                self.assertGreaterEqual(
                    contrast_ratio(tab.styles.color.hex, tab.styles.background.hex), 4.5,
                )
                field.blur()
                await pilot.pause()
                unfocused = field.styles.background_tint
                field.focus()
                await pilot.pause()
                self.assertNotEqual(field.styles.background_tint, unfocused)

            await pilot.click("#--content-tab-systems-cores")
            dropdown = screen.query_one("#default-core", Select)
            self.assertTrue(dropdown.disabled)
            self.assertIn("dim", str(dropdown.query_one("SelectCurrent").styles.text_style))
            arrow = dropdown.query_one(".down-arrow")
            disabled_color = arrow.styles.color
            dropdown.set_options([("Example core", "core")])
            dropdown.disabled = False
            await pilot.pause()
            self.assertNotEqual(arrow.styles.color, disabled_color)
            await pilot.click(dropdown)
            menu = dropdown.query_one("SelectOverlay")
            self.assertTrue(menu.display)
            self.assertEqual(menu.styles.border_top[0], "solid")
            await pilot.press("escape")
            await pilot.click("#--content-tab-arcade")
            self.assertEqual(screen.query_one("#settings-tabs", TabbedContent).active, "arcade")
            self.assertGreater(screen.query_one("#fbneo-import", Button).styles.background_tint.a, 0)

    async def test_legacy_manual_theme_is_ignored_and_removed_on_save(self):
        config = self.store.config / "config.toml"
        config.write_text(config.read_text() + 'theme = "catppuccin-latte"\n')
        app = RomStart(self.store)
        async with app.run_test(size=(48, 14)) as pilot:
            self.assertEqual(app.theme, "omarchy")
            await pilot.press("f2")
            tabs = app.screen.query_one("#settings-tabs", TabbedContent)
            self.assertEqual(tabs.tab_count, 3)
            self.assertEqual(tabs.active, "general")
            roms = app.screen.query_one("#rom_directory", Input).value
            await pilot.click("#cancel")
            self.assertIn("theme =", config.read_text())
            await pilot.press("f2")
            self.assertEqual(app.screen.query_one("#rom_directory", Input).value, roms)
            await pilot.click("#save")
            self.assertNotIn("theme =", config.read_text())
            self.assertFalse(self.store.load_settings().scan_on_startup)
