import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from textual.widgets import Input, OptionList, Select, Static

from romstart.app import RomStart
from romstart.arcade_references import managed_path
from romstart.arcade_settings import ConfirmReference, PAGE_SIZE, ReferenceEditor
from romstart.config import Settings, Store
from romstart.library import Game
from romstart.retroarch import Core
from romstart.settings import PathBrowser, SettingsDialog


class ArcadeInterfaceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict("os.environ", {
            "XDG_CONFIG_HOME": str(self.root / "config"),
            "XDG_DATA_HOME": str(self.root / "data"),
        }))
        cores = {key: Core(key, key) for key in ("fbneo", "mame")}
        self.enterContext(patch("romstart.app.installed_cores", return_value=cores))
        self.store = Store()
        self.store.save_settings(Settings(scan_on_startup=False))
        self.fbneo = managed_path(self.store.config, "fbneo")
        self.fbneo.parent.mkdir(parents=True)
        self.fbneo.write_text("first\tFBNeo Zulu\nsecond\tFBNeo Beta\n", encoding="utf-8")
        self.mame = managed_path(self.store.config, "mame")
        self.mame.write_text("first\tMAME Alpha\nsecond\tMAME Zulu\n", encoding="utf-8")
        self.first = Game("arcade", self.root / "FiRsT.zip", "FiRsT")
        self.second = Game("arcade", self.root / "second.7z", "second")
        self.store.save_state("favorites.json", [self.first.key])
        self.store.save_state("recent.json", [self.first.key])
        self.app = RomStart(self.store)
        self.app.games = [self.first, self.second]

    async def test_core_switch_edit_save_and_preserve_history(self):
        app = self.app
        async with app.run_test(size=(94, 24)) as pilot:
            self.assertEqual([game.name for game in app.games], ["MAME Alpha", "MAME Zulu"])
            await pilot.press("f2")
            await pilot.click("#--content-tab-systems-cores")
            app.screen.query_one("#default-core", Select).value = "fbneo"
            await pilot.click("#--content-tab-arcade")
            await pilot.click("#fbneo-edit")
            self.assertIsInstance(app.screen, ReferenceEditor)
            app.screen.query_one("#reference-search", Input).value = "fbneo zulu"
            await pilot.pause()
            self.assertEqual(app.screen.query_one("#reference-rows", OptionList).option_count, 1)
            await pilot.click("#reference-edit")
            app.screen.query_one("#entry-name", Input).value = "Aardvark Ω"
            await pilot.click("#apply-entry")
            await pilot.click("#reference-use")
            self.assertIn("Pending Save", str(app.screen.query_one("#fbneo-status", Static).content))
            self.assertIn("FBNeo Zulu", self.fbneo.read_text())
            await pilot.click("#save")
            self.assertNotIsInstance(app.screen, SettingsDialog)
            self.assertEqual([game.name for game in app.games], ["Aardvark Ω", "FBNeo Beta"])
            self.assertEqual(app.selected.key, self.first.key)
            self.assertEqual(app.favorites, {self.first.key})
            self.assertEqual(app.recent, [self.first.key])
            self.assertIn("first\tAardvark Ω", self.fbneo.read_text())
            self.assertEqual(self.store.load_core_preferences(), {"arcade": "fbneo"})

    async def test_external_copy_confirmation_editor_cancel_delete_and_clear(self):
        app = self.app
        external = self.root / "external" / "reference.txt"
        external.parent.mkdir()
        external.write_text("first\tExternal Title\n")
        original = self.fbneo.read_bytes()
        async with app.run_test(size=(94, 24)) as pilot:
            await pilot.press("f2")
            await pilot.click("#--content-tab-arcade")
            app.screen.query_one("#fbneo-path", Input).value = str(external.parent)
            await pilot.click("#fbneo-browse")
            self.assertIsInstance(app.screen, PathBrowser)
            for _ in range(20):
                if app.screen.entries:
                    break
                await pilot.pause(0.05)
            await pilot.press("enter")
            self.assertEqual(app.screen.query_one("#fbneo-path", Input).value, str(external))
            await pilot.click("#fbneo-edit")
            await pilot.click("#reference-add")
            app.screen.query_one("#entry-key", Input).value = "FIRST"
            app.screen.query_one("#entry-name", Input).value = "Duplicate"
            await pilot.click("#apply-entry")
            self.assertIn("already exists", str(app.screen.query_one("#entry-error", Static).content))
            key_field = app.screen.query_one("#entry-key", Input)
            key_field.value = "added"
            # Submit from the field while the previous Apply click is still settling.
            key_field.focus()
            await pilot.press("enter")
            self.assertIsInstance(app.screen, ReferenceEditor)
            await pilot.click("#reference-delete")
            self.assertIsInstance(app.screen, ConfirmReference)
            await pilot.click("#reference-decline")
            self.assertIn("added", app.screen.names)
            await pilot.click("#reference-delete")
            await pilot.click("#reference-confirm")
            self.assertNotIn("added", app.screen.names)
            await pilot.click("#reference-cancel")
            self.assertEqual(self.fbneo.read_bytes(), original)

            await pilot.click("#fbneo-edit")
            await pilot.click("#reference-use")
            self.assertIsInstance(app.screen, ConfirmReference)
            await pilot.click("#reference-confirm")
            await pilot.click("#save")
            self.assertIn("External Title", self.fbneo.read_text())
            self.assertEqual(external.read_text(), "first\tExternal Title\n")

            await pilot.press("f2")
            await pilot.click("#--content-tab-arcade")
            await pilot.click("#mame-clear")
            self.assertIsInstance(app.screen, ConfirmReference)
            await pilot.click("#reference-confirm")
            await pilot.click("#cancel")
            self.assertIn("MAME Alpha", self.mame.read_text())

            await pilot.press("f2")
            await pilot.click("#--content-tab-arcade")
            app.screen.query_one("#mame-path", Input).value = str(external)
            await pilot.click("#mame-clear")
            self.assertIsInstance(app.screen, ConfirmReference)
            await pilot.click("#reference-decline")
            self.assertNotIn("Pending Save", str(app.screen.query_one("#mame-status", Static).content))
            await pilot.click("#mame-clear")
            await pilot.click("#reference-confirm")
            await pilot.click("#save")
            self.assertEqual(self.app.references["mame"].names, {})
            self.assertEqual(external.read_text(), "first\tExternal Title\n")
            self.assertEqual(self.app.games[0].name, "FiRsT")
            app.open_settings("arcade")
            await pilot.pause()
            self.assertIn("No reference imported", str(app.screen.query_one("#mame-status", Static).content))

    async def test_full_list_editor_renders_a_single_page_and_searches_later_entries(self):
        total = 25000
        self.mame.write_text("".join(f"set{index:05d}\tSynthetic title {index}\n"
                                     for index in range(total)))
        app = RomStart(self.store)
        async with app.run_test(size=(80, 24)) as pilot:
            app.open_settings("arcade")
            await pilot.pause()
            await pilot.click("#mame-edit")
            self.assertIsInstance(app.screen, ReferenceEditor)
            rows = app.screen.query_one("#reference-rows", OptionList)
            self.assertEqual(rows.option_count, PAGE_SIZE)
            self.assertEqual(len(app.screen.matches), total)
            last = next(reversed(app.screen.names))
            app.screen.query_one("#reference-search", Input).value = last
            await pilot.pause()
            self.assertIn(last, app.screen.matches)
            self.assertLessEqual(rows.option_count, PAGE_SIZE)

    async def test_dat_import_validates_then_confirms_and_respects_cancel_and_save(self):
        app = self.app
        folder = self.root / "imports"
        folder.mkdir()
        source = folder / "names.dat"
        source.write_text(
            '<datafile><header><name>FinalBurn Neo</name></header>'
            '<game name="first"><description>Imported Ω</description></game>'
            '<game name="second"><description>Imported Game</description></game></datafile>'
        )
        malformed = folder / "bad.xml"
        malformed.write_text("<datafile>")
        source_bytes = source.read_bytes()
        original = self.fbneo.read_bytes()

        async def choose(pilot, path, kind="fbneo"):
            with patch("romstart.arcade_settings.Path.home", return_value=folder):
                await pilot.click(f"#{kind}-import")
            self.assertIsInstance(app.screen, PathBrowser)
            browser = app.screen
            for _ in range(30):
                if browser.entries:
                    break
                await pilot.pause(0.04)
            options = browser.query_one("#browse-entries", OptionList)
            options.highlighted = browser.entries.index((path, False))
            await pilot.press("enter")
            for _ in range(30):
                if isinstance(app.screen, ConfirmReference):
                    break
                if isinstance(app.screen, SettingsDialog) and app.screen.arcade.importing is None:
                    break
                await pilot.pause(0.04)

        async with app.run_test(size=(80, 24)) as pilot:
            app.open_settings("arcade")
            await pilot.pause()
            await choose(pilot, malformed)
            self.assertIsInstance(app.screen, SettingsDialog)
            self.assertIn("Import failed", str(app.screen.query_one("#fbneo-status", Static).content))
            self.assertEqual(self.fbneo.read_bytes(), original)

            await choose(pilot, source)
            self.assertIsInstance(app.screen, ConfirmReference)
            self.assertIn("2 entries", app.screen.message)
            await pilot.click("#reference-decline")
            self.assertEqual(self.fbneo.read_bytes(), original)

            await choose(pilot, source)
            await pilot.click("#reference-confirm")
            status = str(app.screen.query_one("#fbneo-status", Static).content)
            self.assertIn("Imported 2 entries", status)
            self.assertIn("Pending Save", status)
            await pilot.click("#cancel")
            self.assertEqual(self.fbneo.read_bytes(), original)

            app.open_settings("arcade")
            await pilot.pause()
            await choose(pilot, source)
            await pilot.click("#reference-confirm")
            await pilot.click("#save")
            self.assertIn("first\tImported Ω", self.fbneo.read_text())
            self.assertEqual(source.read_bytes(), source_bytes)

            mame_source = folder / "mame.xml"
            mame_source.write_text('<mame build="test"><machine name="first">'
                                   '<description>MAME Imported</description></machine></mame>')
            app.open_settings("arcade")
            await pilot.pause()
            await choose(pilot, mame_source, "mame")
            self.assertIsInstance(app.screen, ConfirmReference)
            self.assertIn("1 entry", app.screen.message)
            await pilot.click("#reference-confirm")
            await pilot.click("#save")
            self.assertIn("first\tMAME Imported", self.mame.read_text())
            self.assertEqual(app.games[0].name, "MAME Imported")

    async def test_reference_controls_order_and_layout(self):
        app = self.app
        async with app.run_test(size=(80, 24)) as pilot:
            app.open_settings("arcade")
            await pilot.pause()
            buttons = list(app.screen.query("#arcade-settings Button"))
            self.assertEqual([button.id for button in buttons], [
                f"{kind}-{action}"
                for kind in ("fbneo", "mame")
                for action in ("import", "browse", "edit", "clear")
            ])
            for width in (60, 48):
                await pilot.resize_terminal(width, 24)
                await pilot.pause()
                for button in buttons:
                    self.assertLessEqual(button.region.right, button.parent.parent.region.right)
