#!/usr/bin/env python3
"""Convert official MAME list XML or a local XML DAT to RomStart TSV."""

import argparse
import os
import sys
import tempfile
from pathlib import Path

# Allow direct execution from a source checkout without an installed RomStart.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from romstart.arcade_dat import import_dat
from romstart.arcade_references import KINDS, reference_text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=KINDS)
    parser.add_argument("source", type=Path, help="XML, DAT, or ZIP containing one machine list")
    parser.add_argument("output", type=Path, help="Output TSV path")
    parser.add_argument("--force", action="store_true", help="Replace an existing output file")
    args = parser.parse_args()
    if args.output.exists() and not args.force:
        parser.error("Output already exists. Use --force only to replace it deliberately.")
    try:
        version, reference = import_dat(args.source, args.kind, args.output)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=args.output.parent, mode="w", encoding="utf-8",
                                         delete=False) as handle:
            temporary = Path(handle.name)
            try:
                handle.write(reference_text(reference))
                handle.close()
                if args.force:
                    os.replace(temporary, args.output)
                else:
                    os.link(temporary, args.output)
            finally:
                temporary.unlink(missing_ok=True)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"{KINDS[args.kind]}: {len(reference.names):,} entries ({version or 'version unspecified'})")


if __name__ == "__main__":
    main()
