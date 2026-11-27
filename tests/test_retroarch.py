import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from romstart.config import Settings
from romstart.library import Game
from romstart.retroarch import Core, CoreUnavailable, compatible_cores, game_core, installed_cores, launch_args


class RetroArchTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict("os.environ", {"XDG_CONFIG_HOME": str(self.root / "config")}))
        self.cores = self.root / "Libs Ω & extras"
        self.cores.mkdir()
        self.settings = Settings(core_directory=str(self.cores))

    def test_installed_cores_use_configured_info_directory_and_fallback(self):
        info = self.root / "Info"
        info.mkdir()
        config = self.root / "config/retroarch/retroarch.cfg"
        config.parent.mkdir(parents=True)
        config.write_text(f'libretro_info_path = "{info}"\n')
        for name in ("mesen", "synthetic_core"):
            (self.cores / f"{name}_libretro.so").touch()
        (self.cores / "missing_libretro.so").symlink_to("gone.so")
        (self.cores / "directory_libretro.so").mkdir()
        (self.cores / "unrelated.so").touch()
        (info / "mesen_libretro.info").write_text(
            '# Test metadata\ncorename = "Mésen"\nsupported_extensions = "NES | .fds" # comment\n'
        )
        (info / "synthetic_core_libretro.info").write_bytes(b"\xff")
        self.assertEqual(installed_cores(self.settings), {
            "mesen": Core("mesen", "Mésen", ("nes", "fds")),
            "synthetic_core": Core("synthetic_core", "Synthetic Core"),
        })
        self.assertEqual(installed_cores(Settings(core_directory=str(self.root / "missing"))), {})

    def test_catalog_compatibility_and_explicit_preferences(self):
        mesen = Core("mesen", "Mesen", ("nes",))
        nestopia = Core("nestopia", "Nestopia", ("nes",))
        unrelated = Core("unrelated", "Unrelated", ("nes",))
        cores = {core.id: core for core in (nestopia, unrelated, mesen)}
        self.assertEqual(compatible_cores("nes", cores), [mesen, nestopia])
        self.assertEqual(game_core("nes", cores, {}), mesen)
        self.assertEqual(game_core("nes", cores, {"nes": "nestopia"}), nestopia)
        self.assertIsNone(game_core("nes", cores, {"nes": "unavailable"}))
        self.assertIsNone(game_core("nes", cores, {"nes": "unrelated"}))

    def test_launch_arguments_keep_paths_intact_and_validate_availability(self):
        library = self.cores / "mesen_libretro.so"
        library.touch()
        rom = self.root / "-Quest; 'Ω'.nes"
        rom.touch()
        game = Game("nes", rom, "Quest")
        core = Core("mesen", "Mesen")
        executable = str(self.root / "Retro Arch Ω")
        with patch("romstart.retroarch.shutil.which", return_value=executable):
            self.assertEqual(launch_args(self.settings, game, core), [
                executable, "--fullscreen", "-L", str(library), str(rom),
            ])
            self.settings.fullscreen = False
            self.assertEqual(launch_args(self.settings, game, core), [
                executable, "-L", str(library), str(rom),
            ])
            with self.assertRaises(CoreUnavailable):
                launch_args(self.settings, game, None)
            rom.unlink()
            with self.assertRaisesRegex(ValueError, "ROM is missing"):
                launch_args(self.settings, game, core)
            library.unlink()
            with self.assertRaisesRegex(CoreUnavailable, "unavailable"):
                launch_args(self.settings, game, core)
        with patch("romstart.retroarch.shutil.which", return_value=None):
            with self.assertRaisesRegex(ValueError, "executable is unavailable"):
                launch_args(self.settings, game, core)
