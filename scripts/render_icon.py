"""Generate the Omarchy template and transparent PNGs with librsvg's rsvg-convert."""
from pathlib import Path
from subprocess import run

assets = Path(__file__).resolve().parents[1] / "assets"
master = assets / "branding/romstart.svg"
svg = master.read_text()
template = svg.replace("#63d945", "{{ icon_main }}").replace("#8bee69", "{{ icon_main_end }}")
master.with_suffix(".svg.tpl").write_text(template)
for size in (32, 48, 64, 128, 256, 512):
    path = assets / f"linux/icons/hicolor/{size}x{size}/apps/romstart.png"
    run(["rsvg-convert", "-w", str(size), "-o", str(path)], input=svg.encode(), check=True)
(assets / "branding/romstart.png").write_bytes(path.read_bytes())
