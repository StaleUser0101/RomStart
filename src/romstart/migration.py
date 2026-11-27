"""Copy the legacy profile into a new XDG profile on first launch."""

import fcntl
import json
import os
import re
import shutil
import stat
import tempfile
import tomllib
from pathlib import Path


LEGACY_NAME = "ratui"
CONFIG_FILES = (
    "config.toml", "cores.toml", "references/fbneo.txt", "references/mame.txt",
    "references/defaults/fbneo.txt", "references/defaults/mame.txt",
)
DATA_FILES = ("favorites.json", "recent.json", "selection.json")
REFERENCE_KEYS = ("fbneo_reference", "mame_reference")


def _copy_file(source: Path, target: Path) -> None:
    try:
        mode = source.stat().st_mode
    except FileNotFoundError:
        return
    if stat.S_ISREG(mode):
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)


def _rebase_references(source: Path, staged: Path, destination: Path) -> None:
    config = staged / "config.toml"
    if not config.is_file():
        return
    try:
        text = config.read_text(encoding="utf-8")
        values = tomllib.loads(text)
    except ValueError:
        # Keep invalid legacy settings verbatim, as a fresh load would ignore them.
        return

    updates = {}
    source_root = source.resolve()
    for key in REFERENCE_KEYS:
        value = values.get(key)
        if not isinstance(value, str) or not value or "\x00" in value:
            continue
        try:
            relative = Path(value).expanduser().resolve().relative_to(source_root)
        except (ValueError, RuntimeError):
            continue
        if relative == Path("."):
            continue

        _copy_file(source_root / relative, staged / relative)
        updates[key] = str(destination / relative)
        # The application writes these two fields as top-level TOML strings.
        # Validate the complete edit below so unrelated keys and comments survive.
        pattern = rf"""^([ \t]*(?:{key}|"{key}"|'{key}')[ \t]*=[ \t]*)(?:"(?:[^"\\\n]|\\.)*"|'[^'\n]*')"""
        text = re.sub(pattern, lambda match: match[1] + json.dumps(updates[key], ensure_ascii=False),
                      text, count=1, flags=re.MULTILINE)

    if updates:
        if tomllib.loads(text) != values | updates:
            raise ValueError("Could not safely update the former profile’s reference paths.")
        config.write_text(text, encoding="utf-8")


def _migrate_directory(destination: Path, filenames: tuple[str, ...]) -> None:
    if os.path.lexists(destination):
        return
    source = destination.with_name(LEGACY_NAME)
    try:
        fd = os.open(source, os.O_RDONLY | os.O_DIRECTORY)
    except (FileNotFoundError, NotADirectoryError):
        return
    try:
        # Serialize concurrent launches without adding a lock file to the backup.
        fcntl.flock(fd, fcntl.LOCK_EX)
        if os.path.lexists(destination):
            return
        with tempfile.TemporaryDirectory(prefix=".romstart-migration-", dir=destination.parent) as temp:
            staged = Path(temp) / destination.name
            staged.mkdir(mode=0o700)
            for filename in filenames:
                _copy_file(source / filename, staged / filename)
            if "config.toml" in filenames:
                _rebase_references(source, staged, destination)
            # Publish a complete directory. A concurrent nonempty destination
            # cannot be replaced by a directory rename.
            if any(staged.iterdir()) and not os.path.lexists(destination):
                staged.rename(destination)
    finally:
        os.close(fd)


def migrate_legacy_profile(config: Path, data: Path) -> None:
    if config.resolve() == data.resolve():
        _migrate_directory(config, CONFIG_FILES + DATA_FILES)
    else:
        _migrate_directory(config, CONFIG_FILES)
        _migrate_directory(data, DATA_FILES)
