# Changelog

## 0.2.1

- Redraw the terminal and controller icon for small launchers and high-density displays.
- Follow Omarchy’s Arcade and Papercraft palettes and retain six full-color PNG sizes.
- Refresh managed launcher icons during installation, upgrade and removal.

## 0.2.0

- Rename RATui to RomStart. Use `romstart` for the command and Python package,
  and migrate the former profile into the new XDG directories on first launch.
- Complete the RetroArch library, compatible core selection, background
  launching and diagnostics, favorites, play history, and offline arcade
  reference imports and editing.
- Finalize the live Omarchy palette, compact library layout, fixed Settings
  dimensions, and display-title normalization.
- Use the built-in phosphor-green RomStart theme whenever a valid Omarchy
  palette is unavailable. Resume the active Omarchy theme automatically.
- Add the RomStart PNG icon and a Linux desktop entry that launches
  RomStart in the desktop’s terminal.
- Package RomStart for Arch Linux and provide a Python wheel with Linux menu
  assets and an isolated installation workflow.

## 0.1.0

- Add the two-panel terminal library, search, favorites, and recently played.
- Discover nested ROMs in recognized system folders and collapse supported multi-disc
  playlists and disc image components.
- Add XDG persistence, General settings, and native RetroArch launch using
  installed compatible cores.
- Add per-system default core settings, friendly libretro core names, and
  verified native core package lookup with explicit confirmation.
- Preserve the library selection on return from RetroArch and guide users to
  core settings when the configured core is unavailable.
- Run RetroArch without suspending RATui. Show launch status and a failure
  dialog with bounded per-launch diagnostics.
- Resolve arcade game names with independent FBNeo and MAME references.
  Add the Arcade settings tab, a paged name editor, and offline conversion.
- Ship empty arcade reference templates and use an explicit Clear Reference
  action for local copies.
- Search cleaned display names and ROM basenames within the selected category.
- Render visible game rows on demand, with mouse selection, double-click
  launching, and clickable favorites.
- Keep Recently Played in reverse play order and serialize read-only rescans.
- Show library totals, separate navigation sections, cross-system game columns,
  and selected-game details. Improve focus, search, and shortcut visibility.
- Refine General, Systems & Cores, and Arcade controls for narrow, light, and
  dark terminals.
- Follow Omarchy colors live with terminal ANSI fallback. Retire manual
  palettes and migrate existing preferences on Settings save.
