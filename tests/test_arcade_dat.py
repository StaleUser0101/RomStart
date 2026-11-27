import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from romstart.arcade_dat import import_dat
from romstart.arcade_references import reference_text

FBNEO_DAT = b"""<datafile><header><name>FinalBurn Neo Arcade</name>
<version>test</version><author>Synthetic Authors</author><license>Example license</license>
</header><game name="TestSet"><description>Synthetic &amp; Friends</description></game></datafile>"""

MAME_XML = b"""<mame build="test"><machine name="arcade"><description>Synthetic</description></machine>
<machine name="bios" isbios="yes"><description>Skip me</description></machine></mame>"""


class DatImportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.destination = self.root / "reference.txt"

    def test_fbneo_xml_preserves_attribution_and_source(self):
        source = self.root / "fbneo.DAT"
        source.write_bytes(FBNEO_DAT)
        version, reference = import_dat(source, "fbneo", self.destination)
        self.assertEqual(version, "test")
        self.assertEqual(reference.names, {"testset": "Synthetic & Friends"})
        self.assertIn("# Source author: Synthetic Authors", reference_text(reference))
        self.assertIn("# Source license: Example license", reference_text(reference))
        self.assertEqual(source.read_bytes(), FBNEO_DAT)
        self.assertFalse(self.destination.exists())

    def test_mame_native_and_xml_dat(self):
        source = self.root / "mame.zip"
        with ZipFile(source, "w") as archive:
            archive.writestr("list.xml", MAME_XML)
        _, reference = import_dat(source, "mame", self.destination)
        self.assertEqual(reference.names, {"arcade": "Synthetic"})
        self.assertIn("MAMEdev and contributors", reference_text(reference))
        self.assertNotIn("GPL-2.0-only", reference_text(reference))

        source = self.root / "mame.dat"
        source.write_bytes(b'<datafile><header><name>MAME fixture</name></header>'
                           b'<game name="set"><description>Compatible XML</description></game></datafile>')
        _, reference = import_dat(source, "mame", self.destination)
        self.assertEqual(reference.names, {"set": "Compatible XML"})
        with self.assertRaisesRegex(ValueError, "MAME section"):
            import_dat(source, "fbneo", self.destination)

    def test_invalid_sources_cannot_touch_reference(self):
        self.destination.write_text("old\tExisting reference\n")
        invalid = (
            ("wrong.txt", FBNEO_DAT, "Choose a"),
            ("wrong.dat", MAME_XML, "Expected"),
            ("broken.xml", b"<datafile>", "Could not read"),
            ("empty.dat", b"<datafile/>", "no machine names"),
            ("legacy.dat", b'game ( name "legacy" )', "Could not read"),
            ("corrupt.zip", b"not a ZIP", "Could not read"),
            ("malformed.dat", b'<datafile><game name="dir/set"><description>Bad</description>'
                              b'</game></datafile>', "Invalid machine record"),
            ("duplicate.dat", b'<datafile><game name="Key"><description>One</description></game>'
                              b'<game name="key"><description>Two</description></game></datafile>',
             "Duplicate machine identifier"),
        )
        for filename, data, message in invalid:
            with self.subTest(filename=filename):
                source = self.root / filename
                source.write_bytes(data)
                with self.assertRaisesRegex(ValueError, message):
                    import_dat(source, "fbneo", self.destination)
                self.assertEqual(source.read_bytes(), data)
                self.assertEqual(self.destination.read_text(), "old\tExisting reference\n")

    def test_alias_to_destination_is_rejected(self):
        self.destination.write_bytes(FBNEO_DAT)
        alias = self.root / "alias.dat"
        alias.symlink_to(self.destination)
        with self.assertRaisesRegex(ValueError, "separate from the reference"):
            import_dat(alias, "fbneo", self.destination)
        self.assertEqual(alias.read_bytes(), FBNEO_DAT)
