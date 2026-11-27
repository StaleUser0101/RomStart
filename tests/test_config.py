import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from romstart.config import Settings, Store


class ConfigTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(directory)
        self.enterContext(patch.dict("os.environ", {
            "XDG_CONFIG_HOME": str(self.root / "config"),
            "XDG_DATA_HOME": str(self.root / "data"),
        }))
        self.store = Store()

    def test_round_trip_and_xdg_locations(self):
        settings = Settings(rom_directory='~/Tests/"Collection"', core_directory="/opt/cores",
                            fullscreen=False, scan_on_startup=False)
        self.store.save_settings(settings)
        self.store.save_state("favorites.json", ["synthetic"])
        self.assertEqual(self.store.load_settings(), settings)
        self.assertEqual(self.store.load_state("favorites.json"), ["synthetic"])
        self.assertEqual(list(self.store.config.iterdir()), [self.root / "config/romstart/config.toml"])
        self.assertTrue((self.root / "data/romstart/favorites.json").is_file())

    def test_invalid_and_partial_configuration(self):
        self.store.config.mkdir(parents=True)
        self.store.data.mkdir(parents=True)
        path = self.store.config / "config.toml"
        path.write_text("invalid toml")
        (self.store.data / "recent.json").write_bytes(b"\xff")
        self.assertTrue(self.store.load_settings().fullscreen)
        self.assertEqual(self.store.load_state("recent.json"), [])
        path.write_text('fullscreen = "invalid"\nhide_empty = false\n')
        self.assertTrue(self.store.load_settings().fullscreen)
        self.assertFalse(self.store.load_settings().hide_empty)

    def test_retroarch_configured_directory(self):
        path = self.root / "config/retroarch/retroarch.cfg"
        path.parent.mkdir(parents=True)
        content = 'libretro_directory = "/opt/synthetic/libretro"\n'
        path.write_text(content)
        self.assertEqual(self.store.load_settings().core_directory, "/opt/synthetic/libretro")
        self.assertEqual(path.read_text(), content)

    def test_core_preferences_round_trip_and_ignore_invalid_entries(self):
        self.store.save_core_preferences({"nes": "nestopia", "psx": "mednafen_psx"})
        self.assertEqual(Store().load_core_preferences(), {"nes": "nestopia", "psx": "mednafen_psx"})
        path = self.store.config / "cores.toml"
        path.write_text('nes = "nestopia"\npsx = "../other"\nsnes = 7\n')
        self.assertEqual(Store().load_core_preferences(), {"nes": "nestopia"})
