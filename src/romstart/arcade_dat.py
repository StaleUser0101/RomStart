"""Convert local arcade machine lists into RomStart references."""

import re
import xml.etree.ElementTree as ET
from contextlib import ExitStack
from pathlib import Path
from zipfile import BadZipFile, ZipFile
from zlib import error as ZlibError

from .arcade_references import KINDS, Reference, validate_entry

FBNEO_NAME = re.compile(r"final\s*burn|\bfbneo\b", re.I)
MAME_NAME = re.compile(r"\bmame\b", re.I)
SOURCE_FIELDS = ("name", "description", "author", "homepage", "url", "license", "copyright", "comment")


def parse_dat(stream, kind: str) -> tuple[str, Reference]:
    names = {}
    metadata = {}
    version = ""
    depth = 0
    for event, element in ET.iterparse(stream, events=("start", "end")):
        if event == "start":
            depth += 1
            if depth == 1:
                root = element
                if root.tag != "datafile" and not (kind == "mame" and root.tag == "mame"):
                    raise ValueError(f"Expected {KINDS[kind]} machine-list XML.")
                version = " ".join(root.get("build", "").split())
            continue
        if depth == 2:
            if element.tag == "header":
                version = " ".join(element.findtext("version", version).split())
                metadata = {
                    field: " ".join(element.findtext(field, "").split())
                    for field in SOURCE_FIELDS
                }
            if element.tag in {"machine", "game"} and not (
                element.get("isbios") == "yes" or element.get("isdevice") == "yes"
                or element.get("runnable") == "no"
            ):
                key = element.get("name", "").strip()
                title = " ".join(element.findtext("description", "").split())
                try:
                    key, title = validate_entry(key, title)
                except ValueError as error:
                    raise ValueError(f"Invalid machine record ({key or 'missing identifier'}): {error}") from error
                if key in names:
                    raise ValueError(f"Duplicate machine identifier: {key}")
                names[key] = title
            root.remove(element)
        depth -= 1
    if not names:
        raise ValueError("The source contains no machine names.")

    if root.tag == "datafile":
        identity = " ".join(metadata.get(field, "") for field in ("name", "description", "author"))
        is_fbneo = FBNEO_NAME.search(identity) is not None
        if kind == "mame" and (is_fbneo or not MAME_NAME.search(identity)):
            raise ValueError("Expected MAME list XML or an XML DAT with a MAME header.")
        if kind == "fbneo" and not is_fbneo and MAME_NAME.search(identity):
            raise ValueError("This DAT identifies MAME. Import it in the MAME section.")

    comments = [f"# {KINDS[kind]} machine names ({version or 'version unspecified'})"]
    if root.tag == "mame":
        comments.append("# MAMEdev and contributors. The source version’s license applies.")
    else:
        comments.extend(f"# Source {field}: {value}" for field, value in metadata.items() if value)
        comments.append("# Converted from a local XML DAT. See THIRD_PARTY.md for upstream terms.")
    return version, Reference(names, tuple(comments))


def import_dat(path: Path, kind: str, destination: Path) -> tuple[str, Reference]:
    try:
        if path.suffix.lower() not in {".dat", ".xml", ".zip"}:
            raise ValueError("Choose a .dat, .xml, or ZIP containing one XML file.")
        if not path.is_file():
            raise ValueError("The source file is missing or is not a regular file.")
        if path.resolve() == destination.resolve():
            raise ValueError("Choose a source file separate from the reference destination.")
        with ExitStack() as stack:
            if path.suffix.lower() == ".zip":
                archive = stack.enter_context(ZipFile(path))
                members = [name for name in archive.namelist() if name.lower().endswith((".xml", ".dat"))]
                if len(members) != 1:
                    raise ValueError("Expected one XML or DAT file in the ZIP archive.")
                stream = stack.enter_context(archive.open(members[0]))
            else:
                stream = stack.enter_context(path.open("rb"))
            return parse_dat(stream, kind)
    except (ET.ParseError, BadZipFile, EOFError, LookupError, OSError, RuntimeError, ZlibError) as error:
        raise ValueError(f"Could not read the machine list: {error}") from error
