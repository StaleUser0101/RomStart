"""Native RetroArch core discovery, compatibility and launch arguments."""

import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from .config import Settings, retroarch_path
from .library import SYSTEMS, Game

CORE_SUFFIX = "_libretro.so"
NATIVE_CORE_DIR = Path("/usr/lib/libretro")
INFO_LINE = re.compile(r'^\s*(\w+)\s*=\s*"([^"]*)"\s*(?:#.*)?$')


@dataclass(frozen=True)
class Core:
    id: str
    name: str
    extensions: tuple[str, ...] = ()


def core_metadata(core_id: str, directories: tuple[Path, ...]) -> Core:
    fallback = core_id.replace("_", " ").replace("-", " ").title()
    for directory in directories:
        try:
            lines = (directory / f"{core_id}_libretro.info").read_text(encoding="utf-8-sig").splitlines()
        except (OSError, UnicodeError):
            continue
        values = {}
        for line in lines:
            if match := INFO_LINE.fullmatch(line):
                values[match[1]] = match[2].strip()
        extensions = tuple(
            extension.strip().lower().lstrip(".")
            for extension in values.get("supported_extensions", "").split("|")
            if extension.strip()
        )
        name = values.get("corename") or values.get("display_name")
        if name or extensions:
            return Core(core_id, name or fallback, extensions)
    return Core(core_id, fallback)


def installed_cores(settings: Settings) -> dict[str, Core]:
    directory = Path(settings.core_directory).expanduser()
    info_paths = (directory, directory.parent / "info", Path("/usr/share/libretro/info"))
    configured = retroarch_path("libretro_info_path")
    if configured is not None:
        info_paths = (configured, *info_paths)
    try:
        ids = [
            path.name.removesuffix(CORE_SUFFIX)
            for path in directory.glob(f"*{CORE_SUFFIX}") if path.is_file()
        ]
    except (OSError, ValueError):
        return {}
    return {core_id: core_metadata(core_id, info_paths) for core_id in ids}


def compatible_cores(system: str, installed: dict[str, Core]) -> list[Core]:
    return [installed[core_id] for core_id in SYSTEMS[system].cores if core_id in installed]


def game_core(system: str, installed: dict[str, Core], preferences: dict[str, str]) -> Core | None:
    choices = compatible_cores(system, installed)
    configured = preferences.get(system)
    if configured is not None:
        return next((core for core in choices if core.id == configured), None)
    return choices[0] if choices else None


class CoreUnavailable(ValueError):
    """The selected game needs a core before RetroArch can run."""


def launch_args(settings: Settings, game: Game, core: Core | None) -> list[str]:
    executable = shutil.which(str(Path(settings.executable).expanduser()))
    if executable is None:
        raise ValueError("RetroArch executable is unavailable. Check Settings / General.")
    if core is None or core.id not in SYSTEMS[game.system].cores:
        raise CoreUnavailable("Choose or install a compatible core for this system.")
    core_path = Path(settings.core_directory).expanduser() / f"{core.id}{CORE_SUFFIX}"
    if not core_path.is_file() or not os.access(core_path, os.R_OK):
        raise CoreUnavailable(f"{core.name} is unavailable. Choose or reinstall the core.")
    if not game.path.exists():
        raise ValueError("The selected ROM is missing. Check that the library is mounted.")
    if not game.path.is_file() or not os.access(game.path, os.R_OK):
        raise ValueError("The selected ROM is inaccessible.")
    args = [executable]
    if settings.fullscreen:
        args.append("--fullscreen")
    return args + ["-L", str(core_path.absolute()), str(game.path.absolute())]
