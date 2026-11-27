import io
import tempfile
import unittest
from pathlib import Path
from time import perf_counter

from romstart.arcade_references import (
    bundled_reference, load_reference, load_references, managed_path, parse_reference, reference_text,
    resolve_arcade_names, write_reference,
)
from romstart.config import Settings
from romstart.library import Game
from romstart.retroarch import Core
from romstart.arcade_dat import parse_dat


class ArcadeReferenceTests(unittest.TestCase):
    def setUp(self):
        self.config = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_parse_bom_utf8_malformed_and_casefolded_duplicates(self):
        result = parse_reference(
            "\ufeff# source\r\n\r\nPLAYER\tÉpreuve\r\nPlayer\tDuplicate\n"
            "bad line\nthing\ttoo\tmany\nother.zip\tExtension\nblank\t\n"
        )
        self.assertEqual(result.names, {"player": "Épreuve"})
        self.assertEqual(result.issues, 5)
        self.assertEqual(result.comments, ("# source",))
        path = managed_path(self.config, "fbneo")
        write_reference(path, result)
        self.assertEqual(load_reference(Settings(), self.config, "fbneo").names, result.names)

    def test_missing_invalid_and_local_fbneo_default(self):
        missing = self.config / "external.txt"
        settings = Settings(fbneo_reference=str(missing))
        self.assertIn("missing", load_reference(settings, self.config, "fbneo").problem)
        missing.write_bytes(b"\xff")
        self.assertIn("UTF-8", load_reference(settings, self.config, "fbneo").problem)
        default = self.config / "references/defaults/fbneo.txt"
        write_reference(default, parse_reference("short\tOriginal"))
        settings = Settings()
        self.assertEqual(load_reference(settings, self.config, "fbneo").names["short"], "Original")
        write_reference(managed_path(self.config, "fbneo"), parse_reference("short\tLocal edit"))
        write_reference(default, parse_reference("short\tUpdated default"))
        self.assertEqual(load_reference(settings, self.config, "fbneo").names["short"], "Local edit")

    def test_core_mapping_case_extension_fallback_sorting_and_identity(self):
        first = Game("arcade", Path("/synthetic/arcade/FiRsT.ZIP"), "FiRsT")
        second = Game("arcade", Path("/synthetic/arcade/second.7z"), "second")
        unmatched = Game("arcade", Path("/synthetic/arcade/Other (Unmatched).zip"), "renamed before")
        console = Game("nes", Path("/synthetic/nes/first.zip"), "Original console")
        extra = Game("model2", Path("/synthetic/model2/first.zip"), "first")
        cores = {key: Core(key, key) for key in ("fbneo", "mame", "mame2003_plus")}
        refs = {
            "mame": parse_reference("first\tZulu\nsecond\tAlpha"),
            "fbneo": parse_reference("FIRST\tBeta\nsecond\tOmega"),
        }
        games = [first, second, unmatched, console, extra]
        mame = resolve_arcade_names(games, cores, {"arcade": "mame2003_plus"}, refs)
        self.assertEqual([game.name for game in mame],
                         ["Alpha", "Original console", "Other (Unmatched)", "Zulu", "Zulu"])
        fbneo = resolve_arcade_names(mame, cores, {"arcade": "fbneo"}, refs)
        self.assertEqual([game.name for game in fbneo],
                         ["Beta", "Omega", "Original console", "Other (Unmatched)", "Zulu"])
        self.assertEqual({game.key for game in mame}, {game.key for game in fbneo})
        self.assertEqual(resolve_arcade_names([first], {}, {"arcade": "fbneo"}, refs)[0].name, "Beta")

    def test_cleans_resolved_titles_without_merging_records_or_changing_reference(self):
        games = [
            Game("arcade", Path(f"/synthetic/{filename}"), "")
            for filename in ("One.ZIP", "two.7z", "three.zip", "empty.zip", "Raw_Tag (Tag).zip")
        ]
        source = (
            "one\tA_ (World [Rev A]) Zebra! [Set 1]\n"
            "two\tA  _ Zebra! (Disc 2)\n"
            "three\tA Alpha: Run? [! (v2)]\n"
            "empty\t[Only tags] (Clone)\n"
        )
        reference = parse_reference(source)
        for core_id in ("fbneo", "mame"):
            with self.subTest(core=core_id):
                resolved = resolve_arcade_names(
                    games, {core_id: Core(core_id, core_id)}, {"arcade": core_id},
                    {"fbneo": reference, "mame": reference},
                )
                self.assertEqual([game.name for game in resolved], [
                    "A & Zebra!", "A & Zebra!", "A Alpha: Run?", "empty", "Raw & Tag (Tag)",
                ])
                self.assertEqual([game.path for game in resolved if game.name == "A & Zebra!"],
                                 [games[0].path, games[1].path])
                self.assertIn("one\tA_ (World [Rev A]) Zebra! [Set 1]", reference_text(reference))
                self.assertEqual(reference.names["two"], "A  _ Zebra! (Disc 2)")

    def test_official_sources_and_large_reference(self):
        xml = b'<mame build="demo"><machine name="a"><description>Game &amp; Title</description></machine><machine name="bios" isbios="yes"><description>Skip</description></machine></mame>'
        version, reference = parse_dat(io.BytesIO(xml), "mame")
        self.assertEqual((version, reference.names), ("demo", {"a": "Game & Title"}))
        dat = b'<datafile><header><version>demo</version></header><game name="b"><description>Example game</description></game></datafile>'
        version, reference = parse_dat(io.BytesIO(dat), "fbneo")
        self.assertEqual((version, reference.names), ("demo", {"b": "Example game"}))
        data = "".join(f"rom{index}\tGame {index} Ω\n" for index in range(50000))
        start = perf_counter()
        reference = parse_reference(data)
        self.assertEqual(len(reference.names), 50000)
        self.assertLess(perf_counter() - start, 5)


    def test_fresh_profiles_use_empty_templates_and_preserve_existing_imports(self):
        settings = Settings()
        fresh = load_references(settings, self.config)
        for kind, reference in fresh.items():
            with self.subTest(kind=kind):
                self.assertEqual(reference.names, {})
                self.assertFalse(reference.problem)
                self.assertEqual(reference.issues, 0)
                self.assertEqual(bundled_reference(kind).names, {})
                self.assertFalse(managed_path(self.config, kind).exists())

        originals = {}
        for kind in fresh:
            path = managed_path(self.config, kind)
            write_reference(path, parse_reference(f"# source\nsample\t{kind} import\n"))
            originals[path] = (path.read_bytes(), path.stat().st_mtime_ns)
        bundled_reference.cache_clear()
        updated = load_references(settings, self.config)
        self.assertEqual({kind: reference.names for kind, reference in updated.items()}, {
            kind: {"sample": f"{kind} import"} for kind in fresh
        })
        for path, original in originals.items():
            self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), original)
