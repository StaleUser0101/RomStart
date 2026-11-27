# Changelog

## 0.1.0 (unreleased)

- Add the two-panel terminal library, search, favorites, and recently played.
- Discover nested ROMs in ES-DE system folders and collapse supported multi-disc
  playlists and disc image components.
- Add XDG persistence, General settings, and native RetroArch launch using
  installed compatible cores.
- Follow the active Omarchy palette with a terminal palette fallback.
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
- Add Appearance settings with automatic Omarchy colors, terminal ANSI colors,
  and six attributed presets. Preview selections immediately and save or discard
  them with the shared Settings actions.
