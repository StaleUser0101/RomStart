# RomStart

<img src="assets/branding/romstart.png" alt="RomStart application icon" width="128" height="128">

**Browse. Select. Play.**

RomStart is a Linux terminal library and launcher for RetroArch. It targets
Omarchy and CachyOS and uses Python and Textual.

## Run RomStart

From the project root with Python 3.11 or newer and Textual installed:

```sh
PYTHONPATH=src python -m romstart
```

To install in an isolated environment with pip:

```sh
python -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/romstart
```

Uninstall with `.venv/bin/python -m pip uninstall romstart`. RomStart stores settings
in `${XDG_CONFIG_HOME:-~/.config}/romstart` and favorites, recent games, and
selection in `${XDG_DATA_HOME:-~/.local/share}/romstart`.

On the first launch after upgrading, RomStart copies the former profile’s
settings, core choices, local arcade references, favorites, history, and
selection into its XDG directories. A destination directory that already
exists is skipped. The original profile stays available as a backup, and
reference files chosen outside that profile stay in place. Launch
diagnostics use the new state directory.

The planned Arch package is `romstart`. The planned GitHub repository is
`StaleUser0101/RomStart`.

## Test the Linux application menu entry

The desktop entry uses `Exec=romstart` and `Terminal=true`. Omarchy opens
terminal entries through its default-terminal launcher. Other desktops use
their own terminal launcher. Run these commands from the project root in a
POSIX shell.

If RomStart is already installed on the desktop session’s `PATH`, skip the
temporary executable setup. Otherwise, install into a dedicated environment
and expose its command through `~/.local/bin`. That directory must be on the
desktop session’s `PATH`.

```sh
data_dir="${XDG_DATA_HOME:-$HOME/.local/share}"
test_env="$data_dir/romstart-menu-test"
mkdir -p "$HOME/.local/bin"
python -m venv "$test_env"
"$test_env/bin/python" -m pip install .
ln -s "$test_env/bin/romstart" "$HOME/.local/bin/romstart"
```

With uv, use `uv venv "$test_env"` and
`uv pip install --python "$test_env/bin/python" .` in place of the two Python
installation commands.

Install the desktop entry and icons only if these destinations are unused or
contain assets from a previous RomStart menu test. The stable
`romstart.desktop` ID keeps repeated installs to a single entry.

```sh
data_dir="${XDG_DATA_HOME:-$HOME/.local/share}"
install -Dm644 assets/linux/applications/romstart.desktop "$data_dir/applications/romstart.desktop"
icons=assets/linux/icons/hicolor
for size in 32 48 64 128 256 512; do
    icon="${size}x${size}/apps/romstart.png"
    install -Dm644 "$icons/$icon" "$data_dir/icons/hicolor/$icon"
done
```

If you installed a previous menu-test icon in hicolor’s `scalable/apps`
directory, remove that copy so the launcher can select the approved PNG.

Run `command -v romstart` to verify the executable. On Omarchy, open Apps with
`omarchy-menu summon apps`, search for **RomStart**, and launch it. Verify that
one entry appears with the approved icon and that it opens RomStart in the
configured terminal.

The [approved master PNG](assets/branding/romstart.png) is also used in this
README. For native Arch packaging, install `assets/linux/applications/romstart.desktop`
to `/usr/share/applications/` and its six PNGs to
`/usr/share/icons/hicolor/<size>x<size>/apps/`.

To remove the menu test, delete only its desktop entry and icons. If you
created the dedicated executable and environment, remove those too.

```sh
data_dir="${XDG_DATA_HOME:-$HOME/.local/share}"
rm -f "$data_dir/applications/romstart.desktop"
for size in 32 48 64 128 256 512; do
    rm -f "$data_dir/icons/hicolor/${size}x${size}/apps/romstart.png"
done
```

```sh
test_env="${XDG_DATA_HOME:-$HOME/.local/share}/romstart-menu-test"
if [ "$(readlink "$HOME/.local/bin/romstart")" = "$test_env/bin/romstart" ]; then
    rm "$HOME/.local/bin/romstart"
    rm -r "$test_env"
fi
```

## Browse and play

Place ROMs in ES-DE folders such as `nes`, `snes`, or `psx` under
`~/Games/roms`, or set a different root in General settings. RomStart scans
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
game name or press **Enter** to launch. Click the space to the left of a game
title or press **F** to toggle its favorite status. Only favorites show a star. **Recently Played** lists the latest successful
plays first and moves replayed games to the top.

The header shows the total games and detected systems. All Games, Favorites,
and Recently Played show a System column. The details below the list show the
selected game’s title, system, core, and original ROM filename.

Search ignores capitalization and stays within the current category.
Press **Esc** to clear it and restore the full list. **F5** requests a
read-only rescan. RomStart runs one scan at a time and shows the last in-memory
list if the same library root becomes unavailable. Favorites and play history
survive an unavailable mount. The scanner skips linked subdirectories inside
a system folder to prevent loops.

### Configure RetroArch cores

The native defaults are `/usr/bin/retroarch` and `/usr/lib/libretro`.
RomStart reads the configured `libretro_directory` and `libretro_info_path` from
RetroArch where available. Set the executable, core directory, and fullscreen
flag in **F2 → General**. Browse opens a read-only file or folder picker.
Switch tabs to edit additional settings, then use the shared **Save** or
**Cancel** button.

Open **Systems & Cores** in Settings, select a system, choose a default core,
and click **Save**. Enable **Show all systems** to include empty systems.
The list uses the ES-DE catalog for system compatibility and libretro
`.info` files for friendly names and supported formats. **Automatic** uses
the first installed compatible core in catalog order. An explicit preference
is stored in `${XDG_CONFIG_HOME:-~/.config}/romstart/cores.toml` and remains selected
in your configuration if the library disappears. **Configure Core** in the
launch failure dialog opens the relevant system in Settings.

Select **Install core…** to look up missing cores. On pacman-based systems
such as Omarchy and CachyOS, RomStart checks locally indexed repositories for
compatible packages. It uses package file records where available and checks
known or conventional libretro package names against the package index.
Review the exact repository/package shown before choosing **Install**.
RomStart hands the terminal to sudo and pacman for their prompts. Automatic
installation targets the native core directory. On other distributions,
with a custom core directory, or when no package can be verified, install a
compatible core through the distribution or use RetroArch’s **Core Downloader**
if available. Point **General** at the directory containing the core and
reopen Settings to refresh discovery.

RetroArch launches using its existing configuration. RomStart remains visible
while the game runs and accepts one game launch at a time. A clean exit adds
the game to **Recently Played** without resetting the library selection.

### Launch diagnostics

If RetroArch cannot start or reports a crash or content-loading failure, choose
**View Details** to see captured output and the log path. RomStart stores the
three most recent logs in `${XDG_STATE_HOME:-~/.local/state}/romstart/logs`, with
a 128 KiB limit per launch. Long logs preserve the beginning and most recent
output. Logs can contain local file paths and should be reviewed before sharing.

For arcade BIOS errors, verify the selected core first. MAME looks for parent
archives such as `neogeo.zip` on its ROM search path. FinalBurn Neo has its
own BIOS search order. RomStart leaves the ROM and BIOS libraries untouched.
See the [MAME core’s search path](https://github.com/libretro/mame/blob/master/src/osd/libretro/libretro-internal/retro_init.cpp)
and the [FinalBurn Neo BIOS documentation](https://docs.libretro.com/library/fbneo/#bios).

## Arcade Game Names

RomStart ships empty FinalBurn Neo and MAME reference templates. This keeps
third-party naming lists out of the distribution and lets you choose a list
that matches your ROM collection and the RetroArch core you use. For example,
use an FBNeo DAT for an FBNeo set and the MAME list from the release your MAME
set targets. Older MAME cores may use different set names from current releases.

RomStart matches ROM basenames case-insensitively using the selected arcade core.
The library removes bracketed and parenthetical details from matched names.
Unmatched arcade games use their ROM basename as the display title. Across
the library, underscores in display titles become spaced ampersands. Importing
or editing references leaves ROM files untouched.

### FinalBurn Neo

1. Open the [official libretro FBNeo DAT directory](https://github.com/libretro/FBNeo/tree/master/dats).
   Use the repository revision that matches your collection if you use an older DAT.
2. Select **FinalBurn Neo (ClrMame Pro XML, Arcade only).dat**.
3. Use **Download raw file** on GitHub’s file page. If you use **Raw**, save
   the raw response as a `.dat` file.
4. In RomStart, open **F2 → Arcade → FinalBurn Neo → Import DAT** and select
   the saved file. Review the entry count, confirm any replacement, and
   choose **Save**.

### MAME

1. Open the [official MAME releases page](https://github.com/mamedev/mame/releases).
2. Select the release that matches your core and ROM set, then expand its
   **Assets** list.
3. Download the **full driver information XML ZIP**. Its filename ends in
   `lx.zip`.
4. In RomStart, open **F2 → Arcade → MAME → Import DAT** and select the ZIP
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
`${XDG_CONFIG_HOME:-~/.config}/romstart/references/` and survive installations
and upgrades. Imports and edits work offline after downloading the source.
See [third-party notices](THIRD_PARTY.md) for upstream terms.

## Appearance

RomStart follows the active Omarchy palette and updates while it is open. It
checks Omarchy’s state directory first and supports the older config-directory
path. If neither path provides a readable, valid palette, RomStart uses its
built-in phosphor-green theme. It automatically resumes following Omarchy when
a valid palette becomes available. Older manual theme preferences are ignored
and removed the next time you save Settings.

## Milestone scope

Disc handling recognizes M3U, CUE, GDI, CCD, MDS, and TOC references. ES-DE
standalone launch commands and custom system definitions are outside the
application.

For distribution, the planned artifacts are Python wheels, source archives,
and a native Arch package with a SHA256 checksum manifest. See
[third-party notices](THIRD_PARTY.md) for catalog provenance.

## Tests

See the [development testing notes](TESTING.md) for manual checks.

```sh
PYTHONPATH=src python -m unittest discover -s tests -v
```
