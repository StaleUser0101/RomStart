import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from threading import Event
from unittest.mock import patch

from textual import events
from textual.widgets import Input, Static

from romstart.app import RomStart
from romstart.config import Settings, Store
from romstart.game_list import GameList
from romstart.game_process import LaunchResult
from romstart.launch_dialog import LaunchDialog
from romstart.library import scan
from romstart.retroarch import Core


class LibraryInteractionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict("os.environ", {
            "XDG_CONFIG_HOME": str(self.root / "config"),
            "XDG_DATA_HOME": str(self.root / "data"),
        }))
        self.enterContext(patch("romstart.app.installed_cores", return_value={"mame": Core("mame", "MAME")}))
        self.roms = self.root / "roms"
        self.store = Store()
        self.store.save_settings(Settings(rom_directory=str(self.roms), scan_on_startup=False))

    def rom(self, relative):
        path = self.roms / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
        return path

    async def wait_until(self, pilot, predicate):
        for _ in range(30):
            if predicate():
                return
            await pilot.pause(0.02)
        self.fail("RomStart did not reach the expected state")

    async def test_search_matches_clean_name_and_basename_in_selected_category(self):
        self.rom("arcade/odd-set.ZIP")
        self.rom("nes/Other Odd-Set.nes")
        reference = self.store.config / "references/mame.txt"
        reference.parent.mkdir()
        reference.write_text("odd-set\tMystery Game! (Fixture)\n")
        app = RomStart(self.store)
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.press("f5")
            await self.wait_until(pilot, lambda: not app.scanning)
            await pilot.press("left", "down", "down", "down", "enter")
            self.assertEqual(app.category, "arcade")
            await pilot.press("/", "q", "f")
            self.assertEqual(app.query_one("#search", Input).value, "qf")
            self.assertFalse(app.favorites)
            self.assertIn("No games match", str(app.query_one("#detail", Static).content))
            field = app.query_one("#search", Input)
            for query in ("ODD-SET", "mYsTeRy"):
                field.value = query
                await pilot.pause()
                self.assertEqual([game.name for game in app.visible_games], ["Mystery Game!"])
            await pilot.press("escape")
            self.assertEqual(field.value, "")
            self.assertEqual(len(app.visible_games), 1)

    async def test_mouse_selection_favorites_navigation_and_recent_order(self):
        alpha = self.rom("nes/Alpha.nes")
        zulu = self.rom("nes/Zulu.nes")
        for index in range(40):
            self.rom(f"nes/Synthetic {index:02}.nes")
        self.store.save_state("recent.json", [str(zulu), str(zulu)])
        app = RomStart(self.store)
        async with app.run_test(size=(80, 22)) as pilot:
            await pilot.press("f5")
            await self.wait_until(pilot, lambda: not app.scanning)
            games = app.query_one("#games", GameList)
            self.assertTrue(games.has_focus)
            self.assertEqual(app.categories["@recent"][1], 1)
            games.post_message(events.MouseScrollDown(games, 5, 5, 0, 0, 0, False, False, False))
            await self.wait_until(pilot, lambda: games.scroll_y > 0)
            self.assertEqual(app.selected.path, alpha)
            await pilot.press("end")
            self.assertEqual(app.selected.path, zulu)
            end = games.highlighted
            self.assertGreater(games.scroll_y, 0)
            await pilot.press("pageup")
            self.assertLess(games.highlighted, end)
            await pilot.press("pagedown")
            self.assertEqual(games.highlighted, end)
            await pilot.press("home")
            self.assertEqual(app.selected.path, alpha)
            await pilot.press("tab")
            self.assertNotEqual(app.focused, games)
            games.focus()

            with patch("romstart.app.run_game", return_value=LaunchResult(returncode=0)) as launch:
                await pilot.click(games, offset=(5, 1))
                launch.assert_not_called()
                self.assertEqual(games.highlighted, 1)
                await pilot.click(games, offset=(0, 0))
                self.assertEqual(app.favorites, {str(alpha)})
                self.assertTrue(games.render_line(0).text.startswith("★"))
                self.assertEqual(app.categories["@favorites"][1], 1)
                await pilot.press("f")
                self.assertEqual(app.categories["@favorites"][1], 0)
                self.assertTrue(games.render_line(0).text.startswith("   "))
                await pilot.click(games, offset=(0, 0))
                await pilot.click(games, offset=(5, 0), times=2)
                await self.wait_until(pilot, lambda: not app.game_status and launch.called)
                launch.assert_called_once()
                self.assertEqual(app.recent, [str(alpha), str(zulu)])
                self.assertEqual(app.categories["@recent"][1], 2)

            self.assertEqual(self.store.load_state("favorites.json"), [str(alpha)])
            await pilot.press("left", "down", "down", "enter")
            self.assertEqual(app.category, "@recent")
            self.assertEqual([game.path for game in app.visible_games], [alpha, zulu])
            with patch("romstart.app.run_game", return_value=LaunchResult(returncode=0)):
                await pilot.press("down", "enter")
                await self.wait_until(pilot, lambda: app.recent[0] == str(zulu))
            self.assertEqual([game.path for game in app.visible_games], [zulu, alpha])
            self.assertEqual(app.selected.path, zulu)
            self.assertEqual(app.categories["@recent"][1], 2)

            with patch("romstart.app.run_game", return_value=LaunchResult("Synthetic failure", 1)):
                await pilot.press("down", "enter")
                await self.wait_until(pilot, lambda: isinstance(app.screen, LaunchDialog))
                await pilot.press("escape")
            self.assertTrue(games.has_focus)
            self.assertEqual(self.store.load_state("recent.json"), [str(zulu), str(alpha)])

        restarted = RomStart(self.store)
        self.assertEqual(restarted.favorites, {str(alpha)})
        self.assertEqual(restarted.recent, [str(zulu), str(alpha)])

    async def test_rescan_is_serial_and_retries_new_root_after_current_scan(self):
        chosen = self.rom("nes/deep/Chosen.nes")
        removed = self.rom("nes/deep/Removed.nes")
        self.store.save_state("favorites.json", [str(chosen)])
        self.store.save_state("recent.json", [str(chosen)])
        app = RomStart(self.store)
        gate = Event()
        scan_started = Event()
        runs = []

        def controlled_scan(path):
            runs.append(path)
            if len(runs) in (2, 4):
                scan_started.set()
                gate.wait(5)
            return scan(path)

        self.enterContext(patch("romstart.app.scan", side_effect=controlled_scan))
        async with app.run_test(size=(80, 24)) as pilot:
            try:
                await pilot.press("f5")
                await self.wait_until(pilot, lambda: not app.scanning)
                await pilot.press("left", "down", "down", "down", "enter")
                self.assertEqual(app.selected.path, chosen)
                await pilot.press("f5", "f5", "f5")
                self.assertTrue(scan_started.is_set())
                self.assertEqual(len(runs), 2)
                self.assertIn("Scanning", app.library_status)
                self.rom("nes/deep/Added.nes")
                removed.unlink()
                gate.set()
                await self.wait_until(pilot, lambda: not app.scanning)
                self.assertEqual(app.category, "nes")
                self.assertEqual(app.selected.path, chosen)
                self.assertEqual([game.name for game in app.visible_games], ["Added", "Chosen"])

                offline = self.root / "offline"
                self.roms.rename(offline)
                await pilot.press("f5")
                await self.wait_until(pilot, lambda: not app.scanning)
                self.assertIn("showing last scan", app.library_status)
                self.assertEqual(app.selected.path, chosen)
                self.assertEqual(self.store.load_state("favorites.json"), [str(chosen)])
                self.assertEqual(self.store.load_state("recent.json"), [str(chosen)])

                fallback = self.root / "alternate"
                (fallback / "nes").mkdir(parents=True)
                (fallback / "nes/New.nes").touch()
                gate.clear()
                scan_started.clear()
                await pilot.press("f5")
                self.assertTrue(scan_started.is_set())
                app.settings = replace(app.settings, rom_directory=str(fallback))
                await pilot.press("f5")
                self.assertEqual(len(runs), 4)
                gate.set()
                await self.wait_until(pilot, lambda: not app.scanning)
                self.assertEqual(runs[-2:], [self.roms, fallback])
                self.assertEqual([game.name for game in app.visible_games], ["New"])
            finally:
                gate.set()
