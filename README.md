# RATui

**Browse. Select. Play.**

RATui is a Linux terminal library and launcher for RetroArch. It targets
Omarchy and CachyOS and uses Python and Textual.

## Run the 0.1.0 prototype

From the project root with Python 3.11 or newer and Textual installed:

```sh
PYTHONPATH=src python -m ratui
```

To install in an isolated environment with pip:

```sh
python -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/ratui
```

Uninstall with `.venv/bin/python -m pip uninstall ratui`. RATui stores settings
in `${XDG_CONFIG_HOME:-~/.config}/ratui` and favorites, recent games, and
selection in `${XDG_DATA_HOME:-~/.local/share}/ratui`.

## Browse and play

Place ROMs in ES-DE folders such as `nes`, `snes`, or `psx` under
`~/Games/roms`, or set a different root in General settings. RATui scans
nested folders in the background and displays populated systems by default.
The catalog covers 154 systems with direct RetroArch core entries in the
upstream Linux definitions. Extension lists are system-wide. Individual cores
can support a narrower set of files.

| Key | Action |
| --- | --- |
| ↑ / ↓ | Move through the focused list |
| Page Up / Page Down | Move one page through a list |
| Home / End | Jump to the first or last list item |
| ← / → | Switch lists |
| Tab | Move focus |
| Enter | Activate the focused control or launch the selected game |
| / | Search the current list by display name or ROM basename |
| F | Toggle the selected favorite |
| F2 | Open Settings |
| F5 | Rescan |
| Esc | Cancel a dialog or clear search and return to the list |
| Q | Quit |

Scroll with the mouse wheel and click a row to select it. Double-click the
game name or press **Enter** to launch. Click a row’s star or press **F** to
toggle its favorite status. **Recently Played** lists the latest successful
plays first and moves replayed games to the top.

Search ignores capitalization and stays within the current category.
Press **Esc** to clear it and restore the full list. **F5** requests a
read-only rescan. RATui runs one scan at a time and shows the last in-memory
list if the same library root becomes unavailable. Favorites and play history
survive an unavailable mount. The scanner skips linked subdirectories inside
a system folder to prevent loops.

### Configure RetroArch cores

The native defaults are `/usr/bin/retroarch` and `/usr/lib/libretro`.
RATui reads the configured `libretro_directory` and `libretro_info_path` from
RetroArch where available. Set the executable, core directory, and fullscreen
flag in **F2 → General**. Browse opens a read-only file or folder picker.
Switch tabs to edit additional settings, then use the shared **Save** or
**Cancel** button.

Open **Systems & Cores** in Settings, select a system, choose a default core,
and click **Save**. Enable **Show all systems** to include empty systems.
The list uses the ES-DE catalog for system compatibility and libretro
`.info` files for friendly names and supported formats. **Automatic** uses
the first installed compatible core in catalog order. An explicit preference
is stored in `${XDG_CONFIG_HOME:-~/.config}/ratui/cores.toml` and remains selected
in your configuration if the library disappears. **Configure Core** in the
launch failure dialog opens the relevant system in Settings.

Select **Install core…** to look up missing cores. On pacman-based systems
such as Omarchy and CachyOS, RATui checks locally indexed repositories for
compatible packages. It uses package file records where available and checks
known or conventional libretro package names against the package index.
Review the exact repository/package shown before choosing **Install**.
RATui hands the terminal to sudo and pacman for their prompts. Automatic
installation targets the native core directory. On other distributions,
with a custom core directory, or when no package can be verified, install a
compatible core through the distribution or use RetroArch’s **Core Downloader**
if available. Point **General** at the directory containing the core and
reopen Settings to refresh discovery.

RetroArch launches using its existing configuration. RATui remains visible
while the game runs and accepts one game launch at a time. A clean exit adds
the game to **Recently Played** without resetting the library selection.

### Launch diagnostics

If RetroArch cannot start or reports a crash or content-loading failure, choose
**View Details** to see captured output and the log path. RATui stores the
three most recent logs in `${XDG_STATE_HOME:-~/.local/state}/ratui/logs`, with
a 128 KiB limit per launch. Long logs preserve the beginning and most recent
output. Logs can contain local file paths and should be reviewed before sharing.

For arcade BIOS errors, verify the selected core first. MAME looks for parent
archives such as `neogeo.zip` on its ROM search path. FinalBurn Neo has its
own BIOS search order. RATui leaves the ROM and BIOS libraries untouched.
See the [MAME core’s search path](https://github.com/libretro/mame/blob/master/src/osd/libretro/libretro-internal/retro_init.cpp)
and the [FinalBurn Neo BIOS documentation](https://docs.libretro.com/library/fbneo/#bios).

RATui follows Omarchy's active palette from its state directory, with support
for the older config-directory path. On other systems it uses terminal ANSI
colors.

## Arcade Game Names

RATui ships empty FinalBurn Neo and MAME reference templates. This keeps
third-party naming lists out of the distribution and lets you choose a list
that matches your ROM collection and the RetroArch core you use. For example,
use an FBNeo DAT for an FBNeo set and the MAME list from the release your MAME
set targets. Older MAME cores may use different set names from current releases.

RATui matches ROM basenames case-insensitively using the selected arcade core.
The library removes bracketed and parenthetical details from matched names.
Unmatched games display their original ROM basename. Importing and editing
references never modifies ROM files.

### FinalBurn Neo

1. Open the [official libretro FBNeo DAT directory](https://github.com/libretro/FBNeo/tree/master/dats).
   Use the repository revision that matches your collection if you use an older DAT.
2. Select **FinalBurn Neo (ClrMame Pro XML, Arcade only).dat**.
3. Use **Download raw file** on GitHub’s file page. If you use **Raw**, save
   the raw response as a `.dat` file.
4. In RATui, open **F2 → Arcade → FinalBurn Neo → Import DAT** and select
   the saved file. Review the entry count, confirm any replacement, and
   choose **Save**.

### MAME

1. Open the [official MAME releases page](https://github.com/mamedev/mame/releases).
2. Select the release that matches your core and ROM set, then expand its
   **Assets** list.
3. Download the **full driver information XML ZIP**. Its filename ends in
   `lx.zip`.
4. In RATui, open **F2 → Arcade → MAME → Import DAT** and select the ZIP
   directly. Review the entry count, confirm any replacement, and choose
   **Save**.

### Manage references

- **Import DAT** accepts compatible XML DAT and machine-list XML files, plus
  ZIP archives containing a single XML or XML DAT list. To update a reference,
  import the new source, review and confirm the replacement, then **Save**.
  An update replaces the local reference, including edits to that copy.
- **Browse** selects an existing UTF-8, tab-separated reference file.
- **Edit** opens the searchable name editor. Add or change entries using the
  ROM basename without its extension. Full descriptions are visible in the
  editor. Choose **Use Changes**, then **Save** to write the editable local
  copy.
- **Clear Reference** stages an empty local reference. Confirm before clearing
  a populated reference and choose **Save** to apply the change. **Cancel**
  leaves the previous reference active, and external reference files stay
  untouched.

Local reference copies are stored under
`${XDG_CONFIG_HOME:-~/.config}/ratui/references/` and survive installations
and upgrades. Imports and edits work offline after downloading the source.
See [third-party notices](THIRD_PARTY.md) for upstream terms.

## Appearance

Open **F2 → Appearance** and select a theme to preview it immediately.
**Save** keeps the selection for the next launch. **Cancel** or **Esc**
restores the saved choice.

- **Automatic (Omarchy)** follows the active Omarchy colors and picks up
  changes while RATui is open. If the palette is missing or unreadable,
  RATui uses terminal ANSI colors.
- **Terminal Default** uses the terminal’s ANSI palette independently of
  Omarchy.
- **Tokyo Night**, **Catppuccin Mocha**, **Gruvbox Dark**, **Nord**,
  **Everforest**, and **Catppuccin Latte** use built-in palettes. Latte is
  a light theme. See [third-party notices](THIRD_PARTY.md) for sources.

Theme settings apply inside RATui. Omarchy and terminal configuration
files remain untouched.

## Milestone scope

Disc handling recognizes M3U, CUE, GDI, CCD, MDS, and TOC references. ES-DE
standalone launch commands and custom system definitions are outside the
prototype.

For distribution, the planned artifacts are Python wheels, source archives,
and a native Arch package with a SHA256 checksum manifest. See
[third-party notices](THIRD_PARTY.md) for catalog provenance.

## Tests

See the [development testing notes](TESTING.md) for manual checks.

```sh
PYTHONPATH=src python -m unittest discover -s tests -v
```
