"""Regenerate the full-color PNGs with librsvg's rsvg-convert."""
from pathlib import Path
from subprocess import run

assets = Path(__file__).resolve().parents[1] / "assets"
svg = (assets / "branding/romstart.svg.tpl").read_text()
for role, color in dict(main="#16ee85", main_end="#83ffb6", mark="#ff586f",
                        red="#ff6674", orange="#ffcb54").items():
    svg = svg.replace("{{ icon_" + role + " }}", color)
if "{{" in svg:
    raise ValueError("Unknown palette role")
for size in (32, 48, 64, 128, 256, 512):
    path = assets / f"linux/icons/hicolor/{size}x{size}/apps/romstart.png"
    run(["rsvg-convert", "-w", str(size), "-o", str(path)], input=svg.encode(), check=True)
(assets / "branding/romstart.png").write_bytes(path.read_bytes())
