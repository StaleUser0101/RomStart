import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from romstart.app import main
from romstart.arcade_references import load_references
from romstart.config import Settings, Store
from romstart.migration import LEGACY_NAME, migrate_legacy_profile


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict("os.environ", {
            "XDG_CONFIG_HOME": str(self.root / "config"),
            "XDG_DATA_HOME": str(self.root / "data"),
            "XDG_STATE_HOME": str(self.root / "state"),
        }))
        self.store = Store()
        self.old_config = self.store.config.with_name(LEGACY_NAME)
        self.old_data = self.store.data.with_name(LEGACY_NAME)

    def write(self, base, name, content):
        path = base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode() if isinstance(content, str) else content)
        return path

    def migrate(self):
        migrate_legacy_profile(self.store.config, self.store.data)

    def test_first_launch_copies_profile_and_rebases_internal_reference(self):
        custom = self.write(self.old_config, "references/custom names.txt", b"Quest\tCustom Title\r\n")
        managed = self.write(self.old_config, "references/fbneo.txt", "quest\tAn edited name\n")
        mame = self.write(self.old_config, "references/mame.txt", "quest\tManaged MAME name\n")
        default = self.write(self.old_config, "references/defaults/fbneo.txt", "backup\tFallback\n")
        external = self.write(self.root, "external.txt", "quest\tExternal name\n")
        original = Settings(rom_directory="/synthetic/ROMs", executable="/synthetic/RetroArch",
                            core_directory="/synthetic/Cores", fullscreen=False,
                            scan_on_startup=False, hide_empty=False, remember_selection=False,
                            fbneo_reference=str(custom), mame_reference=str(external))
        config = self.write(
            self.old_config, "config.toml",
            "".join(f"{key} = {json.dumps(value)}\n" for key, value in vars(original).items())
            + "# Preserve comments and other settings\n[extra]\nflag = true\n",
        )
        original_config = config.read_bytes()
        self.write(self.old_config, "cores.toml", 'nes = "mesen"\n')
        state = {
            "favorites.json": ["/synthetic/ROMs/nes/Quest.nes"],
            "recent.json": ["/synthetic/ROMs/nes/Quest.nes"],
            "selection.json": ["nes", "/synthetic/ROMs/nes/Quest.nes"],
        }
        for name, contents in state.items():
            self.write(self.old_data, name, json.dumps(contents))
        diagnostic = self.write(self.root / "state" / LEGACY_NAME, "logs/launch.log", "old log")
        with patch("romstart.app.RomStart.run") as run:
            main()
            run.assert_called_once_with()

        settings = self.store.load_settings()
        self.assertEqual(vars(settings), vars(original) | {
            "fbneo_reference": str(self.store.config / "references/custom names.txt"),
        })
        self.assertEqual(self.store.load_core_preferences(), {"nes": "mesen"})
        for name, contents in state.items():
            self.assertEqual(self.store.load_state(name), contents)
            self.assertEqual((self.store.data / name).read_bytes(), (self.old_data / name).read_bytes())
        for original_file in (custom, managed, mame, default):
            copied = self.store.config / original_file.relative_to(self.old_config)
            self.assertEqual(copied.read_bytes(), original_file.read_bytes())
        references = load_references(settings, self.store.config)
        self.assertEqual(references["fbneo"].names, {"quest": "Custom Title"})
        self.assertEqual(references["mame"].names, {"quest": "External name"})
        self.assertEqual(config.read_bytes(), original_config)
        self.assertIn(b"[extra]\nflag = true\n", (self.store.config / "config.toml").read_bytes())
        self.assertEqual(external.read_bytes(), b"quest\tExternal name\n")
        self.assertTrue(diagnostic.is_file())
        self.assertFalse((self.root / "state" / "romstart").exists())

        custom.write_text("quest\tLegacy changed later\n")
        self.migrate()
        self.assertEqual(load_references(settings, self.store.config)["fbneo"].names,
                         {"quest": "Custom Title"})

    def test_existing_profile_and_symlink_are_never_replaced(self):
        self.write(self.old_config, "config.toml", "fullscreen = false\n")
        self.write(self.old_data, "favorites.json", '["legacy"]')
        self.write(self.store.config, "config.toml", "fullscreen = true\n")
        target = self.root / "external-profile"
        self.store.data.symlink_to(target, target_is_directory=True)
        self.migrate()
        self.assertTrue(self.store.load_settings().fullscreen)
        self.assertTrue(self.store.data.is_symlink())
        self.assertFalse(target.exists())

    def test_failed_copy_can_retry_without_partial_destination(self):
        self.write(self.old_config, "config.toml", "fullscreen = false\n")
        self.write(self.old_config, "references/fbneo.txt", "quest\tLocal title\n")
        with patch("romstart.migration.shutil.copyfile", side_effect=PermissionError("test failure")):
            with self.assertRaises(PermissionError):
                self.migrate()
        self.assertFalse(self.store.config.exists())
        self.assertEqual(list(self.store.config.parent.iterdir()), [self.old_config])
        self.migrate()
        self.assertFalse(self.store.load_settings().fullscreen)
        self.assertEqual(load_references(self.store.load_settings(), self.store.config)["fbneo"].names,
                         {"quest": "Local title"})

    def test_shared_xdg_directory_copies_both_file_sets(self):
        self.write(self.old_config, "config.toml", "fullscreen = false\n")
        self.write(self.old_config, "recent.json", '["/synthetic/Game.nes"]')
        with patch.dict("os.environ", {"XDG_DATA_HOME": str(self.store.config.parent)}):
            store = Store()
            migrate_legacy_profile(store.config, store.data)
        self.assertFalse(store.load_settings().fullscreen)
        self.assertEqual(store.load_state("recent.json"), ["/synthetic/Game.nes"])

    def test_fresh_launch_does_not_create_a_profile(self):
        self.migrate()
        self.assertFalse(self.store.config.exists())
        self.assertFalse(self.store.data.exists())
        references = load_references(self.store.load_settings(), self.store.config)
        self.assertTrue(all(not reference.names for reference in references.values()))
