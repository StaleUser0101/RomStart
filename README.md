# RomStart

<img src="assets/branding/romstart.png" alt="RomStart application icon" width="128" height="128">

**Browse. Select. Play.**

RomStart is a lightweight terminal frontend for RetroArch from StaleUser0101.
The native package targets Omarchy and CachyOS.

- Browse system-based ROM folders and search by title or filename.
- Mark favorites, revisit recent games, and choose a RetroArch core per system.
- Import and edit independent FinalBurn Neo and MAME naming references.
- Follow the active Omarchy palette live or use the built-in phosphor-green theme.

## Launcher icon

With Omarchy’s Arcade or Papercraft set, the terminal and controller follow
the desktop icon palette even while RomStart is closed. Original, missing
palettes and other desktops use the green PNGs at 32, 48, 64, 128, 256 and
512 pixels. An existing personal icon takes precedence. The native package
supplies both templates. Quick Install in standalone mode links them under
`~/.config/omarchy/icons/{arcade,papercraft}/` when supported, skipping
personal replacements and cloned sets. Removal leaves personal icons alone.
If the session is unavailable, the next theme switch refreshes the launcher.

## Quick Install

Run as your regular user from an interactive terminal.

```sh
curl -fsSL https://raw.githubusercontent.com/StaleUser0101/RomStart/main/install.sh | bash
```

To inspect the installer before running it, download a local copy and read it
with your preferred pager or editor.

```sh
curl --disable --proto '=https' --proto-redir '=https' -fsSL \
  https://raw.githubusercontent.com/StaleUser0101/RomStart/main/install.sh -o install.sh
less install.sh
bash install.sh
```

The installer detects your distribution from `/etc/os-release` and selects the
latest stable GitHub release. On Omarchy, CachyOS, and other Arch-based
distributions it uses the native Pacman package. On other Linux distributions
it installs the wheel and its dependencies in a dedicated user-level virtual
environment. Both methods install the official menu entry and six hicolor PNG
icons. For standalone menu launching, include `~/.local/bin` in your desktop
session's `PATH`.

Quick Install requires Bash, curl, Python 3.11+, `sha256sum`, `flock`, and standard
Linux utilities. Native installation also requires Pacman, `vercmp` for upgrades,
`bsdtar`, and sudo. The native build requires the system Python major and minor
version it was packaged for (Python 3.14 for v0.2.1). Standalone requires Python
venv and ensurepip support (for example, `python3-venv` on Debian and Ubuntu)
and access to PyPI for dependency wheels.

Quick Install verifies the selected release asset against its published
`SHA256SUMS.txt` entry and checks the package metadata before asking for confirmation.
Pacman applies your existing signature policy to the unsigned native package.
Run Quick Install again to upgrade. A current installation is skipped, and
newer versions are kept. On an Arch-based distribution, Quick Install can also
switch an installer-managed standalone installation to Pacman after you
confirm the migration. Independently managed installs require manual removal
before switching methods.

Remove a quick-installer standalone installation with the downloaded script
and remove a native installation with Pacman.

```sh
bash install.sh --uninstall
# For a native installation
sudo pacman -R romstart
```

Upgrades, migration, and removal preserve settings, core preferences, favorites,
recently played history, and imported arcade references. RomStart keeps its
automatic Omarchy theme integration and phosphor-green fallback. Gameplay
requires RetroArch and compatible libretro cores, which you install separately.

## Download v0.2.1

| Download | Use |
| --- | --- |
| [Arch package](https://github.com/StaleUser0101/RomStart/releases/download/v0.2.1/romstart-0.2.1-1-any.pkg.tar.zst) | Arch Linux, Omarchy, and CachyOS |
| [Python wheel](https://github.com/StaleUser0101/RomStart/releases/download/v0.2.1/romstart-0.2.1-py3-none-any.whl) | General Linux installation with Python 3.11+ |
| [Python source distribution](https://github.com/StaleUser0101/RomStart/releases/download/v0.2.1/romstart-0.2.1.tar.gz) | Build from source |
| [SHA256SUMS.txt](https://github.com/StaleUser0101/RomStart/releases/download/v0.2.1/SHA256SUMS.txt) | Verify downloads |

The native Arch package is unsigned. Verify the download against the provided
SHA256 manifest before installation.

## Screenshots

The screenshots use a synthetic library and sample paths.

![RomStart library with the built-in phosphor-green theme](assets/screenshots/library.png)

![RomStart General Settings](assets/screenshots/settings.png)

## System requirements

- Linux with a terminal. Python 3.11 or newer is required. The Arch package
  installs its Python dependencies through pacman. The wheel uses an isolated
  Python environment with pip.
- A native RetroArch installation, compatible libretro cores, and your own
  ROM library for gameplay. You can browse the library before installing cores.
- An XDG-compatible desktop and a configured terminal for application menu
  launching. The `romstart` command also runs directly in a terminal.

## Manual install on Arch, Omarchy, or CachyOS

Download `romstart-0.2.1-1-any.pkg.tar.zst` and `SHA256SUMS.txt` from the release
assets. If you previously installed the menu test, follow the cleanup steps
below first. On an up-to-date system, run from the download directory:

```sh
sha256sum --ignore-missing --check SHA256SUMS.txt
sudo pacman -U ./romstart-0.2.1-1-any.pkg.tar.zst
```

Launch **RomStart** from the application menu, or run `romstart`. On Omarchy,
`omarchy-menu summon apps` opens the Apps menu. Install or upgrade the package
with `pacman -U` and remove it with:

```sh
sudo pacman -R romstart
```

Pacman installs the command, Python modules, menu entry, hicolor PNGs, and
license notices. To build locally, place the matching `romstart-0.2.1.tar.gz`
source distribution alongside `PKGBUILD` and `romstart.install`. For distribution,
use Arch devtools with the stable core and extra repositories in a fresh
directory containing only those three files. Run as a regular account.

```sh
makepkg --verifysource || exit 1
work=$(mktemp -d) || exit 1
mkdir "$work/cache" "$work/chroot"
mkarchroot -c "$work/cache" -C /usr/share/devtools/pacman.conf.d/extra.conf \
  -M /usr/share/devtools/makepkg.conf.d/x86_64.conf "$work/chroot/root" \
  base-devel python python-rich python-textual hicolor-icon-theme \
  python-build python-installer python-setuptools || exit 1
PACKAGER=StaleUser0101 makechrootpkg -c -r "$work/chroot" -l clean || exit 1
bsdtar -xOf romstart-*.pkg.tar.zst .PKGINFO .BUILDINFO
```

Check the installed dependency list against the chroot, inspect paths and
packager identity, and retain the generated metadata intact.

## Manual install on other Linux distributions

Download `romstart-0.2.1-py3-none-any.whl` and `SHA256SUMS.txt`. Run these commands
in a POSIX shell from the download directory. Use a location where the desktop
session can find `~/.local/bin` on its `PATH`. If you previously installed the
menu test, follow the cleanup steps below first.

```sh
sha256sum --ignore-missing --check SHA256SUMS.txt
data_dir="${XDG_DATA_HOME:-$HOME/.local/share}"
venv_dir="$data_dir/romstart-venv"
python3 -m venv "$venv_dir"
"$venv_dir/bin/python" -m pip install --upgrade ./romstart-0.2.1-py3-none-any.whl
mkdir -p "$HOME/.local/bin"
if [ "$(readlink "$HOME/.local/bin/romstart")" != "$venv_dir/bin/romstart" ]; then
    ln -sT "$venv_dir/bin/romstart" "$HOME/.local/bin/romstart"
fi
install -Dm644 "$venv_dir/share/applications/romstart.desktop" \
    "$data_dir/applications/romstart.desktop"
for size in 32 48 64 128 256 512; do
    icon="icons/hicolor/${size}x${size}/apps/romstart.png"
    install -Dm644 "$venv_dir/share/$icon" "$data_dir/$icon"
done
if command -v omarchy-theme-icon-palette >/dev/null; then
    for set in arcade papercraft; do
        dir="$HOME/.config/omarchy/icons/$set"
        [ ! -L "$dir" ] && [ ! -e "$dir/.git" ] && [ ! -e "$dir/romstart.svg" ] &&
            [ ! -L "$dir/romstart.svg" ] && [ ! -e "$dir/romstart.svg.tpl" ] &&
            [ ! -L "$dir/romstart.svg.tpl" ] && mkdir -p "$dir" &&
            ln -sT "$venv_dir/share/romstart/romstart.svg.tpl" "$dir/romstart.svg.tpl"
    done
    omarchy-theme-set-icons
fi
command -v romstart
```

Install your distribution’s Python venv support if `python3 -m venv` is
unavailable. Pip installs the wheel and its Python dependencies inside that
environment. To upgrade, repeat the installation with the new wheel. The
same `romstart.desktop` ID keeps one menu entry. Open the menu and select
**RomStart** to launch it in the configured terminal.

### Remove a manual user-level installation

For a manual wheel installation, use `"$data_dir/romstart-venv"`.
For the temporary menu test, use `"$data_dir/romstart-menu-test"` as shown
instead. Run this only for the installation you want to remove. The guard
checks the launcher symlink and virtual environment before removing files.

```sh
data_dir="${XDG_DATA_HOME:-$HOME/.local/share}"
venv_dir="$data_dir/romstart-venv"
launcher="$HOME/.local/bin/romstart"

if [ "$(readlink "$launcher")" = "$venv_dir/bin/romstart" ] &&
   [ -f "$venv_dir/pyvenv.cfg" ] && [ ! -L "$venv_dir" ]; then
    rm -- "$launcher"
    rm -f -- "$data_dir/applications/romstart.desktop"
    for size in 32 48 64 128 256 512; do
        rm -f -- "$data_dir/icons/hicolor/${size}x${size}/apps/romstart.png"
    done
    for set in arcade papercraft; do
        link="$HOME/.config/omarchy/icons/$set/romstart.svg.tpl"
        if [ "$(readlink "$link")" = "$venv_dir/share/romstart/romstart.svg.tpl" ]; then
            rm -- "$link"
        fi
    done
    command -v omarchy-theme-set-icons >/dev/null && omarchy-theme-set-icons
    rm -r -- "$venv_dir"
else
    printf '%s\n' 'RomStart launcher or environment differs from the expected installation.'
fi
```

### User data and upgrades

The program is separate from the profile:

- `${XDG_CONFIG_HOME:-~/.config}/romstart` holds settings, core preferences, and
  editable arcade reference copies.
- `${XDG_DATA_HOME:-~/.local/share}/romstart` holds favorites, recent games, and
  the last selection.
- `${XDG_STATE_HOME:-~/.local/state}/romstart` holds bounded launch logs.

Both installation methods preserve these directories during upgrades and
removal. On first launch after upgrading from RATui, RomStart copies the former
profile into the new XDG directories. It keeps the original and skips any
destination directory that already exists. External references stay in place.

For development from the source tree, run `PYTHONPATH=src python -m romstart`
with the Python dependencies available.

## Browse and play

Organize ROMs in system folders such as `nes`, `snes`, or `psx` under
`~/Games/roms`, or set a different library root in General settings. RomStart
automatically recognizes system folders using 154 bundled definitions with
RetroArch core entries. It scans nested folders in the background and displays
populated systems by default. Extension lists are system-wide. Individual cores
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
The list uses the bundled system catalog for core compatibility and libretro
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

## Known limitations

Disc handling recognizes M3U, CUE, GDI, CCD, MDS, and TOC references.
RomStart uses its bundled system definitions. Custom system definitions and
standalone emulator commands are outside RomStart’s scope. Installed cores may
support fewer formats than the system-wide extension list. v0.2.1 uses
keyboard and mouse. RomStart is in maintenance mode.
Scraping, ROM auditing, and BIOS management remain outside the app.

## License and attribution

Copyright © 2026 StaleUser0101. RomStart and its official icon are distributed
under the [MIT license](LICENSE). The [third-party notices](THIRD_PARTY.md)
record the bundled system catalog’s source and license, along with attribution
and terms for the arcade reference sources.

## Tests

See the [development testing notes](TESTING.md) for manual checks.

```sh
PYTHONPATH=src python -m unittest discover -s tests -v
```
