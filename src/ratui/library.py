"""Read-only discovery of games in ES-DE system folders."""

import json
import os
import re
import stat
from dataclasses import dataclass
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
CUE_FILE = re.compile(r'^\s*(?:FILE|DATAFILE|AUDIOFILE)\s+(?:"([^"]+)"|(\S+))\s+', re.I)


@dataclass(frozen=True)
class Game:
    system: str
    path: Path
    name: str

    @property
    def key(self) -> str:
        return str(self.path)


@dataclass
class ScanResult:
    games: list[Game]
    inaccessible: int


def display_name(path: Path, arcade: bool = False) -> str:
    if arcade:
        return path.stem
    return normalize_name(path.stem) or path.name


def normalize_name(name: str, *, preserve_disc: bool = True) -> str:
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
    return " ".join(name.split())


def components(path: Path) -> set[Path]:
    extension = path.suffix.lower()
    if extension not in {".m3u", ".cue", ".gdi", ".ccd", ".mds", ".toc"}:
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
    root = Path(os.path.abspath(root.expanduser()))
    games = []
    inaccessible = 0

    def on_error(_error: OSError) -> None:
        nonlocal inaccessible
        inaccessible += 1

    try:
        folders = list(root.iterdir())
    except OSError:
        return ScanResult([], 1)
    for folder in folders:
        system = SYSTEMS.get(folder.name)
        if system is None:
            continue
        try:
            if not folder.is_dir():
                continue
        except OSError as error:
            on_error(error)
            continue
        candidates = []
        hidden = set()
        for directory, dirs, names in os.walk(folder, onerror=on_error):
            dirs[:] = [name for name in dirs if not name.startswith(".")]
            for name in names:
                path = Path(directory, name)
                if name.startswith(".") or path.suffix.lower() not in system.extensions:
                    continue
                try:
                    if not stat.S_ISREG(path.stat().st_mode):
                        continue
                except OSError as error:
                    on_error(error)
                    continue
                candidates.append(path)
                hidden.update(components(path))
        games.extend(
            Game(folder.name, path, display_name(path, folder.name in ARCADE))
            for path in candidates if path not in hidden
        )
    games.sort(key=lambda game: (game.name.casefold(), game.key))
    return ScanResult(games, inaccessible)
