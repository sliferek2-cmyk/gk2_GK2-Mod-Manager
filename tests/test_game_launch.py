import subprocess
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import game_launch as launcher


class GameLaunchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='GK2 folder & space ')
        self.addCleanup(temp.cleanup)
        self.game = Path(temp.name).resolve()
        self.exe = self.game / launcher.GAME_EXE
        self.exe.touch()
        self.win = SimpleNamespace(name='nt', environ={'SystemRoot': 'C:/Windows'})
        self.scan = SimpleNamespace(stdout=b'"explorer.exe","1"\r\n"GalaxyClient.exe","2"\r\n')
        self.proc = Mock(pid=1234)
        self.proc.poll.return_value = None
        self.addCleanup(setattr, launcher, '_process', None)
        launcher._process = None

    def test_launch_absolute_path_and_working_directory(self):
        with patch.object(launcher, 'os', self.win), patch.object(launcher.subprocess, 'run', return_value=self.scan) as run, \
             patch.object(launcher.subprocess, 'Popen', return_value=self.proc) as popen:
            self.assertIs(launcher.launch(self.game), self.proc)
            args, kw = popen.call_args
            self.assertEqual(args, ([str(self.exe)],))
            self.assertEqual(kw['cwd'], str(self.game))
            self.assertFalse(kw['shell'])
            self.assertEqual(kw['stdout'], subprocess.DEVNULL)
            self.assertEqual(kw['stderr'], subprocess.DEVNULL)
            self.assertTrue(kw['close_fds'])
            self.assertEqual(run.call_args.kwargs['timeout'], 10)
            self.proc.wait.assert_not_called()
            self.proc.terminate.assert_not_called()
            self.proc.kill.assert_not_called()

    def test_external_game_running(self):
        scan = SimpleNamespace(stdout=b'"GraveyardKeeper2.EXE","5"\r\n')
        with patch.object(launcher, 'os', self.win), patch.object(launcher.subprocess, 'run', return_value=scan), \
             patch.object(launcher.subprocess, 'Popen') as popen:
            with self.assertRaises(launcher.LaunchError): launcher.launch(self.game)
            popen.assert_not_called()

    def test_repeat_click_and_relaunch_after_exit(self):
        with patch.object(launcher, 'os', self.win), patch.object(launcher.subprocess, 'run', return_value=self.scan) as run, \
             patch.object(launcher.subprocess, 'Popen', return_value=self.proc) as popen:
            launcher.launch(self.game)
            with self.assertRaises(launcher.LaunchError): launcher.launch(self.game)
            self.assertEqual(popen.call_count, 1)
            self.assertEqual(run.call_count, 1)
            self.proc.poll.return_value = 0
            launcher.launch(self.game)
            self.assertEqual(popen.call_count, 2)
            self.assertEqual(run.call_count, 2)

    def test_missing_exe(self):
        self.exe.unlink()
        with patch.object(launcher, 'os', self.win), patch.object(launcher.subprocess, 'run') as run, \
             patch.object(launcher.subprocess, 'Popen') as popen:
            with self.assertRaises(launcher.LaunchError): launcher.launch(self.game)
            run.assert_not_called()
            popen.assert_not_called()

    def test_non_windows(self):
        with patch.object(launcher, 'os', SimpleNamespace(name='posix')), patch.object(launcher.subprocess, 'Popen') as popen:
            with self.assertRaises(launcher.LaunchError): launcher.launch(self.game)
            popen.assert_not_called()

    def test_unreliable_process_scan(self):
        with patch.object(launcher, 'os', self.win), patch.object(launcher.subprocess, 'Popen') as popen:
            for stdout in (b'', b'ERROR: access denied'):
                with patch.object(launcher.subprocess, 'run', return_value=SimpleNamespace(stdout=stdout)):
                    with self.assertRaises(launcher.LaunchError): launcher.launch(self.game)
            with patch.object(launcher.subprocess, 'run', side_effect=subprocess.TimeoutExpired('tasklist', 10)):
                with self.assertRaises(subprocess.TimeoutExpired): launcher.launch(self.game)
            popen.assert_not_called()

    def test_missing_system_root(self):
        with patch.object(launcher, 'os', SimpleNamespace(name='nt', environ={})), \
             patch.object(launcher.subprocess, 'run') as run, patch.object(launcher.subprocess, 'Popen') as popen:
            with self.assertRaises(launcher.LaunchError): launcher.launch(self.game)
            run.assert_not_called()
            popen.assert_not_called()

    def test_failed_spawn_can_retry(self):
        with patch.object(launcher, 'os', self.win), patch.object(launcher.subprocess, 'run', return_value=self.scan), \
             patch.object(launcher.subprocess, 'Popen', side_effect=[OSError('denied'), self.proc]):
            with self.assertRaises(OSError): launcher.launch(self.game)
            self.assertIs(launcher.launch(self.game), self.proc)


if __name__ == '__main__':
    unittest.main()
