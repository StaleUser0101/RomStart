# RomStart v0.2.0

RomStart is a Linux terminal library and launcher for RetroArch. Browse your
ROM library by system with automatic folder recognition for 154 gaming systems.
Search by title or filename, mark favorites, and return to recently played games.
RomStart remembers per-system core choices, keeps the library open during
gameplay, and captures bounded launch diagnostics.

- RATui becomes RomStart. Existing profiles are copied into the new XDG
  locations on first launch, with the original profile kept as a backup.
- The library follows active Omarchy palettes live and uses RomStart’s
  phosphor-green theme when an Omarchy palette is unavailable.
- FinalBurn Neo and MAME references can be imported and edited independently.
  Both bundled templates start empty.
- The application menu uses the official RomStart icon and opens the app in
  the desktop’s configured terminal.

Native package installation and application menu launch were manually verified
on Omarchy and CachyOS.

## Downloads

- `romstart-0.2.0-1-any.pkg.tar.zst` for Arch Linux, Omarchy, and CachyOS.
- `romstart-0.2.0-py3-none-any.whl` for other Linux distributions with Python 3.11
  or newer. The wheel includes the desktop entry and hicolor PNGs.
- `romstart-0.2.0.tar.gz` for source builds.
- `SHA256SUMS` for verifying the downloads.

The native Arch package is unsigned. Verify its download with the supplied
SHA256 manifest. RomStart and its official icon are MIT-licensed.
Copyright © 2026 StaleUser0101.

See the [installation instructions](https://github.com/StaleUser0101/RomStart/blob/main/README.md),
[changelog](https://github.com/StaleUser0101/RomStart/blob/main/CHANGELOG.md), and
[third-party notices](https://github.com/StaleUser0101/RomStart/blob/v0.2.0/THIRD_PARTY.md).
