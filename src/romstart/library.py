"""Read-only discovery of games in recognized system folders."""

import json
import os
import re
import stat
from dataclasses import dataclass
from functools import cached_property
from importlib.resources import files
from pathlib import Path


@dataclass(frozen=True)
class System:
    name: str
    extensions: tuple[str, ...]
    cores: tuple[str, ...]


SYSTEMS = {
    key: System(name, tuple(extensions), tuple(cores))
    for key, (name, extensions, cores) in json.loads(
        files(__package__).joinpath("systems.json").read_text(encoding="utf-8")
    ).items()
}
ARCADE = {
    "arcade", "consolearcade", "cps", "cps1", "cps2", "cps3", "daphne", "fbneo",
    "laserdisc", "mame", "model2", "model3", "neogeo", "stv",
}
DISC = re.compile(r"\s*(?:disc|disk|cd)\s*\d+(?:\s+of\s+\d+)?\s*", re.I)
DESCRIPTORS = {".m3u", ".cue", ".gdi", ".ccd", ".mds", ".toc"}
CUE_FILE = re.compile(r'^\s*(?:FILE|DATAFILE|AUDIOFILE)\s+(?:"([^"]+)"|(\S+))\s+', re.I)


@dataclass(frozen=True)
class Game:
    system: str
    path: Path
    name: str

    @cached_property
    def key(self) -> str:
        return str(self.path)

    @cached_property
    def search_terms(self) -> tuple[str, str]:
        return self.name.casefold(), self.path.stem.casefold()

    def matches_search(self, term: str) -> bool:
        title, basename = self.search_terms
        return term in title or term in basename


@dataclass
class ScanResult:
    games: list[Game]
    inaccessible: int
    root_available: bool = True


def _normalize_spacing(name: str) -> str:
    return " ".join(name.replace("_", " & ").split())


def display_name(path: Path, arcade: bool = False) -> str:
    if not arcade and (name := normalize_name(path.stem)):
        return name
    fallback = path.stem if arcade else path.name
    return _normalize_spacing(fallback) if "_" in fallback else fallback


def normalize_name(name: str, *, preserve_disc: bool = True) -> str:
    if "(" not in name and "[" not in name:
        return _normalize_spacing(name)

    # Handle nested tags from the outside so inner disc labels stay inside metadata.
    stack = []
    removals = []
    for index, character in enumerate(name):
        if character in "([":
            stack.append((index, ")" if character == "(" else "]"))
        elif stack and character == stack[-1][1]:
            start, _ = stack.pop()
            if not stack:
                tag = name[start:index + 1]
                if not preserve_disc or not DISC.fullmatch(tag[1:-1]):
                    removals.append((start, index + 1))
    for start, end in reversed(removals):
        name = name[:start] + " " + name[end:]
    return _normalize_spacing(name)


def components(path: Path) -> set[Path]:
    extension = path.suffix.lower()
    if extension not in DESCRIPTORS:
        return set()
    if extension == ".ccd":
        return {path.with_suffix(".img"), path.with_suffix(".sub")}
    if extension == ".mds":
        return {path.with_suffix(".mdf")}
    entries = set()
    try:
        with path.open(encoding="utf-8-sig", errors="replace") as handle:
            for number, line in enumerate(handle):
                line = line.strip()
                if extension in {".cue", ".toc"}:
                    match = CUE_FILE.match(line)
                    line = (match[1] or match[2]) if match else ""
                elif extension == ".gdi":
                    fields = line.split(maxsplit=4)
                    line = fields[4].rsplit(maxsplit=1)[0].strip('"') if number and len(fields) == 5 else ""
                if line and not line.startswith("#"):
                    entries.add(Path(os.path.abspath(path.parent / line.replace("\\", "/"))))
    except OSError:
        return set()
    return entries


def scan(root: Path) -> ScanResult:
    try:
        root = Path(os.path.abspath(root.expanduser()))
        with os.scandir(root) as entries:
            folders = [entry for entry in entries if entry.name in SYSTEMS]
    except (OSError, RuntimeError, ValueError):
        return ScanResult([], 1, root_available=False)

    games = []
    inaccessible = 0
    for folder in folders:
        try:
            if not stat.S_ISDIR(folder.stat().st_mode):
                continue
        except OSError:
            inaccessible += 1
            continue

        system = SYSTEMS[folder.name]
        candidates = []
        hidden = set()
        pending = [folder.path]
        while pending:
            try:
                with os.scandir(pending.pop()) as entries:
                    for entry in entries:
                        if entry.name.startswith("."):
                            continue
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                pending.append(entry.path)
                                continue
                            extension = os.path.splitext(entry.name)[1].lower()
                            if extension not in system.extensions:
                                continue
                            if entry.is_symlink():
                                regular = stat.S_ISREG(entry.stat().st_mode)
                            else:
                                regular = entry.is_file(follow_symlinks=False)
                            if regular:
                                path = Path(entry.path)
                                candidates.append(path)
                                if extension in DESCRIPTORS:
                                    hidden.update(components(path))
                        except OSError:
                            inaccessible += 1
            except OSError:
                inaccessible += 1

        games.extend(
            Game(folder.name, path, display_name(path, folder.name in ARCADE))
            for path in candidates if path not in hidden
        )
    games.sort(key=lambda game: (game.name.casefold(), game.key))
    return ScanResult(games, inaccessible)
