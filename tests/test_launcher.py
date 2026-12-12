from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import launcher


class LauncherTests(unittest.TestCase):
    def test_detached_launch_preserves_arguments_and_does_not_wait(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with patch.object(launcher, 'ROOT', root), \
                 patch.object(subprocess, 'CREATE_NO_WINDOW', 0x08000000, create=True), \
                 patch.object(subprocess, 'Popen') as popen:
                self.assertEqual(launcher.start_gui(['D:\\GOG Games\\Graveyard Keeper 2']), 0)
                args, kwargs = popen.call_args
                self.assertEqual(args[0][0], sys.executable)
                self.assertEqual(args[0][-2:], ['--gui-window', 'D:\\GOG Games\\Graveyard Keeper 2'])
                self.assertEqual(kwargs['creationflags'], 0x08000000)
                self.assertEqual(kwargs['stdin'], subprocess.DEVNULL)
                self.assertEqual(kwargs['stderr'], subprocess.STDOUT)
                self.assertTrue(kwargs['close_fds'])
                popen.return_value.wait.assert_not_called()
                self.assertTrue(kwargs['stdout'].closed)
                self.assertTrue((root / 'raporty' / 'uruchomienie-gui.log').is_file())

    def test_spawn_failure_returns_error(self):
        with tempfile.TemporaryDirectory() as td, \
             patch.object(launcher, 'ROOT', Path(td)), \
             patch.object(subprocess, 'CREATE_NO_WINDOW', 0x08000000, create=True), \
             patch.object(subprocess, 'Popen', side_effect=OSError('spawn failed')), \
             patch('builtins.print'):
            self.assertEqual(launcher.start_gui([]), 1)

    def test_hidden_window_disables_interactive_fallback(self):
        with patch('gui.main', return_value=0) as main:
            self.assertEqual(launcher.run_window(), 0)
            main.assert_called_once_with(console_fallback=False)

    def test_hidden_window_error_is_reported(self):
        with patch('gui.main', side_effect=RuntimeError('Tk unavailable')), \
             patch.object(launcher, 'show_start_error') as popup, \
             patch.object(launcher.traceback, 'print_exc') as log:
            self.assertEqual(launcher.run_window(), 1)
            self.assertEqual(str(popup.call_args.args[0]), 'Tk unavailable')
            log.assert_called_once()


if __name__ == '__main__':
    unittest.main()
