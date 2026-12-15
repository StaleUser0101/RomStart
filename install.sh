#!/usr/bin/env bash
# Keep the entry point last so an incomplete curl stream cannot start an install.
set -euo pipefail

fail() {
    printf 'RomStart: %s\n' "$*" >&2
    exit 1
}

require_commands() {
    local name
    for name in "$@"; do
        command -v "$name" >/dev/null || fail "Missing required command: $name"
    done
}

download() {
    local url=$1 output=$2 status
    shift 2
    # Ignore curlrc, including options that could disable certificate verification.
    if ! status=$(curl --disable --proto '=https' --proto-redir '=https' --location \
        --fail --show-error --connect-timeout 15 --max-time 180 --retry 2 \
        --output "$output" --write-out '%{http_code}' "$@" "$url"); then
        case "$status" in
            403|429) fail 'GitHub denied or rate-limited the download. Try again later.' ;;
            *) fail "Download failed (HTTP ${status:-unknown}). Check your connection and try again." ;;
        esac
    fi
}

select_assets() {
    python3 -I - "$@" <<'PY'
import json
import re
import sys

metadata, release_base, arch, method = sys.argv[1:]

def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result

try:
    with open(metadata, encoding="utf-8") as stream:
        release = json.load(stream, object_pairs_hook=unique_object)
    tag = release["tag_name"]
    if (release["draft"] is not False or release["prerelease"] is not False
            or not re.fullmatch(r"v(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", tag)):
        raise ValueError("expected a stable vMAJOR.MINOR.PATCH release")
    version = tag[1:]
    if not isinstance(release["assets"], list):
        raise ValueError("invalid release assets")
    names = {}
    for asset in release["assets"]:
        name = asset["name"]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", name) or name in names:
            raise ValueError("invalid or duplicate release asset name")
        names[name] = asset
    wheel = f"romstart-{version}-py3-none-any.whl"
    selected = wheel
    if method == "native":
        prefix = rf"romstart-{re.escape(version)}-[0-9]+(?:\.[0-9]+)?"
        matches = [name for name in names
                   if re.fullmatch(rf"{prefix}-{re.escape(arch)}\.pkg\.tar\.zst", name)]
        if not matches and arch != "any":
            matches = [name for name in names if re.fullmatch(rf"{prefix}-any\.pkg\.tar\.zst", name)]
        if len(matches) != 1:
            raise ValueError("expected one native package for this architecture")
        selected = matches[0]
    manifest = "SHA256SUMS.txt" if "SHA256SUMS.txt" in names else "SHA256SUMS"
    for name in (selected, manifest):
        asset = names.get(name)
        if (not asset or asset["state"] != "uploaded"
                or asset["browser_download_url"] != f"{release_base}/{tag}/{name}"):
            raise ValueError(f"missing or invalid release asset: {name}")
    print(tag, selected, manifest)
except (OSError, KeyError, TypeError, ValueError) as error:
    sys.exit(f"Invalid GitHub release metadata: {error}")
PY
}

fetch_verified() {
    local asset=$1 manifest=$2 digest
    printf 'Downloading %s and %s\n' "$asset" "$manifest"
    download "$release_base/$tag/$manifest" "$scratch/$manifest" --silent
    download "$release_base/$tag/$asset" "$scratch/$asset" --progress-bar
    digest=$(python3 -I - "$scratch/$manifest" "$asset" <<'PY'
import re
import sys

manifest, asset = sys.argv[1:]
with open(manifest, encoding="ascii") as stream:
    entries = [match[1] for line in stream
               if (match := re.fullmatch(r"([a-fA-F0-9]{64}) [ *]" + re.escape(asset),
                                        line.rstrip("\r\n")))]
if len(entries) != 1:
    sys.exit("Expected one SHA-256 entry for the selected asset")
print(entries[0])
PY
    ) || fail "Invalid checksum manifest: $manifest"
    (cd -- "$scratch" && printf '%s  %s\n' "$digest" "$asset" | sha256sum --check) ||
        fail "Checksum verification failed for $asset"
}

standalone_state() {
    python3 -I - "$data_home" "$HOME/.local/bin/romstart" "$@" <<'PY'
import os
import re
import shutil
import signal
import stat
import struct
import subprocess
import sys
import tempfile
from email.parser import BytesParser
from pathlib import Path
from zipfile import BadZipFile, ZipFile

data, command = map(Path, sys.argv[1:3])
action, *args = sys.argv[3:]
root = data / "romstart-quick-install"
current = root / "current"
marker = root / "owner"
ownership = "RomStart quick installer v1\n"
desktop = "applications/romstart.desktop"
icons = {f"icons/hicolor/{size}x{size}/apps/romstart.png": size
         for size in (32, 48, 64, 128, 256, 512)}
links = {command: current / "bin/romstart"}
links.update({data / path: current / "share" / path for path in (desktop, *icons)})
version_pattern = r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}"


def exists(path):
    return os.path.lexists(path)


def matches(path, target):
    return path.is_symlink() and path.readlink() == target


template = "romstart/romstart.svg.tpl"
overlay = current / "share" / template


def theme_links(installing):
    for name in ("arcade", "papercraft"):
        directory = Path.home() / ".config/omarchy/icons" / name
        path = directory / overlay.name
        if directory.is_symlink() or exists(directory / ".git"):
            continue
        if matches(path, overlay) or (installing and shutil.which("omarchy-theme-icon-palette")
                                      and not exists(path) and not exists(directory / "romstart.svg")):
            yield path, overlay


def refresh_icons():
    if shutil.which("omarchy-theme-set-icons"):
        env = os.environ.copy()
        env.setdefault("OMARCHY_PATH", "/usr/share/omarchy")
        try:
            subprocess.run(["omarchy-theme-set-icons"], env=env, check=True)
        except (OSError, subprocess.CalledProcessError):
            print("RomStart icon refresh deferred until the next theme change.", file=sys.stderr)


def validate_wheel(path, version):
    info = f"romstart-{version}.dist-info/"
    wheel_data = f"romstart-{version}.data/data/share/"
    with ZipFile(path) as wheel:
        names = wheel.namelist()
        if len(names) != len(set(names)):
            raise ValueError("duplicate wheel members")
        metadata = BytesParser().parsebytes(wheel.read(info + "METADATA"))
        for field, expected in (("Name", "romstart"), ("Version", version)):
            if metadata.get_all(field) != [expected]:
                raise ValueError("unexpected wheel identity")
        tags = BytesParser().parsebytes(wheel.read(info + "WHEEL"))
        if (tags.get_all("Tag") != ["py3-none-any"]
                or tags.get_all("Root-Is-Purelib") != ["true"]):
            raise ValueError("unexpected wheel platform")
        requires = metadata.get_all("Requires-Python") or []
        if len(requires) != 1 or not (minimum := re.fullmatch(r">=(\d+)\.(\d+)", requires[0])):
            raise ValueError("unsupported wheel Requires-Python metadata")
        if sys.version_info[:2] < tuple(map(int, minimum.groups())):
            raise ValueError(f"wheel requires Python {requires[0]}")
        if wheel_data + desktop not in names:
            raise ValueError("wheel is missing the desktop entry")
        if version != "0.2.0" and wheel_data + template not in names:
            raise ValueError("wheel is missing the icon template")
        for icon, size in icons.items():
            with wheel.open(wheel_data + icon) as stream:
                header = stream.read(24)
            if (len(header) != 24 or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
                    or struct.unpack(">II", header[16:]) != (size, size)):
                raise ValueError(f"invalid wheel icon: {icon}")


def inspect():
    if not exists(root):
        if exists(data / "romstart-venv") or exists(data / "romstart-menu-test"):
            raise ValueError("a manual installation exists; see the README for removal")
        for path in links:
            if exists(path):
                raise ValueError(f"independently managed file exists: {path}")
        return None, None
    if (root.is_symlink() or not root.is_dir() or marker.is_symlink()
            or not marker.is_file() or marker.read_text() != ownership or not current.is_symlink()):
        raise ValueError(f"unrecognized standalone directory: {root}")
    generation = current.readlink()
    if not re.fullmatch(r"venv-[a-z0-9_]+", str(generation)):
        raise ValueError("unrecognized standalone virtual environment")
    venv = root / generation
    if venv.is_symlink() or not venv.is_dir() or not (venv / "pyvenv.cfg").is_file():
        raise ValueError("standalone virtual environment is missing")
    metadata = list(venv.glob("lib/python*/site-packages/romstart-*.dist-info/METADATA"))
    if len(metadata) != 1:
        raise ValueError("cannot identify the standalone version")
    info = BytesParser().parsebytes(metadata[0].read_bytes())
    version = info.get("Version", "")
    if info.get_all("Name") != ["romstart"] or not re.fullmatch(version_pattern, version):
        raise ValueError("cannot compare the standalone version safely")
    for path, target in links.items():
        if exists(path) and not matches(path, target):
            raise ValueError(f"independently managed file exists: {path}")
    return venv, version


def remove(venv):
    # Validate ownership before unlinking anything. Leave unpacked files alone.
    overlays = list(theme_links(False))
    for path, target in (*overlays, *links.items()):
        if matches(path, target):
            path.unlink()
    if overlays:
        refresh_icons()
    current.unlink()
    marker.unlink()
    shutil.rmtree(venv)
    try:
        root.rmdir()
    except OSError:
        print(f"RomStart: remaining files were left in {root}", file=sys.stderr)


def interrupted(signum, _frame):
    raise ValueError(f"interrupted by signal {signum}")


def install(old, wheel):
    for signum in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, interrupted)
    fresh = old is None
    if fresh:
        root.mkdir(mode=0o700, parents=True)
    created_links = []
    venv = None
    try:
        venv = Path(tempfile.mkdtemp(prefix="venv-", dir=root))
        subprocess.run([sys.executable, "-I", "-m", "venv", str(venv)], check=True)
        # Disable pip configuration and environment overrides. Only wheels are
        # accepted, so dependency installation cannot invoke a source build.
        env = {key: value for key, value in os.environ.items() if not key.startswith("PIP_")}
        env["PIP_CONFIG_FILE"] = os.devnull
        subprocess.run([str(venv / "bin/python"), "-I", "-m", "pip", "--isolated",
                        "--disable-pip-version-check", "--no-input", "install", "--no-cache-dir",
                        "--only-binary=:all:", "--index-url", "https://pypi.org/simple", wheel],
                       env=env, check=True)
        overlays = list(theme_links(True)) if (venv / "share" / template).is_file() else []
        for path, target in (*links.items(), *overlays):
            relative = target.relative_to(current)
            if not stat.S_ISREG((venv / relative).stat().st_mode):
                raise ValueError(f"wheel did not install {relative}")
            if not matches(path, target):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.symlink_to(target)
                created_links.append((path, target))
        if fresh:
            with marker.open("x") as stream:
                stream.write(ownership)
        pending = venv / ".next"
        pending.symlink_to(venv.name)
        pending.replace(current)
        if overlays:
            refresh_icons()
    finally:
        if venv is None or not matches(current, Path(venv.name)):
            for path, target in created_links:
                if matches(path, target):
                    path.unlink()
            if venv is not None:
                shutil.rmtree(venv)
            if fresh:
                marker.unlink(missing_ok=True)
                root.rmdir()
    if old is not None:
        shutil.rmtree(old)


try:
    if action == "validate":
        validate_wheel(*args)
    else:
        venv, version = inspect()
        if action == "inspect":
            print(version or "")
        elif version != (args[0] or None):
            raise ValueError("standalone installation changed during confirmation")
        elif action == "remove":
            if venv is not None:
                remove(venv)
        elif action == "install":
            install(venv, args[1])
except (BadZipFile, KeyError, OSError, ValueError, subprocess.SubprocessError) as error:
    sys.exit(f"RomStart: {error}")
PY
}

verify_native() {
    local package=$1 expected_version=$2 expected_arch=$3 host_arch=$4
    local info paths target pkg_python='' system_python size
    local -a required=(usr/share/applications/romstart.desktop)
    info=$(bsdtar -xOf "$package" .PKGINFO) || fail 'Cannot inspect the native package.'
    python3 -I -c '
import sys
from collections import defaultdict

metadata = defaultdict(list)
for line in sys.stdin:
    key, sep, value = line.rstrip("\n").partition(" = ")
    if sep:
        metadata[key].append(value)
version, arch, host = sys.argv[1:]
if (metadata["pkgname"] != ["romstart"] or metadata["pkgver"] != [version]
        or metadata["arch"] != [arch] or arch not in ("any", host)):
    sys.exit("Unexpected native package identity, version, or architecture")
' "$expected_version" "$expected_arch" "$host_arch" <<< "$info" ||
        fail 'Native package metadata verification failed.'
    paths=$(bsdtar -tf "$package") || fail 'Cannot list native package files.'
    while IFS= read -r target; do
        if [[ $target =~ ^(\./)?usr/lib/python([0-9]+\.[0-9]+)/site-packages/romstart/__init__\.py$ ]]; then
            [[ -z $pkg_python ]] || fail 'Ambiguous Python version in the native package.'
            pkg_python=${BASH_REMATCH[2]}
        fi
    done <<< "$paths"
    for size in 32 48 64 128 256 512; do
        required+=("usr/share/icons/hicolor/${size}x${size}/apps/romstart.png")
    done
    if [[ $expected_version != 0.2.0-* ]]; then
        required+=(usr/share/omarchy/icons/{arcade,papercraft}/romstart.svg.tpl)
    fi
    for target in "${required[@]}"; do
        [[ $'\n'$paths$'\n' == *$'\n'"$target"$'\n'* ||
           $'\n'$paths$'\n' == *$'\n'"./$target"$'\n'* ]] ||
            fail "Native package is missing $target."
    done
    system_python=$(/usr/bin/python3 -I -c 'import sys; print("%d.%d" % sys.version_info[:2])') ||
        fail 'Cannot determine the system Python version.'
    [[ -n $pkg_python && $pkg_python == "$system_python" ]] ||
        fail "Native package Python version (${pkg_python:-unknown}) does not match system Python $system_python."
}

confirm() {
    local answer
    printf '%s? [y/N] ' "$1" >&3
    if ! IFS= read -r answer <&3 || [[ $answer != [yY] && ${answer,,} != yes ]]; then
        printf 'Operation cancelled.\n'
        exit 0
    fi
}

main() {
    local repository=StaleUser0101/RomStart
    local release_base="https://github.com/$repository/releases/download"
    local mode=standalone distro='' like='' os_name='' os_release key value word
    local data_home standalone_version native_version='' installed_info package_name extra resolved
    local scratch cleanup arch selection tag asset manifest package_version package_arch action
    local native_cmp=-1 standalone_cmp=-1
    local -a distro_ids
    [[ $# == 0 || ( $# == 1 && $1 == --uninstall ) ]] || fail 'Usage: bash install.sh [--uninstall]'
    printf 'RomStart\n'
    (( EUID != 0 )) || fail 'Run this installer as your regular user.'
    require_commands uname python3 flock
    [[ $(uname -s) == Linux ]] || fail 'This installer requires Linux.'
    [[ ${HOME:-} == /* ]] || fail 'An absolute HOME is required.'
    python3 -I -c 'import sys; sys.exit(sys.version_info < (3, 11))' ||
        fail 'Python 3.11 or newer is required.'
    data_home=${XDG_DATA_HOME:-$HOME/.local/share}
    [[ $data_home == /* ]] || data_home="$HOME/.local/share"
    # Serialize this user's quick installer operations without creating a lock file.
    exec 9<"$HOME" || fail 'Cannot open the home directory.'
    flock -n 9 || fail 'Another RomStart installer operation is in progress.'
    standalone_version=$(standalone_state inspect) || fail 'Cannot manage the standalone installation safely.'
    if [[ ${1:-} == --uninstall ]]; then
        if [[ -z $standalone_version ]]; then
            printf 'No quick-installer standalone installation found. Use Pacman to remove a native package.\n'
            return
        fi
        { exec 3<>/dev/tty; } 2>/dev/null || fail 'An interactive terminal is required.'
        confirm 'Quit any running RomStart session. Remove the standalone installation'
        standalone_state remove "$standalone_version" || fail 'Standalone removal failed.'
        printf 'Standalone RomStart removed. User configuration and library data were preserved.\n'
        return
    fi

    require_commands cat curl sha256sum mktemp rm
    os_release=$(cat /etc/os-release) || fail 'Cannot read /etc/os-release.'
    while IFS='=' read -r key value; do
        value=${value#\"}
        value=${value%\"}
        value=${value#\'}
        value=${value%\'}
        case "$key" in
            ID) distro=$value ;;
            ID_LIKE) like=$value ;;
            PRETTY_NAME) os_name=$value ;;
        esac
    done <<< "$os_release"
    [[ $distro =~ ^[a-z0-9._-]+$ ]] || fail 'Invalid or missing operating system ID.'
    printf 'Operating system: %s\n' "${os_name:-$distro}"
    read -r -a distro_ids <<< "$distro $like"
    for word in "${distro_ids[@]}"; do
        case "$word" in
            arch|archlinux|omarchy|cachyos|endeavouros|manjaro|garuda|artix) mode=native; break ;;
        esac
    done
    if [[ $mode == native ]]; then
        require_commands pacman
    fi
    if command -v pacman >/dev/null && installed_info=$(pacman -Q romstart 2>/dev/null); then
        [[ $mode == native ]] || fail 'A Pacman installation already exists on this distribution.'
        read -r package_name native_version extra <<< "$installed_info"
        [[ $package_name == romstart && -n $native_version && -z $extra &&
            $installed_info == "romstart $native_version" ]] || fail 'Unexpected installed package metadata.'
        printf 'Installed (native): %s\n' "$native_version"
    fi
    if [[ -n $standalone_version ]]; then
        printf 'Installed (standalone): %s\n' "$standalone_version"
    fi
    while IFS= read -r resolved; do
        [[ -n $resolved ]] || continue
        if [[ ! ( -n $standalone_version && $resolved -ef "$HOME/.local/bin/romstart" ) &&
              ! ( -n $native_version && $resolved -ef /usr/bin/romstart ) ]]; then
            fail "An independently managed RomStart command is on PATH: $resolved"
        fi
    done < <(type -aP romstart || true)

    arch=$(uname -m) || fail 'Cannot determine CPU architecture.'
    scratch=$(mktemp -d) || fail 'Cannot create a temporary directory.'
    printf -v cleanup 'rm -rf -- %q' "$scratch"
    # shellcheck disable=SC2064
    trap "$cleanup" EXIT
    trap 'exit 129' HUP
    trap 'exit 130' INT
    trap 'exit 143' TERM
    download "https://api.github.com/repos/$repository/releases/latest" "$scratch/release.json" \
        --silent --header 'Accept: application/vnd.github+json'
    selection=$(select_assets "$scratch/release.json" "$release_base" "$arch" "$mode") ||
        fail 'Could not select a stable release with the required assets.'
    read -r tag asset manifest <<< "$selection"
    printf 'Latest available: %s\n' "$tag"
    printf 'Installation method: %s\n' "$mode"
    if [[ $mode == native ]]; then
        package_version=${asset#romstart-}
        package_version=${package_version%-*.pkg.tar.zst}
        package_arch=${asset%.pkg.tar.zst}
        package_arch=${package_arch##*-}
        if [[ -n $native_version ]]; then
            require_commands vercmp
            native_cmp=$(vercmp "$native_version" "$package_version") ||
                fail 'Cannot compare native package versions.'
            [[ $native_cmp =~ ^(-1|0|1)$ ]] || fail 'Unexpected native version comparison.'
        fi
    fi
    if [[ -n $standalone_version ]]; then
        standalone_cmp=$(python3 -I -c '
import sys
current, latest = (tuple(map(int, v.split("."))) for v in sys.argv[1:])
print((current > latest) - (current < latest))
' "$standalone_version" "${tag#v}") || fail 'Cannot compare standalone versions.'
    fi
    if [[ $native_cmp == 1 || $standalone_cmp == 1 ]]; then
        printf 'A newer version is already installed.\n'
        return
    fi
    if [[ ( $mode == standalone && $standalone_cmp == 0 ) ||
          ( $native_cmp == 0 && -z $standalone_version ) ]]; then
        printf 'The latest version is already installed.\n'
        return
    fi
    if [[ $mode == standalone ]]; then
        python3 -I -c 'import ensurepip, venv' || fail 'Install Python venv and ensurepip support.'
    elif [[ $native_cmp != 0 ]]; then
        require_commands sudo bsdtar
    fi
    { exec 3<>/dev/tty; } 2>/dev/null || fail 'An interactive terminal is required to confirm installation.'
    if [[ $native_cmp != 0 ]]; then
        fetch_verified "$asset" "$manifest"
        if [[ $mode == native ]]; then
            verify_native "$scratch/$asset" "$package_version" "$package_arch" "$arch"
        else
            standalone_state validate "$scratch/$asset" "${tag#v}" || fail 'Wheel verification failed.'
        fi
    fi
    action="Install RomStart $tag"
    if [[ $mode == native && -n $standalone_version ]]; then
        action="Switch to native RomStart $tag and remove the standalone installation after Pacman succeeds"
    elif [[ -n $native_version || -n $standalone_version ]]; then
        action="Upgrade RomStart to $tag"
    fi
    confirm "Quit any running RomStart session. $action"
    if [[ $mode == standalone ]]; then
        standalone_state install "$standalone_version" "$scratch/$asset" ||
            fail 'Standalone installation failed. Check Python venv support and dependency downloads.'
        printf 'Launch %s/.local/bin/romstart or open RomStart from the application menu.\n' "$HOME"
    else
        # Recheck the native version after confirmation before passing control to Pacman.
        installed_info=$(pacman -Q romstart 2>/dev/null) || installed_info=''
        [[ $installed_info == "${native_version:+romstart $native_version}" ]] ||
            fail 'The installed native version changed. Run the installer again.'
        if [[ $native_cmp != 0 ]]; then
            sudo pacman -U -- "$scratch/$asset" <&3 >&3 2>&3 || fail 'Pacman installation failed.'
            [[ $(pacman -Q romstart) == "romstart $package_version" ]] ||
                fail 'Pacman did not install the selected version.'
        fi
        if [[ -n $standalone_version ]]; then
            pacman -Qk romstart || fail 'Native package files are missing. The standalone installation was kept.'
            standalone_state remove "$standalone_version" ||
                fail 'Native package installed, but standalone cleanup failed.'
        fi
        printf 'Launch /usr/bin/romstart or open RomStart from the application menu.\n'
    fi
    printf 'Gameplay requires RetroArch and compatible libretro cores.\n'
}

main "$@"
