"""Quick-install integration tests. All writes and package operations are isolated."""

import errno
import hashlib
import json
import os
import pty
import select
import signal
import subprocess
import sys
import zipfile
import tempfile
import time
import unittest
from pathlib import Path


INSTALLER = Path(__file__).resolve().parents[2] / "install.sh"
BASE = "https://github.com/StaleUser0101/RomStart/releases/download"
TAG = "v4.5.6"
PACKAGE = "romstart-4.5.6-2-any.pkg.tar.zst"
WHEEL = "romstart-4.5.6-py3-none-any.whl"
ASSETS = INSTALLER.parent / "assets/linux"
MENU = "applications/romstart.desktop"
ICONS = [f"icons/hicolor/{n}x{n}/apps/romstart.png" for n in (32, 48, 64, 128, 256, 512)]
SYSTEM_PYTHON = subprocess.check_output(
    ["/usr/bin/python3", "-I", "-c", 'import sys; print("%d.%d" % sys.version_info[:2])'],
    text=True,
).strip()

MOCK = r'''
import os
import re
import shutil
import sys
from pathlib import Path

name = Path(sys.argv[0]).name
args = sys.argv[1:]
fixture = Path(os.environ["FIXTURE"])
with (fixture / "calls").open("a") as log:
    print(name, *args, file=log)

if name == "uname":
    print(os.environ.get("KERNEL", "Linux") if args == ["-s"] else "x86_64")
elif name == "cat":
    assert args == ["/etc/os-release"], args
    print((fixture / "os-release").read_text(), end="")
elif name == "curl":
    assert args[0] == "--disable"
    assert args[args.index("--proto") + 1] == "=https"
    assert args[args.index("--proto-redir") + 1] == "=https"
    url = args[-1]
    assert url.startswith("https://")
    output = Path(args[args.index("--output") + 1])
    asset = url.rsplit("/", 1)[-1]
    if asset == os.environ.get("FAIL_ASSET"):
        output.write_text("interrupted")
        print(os.environ.get("FAIL_STATUS", "000"), end="")
        sys.exit(22)
    shutil.copyfile(fixture / asset, output)
    print("200", end="")
elif name == "pacman":
    if args == ["-Q", "romstart"]:
        database = fixture / "native"
        if not database.exists():
            sys.exit(1)
        print("romstart", database.read_text())
    elif args == ["-Qk", "romstart"]:
        sys.exit(1 if os.environ.get("MISSING_NATIVE_FILES") else 0)
    else:
        raise AssertionError(args)
elif name == "bsdtar":
    if args[0] == "-xOf":
        print("pkgname = " + os.environ.get("PACKAGE_NAME", "romstart"))
        print("pkgver = 4.5.6-2")
        print("arch = " + os.environ.get("PACKAGE_ARCH", "any"))
    else:
        assert args[0] == "-tf"
        print("usr/lib/python" + os.environ["PACKAGE_PYTHON"] +
              "/site-packages/romstart/__init__.py")
        print("usr/share/applications/romstart.desktop")
        for name in ("arcade", "papercraft"):
            print(f"usr/share/omarchy/icons/{name}/romstart.svg.tpl")
        for n in (32, 48, 64, 128, 256, 512):
            print(f"usr/share/icons/hicolor/{n}x{n}/apps/romstart.png")
elif name == "vercmp":
    def version(value):
        return tuple(map(int, re.split(r"[.-]", value)))
    installed, available = map(version, args)
    print((installed > available) - (installed < available))
elif name == "sudo":
    assert args[:3] == ["pacman", "-U", "--"]
    assert sys.stdin.isatty()
    if os.environ.get("FAIL_PACMAN"):
        sys.exit(1)
    (fixture / "native").write_text("4.5.6-2")
elif name == "mpv":
    raise AssertionError("Quick install must never launch MPV")
else:
    raise AssertionError(name)
'''

@unittest.skipUnless(os.geteuid() != 0, "Quick install requires an unprivileged user")
class QuickInstallTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.fixture = Path(temporary.name)
        self.scratch = self.fixture / "tmp"
        self.home = self.fixture / "home"
        self.commands = self.fixture / "commands"
        for path in (self.scratch, self.home, self.commands):
            path.mkdir()
        self.env = {
            "PATH": str(self.commands),
            "FIXTURE": str(self.fixture),
            "HOME": str(self.home),
            "XDG_DATA_HOME": str(self.home / "test data"),
            "XDG_CONFIG_HOME": str(self.home / "config"),
            "XDG_CACHE_HOME": str(self.home / "cache"),
            "TMPDIR": str(self.scratch),
            "PACKAGE_PYTHON": SYSTEM_PYTHON,
            "LC_ALL": "C",
        }
        for name in ("bash", "sha256sum", "mktemp", "rm", "flock"):
            self.commands.joinpath(name).symlink_to("/usr/bin/" + name)
        for name in ("uname", "cat", "curl", "pacman", "vercmp", "bsdtar", "sudo"):
            command = self.commands / name
            command.write_text(f"#!{sys.executable}\n" + MOCK)
            command.chmod(0o755)
        self.commands.joinpath("python3").symlink_to(sys.executable)
        self.data = Path(self.env["XDG_DATA_HOME"])
        self.root = self.data / "romstart-quick-install"
        self.command = self.home / ".local/bin/romstart"
        self.set_distro("cachyos", "arch")
        self.fixture.joinpath(PACKAGE).write_bytes(b"native package fixture")
        self.make_wheel()
        self.release = {
            "tag_name": TAG, "draft": False, "prerelease": False,
            "assets": [
                {"name": name, "state": "uploaded", "browser_download_url": f"{BASE}/{TAG}/{name}"}
                for name in (PACKAGE, WHEEL, "SHA256SUMS")
            ],
        }

    def set_distro(self, name, like=""):
        self.fixture.joinpath("os-release").write_text(
            f'ID={name}\nID_LIKE="{like}"\nPRETTY_NAME="{name} test"\n'
        )

    def make_wheel(self, requires=">=3.11", name="romstart", *, entry_point=True):
        with zipfile.ZipFile(self.fixture / WHEEL, "w") as wheel:
            wheel.writestr("romstart-4.5.6.dist-info/METADATA",
                           f"Metadata-Version: 2.4\nName: {name}\nVersion: 4.5.6\nRequires-Python: {requires}\n")
            wheel.writestr("romstart-4.5.6.dist-info/WHEEL",
                           "Wheel-Version: 1.0\nTag: py3-none-any\nRoot-Is-Purelib: true\n")
            wheel.writestr("romstart.py", "def main(): pass\n")
            if entry_point:
                wheel.writestr("romstart-4.5.6.dist-info/entry_points.txt",
                               "[console_scripts]\nromstart = romstart:main\n")
            wheel.write(INSTALLER.parent / "assets/branding/romstart.svg.tpl",
                        "romstart-4.5.6.data/data/share/romstart/romstart.svg.tpl")
            for path in (MENU, *ICONS):
                wheel.write(ASSETS / path, "romstart-4.5.6.data/data/share/" + path)
            record = "romstart-4.5.6.dist-info/RECORD"
            wheel.writestr(record, "".join(f"{path},,\n" for path in [*wheel.namelist(), record]))
        self.fixture.joinpath("SHA256SUMS").write_text("".join(
            f"{hashlib.sha256((self.fixture / asset).read_bytes()).hexdigest()}  {asset}\n"
            for asset in (PACKAGE, WHEEL)
        ))

    def seed_standalone(self, version="4.5.5"):
        self.set_distro("ubuntu", "debian")
        self.run_install()
        metadata, = self.root.glob("venv-*/lib/python*/site-packages/romstart-*.dist-info/METADATA")
        metadata.write_text(metadata.read_text().replace("4.5.6", version))

    def assert_menu(self):
        for path in (MENU, *ICONS):
            self.assertEqual((self.data / path).read_bytes(), (ASSETS / path).read_bytes())
        self.assertTrue(os.access(self.command, os.X_OK))

    def run_install(self, *, answer="y", piped=False, interactive=True, code=0, uninstall=False):
        self.fixture.joinpath("latest").write_text(json.dumps(self.release))
        command = ["/usr/bin/bash", str(INSTALLER)]
        if uninstall:
            command.append("--uninstall")
        if piped:
            command = ["/usr/bin/bash", "-o", "pipefail", "-c",
                       '/usr/bin/cat "$1" | /usr/bin/bash', "bash", str(INSTALLER)]
        if not interactive:
            process = subprocess.run(command, env=self.env, start_new_session=True, stdin=subprocess.DEVNULL,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10)
            status, output = process.returncode, process.stdout
        else:
            pid, master = pty.fork()
            if pid == 0:
                os.execve(command[0], command, self.env)
            output = b""
            sent = False
            deadline = time.monotonic() + 30
            try:
                while True:
                    ready, _, _ = select.select([master], [], [], max(0, deadline - time.monotonic()))
                    if not ready:
                        self.fail(f"Installer timed out. Output: {output!r}")
                    try:
                        chunk = os.read(master, 65536)
                    except OSError as error:
                        if error.errno != errno.EIO:
                            raise
                        break
                    if not chunk:
                        break
                    output += chunk
                    if not sent and b"[y/N]" in output:
                        os.write(master, answer.encode() + b"\n")
                        sent = True
            except BaseException:
                os.killpg(pid, signal.SIGKILL)
                raise
            finally:
                os.close(master)
                status = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
        output = output.decode()
        self.assertEqual(status, code, output)
        self.assertEqual(list(self.scratch.iterdir()), [], output)
        return output

    def test_native_distributions(self):
        for distro, like in (("omarchy", ""), ("cachyos", ""), ("custom", "arch linux")):
            with self.subTest(distro=distro):
                self.set_distro(distro, like)
                self.assertIn("Installation method: native", self.run_install(piped=True))
                self.assertEqual((self.fixture / "native").read_text(), "4.5.6-2")
                (self.fixture / "native").unlink()

    def test_theme_upgrade_and_override(self):
        self.seed_standalone()
        sets = self.home / ".config/omarchy/icons"
        self.assertFalse(sets.exists())
        custom = sets / "arcade/romstart.svg"
        custom.parent.mkdir(parents=True)
        custom.write_text("custom")
        (self.commands / "omarchy-theme-icon-palette").symlink_to("/usr/bin/true")
        refresh = self.commands / "omarchy-theme-set-icons"
        refresh.write_text('#!/bin/bash\necho refresh >> "$HOME/events"\n')
        refresh.chmod(0o755)
        self.run_install()
        link = sets / "papercraft/romstart.svg.tpl"
        self.assertTrue(link.is_symlink() and link.is_file())
        self.assertFalse(custom.with_suffix(".svg.tpl").is_symlink())
        self.run_install(uninstall=True)
        self.assertFalse(link.is_symlink())
        self.assertEqual(custom.read_text(), "custom")
        self.assertEqual((self.home / "events").read_text().splitlines(), ["refresh"] * 2)

    def test_standalone_install_and_removal_preserve_profile(self):
        self.set_distro("ubuntu", "debian")
        profile = [
            Path(self.env["XDG_CONFIG_HOME"]) / "romstart/references/fbneo.txt",
            Path(self.env["XDG_CONFIG_HOME"]) / "romstart/settings.json",
            Path(self.env["XDG_CONFIG_HOME"]) / "ratui/settings.json",
            Path(self.env["XDG_CONFIG_HOME"]) / "retroarch/retroarch.cfg",
            self.data / "romstart/favorites.json",
            self.data / "romstart/recent.json",
            self.home / "roms/game.zip",
            self.home / "bios/system.bin",
        ]
        for path in profile:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(path.name)
        self.assertIn("Installation method: standalone", self.run_install())
        self.assert_menu()
        self.assertIn("latest version is already installed", self.run_install(interactive=False))
        self.assertIn("Standalone RomStart removed", self.run_install(uninstall=True))
        for path in (self.root, self.command, *(self.data / p for p in (MENU, *ICONS))):
            self.assertFalse(os.path.lexists(path))
        for path in profile:
            self.assertEqual(path.read_text(), path.name)
        self.assertNotIn("sudo ", (self.fixture / "calls").read_text())

    def test_standalone_upgrade_and_failed_upgrade(self):
        self.seed_standalone()
        old = (self.root / "current").readlink()
        self.make_wheel(entry_point=False)
        self.assertIn("Standalone installation failed", self.run_install(code=1))
        self.assertEqual((self.root / "current").readlink(), old)
        self.assert_menu()
        self.make_wheel()
        self.assertIn("Upgrade RomStart", self.run_install())
        self.assertNotEqual((self.root / "current").readlink(), old)
        self.assertFalse((self.root / old).exists())
        self.assert_menu()

    def test_native_upgrade_current_and_newer(self):
        native = self.fixture / "native"
        native.write_text("4.5.6-1")
        self.assertIn("Upgrade RomStart", self.run_install())
        self.assertIn("latest version is already installed", self.run_install(interactive=False))
        native.write_text("4.5.7-1")
        self.assertIn("newer version is already installed", self.run_install(interactive=False))
        self.assertEqual(native.read_text(), "4.5.7-1")

    def test_migration_preserves_install_until_native_succeeds(self):
        self.seed_standalone()
        self.set_distro("omarchy")
        self.assertIn("cancelled", self.run_install(answer="n"))
        self.assert_menu()
        self.env["FAIL_PACMAN"] = "1"
        self.assertIn("Pacman installation failed", self.run_install(code=1))
        self.assert_menu()
        del self.env["FAIL_PACMAN"]
        self.env["MISSING_NATIVE_FILES"] = "1"
        self.assertIn("standalone installation was kept", self.run_install(code=1))
        self.assert_menu()
        del self.env["MISSING_NATIVE_FILES"]
        self.assertIn("remove the standalone installation", self.run_install())
        self.assertFalse(self.root.exists())
        self.assertFalse(self.command.is_symlink())
        self.assertFalse((self.data / MENU).is_symlink())

    def test_standalone_downgrade_prevention_during_upgrade_and_migration(self):
        self.seed_standalone("4.5.7")
        self.assertIn("newer version is already installed", self.run_install(interactive=False))
        self.set_distro("cachyos")
        self.assertIn("newer version is already installed", self.run_install(interactive=False))
        self.assert_menu()
        self.assertFalse((self.fixture / "native").exists())

    def test_conflicting_executable_and_manual_install(self):
        command = self.commands / "romstart"
        command.symlink_to("/usr/bin/bash")
        self.assertIn("independently managed RomStart command", self.run_install(code=1))
        command.unlink()
        manual = self.data / "romstart-venv"
        manual.mkdir(parents=True)
        self.assertIn("manual installation exists", self.run_install(code=1))
        self.assertTrue(manual.exists())

    def test_conflicting_desktop_file_during_removal(self):
        self.seed_standalone()
        menu = self.data / MENU
        menu.unlink()
        menu.write_text("unrelated")
        self.assertIn("independently managed file exists", self.run_install(uninstall=True, code=1))
        self.assertEqual(menu.read_text(), "unrelated")
        self.assertTrue(self.command.is_symlink())

    def test_latest_endpoint_and_strict_release_metadata(self):
        self.assertIn("Latest available: v4.5.6", self.run_install(answer="n"))
        self.assertIn("https://api.github.com/repos/StaleUser0101/RomStart/releases/latest",
                      (self.fixture / "calls").read_text())
        for key, value in (("draft", True), ("prerelease", True), ("draft", 0),
                           ("tag_name", "v4.5.6-rc.1"), ("tag_name", "v04.5.6")):
            with self.subTest(key=key, value=value):
                original = self.release[key]
                self.release[key] = value
                self.assertIn("expected a stable", self.run_install(code=1))
                self.release[key] = original
        self.release["assets"][0]["browser_download_url"] = "https://other.example/package"
        self.assertIn("missing or invalid release asset", self.run_install(code=1))

    def test_missing_assets(self):
        self.release["assets"] = self.release["assets"][:-1]
        self.assertIn("missing or invalid release asset: SHA256SUMS", self.run_install(code=1))
        self.set_distro("ubuntu")
        self.release["assets"] = self.release["assets"][:1]
        self.assertIn(WHEEL, self.run_install(code=1))

    def test_checksum_failure(self):
        (self.fixture / PACKAGE).write_text("tampered")
        self.assertIn("Checksum verification failed", self.run_install(code=1))
        self.assertFalse((self.fixture / "native").exists())

    def test_incompatible_native_metadata(self):
        for key, value, message in (
            ("PACKAGE_NAME", "unrelated", "Unexpected native package identity"),
            ("PACKAGE_ARCH", "aarch64", "Unexpected native package identity"),
            ("PACKAGE_PYTHON", "3.99", "does not match system Python"),
        ):
            with self.subTest(key=key):
                self.env[key] = value
                self.assertIn(message, self.run_install(code=1))
                del self.env[key]
        self.assertFalse((self.fixture / "native").exists())

    def test_incompatible_wheel(self):
        self.set_distro("debian")
        self.make_wheel(requires=">=99.0")
        self.assertIn("wheel requires Python >=99.0", self.run_install(code=1))
        self.make_wheel(name="unrelated")
        self.assertIn("unexpected wheel identity", self.run_install(code=1))
        self.assertFalse(self.root.exists())

    def test_cancellation_and_missing_terminal(self):
        self.set_distro("debian")
        self.assertIn("cancelled", self.run_install(answer=""))
        self.assertIn("interactive terminal", self.run_install(interactive=False, code=1))
        self.assertFalse(self.root.exists())

    def test_missing_dependencies(self):
        (self.commands / "sudo").unlink()
        self.assertIn("Missing required command: sudo", self.run_install(code=1))
        (self.commands / "curl").unlink()
        self.assertIn("Missing required command: curl", self.run_install(code=1))

    def test_download_failure_cleans_up_partial_files(self):
        for asset in ("latest", "SHA256SUMS", PACKAGE):
            with self.subTest(asset=asset):
                self.env["FAIL_ASSET"] = asset
                self.assertIn("Download failed", self.run_install(code=1))
        self.assertFalse((self.fixture / "native").exists())

    def test_truncated_stream_never_runs_main(self):
        source = INSTALLER.read_bytes().rsplit(b'\nmain "$@"', 1)[0]
        result = subprocess.run(["/usr/bin/bash"], input=source, env=self.env, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.fixture / "calls").exists())


if __name__ == "__main__":
    unittest.main()
