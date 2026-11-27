"""Read and apply independent arcade naming references."""

import re
from dataclasses import dataclass, field, replace
from functools import lru_cache
from importlib.resources import files
from pathlib import Path

from .config import Settings, atomic_write
from .library import ARCADE, SYSTEMS, Game, display_name, normalize_name
from .retroarch import Core, game_core

KINDS = {"fbneo": "FinalBurn Neo", "mame": "MAME"}
CONTROL = re.compile(r"[\x00-\x1f\x7f]")


@dataclass(frozen=True)
class Reference:
    names: dict[str, str] = field(default_factory=dict)
    comments: tuple[str, ...] = ()
    issues: int = 0
    problem: str = ""


def validate_entry(key: str, name: str) -> tuple[str, str]:
    if (
        not key or key in {".", ".."} or key.startswith("#") or "/" in key or "\\" in key
        or key.casefold().endswith((".zip", ".7z", ".chd")) or CONTROL.search(key)
    ):
        raise ValueError("Enter a ROM basename without a path or file extension.")
    if not name or CONTROL.search(name):
        raise ValueError("Enter a display name on a single line without tabs.")
    return key.casefold(), name


def parse_reference(content: str) -> Reference:
    names = {}
    comments = []
    issues = 0
    for line in content.removeprefix("\ufeff").split("\n"):
        line = line.rstrip("\r")
        if line.lstrip().startswith("#"):
            comments.append(line)
            continue
        if not line.strip():
            continue
        try:
            key, name = line.split("\t")
            key, name = validate_entry(key.strip(), name.strip())
            if key in names:
                raise ValueError("Duplicate entry")
        except ValueError:
            issues += 1
            continue
        names[key] = name
    return Reference(names, tuple(comments), issues)


def read_reference(path: Path) -> Reference:
    try:
        if path.exists() and not path.is_file():
            return Reference(problem="Invalid reference path. Choose a UTF-8 text file.")
        return parse_reference(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return Reference(problem="Reference file missing.")
    except UnicodeError:
        return Reference(problem="Invalid UTF-8 reference file.")
    except (OSError, ValueError) as error:
        return Reference(problem=f"Could not read reference file: {error}")


def reference_text(reference: Reference) -> str:
    rows = [*reference.comments, *(f"{key}\t{reference.names[key]}" for key in sorted(reference.names))]
    return "\n".join(rows) + "\n" if rows else ""


def write_reference(path: Path, reference: Reference) -> None:
    atomic_write(path, reference_text(reference))


def managed_path(config: Path, kind: str) -> Path:
    return config / "references" / f"{kind}.txt"


def reference_path(settings: Settings, config: Path, kind: str) -> Path:
    value = getattr(settings, f"{kind}_reference")
    return Path(value).expanduser().absolute() if value else managed_path(config, kind)


@lru_cache(maxsize=len(KINDS))
def bundled_reference(kind: str) -> Reference:
    return parse_reference(files(__package__).joinpath("defaults", f"{kind}.txt").read_text(encoding="utf-8"))


def default_reference(config: Path, kind: str) -> Reference:
    if kind == "fbneo":
        local = config / "references" / "defaults" / "fbneo.txt"
        data = read_reference(local)
        if data.problem != "Reference file missing.":
            return data
    return bundled_reference(kind)


def load_reference(settings: Settings, config: Path, kind: str) -> Reference:
    try:
        path = reference_path(settings, config, kind)
    except (RuntimeError, ValueError) as error:
        return Reference(problem=f"Invalid reference path: {error}")
    data = read_reference(path)
    if path == managed_path(config, kind) and data.problem == "Reference file missing.":
        return default_reference(config, kind)
    return data


def load_references(settings: Settings, config: Path) -> dict[str, Reference]:
    return {kind: load_reference(settings, config, kind) for kind in KINDS}


def resolve_arcade_names(
    games: list[Game], cores: dict[str, Core], preferences: dict[str, str], references: dict[str, Reference],
) -> list[Game]:
    systems = {game.system for game in games} & ARCADE
    if not systems:
        return games
    lookups = {}
    for system in systems:
        core = game_core(system, cores, preferences)
        core_id = preferences.get(system, core.id if core else SYSTEMS[system].cores[0])
        if core_id not in SYSTEMS[system].cores:
            continue
        if core_id == "fbneo":
            lookups[system] = references["fbneo"].names
        elif core_id.startswith(("mame", "hbmame")):
            lookups[system] = references["mame"].names

    resolved = []
    for game in games:
        if game.system in ARCADE:
            basename = game.path.stem
            description = lookups.get(game.system, {}).get(basename.casefold(), "")
            name = normalize_name(description, preserve_disc=False) or display_name(game.path, arcade=True)
            if name != game.name:
                game = replace(game, name=name)
        resolved.append(game)
    return sorted(resolved, key=lambda game: (game.name.casefold(), game.key))
