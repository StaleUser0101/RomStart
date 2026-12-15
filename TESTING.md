# Development testing notes

## Launcher checks

Run `python -m unittest discover -s tests/installer -v` separately for isolated
quick installer tests. The main suite exercises the native renderer when
available. Check the final package in the application menu after installation,
upgrade and removal. Switch between Arcade, Papercraft and Original and verify
personal icons survive. Check that the command opens the same library.

## v0.2.0 release compatibility

StaleUser0101 confirmed native package installation and successful manual
application testing on Omarchy and CachyOS. The icon and desktop
entry appeared in the application menus and opened RomStart in a terminal.

## Quick installer on Omarchy

StaleUser0101 confirmed that the installer detected the existing native
RomStart v0.2.0 package and skipped reinstalling the current version. After
removing the package with Pacman, the streamed installer verified the release
package against `SHA256SUMS` and completed a fresh Pacman installation.

The RomStart entry and icon appeared in the application menu. RomStart opened
from the menu, retained the existing user configuration, and launched a game
successfully through RetroArch.

## Manual checks

- In pre-rename testing on Omarchy, PlayStation games launched successfully after
  explicitly selecting the installed **Beetle PSX HW** core.
- Manual checks also covered FinalBurn Neo and Game Boy Advance
  gameplay, the background RetroArch launch behavior, and the redesigned
  tabbed Settings interface.

## Settings review

1. Run `PYTHONPATH=src python -m romstart` and press **F2**.
2. Use the arrow keys on the tab bar or click a tab. Use **Tab** to reach
   the fields and buttons.
3. In **General**, try each **Browse** button. Enter opens a directory or
   selects a file. For a directory field, **Use Folder** selects the
   directory currently shown. **Up** or Backspace moves to its parent.
4. Edit a path or preference and a default core, then switch tabs. Use
   **Cancel** to discard the drafts or **Save** to keep both tabs' changes.
5. Resize the terminal and check that the bottom actions remain visible.


## Arcade reference review

1. Open **F2 → Arcade** and inspect the two loaded entry counts. Use **Import DAT**
   to validate an FBNeo Arcade XML DAT or MAME list, then Save and check the count.
2. Open **Edit**, search by basename or title, and add or edit an entry.
   Use **Use Changes**, then switch tabs and return. **Save** updates the
   library alphabetically and keeps favorites and recent games attached to
   their original paths.
3. Browse to an external TSV and edit a name. Save the edited local copy and
   confirm the external file is unchanged.
4. Try **Clear Reference**, decline the first confirmation, and then repeat
   and confirm. Use **Cancel** to preserve the current reference, or **Save**
   to apply the empty reference. Use an isolated profile for this check.


## Library review

The following library checks passed during manual testing.

1. Run `PYTHONPATH=src python -m romstart`. Open a populated system and search
   for part of a cleaned name or original ROM basename. Try an unmatched
   term, then press **Esc**.
2. Use the arrow keys, **Tab**, **Home**, **End**, **Page Up**, **Page Down**,
   and the mouse wheel in a long list. Click one row to select it, click
   its star to toggle favorites, and double-click its name or press
   **Enter** to launch.
3. Replay an item from **Recently Played** and confirm it moves to the top.
   Restart RomStart and check that history and favorites are preserved.
4. In a synthetic test library, add or remove a file and press **F5**.
   Press **F5** repeatedly during a scan and check that only one scan starts.
   Make the synthetic library root temporarily unavailable and confirm
   that favorites and history remain available when the library returns.

## Library benchmark

Run the headless benchmark from the source root:

```sh
for size in 1000 10000 50000; do
  PYTHONPATH=src python scripts/benchmark_library.py "$size"
done
```

The benchmark uses an isolated temporary XDG profile, nested NES and Arcade
directories, and a synthetic MAME naming reference with one entry per arcade
file. Each size runs in a fresh process. Scan time includes arcade name
resolution and reference loading. Population measures headless startup
with the resolved library available. Search and navigation timings include
a headless repaint. Navigation is the median of four Home, End, and page
operations. Memory is process RSS after the operations, including Python
and Textual. These measurements used a local tmpfs and a 96×28 viewport.

Each number is shown as baseline `eef1c0c` → Milestone 4.

| Games | Scan ms | Population ms | Title search ms | Basename search ms | Clear search ms | Navigation ms | RSS MiB |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | 9.6 → 16.2 | 149.1 → 136.4 | 72.0 → 44.1 | 46.7 → 35.6 | 49.2 → 45.0 | 71.6 → 46.2 | 49.5 → 48.2 |
| 10,000 | 103.0 → 81.9 | 334.1 → 140.9 | 75.3 → 46.8 | 46.7 → 47.8 | 128.0 → 35.2 | 45.3 → 49.6 | 70.4 → 63.7 |
| 50,000 | 585.3 → 483.7 | 1118.8 → 306.4 | 50.9 → 61.0 | 75.3 → 53.3 | 719.6 → 36.8 | 48.2 → 53.5 | 171.8 → 136.2 |

The baseline basename query searched display names only. The first title
query in Milestone 4 also builds the cached search terms. Timing varies with
the filesystem, terminal, and host load. An unresponsive network mount can
delay the background scan until the operating system returns.


## Library and Settings visual review

1. Run `PYTHONPATH=src python -m romstart`. Check the totals in the header and the
   sidebar’s Library and Systems sections. Switch among All Games, Favorites,
   Recently Played, and an individual system. Check the right-aligned System
   column in the first three views and the selected game’s details in each.
2. Use **/** to search, **Esc** to clear it, and **F** or the space left of a
   title to toggle favorites. Only favorited rows show a star. Press **Enter**
   with the game list focused to launch.
3. Open **F2**. Check the General, Systems & Cores, and Arcade tabs. Try
   keyboard and mouse navigation, and confirm that Save, Cancel, focused
   controls, and disabled controls are visually distinct.
4. Resize to 48×14 and verify the Settings actions remain reachable. While
   RomStart is open, switch between a light and a dark Omarchy palette and check
   the library and Settings. With isolated XDG paths, remove the palette, make
   it unreadable, or replace it with malformed TOML. Confirm the phosphor-green
   theme appears and that restoring a valid palette switches back automatically.
5. Start with isolated XDG paths and no Omarchy palette. Check the library,
   Settings, dropdowns, and dialogs for consistent colors. Verify selected rows,
   focused and disabled controls, amber library warnings, and red errors.
