"""Run RetroArch without sharing RomStart's terminal and keep bounded diagnostics."""

import re
import signal
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .config import Settings, xdg
from .library import Game
from .retroarch import Core, CoreUnavailable, launch_args

LOG_LIMIT = 128 * 1024
LOG_COUNT = 3
TRUNCATED = b"\n[Earlier diagnostic output omitted]\n"
BIOS_ERROR = re.compile(
    r"(?:\b(?:required|essential)\s+(?:\w+\s+)?(?:bios|firmware)\b.*(?:missing|not found)"
    r"|(?:missing|could not (?:find|load)|failed to (?:find|load))\s+(?:required\s+)?"
    r"(?:bios|firmware)(?:\s+file)?(?:\s*[:.!]|\s+[\w./-]+\.(?:bin|rom|zip))"
    r"|\b(?:bios|firmware)(?:\s+file)?\s+[\w./-]+\.(?:bin|rom|zip)\s+(?:is\s+)?(?:missing|not found)"
    r")",
    re.IGNORECASE,
)
NEO_GEO_ERROR = re.compile(
    r"(?:000-lo\.lo|sfix\.sfix|sp-s2\.sp1|sm1\.sm1).*\b(?:missing|not found)\b",
    re.IGNORECASE,
)
CONTENT_ERROR = re.compile(
    r"\b(?:failed to (?:load|open) content|error loading content|failed to load game|"
    r"romset is (?:unknown|invalid)|required files are missing)\b",
    re.IGNORECASE,
)
CORE_ERROR = re.compile(r"\bfailed to (?:open|load) libretro core\b", re.IGNORECASE)


@dataclass(frozen=True)
class LaunchResult:
    explanation: str = ""
    returncode: int | None = None
    log: Path | None = None
    output: str = ""
    configure_core: bool = False

    @property
    def exit_status(self) -> str:
        if self.returncode is None:
            return ""
        if self.returncode < 0:
            number = -self.returncode
            try:
                name = signal.Signals(number).name
            except ValueError:
                name = "unknown signal"
            return f"Signal {number} ({name})"
        return f"Exit code {self.returncode}"


def describe_exit(returncode: int, output: str, path: Path | None, core: Core | None) -> LaunchResult:
    neo_geo_error = NEO_GEO_ERROR.search(output) is not None
    bios_error = neo_geo_error or BIOS_ERROR.search(output) is not None
    content_error = CONTENT_ERROR.search(output) is not None
    core_error = CORE_ERROR.search(output) is not None
    if returncode < 0:
        if bios_error:
            explanation = "RetroArch crashed after reporting missing or unreadable BIOS files."
        elif content_error:
            explanation = "RetroArch crashed after reporting a content-loading error."
        else:
            explanation = "RetroArch was terminated unexpectedly."
    elif bios_error:
        explanation = "RetroArch reported missing or unreadable BIOS files."
    elif core_error:
        explanation = "RetroArch could not load the selected core library."
    elif content_error:
        explanation = "RetroArch could not load the selected content."
    elif returncode:
        explanation = "RetroArch exited with an error. View Details shows the available diagnostics."
    else:
        explanation = ""
    if neo_geo_error and core and core.id == "mame":
        explanation += " Check for neogeo.zip in the game folder or the MAME BIOS search path."
    return LaunchResult(explanation, returncode, path, output, core_error)


def run_game(settings: Settings, game: Game, core: Core | None, started: Callable[[], None]) -> LaunchResult:
    try:
        args = launch_args(settings, game, core)
    except CoreUnavailable as error:
        return LaunchResult(str(error), configure_core=True)
    except (OSError, ValueError) as error:
        return LaunchResult(str(error))

    directory = xdg("XDG_STATE_HOME", ".local/state") / "romstart" / "logs"
    path = None
    snapshot = b""
    returncode = None
    spawned = False
    try:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=directory, prefix="retroarch-", suffix=".log",
                                         mode="w+b", delete=False) as log:
            path = Path(log.name)
            older = sorted(
                (item for item in directory.glob("retroarch-*.log") if item != path),
                key=lambda item: item.stat().st_mtime_ns, reverse=True,
            )
            for item in older[LOG_COUNT - 1:]:
                item.unlink(missing_ok=True)
            head = bytearray()
            tail = bytearray()
            head_limit = LOG_LIMIT // 4
            tail_limit = LOG_LIMIT - head_limit - len(TRUNCATED)
            omitted = False
            log_ok = True
            with subprocess.Popen(
                args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, start_new_session=True,
            ) as process:
                spawned = True
                started()
                assert process.stdout is not None
                while chunk := process.stdout.read1(8192):
                    remaining = max(0, head_limit - len(head))
                    head.extend(chunk[:remaining])
                    tail.extend(chunk[remaining:])
                    if len(tail) > tail_limit:
                        del tail[:-tail_limit]
                        omitted = True
                    snapshot = head + (TRUNCATED if omitted else b"") + tail
                    if log_ok:
                        try:
                            log.seek(0)
                            log.write(snapshot)
                            log.truncate()
                            log.flush()
                        except OSError:
                            # Keep draining the pipe even if the state filesystem fills up.
                            log_ok = False
                returncode = process.wait()
            if not log_ok:
                path = None
    except OSError as error:
        if spawned:
            explanation = "Could not read RetroArch diagnostics"
        elif path:
            explanation = "Could not start RetroArch"
        else:
            explanation = "Could not prepare the RetroArch diagnostic log"
        return LaunchResult(f"{explanation}: {error}", returncode, path,
                            snapshot.decode("utf-8", errors="replace"))
    output = snapshot.decode("utf-8", errors="replace")
    return describe_exit(returncode, output, path, core)
