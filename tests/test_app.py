import tempfile
import tomllib
import unittest
from pathlib import Path
from contextlib import nullcontext
from threading import Event
from unittest.mock import patch

from textual.widgets import Checkbox, Input, OptionList, Select, Static, TabbedContent
from textual.widgets.select import InvalidSelectValueError

from romstart.app import RomStart
from romstart.config import Settings, Store
from romstart.core_install import Package
from romstart.core_settings import InstallConfirmation
from romstart.game_list import GameColumns, GameList
from romstart.game_process import LaunchResult
from romstart.launch_dialog import LaunchDialog
from romstart.library import SYSTEMS, Game
from romstart.retroarch import Core
from romstart.settings import PathBrowser, SettingsDialog


class AppTests(unittest.IsolatedAsyncioTestCase):
    async def test_sidebar_counts_align_at_multiple_terminal_widths(self):
        store = Store()
        self.enterContext(patch.object(store, "load_settings", return_value=Settings(
            scan_on_startup=False, remember_selection=False,
        )))
        self.enterContext(patch.object(store, "load_state", return_value=[]))
        app = RomStart(store)
        app.games = [Game("nes", Path(f"/synthetic/{index}.nes"), "Quest")
                     for index in range(1234)]
        app.favorites = {game.key for game in app.games[:12]}
        app.recent = [app.games[0].key]

        async with app.run_test(size=(110, 24)) as pilot:
            with (Path(__file__).resolve().parents[1] / "pyproject.toml").open("rb") as metadata:
                version = tomllib.load(metadata)["project"]["version"]
            header = app.query_one("#brand", Static)
            self.assertEqual(str(header.content), f"RomStart v{version}")
            self.assertEqual(header.size.height, 1)
            self.assertEqual(header.visual.spans[0].style, ".brand--version")
            systems = app.query_one("#systems", OptionList)
            await pilot.press("left")
            widths = []
            for terminal_width in (110, 52):
                await pilot.resize_terminal(terminal_width, 24)
                await pilot.pause()
                rows = [systems.render_line(index) for index in (0, 1, 2, 5)]
                widths.append(rows[0].cell_length)
                for row, count in zip(rows, ("1,234", "12", "1", "1,234"), strict=True):
                    label, actual = row.text.rstrip().rsplit(" ", 1)
                    self.assertEqual(actual, count)
                    self.assertTrue(label.endswith(" "))
                    self.assertEqual(len(row.text.rstrip()), len(rows[0].text.rstrip()))
                if terminal_width == 52:
                    self.assertIn("…", rows[2].text)
                    self.assertTrue(rows[3].text.startswith("NES "))
                highlight = {segment.style.bgcolor for segment in rows[0] if segment.text}
                self.assertEqual(len(highlight), 1)
                self.assertNotIn(None, highlight)
            self.assertGreater(widths[0], widths[1])
            sidebar_width = systems.size.width
            await pilot.click("#systems", offset=(len(rows[3].text.rstrip()) - 1, 5))
            self.assertEqual(app.category, "nes")
            self.assertEqual(systems.size.width, sidebar_width)

    async def test_library_columns_totals_and_game_details(self):
        store = Store()
        self.enterContext(patch.object(store, "load_settings", return_value=Settings(scan_on_startup=False)))
        self.enterContext(patch.object(store, "load_state", return_value=[]))
        self.enterContext(patch.object(store, "load_core_preferences", return_value={}))
        self.enterContext(patch("romstart.app.installed_cores", return_value={}))
        app = RomStart(store)
        app.games = [Game("nes", Path(f"/synthetic/Example ({index}).nes"), "Example Quest")
                     for index in range(30)]
        app.games.append(Game("scv", Path("/synthetic/Synthetic.zip"), "Synthetic"))
        app.favorites = {app.games[0].key}
        app.recent = [app.games[-1].key]

        async with app.run_test(size=(80, 24)) as pilot:
            games = app.query_one("#games", GameList)
            columns = app.query_one("#game-columns", GameColumns)
            self.assertEqual(str(app.query_one("#library-totals", Static).content), "31 games  ·  2 systems")
            self.assertEqual(app.screen.active_bindings["enter"].binding.description, "Launch")
            for width in (80, 48):
                await pilot.resize_terminal(width, 24)
                heading = columns.render()
                row = games.render_line(0)
                self.assertTrue(heading.plain.endswith("System"))
                self.assertTrue(row.text.endswith("NES"))
                self.assertEqual(heading.cell_len, row.cell_length)
                self.assertTrue(row.text.startswith("★  Example"))
            self.assertTrue(games.render_line(1).text.startswith("   "))
            detail = app.query_one("#detail", Static)
            self.assertEqual(detail.region.width, app.query_one("#main").region.width)
            self.assertEqual(detail.styles.border_top, app.query_one("#sidebar").styles.border_right)
            detail_region = detail.region
            await pilot.press("end")
            self.assertGreater(games.scroll_y, 0)
            self.assertEqual(detail.region, detail_region)
            await pilot.press("home")
            self.assertEqual(str(detail.content), "Example Quest  ·  NES\nCore  No compatible core\nROM   Example (0).nes")

            await pilot.press("left", "down")
            self.assertEqual(app.category, "@favorites")
            self.assertTrue(columns.render().plain.endswith("System"))
            await pilot.press("down")
            self.assertEqual(app.category, "@recent")
            self.assertTrue(columns.render().plain.endswith("System"))
            await pilot.press("down", "enter")
            self.assertEqual(app.category, "nes")
            self.assertNotIn("System", columns.render().plain)
            self.assertEqual(games.render_line(0).text.strip(), "★  Example Quest")

    async def test_system_labels_and_tooltips_follow_available_width(self):
        store = Store()
        self.enterContext(patch.object(store, "load_settings", return_value=Settings(
            scan_on_startup=False, remember_selection=False,
        )))
        self.enterContext(patch.object(store, "load_state", return_value=[]))
        self.enterContext(patch.object(store, "load_core_preferences", return_value={}))
        self.enterContext(patch("romstart.app.installed_cores", return_value={}))
        app = RomStart(store)
        app.games = [Game("scv", Path("/synthetic/Quest.zip"), "Quest")]
        full_name = SYSTEMS["scv"].name

        async with app.run_test(size=(110, 24), tooltips=True) as pilot:
            sidebar = app.query_one("#systems", OptionList)
            self.assertIn("Super Cassette Vision", sidebar.render_line(5).text)
            await pilot.click("#systems", offset=(0, 5))
            self.assertEqual(app.category, "scv")
            title = app.query_one("#title", Static)
            self.assertEqual(str(title.content), "Super Cassette Vision  ·  1")

            await pilot.resize_terminal(36, 24)
            await pilot.hover("#systems", offset=(0, 5))
            self.assertIn("…", sidebar.render_line(5).text)
            self.assertEqual(str(sidebar.tooltip), full_name)
            self.assertTrue(str(title.content).endswith("  ·  1"))
            self.assertEqual(str(title.tooltip), full_name)

            await pilot.resize_terminal(110, 24)
            app.open_core_settings()
            await pilot.pause()
            systems = app.screen.query_one("#core-systems", OptionList)
            dropdown = app.screen.query_one("#default-core", Select)
            self.assertIn("Super Cassette Vision", systems.render_line(0).text)
            self.assertLessEqual(systems.region.right, dropdown.region.x)
            await pilot.resize_terminal(28, 24)
            await pilot.pause()
            self.assertLessEqual(systems.region.bottom, dropdown.region.y)
            row = systems.render_line(0).text.rstrip()
            self.assertIn("…", row)
            self.assertTrue(row.endswith("  1"))
            content = systems.content_region
            await pilot.hover(systems, offset=(content.x - systems.region.x, content.y - systems.region.y))
            self.assertEqual(str(systems.tooltip), full_name)
            await pilot.pause(0.6)
            tooltip = app.screen.query_one("#textual-tooltip", Static)
            self.assertTrue(tooltip.display)
            self.assertEqual(str(tooltip.content), full_name)

    async def test_scan_navigation_search_favorites_and_settings(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        root = Path(directory)
        self.enterContext(patch.dict("os.environ", {
            "XDG_CONFIG_HOME": str(root / "config"),
            "XDG_DATA_HOME": str(root / "data"),
        }))
        roms = root / "roms"
        for filename in ("nes/Quest.nes", "snes/Fable.sfc"):
            path = roms / filename
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        store = Store()
        store.save_settings(Settings(rom_directory=str(roms), core_directory=str(root / "cores")))
        core = root / "cores" / "mesen_libretro.so"
        core.parent.mkdir()
        core.touch()
        app = RomStart(store)
        async with app.run_test(size=(80, 24)) as pilot:
            for _ in range(20):
                if not app.scanning:
                    break
                await pilot.pause(0.05)
            self.assertFalse(app.scanning)
            self.assertEqual([game.name for game in app.visible_games], ["Fable", "Quest"])
            await pilot.press("/", "q")
            self.assertEqual(app.query_one("#search", Input).value, "q")
            self.assertEqual(app.selected.name, "Quest")
            await pilot.press("escape", "f")
            self.assertEqual(len(app.favorites), 1)
            await pilot.press("left", "down")
            self.assertEqual(app.category, "@favorites")
            await pilot.press("enter")
            self.assertTrue(app.query_one("#games", GameList).has_focus)
            with patch("romstart.app.run_game", return_value=LaunchResult(returncode=0)) as launch:
                await pilot.press("enter")
                await self.wait_for_game(pilot, app)
                self.assertEqual(launch.call_count, 1)
                self.assertEqual(launch.call_args.args[2].id, "mesen")
                self.assertEqual(store.load_state("recent.json"), [str(roms / "nes/Quest.nes")])
            await pilot.press("f2")
            self.assertIsInstance(app.screen, SettingsDialog)
            await pilot.click("#save")
            self.assertNotIsInstance(app.screen, SettingsDialog)
            await pilot.press("f2", "escape")
            self.assertNotIsInstance(app.screen, SettingsDialog)

    async def test_core_settings_preferences_and_failed_launch(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict("os.environ", {
            "XDG_CONFIG_HOME": str(root / "config"),
            "XDG_DATA_HOME": str(root / "data"),
        }))
        rom = root / "Quest Ω.nes"
        rom.touch()
        for core_id in ("mesen", "nestopia", "snes9x"):
            (root / f"{core_id}_libretro.so").touch()
        store = Store()
        store.save_settings(Settings(core_directory=str(root), scan_on_startup=False))
        app = RomStart(store)
        app.games = [Game("nes", rom, "Quest")]
        async with app.run_test(size=(72, 24)) as pilot:
            await pilot.press("f2")
            await pilot.click("#--content-tab-systems-cores")
            self.assertIsInstance(app.screen, SettingsDialog)
            screen = app.screen
            self.assertEqual(screen.query_one("#core-systems", OptionList).option_count, 1)
            await pilot.click("#show-all")
            self.assertGreater(screen.query_one("#core-systems", OptionList).option_count, 1)
            await pilot.click("#show-all")
            select = screen.query_one("#default-core", Select)
            with self.assertRaises(InvalidSelectValueError):
                select.value = "snes9x"
            select.value = "nestopia"
            await pilot.pause()
            await pilot.click("#save")
            self.assertEqual(Store().load_core_preferences(), {"nes": "nestopia"})
            self.assertIn(app.cores["nestopia"].name, str(app.query_one("#detail", Static).content))

            with patch("romstart.app.run_game", return_value=LaunchResult(
                "RetroArch was terminated unexpectedly.", -11, output="Crash diagnostic",
            )) as launch:
                await pilot.press("enter")
                await self.wait_for_game(pilot, app)
                self.assertEqual(launch.call_args.args[2].id, "nestopia")
                self.assertEqual(store.load_state("recent.json"), [])
                self.assertIsInstance(app.screen, LaunchDialog)
                self.assertIn("SIGSEGV", app.screen.result.exit_status)
                await pilot.click("#view-launch-details")
                self.assertFalse(app.screen.query_one("#launch-diagnostics").has_class("hidden"))
                await pilot.click("#close-launch-dialog")
                self.assertTrue(app.query_one("#games", GameList).has_focus)

            (root / "nestopia_libretro.so").unlink()
            with patch("romstart.retroarch.shutil.which", return_value="/opt/retroarch"):
                await pilot.press("enter")
                await self.wait_for_game(pilot, app)
                self.assertIsInstance(app.screen, LaunchDialog)
                self.assertIn("unavailable", app.screen.result.explanation)
                await pilot.click("#configure-launch-core")
                self.assertIsInstance(app.screen, SettingsDialog)
                self.assertIn("unavailable", str(app.screen.query_one("#core-note", Static).content))
                self.assertEqual(store.load_core_preferences(), {"nes": "nestopia"})

    async def wait_for_game(self, pilot, app):
        for _ in range(30):
            if not app.game_status:
                return
            await pilot.pause(0.05)
        self.fail("RetroArch result did not reach the app")

    async def test_launch_is_nonblocking_and_preserves_selection_and_scroll(self):
        store = Store()
        self.enterContext(patch.object(store, "load_settings", return_value=Settings(
            scan_on_startup=False, remember_selection=False,
        )))
        self.enterContext(patch.object(store, "load_state", return_value=[]))
        self.enterContext(patch.object(store, "load_core_preferences", return_value={}))
        self.enterContext(patch.object(store, "save_state"))
        self.enterContext(patch("romstart.app.installed_cores", return_value={}))
        app = RomStart(store)
        app.games = [Game("nes", Path(f"/synthetic/{index}.nes"), f"Quest {index}")
                     for index in range(40)]
        release = Event()

        def run(_settings, _game, _core, started):
            started()
            if not release.wait(5):
                return LaunchResult("Test process timed out.")
            return LaunchResult(returncode=0)

        async with app.run_test(size=(72, 20)) as pilot:
            games = app.query_one("#games", GameList)
            games.highlighted = 27
            games.scroll_to_highlight()
            await pilot.pause()
            selection = (app.category, app.selected, games.scroll_y)
            self.assertGreater(selection[2], 0)
            with patch("romstart.app.run_game", side_effect=run) as launch:
                try:
                    await pilot.press("enter", "enter")
                    for _ in range(20):
                        if app.game_status == "Game running in RetroArch":
                            break
                        await pilot.pause(0.05)
                    self.assertEqual(app.game_status, "Game running in RetroArch")
                    self.assertEqual(launch.call_count, 1)
                    self.assertTrue(games.has_focus)
                finally:
                    release.set()
                await self.wait_for_game(pilot, app)
            self.assertEqual((app.category, app.selected, games.scroll_y), selection)
            self.assertTrue(games.has_focus)

    async def test_installation_requires_confirmation_and_refreshes_on_success(self):
        store = Store()
        self.enterContext(patch.object(store, "load_settings", return_value=Settings(
            core_directory="/usr/lib/libretro", scan_on_startup=False,
        )))
        self.enterContext(patch.object(store, "load_state", return_value=[]))
        self.enterContext(patch.object(store, "load_core_preferences", return_value={}))
        self.enterContext(patch("romstart.app.installed_cores", return_value={}))
        app = RomStart(store)
        app.games = [Game("nes", Path("/synthetic/Quest.nes"), "Quest")]
        package = Package("extra/libretro-mesen", "mesen", "/usr/bin/pacman", "/usr/bin/sudo")
        installed = {"mesen": Core("mesen", "Mesen")}
        async with app.run_test(size=(64, 24)) as pilot:
            app.open_core_settings("nes")
            await pilot.pause()
            screen = app.screen
            with (
                patch("romstart.core_settings.available_packages", return_value=[package]),
                patch("romstart.core_settings.installed_cores", return_value=installed),
                patch.object(app, "suspend", return_value=nullcontext()),
                patch.object(Package, "install", side_effect=[1, 0]) as install,
            ):
                for cancel in (True, False, False):
                    await pilot.click("#find-packages")
                    for _ in range(20):
                        if isinstance(app.screen, InstallConfirmation):
                            break
                        await pilot.pause(0.05)
                    self.assertIsInstance(app.screen, InstallConfirmation)
                    self.assertEqual(app.screen.query_one("#install-package", Select).value, package.target)
                    before = install.call_count
                    await pilot.click("#cancel-install" if cancel else "#confirm-install")
                    self.assertEqual(install.call_count, before + (not cancel))
                    status = str(screen.query_one("#install-status", Static).content)
                    if cancel:
                        self.assertIn("canceled", status)
                    elif before == 0:
                        self.assertIn("failed", status)
                        self.assertEqual(app.cores, {})
                    else:
                        self.assertIn("Installed", status)
                        self.assertEqual(app.cores, installed)

    async def test_settings_dimensions_and_actions_stay_fixed_across_tabs(self):
        store = Store()
        self.enterContext(patch.object(store, "load_settings", return_value=Settings(scan_on_startup=False)))
        self.enterContext(patch.object(store, "load_state", return_value=[]))
        self.enterContext(patch.object(store, "load_core_preferences", return_value={}))
        self.enterContext(patch("romstart.app.installed_cores", return_value={}))
        app = RomStart(store)
        app.games = [Game("nes", Path("/synthetic/Quest.nes"), "Quest")]

        async with app.run_test(size=(110, 34)) as pilot:
            await pilot.press("f2")
            screen = app.screen
            dialog = screen.query_one("#settings")
            controls = [screen.query_one(selector) for selector in ("#save", "#cancel")]
            tabs = screen.query_one("#settings-tabs", TabbedContent)
            for size, expected_height in (((110, 34), 22), ((48, 14), 14)):
                await pilot.resize_terminal(*size)
                tabs.active = "general"
                await pilot.pause()
                regions = [widget.region for widget in [dialog, *controls]]
                self.assertEqual(dialog.region.height, expected_height)
                self.assertTrue(all(region.bottom <= size[1] for region in regions))
                for tab in ("systems-cores", "arcade"):
                    await pilot.click(f"#--content-tab-{tab}")
                    self.assertEqual(tabs.active, tab)
                    self.assertEqual([widget.region for widget in [dialog, *controls]], regions)
                    if tab == "systems-cores":
                        systems = screen.query_one("#core-systems", OptionList)
                        self.assertEqual(systems.styles.gutter.width, 0)

    async def test_settings_tabs_keep_drafts_and_browse_paths(self):
        from textual.containers import VerticalScroll

        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict("os.environ", {
            "XDG_CONFIG_HOME": str(root / "config"),
            "XDG_DATA_HOME": str(root / "data"),
        }))
        roms = root / "ROM Library"
        nested = roms / "Nested Ω"
        nested.mkdir(parents=True)
        cores = root / "cores"
        cores.mkdir()
        (cores / "mesen_libretro.so").touch()
        executable = root / "RetroArch Ω"
        executable.touch()
        store = Store()
        original = Settings(rom_directory=str(roms), executable=str(root / "old path"),
                            core_directory=str(cores), scan_on_startup=False)
        store.save_settings(original)
        app = RomStart(store)
        app.games = [Game("nes", nested / "Synthetic.nes", "Synthetic")]

        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.press("f2")
            screen = app.screen
            tabs = screen.query_one("#settings-tabs", TabbedContent)
            general = screen.query_one("#general-settings", VerticalScroll)
            self.assertEqual(tabs.active, "general")
            self.assertEqual(general.max_scroll_y, 0)
            await pilot.press("right")
            self.assertEqual(tabs.active, "systems-cores")
            await pilot.press("left")
            self.assertEqual(tabs.active, "general")

            await pilot.click("#browse-rom_directory")
            self.assertIsInstance(app.screen, PathBrowser)
            browser = app.screen
            for _ in range(20):
                if browser.entries:
                    break
                await pilot.pause(0.05)
            self.assertEqual(browser.entries, [(nested, True)])
            await pilot.press("enter")
            self.assertEqual(browser.directory, nested)
            for _ in range(20):
                if not browser.query_one("#browse-use").disabled:
                    break
                await pilot.pause(0.05)
            await pilot.click("#browse-use")
            self.assertEqual(screen.query_one("#rom_directory", Input).value, str(nested))

            await pilot.click("#browse-executable")
            browser = app.screen
            for _ in range(20):
                if browser.entries:
                    break
                await pilot.pause(0.05)
            self.assertIsInstance(browser, PathBrowser)
            options = browser.query_one("#browse-entries", OptionList)
            options.highlighted = browser.entries.index((executable, False))
            await pilot.press("enter")
            self.assertEqual(screen.query_one("#executable", Input).value, str(executable))
            await pilot.click("#browse-core_directory")
            self.assertIsInstance(app.screen, PathBrowser)
            await pilot.press("escape")
            self.assertEqual(screen.query_one("#core_directory", Input).value, str(cores))

            await pilot.click("#fullscreen")
            await pilot.click("#--content-tab-systems-cores")
            screen.query_one("#default-core", Select).value = "mesen"
            await pilot.click("#--content-tab-general")
            self.assertEqual(screen.query_one("#rom_directory", Input).value, str(nested))
            self.assertFalse(screen.query_one("#fullscreen", Checkbox).value)
            await pilot.click("#--content-tab-systems-cores")
            self.assertEqual(screen.query_one("#default-core", Select).value, "mesen")
            await pilot.resize_terminal(48, 14)
            await pilot.click("#--content-tab-general")
            self.assertGreater(general.max_scroll_y, 0)
            self.assertLess(screen.query_one("#save").region.y, 14)
            await pilot.click("#cancel")
            self.assertEqual(store.load_settings(), original)
            self.assertEqual(store.load_core_preferences(), {})

            await pilot.resize_terminal(80, 24)
            await pilot.press("f2")
            screen = app.screen
            self.assertEqual(screen.query_one("#rom_directory", Input).value, str(roms))
            screen.query_one("#executable", Input).value = str(executable)
            await pilot.click("#fullscreen")
            await pilot.click("#--content-tab-systems-cores")
            screen.query_one("#default-core", Select).value = "mesen"
            await pilot.pause()
            await pilot.click("#save")
            self.assertNotIsInstance(app.screen, SettingsDialog)
            self.assertEqual(store.load_settings().executable, str(executable))
            self.assertFalse(store.load_settings().fullscreen)
            self.assertEqual(store.load_core_preferences(), {"nes": "mesen"})
