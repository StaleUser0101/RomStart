import subprocess
import unittest
from unittest.mock import patch

from romstart.core_install import available_packages


class PackageTests(unittest.TestCase):
    def test_native_repository_verification_and_install_arguments(self):
        repo = "extra libretro-beetle-psx 1\nextra unexpected-name 2\nextra libretro-mesen 3 [installed]\n"
        owners = "\0".join(("extra", "unexpected-name", "2", "usr/lib/libretro/nestopia_libretro.so")) + "\n"
        with (
            patch("romstart.core_install.shutil.which", side_effect=lambda name: f"/usr/bin/{name}"),
            patch("romstart.core_install.subprocess.run", side_effect=[
                subprocess.CompletedProcess([], 0, repo),
                subprocess.CompletedProcess([], 1, owners),
                subprocess.CompletedProcess([], 1),
            ]) as run,
        ):
            packages = available_packages(["mednafen_psx", "nestopia", "mesen", "missing"], "/usr/lib/libretro")
            self.assertEqual([p.target for p in packages], ["extra/libretro-beetle-psx", "extra/unexpected-name"])
            self.assertEqual(packages[0].install(), 1)
            run.assert_called_with(
                ["/usr/bin/sudo", "/usr/bin/pacman", "-S", "--needed", "--", "extra/libretro-beetle-psx"],
                check=False,
            )

    def test_unsupported_method_does_not_run_commands(self):
        with (
            patch("romstart.core_install.shutil.which", return_value=None),
            patch("romstart.core_install.subprocess.run") as run,
        ):
            self.assertEqual(available_packages(["mesen"], "/usr/lib/libretro"), [])
            run.assert_not_called()
