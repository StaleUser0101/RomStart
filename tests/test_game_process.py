import os
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from romstart.config import Settings
from romstart.game_process import LOG_COUNT, LOG_LIMIT, run_game
from romstart.library import Game
from romstart.retroarch import Core


class GameProcessTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, {"XDG_STATE_HOME": str(root)}))
        self.logs = root / "romstart/logs"
        self.game = Game("nes", root / "Synthetic.nes", "Synthetic")
        self.core = Core("mesen", "Mesen")
        self.settings = Settings()
        self.started = Mock()

    def run_child(self, source):
        with patch("romstart.game_process.launch_args", return_value=[sys.executable, "-c", source]):
            return run_game(self.settings, self.game, self.core, self.started)

    def test_stdout_and_stderr_are_logged_and_warnings_allow_clean_exit(self):
        result = self.run_child(
            "import sys; assert sys.stdin.read() == ''; print('stdout'); "
            "print('Failed to register with host portal; optional BIOS missing', file=sys.stderr)"
        )
        self.started.assert_called_once()
        self.assertEqual(result.returncode, 0)
        self.assertFalse(result.explanation)
        self.assertEqual(result.log.parent, self.logs)
        self.assertEqual(result.output, result.log.read_text())
        self.assertIn("stdout", result.output)
        self.assertIn("host portal", result.output)
        self.assertEqual(result.log.stat().st_mode & 0o777, 0o600)

    def test_reports_nonzero_exit_crash_and_early_content_failures(self):
        failure = self.run_child("raise SystemExit(2)")
        self.assertEqual(failure.exit_status, "Exit code 2")
        self.assertIn("exited with an error", failure.explanation)

        crash = self.run_child(
            "import os, resource, signal; resource.setrlimit(resource.RLIMIT_CORE, (0, 0)); "
            "os.kill(os.getpid(), signal.SIGTERM)"
        )
        self.assertEqual(crash.returncode, -signal.SIGTERM)
        self.assertIn("SIGTERM", crash.exit_status)
        self.assertIn("terminated", crash.explanation)

        content = self.run_child("print('[ERROR] Failed to load content.')")
        self.assertIn("could not load", content.explanation)
        bios = self.run_child("print('ROM with name 000-lo.lo and CRC is missing')")
        self.assertIn("BIOS files", bios.explanation)

    def test_spawn_failure_redirects_all_streams_and_reports_error(self):
        with (
            patch("romstart.game_process.launch_args", return_value=["/fake/retroarch"]),
            patch("romstart.game_process.subprocess.Popen", side_effect=OSError("cannot start")) as popen,
        ):
            result = run_game(self.settings, self.game, self.core, self.started)
        popen.assert_called_once_with(
            ["/fake/retroarch"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, start_new_session=True,
        )
        self.started.assert_not_called()
        self.assertIsNone(result.returncode)
        self.assertIn("cannot start", result.explanation)

    def test_diagnostics_are_bounded_and_old_logs_pruned(self):
        result = self.run_child(f"print('start'); print('x' * {LOG_LIMIT * 2}); print('tail')")
        self.assertLessEqual(result.log.stat().st_size, LOG_LIMIT)
        self.assertTrue(result.output.startswith("start"))
        self.assertIn("output omitted", result.output)
        self.assertTrue(result.output.endswith("tail\n"))
        first = result.log
        for _ in range(LOG_COUNT):
            self.run_child("print('other run')")
        self.assertFalse(first.exists())
        self.assertEqual(len(list(self.logs.glob("retroarch-*.log"))), LOG_COUNT)
