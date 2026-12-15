"""Regenerate the phosphor-green PNGs with librsvg's rsvg-convert."""
from pathlib import Path
from subprocess import run

assets = Path(__file__).resolve().parents[1] / "assets"
svg = (assets / "branding/romstart.svg.tpl").read_text()
svg = svg.replace("{{ icon_main }}", "#39FF14")
if "{{" in svg:
    raise ValueError("Unknown palette role")
for size in (32, 48, 64, 128, 256, 512):
    path = assets / f"linux/icons/hicolor/{size}x{size}/apps/romstart.png"
    run(["rsvg-convert", "-w", str(size), "-o", str(path)], input=svg.encode(), check=True)
(assets / "branding/romstart.png").write_bytes(path.read_bytes())
