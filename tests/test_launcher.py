"""Exercise the installed Omarchy renderer without changing the active session."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree


@unittest.skipUnless(shutil.which("omarchy-theme-icon-palette"), "requires Omarchy icon palettes")
class LauncherTests(unittest.TestCase):
    def test_sets_overrides_and_fallback(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        stock = home / "stock"
        current = home / ".local/state/omarchy/current"
        palette = current / "theme/colors.toml"
        palette.parent.mkdir(parents=True)
        link = home / "data/icons/hicolor/scalable/apps/romstart.svg"
        env = dict(os.environ, HOME=str(home), OMARCHY_PATH=str(stock),
                   XDG_STATE_HOME=str(home / "state"), XDG_DATA_HOME=str(home / "data"),
                   XDG_CONFIG_HOME=str(home / ".config"))
        template = Path(__file__).resolve().parents[1] / "assets/branding/romstart.svg.tpl"

        def refresh():
            subprocess.run(["omarchy-theme-set-icons"], env=env, check=True)

        for name, color, mode in (("arcade", "#f03260", "dark"), ("papercraft", "#1654ef", "light")):
            target = stock / "icons" / name / template.name
            target.parent.mkdir(parents=True)
            shutil.copyfile(template, target)
            (current / "icons.name").write_text(name)
            refresh()
            revision = (current / "icons.revision").read_bytes()
            palette.write_text(f'mode = "{mode}"\nbackground = "#222222"\nforeground = "#eeeeee"\n'
                               f'accent = "#44ff99"\nicon_main = "{color}"\nicon_mark = "#bb44cc"\n')
            refresh()
            self.assertNotEqual(revision, (current / "icons.revision").read_bytes())
            self.assertEqual(ElementTree.parse(link).getroot().get("viewBox"), "0 0 512 512")
            self.assertIn(color, link.read_text())
            paints = {value for element in ElementTree.parse(link).iter()
                      for key, value in element.items() if key in ("stroke", "fill")}
            self.assertEqual(paints, {color, "#0b1012", "none"})
            self.assertNotIn("{{", link.read_text())
            custom = home / ".config/omarchy/icons" / name / "romstart.svg"
            custom.parent.mkdir(parents=True)
            custom.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
            refresh()
            self.assertEqual(link.read_bytes(), custom.read_bytes())
            custom.unlink()
            (current / "icons.name").write_text("original")
            refresh()
            self.assertFalse(link.is_symlink())
            (current / "icons.name").write_text(name)
            refresh()
            self.assertTrue(link.is_file())
            palette.write_text("invalid")
            refresh()
            self.assertFalse(link.is_symlink())
