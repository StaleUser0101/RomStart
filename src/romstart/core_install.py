"""Verify and install compatible native packages through pacman."""

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .retroarch import CORE_SUFFIX, NATIVE_CORE_DIR

# Packages whose published names differ from the libretro library identifiers.
PACKAGE_NAMES = {
    "mednafen_pce": ("libretro-beetle-pce",),
    "mednafen_pce_fast": ("libretro-beetle-pce-fast",),
    "mednafen_psx": ("libretro-beetle-psx",),
    "mednafen_psx_hw": ("libretro-beetle-psx-hw",),
    "mednafen_supergrafx": ("libretro-beetle-supergrafx",),
    "mupen64plus_next": ("libretro-mupen64plus-next",),
    "parallel_n64": ("libretro-parallel-n64",),
}


@dataclass(frozen=True)
class Package:
    target: str
    core: str
    pacman: str
    sudo: str

    def install(self) -> int:
        # sudo and pacman own their prompts and use the inherited terminal.
        return subprocess.run([self.sudo, self.pacman, "-S", "--needed", "--", self.target],
                              check=False).returncode


def available_packages(core_ids: list[str], directory: str) -> list[Package]:
    pacman = shutil.which("pacman")
    sudo = shutil.which("sudo")
    if not pacman or not sudo or not core_ids:
        return []
    try:
        if Path(directory).expanduser().resolve() != NATIVE_CORE_DIR:
            return []
    except (OSError, RuntimeError, ValueError):
        return []
    libraries = {
        str(NATIVE_CORE_DIR / f"{core_id}{CORE_SUFFIX}").lstrip("/"): core_id
        for core_id in core_ids
    }
    try:
        repository = subprocess.run([pacman, "-Sl"], capture_output=True, text=True,
                                    check=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return []
    available: dict[str, list[str]] = {}
    for line in repository.stdout.splitlines():
        fields = line.split()
        if len(fields) >= 3 and "[installed" not in line:
            repo, name = fields[:2]
            available.setdefault(name, []).append(f"{repo}/{name}")
    try:
        owners = subprocess.run(
            [pacman, "-F", "--machinereadable", "--", *libraries],
            capture_output=True, text=True, check=False, timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        owners = None

    targets: dict[str, str] = {}
    if owners is not None:
        for line in owners.stdout.splitlines():
            fields = line.split("\0")
            if len(fields) == 4:
                repo, name, _, path = fields
                target = f"{repo}/{name}"
                if path in libraries and target in available.get(name, ()):
                    targets.setdefault(libraries[path], target)
    for core_id in core_ids:
        if core_id not in targets:
            base = "libretro-" + core_id.lower().replace("_", "-")
            names = (*PACKAGE_NAMES.get(core_id, ()), base, base + "-git")
            for name in names:
                if name in available:
                    targets[core_id] = available[name][0]
                    break
    return [Package(targets[core], core, pacman, sudo) for core in core_ids if core in targets]
