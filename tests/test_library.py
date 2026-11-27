import tempfile
import unittest
from pathlib import Path

from romstart.library import display_name, scan


class LibraryTests(unittest.TestCase):
    def test_normalization(self):
        cases = {
            "Star!  Lab (World [Rev A]) [!] (Disc 2).CHD": "Star! Lab (Disc 2)",
            "[Beta].nes": "[Beta].nes",
            "One (Disc 1 of 2) [Europe].cue": "One (Disc 1 of 2)",
            "One (Tag (Disc 2)).cue": "One",
            "Star_ Lab __Quest (Rev_A) [!_!] (Disc 2).CHD": "Star & Lab & & Quest (Disc 2)",
            "_Quest_.nes": "& Quest &",
        }
        for filename, expected in cases.items():
            with self.subTest(filename=filename):
                self.assertEqual(display_name(Path(filename)), expected)
        self.assertEqual(display_name(Path("a_set [tag].zip"), arcade=True), "a & set [tag]")

    def test_scan_nested_multidisc_and_components(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            files = {
                "psx/Series/Alpha_Quest.m3u": "#EXTM3U\nPart A.cue\nPart B.chd\n",
                "psx/Series/Part A.cue": 'FILE "track one.bin" BINARY\n',
                "psx/Series/track one.bin": "",
                "psx/Series/Part B.chd": "",
                "psx/Series/Beta (Disc 3).CHD": "",
                "psx/Series/Gamma.ccd": "",
                "psx/Series/Gamma.img": "",
                "psx/Series/Notes.txt": "",
                "nes/Nested/Zeta.NES": "",
                "nes/Nested/Zeta_A.NES": "",
                "nes/Nested/Zeta B.NES": "",
                "unknown/Fake.nes": "",
                "fbneo/arc_set.zip": "",
            }
            for key, text in files.items():
                path = root / key
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
            result = scan(root)
            self.assertEqual(result.inaccessible, 0)
            self.assertEqual(
                [game.name for game in result.games],
                ["Alpha & Quest", "arc & set", "Beta (Disc 3)", "Gamma", "Zeta", "Zeta & A", "Zeta B"],
            )
            self.assertEqual(scan(root / "missing").inaccessible, 1)

    def test_scan_skips_linked_directories_and_reports_inaccessible_entries(self):
        from os import scandir
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            system = root / "nes"
            nested = system / "deep"
            nested.mkdir(parents=True)
            protected = system / "unreadable"
            protected.mkdir()
            source = nested / "Real.nes"
            source.touch()
            (nested / "Loop").symlink_to(system, target_is_directory=True)
            (system / "Good link.nes").symlink_to(source)
            (system / "Broken.nes").symlink_to(nested / "absent.nes")

            def open_directory(path):
                if Path(path) == protected:
                    raise PermissionError(path)
                return scandir(path)

            with patch("romstart.library.os.scandir", side_effect=open_directory):
                result = scan(root)
            self.assertTrue(result.root_available)
            self.assertEqual(result.inaccessible, 2)
            self.assertEqual([game.name for game in result.games], ["Good link", "Real"])
            self.assertFalse(scan(root / "missing").root_available)
