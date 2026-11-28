# RomStart project instructions

- Use the display name RomStart and the tagline “Browse. Select. Play.” The Python package, executable, and future Arch package are `romstart`. The public repository is `StaleUser0101/RomStart`.
- Keep Python and Textual as the implementation stack. Target native Omarchy first, CachyOS second, and other Linux distributions where practical.
- Keep the bundled catalog focused on ROM folders and extensions with direct RetroArch core entries. Record the catalog’s upstream source, revision, and license in THIRD_PARTY.md when updating bundled data.
- Treat ROM libraries, RetroArch settings and data, and Omarchy themes as read-only from RomStart. Launch only RetroArch with a subprocess argument list. Obtain explicit approval before any system package installation.
- Use the bundled system catalog for system-to-core compatibility and libretro info files for names and supported formats. Preserve explicit per-system core choices and prompt for action if they become unavailable.
- Verify core package availability before offering installation. Leave authentication and package prompts to the native tools on the terminal.
- Use XDG configuration and data directories, human-readable files, and atomic replacements. Preserve favorites, history, and edited arcade references across unavailable storage and upgrades.
- Keep FBNeo and MAME reference files independent and use upstream machine lists. Keep external reference files read-only. Distribute only empty reference templates. Keep user-imported data out of the repository and distribution packages, and retain upstream attribution in converted files.
- Keep game identity tied to the ROM path. Render only visible game rows, keep Recently Played in play order, and serialize read-only library scans.
- Keep the interface compact and responsive. Support keyboard and mouse throughout, protect input fields from global shortcuts, and follow valid active Omarchy palettes live, with the built-in RomStart phosphor-green theme as the automatic fallback.
- Exclude artwork, video previews, scraping, standalone emulators, per-game core overrides, playlist importing, controller navigation, playtime tracking, ROM or BIOS downloading, auditing or rebuilding, RetroArch configuration editing, database engines, and telemetry.
- Keep the repository free of private identifiers, machine-specific paths and configuration, credentials, ROMs, BIOS files, and real collection names. Use synthetic fixtures.
- Keep version metadata, changelog, and usage documentation consistent. Use StaleUser0101 for project authorship and copyright. Use MIT for RomStart and its official icon, and preserve third-party notices.
- Develop incrementally. Run `PYTHONPATH=src python -m unittest discover -s tests -v` before handing off a milestone. Obtain authorization before publishing, pushing, or creating the public repository.
