"""XDG settings and library state."""

import json
import os
import re
import tempfile
import tomllib
from dataclasses import asdict, dataclass, fields
from pathlib import Path


def xdg(variable: str, default: str) -> Path:
    value = Path(os.environ.get(variable, ""))
    return value if value.is_absolute() else Path.home() / default


def read_toml(path: Path) -> dict:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def atomic_write(path: Path, content: str | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=path.parent, mode="wb", delete=False
        ) as handle:
            temporary = Path(handle.name)
            handle.write(content.encode("utf-8") if isinstance(content, str) else content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def retroarch_path(key: str) -> Path | None:
    path = xdg("XDG_CONFIG_HOME", ".config") / "retroarch/retroarch.cfg"
    try:
        match = re.search(rf'^\s*{re.escape(key)}\s*=\s*"([^"]+)"', path.read_text(), re.M)
    except (OSError, UnicodeError):
        match = None
    if match:
        value = Path(match[1]).expanduser()
        if value.is_absolute():
            return value
    return None


@dataclass
class Settings:
    rom_directory: str = "~/Games/roms"
    executable: str = "/usr/bin/retroarch"
    core_directory: str = ""
    fullscreen: bool = True
    scan_on_startup: bool = True
    remember_selection: bool = True
    hide_empty: bool = True
    fbneo_reference: str = ""
    mame_reference: str = ""
    theme: str = "automatic"


class Store:
    def __init__(self) -> None:
        self.config = xdg("XDG_CONFIG_HOME", ".config") / "ratui"
        self.data = xdg("XDG_DATA_HOME", ".local/share") / "ratui"

    def load_settings(self) -> Settings:
        settings = Settings(core_directory=str(retroarch_path("libretro_directory") or "/usr/lib/libretro"))
        values = read_toml(self.config / "config.toml")
        for field in fields(settings):
            value = values.get(field.name)
            if isinstance(value, str) and (not value.strip() or "\x00" in value):
                continue
            if type(value) is type(getattr(settings, field.name)):
                setattr(settings, field.name, value)
        return settings

    def save_settings(self, settings: Settings) -> None:
        content = "".join(
            f"{key} = {json.dumps(value, ensure_ascii=False)}\n"
            for key, value in asdict(settings).items()
        )
        atomic_write(self.config / "config.toml", content)

    def load_core_preferences(self) -> dict[str, str]:
        return {
            system: core for system, core in read_toml(self.config / "cores.toml").items()
            if isinstance(core, str) and re.fullmatch(r"[\w-]+", core)
        }

    def save_core_preferences(self, preferences: dict[str, str]) -> None:
        content = "".join(
            f"{json.dumps(system)} = {json.dumps(core)}\n"
            for system, core in sorted(preferences.items())
        )
        atomic_write(self.config / "cores.toml", content)

    def load_state(self, filename: str) -> list[str]:
        try:
            data = json.loads((self.data / filename).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return [item for item in data if isinstance(item, str)] if isinstance(data, list) else []

    def save_state(self, filename: str, values: list[str]) -> None:
        atomic_write(self.data / filename, json.dumps(values, ensure_ascii=False, indent=2) + "\n")
