"""Measure synthetic library discovery, headless rendering, and RSS on Linux."""

import argparse
import asyncio
import json
import os
import tempfile
import time
from pathlib import Path
from statistics import median
from unittest.mock import patch

from textual.widgets import Input

from romstart.app import RomStart
from romstart.arcade_references import load_references, resolve_arcade_names
from romstart.config import Settings, Store
from romstart.library import scan
from romstart.retroarch import Core


def rss_mib():
    with open("/proc/self/status") as status:
        return int(next(line.split()[1] for line in status if line.startswith("VmRSS:"))) / 1024


async def measure(size):
    with tempfile.TemporaryDirectory(prefix="romstart-benchmark-") as directory:
        root = Path(directory)
        os.environ["XDG_CONFIG_HOME"] = str(root / "config")
        os.environ["XDG_DATA_HOME"] = str(root / "data")
        store = Store()
        roms = root / "roms"
        references = store.config / "references"
        references.mkdir(parents=True)
        store.save_settings(Settings(rom_directory=str(roms), scan_on_startup=False))
        cores = {"mame": Core("mame", "Synthetic MAME")}
        with (references / "mame.txt").open("w") as reference:
            for index in range(size):
                system, suffix = ("arcade", "zip") if index % 2 == 0 else ("nes", "nes")
                folder = roms / system / f"batch-{index // 500:03}"
                if index % 500 < 2:
                    folder.mkdir(parents=True, exist_ok=True)
                stem = f"game-{index:05}"
                (folder / f"{stem}.{suffix}").touch()
                if system == "arcade":
                    reference.write(f"{stem}\tSynthetic Title {index:05} (Demo)\n")

        before_rss = rss_mib()
        settings = store.load_settings()
        started = time.perf_counter()
        result = scan(roms)
        games = resolve_arcade_names(result.games, cores, {}, load_references(settings, store.config))
        scan_time = time.perf_counter() - started
        assert len(games) == size and result.inaccessible == 0

        with patch("romstart.app.installed_cores", return_value=cores), patch("romstart.app.omarchy_theme", return_value=None):
            app = RomStart(store)
            app.games = games
            started = time.perf_counter()
            async with app.run_test(size=(96, 28)) as pilot:
                await pilot.pause()
                population = time.perf_counter() - started
                search = app.query_one("#search", Input)
                query_times = []
                for query in ("tItLe 000", "game-000", ""):
                    with search.prevent(Input.Changed):
                        search.value = query
                    start = time.perf_counter()
                    app.show_games()
                    await pilot.pause()
                    query_times.append(time.perf_counter() - start)
                assert len(app.visible_games) == size
                game_list = app.query_one("#games")
                navigation = []
                for action in (game_list.action_last, game_list.action_page_up,
                               game_list.action_first, game_list.action_page_down):
                    start = time.perf_counter()
                    action()
                    await pilot.pause()
                    navigation.append(time.perf_counter() - start)
                end_rss = rss_mib()
    return {"games": size, "scan_ms": round(scan_time * 1000, 1), "population_ms": round(population * 1000, 1),
            "search_ms": [round(value * 1000, 1) for value in query_times],
            "navigation_median_ms": round(median(navigation) * 1000, 1),
            "rss_mib": round(end_rss, 1), "incremental_rss_mib": round(end_rss - before_rss, 1)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("games", type=int, choices=(1000, 10000, 50000))
    args = parser.parse_args()
    print(json.dumps(asyncio.run(measure(args.games))), flush=True)
