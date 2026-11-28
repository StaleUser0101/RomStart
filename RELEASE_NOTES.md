# RomStart v0.2.0

RomStart is a Linux terminal library and launcher for RetroArch. Browse your
ROM library by system, search by title or filename, mark favorites, and return
to recently played games. RomStart remembers per-system core choices, keeps
the library open during gameplay, and captures bounded launch diagnostics.

- RATui becomes RomStart. Existing profiles are copied into the new XDG
  locations on first launch, with the original profile kept as a backup.
- The library follows active Omarchy palettes live and uses RomStart’s
  phosphor-green theme when an Omarchy palette is unavailable.
- FinalBurn Neo and MAME references can be imported and edited independently.
  Both bundled templates start empty.
- The application menu uses the official RomStart icon and opens the app in
  the desktop’s configured terminal.

## Downloads

- `romstart-0.2.0-1-any.pkg.tar.zst` for Arch Linux, Omarchy, and CachyOS.
- `romstart-0.2.0-py3-none-any.whl` for other Linux distributions with Python 3.11
  or newer. The wheel includes the desktop entry and hicolor PNGs.
- `romstart-0.2.0.tar.gz` for source builds.
- `SHA256SUMS` for verifying the downloads.

See the [installation instructions](README.md), [changelog](CHANGELOG.md), and
[third-party notices](THIRD_PARTY.md).
