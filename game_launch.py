"""Launch the detected local game on Windows, without a shell or installer."""
import csv
import io
import os
from pathlib import Path
import subprocess


GAME_EXE = 'GraveyardKeeper2.exe'
_process = None


class LaunchError(ValueError):
    pass


def game_running():
    if _process is not None and _process.poll() is None:
        return True
    system_root = os.environ.get('SystemRoot')
    if not system_root:
        raise LaunchError('Brak SystemRoot; nie mozna sprawdzic procesow.')
    result = subprocess.run(
        [str(Path(system_root) / 'System32/tasklist.exe'), '/FO', 'CSV', '/NH'],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=10,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    names = {row[0].lower() for row in csv.reader(io.StringIO(result.stdout.decode('utf-8', 'replace'))) if row}
    if not any(name.endswith('.exe') for name in names):
        raise LaunchError('Nie mozna potwierdzic listy procesow Windows.')
    return GAME_EXE.lower() in names


def launch(game):
    """Return the new Popen handle; do not wait for or terminate the game."""
    global _process
    if os.name != 'nt':
        raise LaunchError('Uruchamianie gry jest dostepne na Windows.')
    game = Path(game).resolve()
    exe = game / GAME_EXE
    if not exe.is_file():
        raise LaunchError('Nie znaleziono pliku gry: ' + str(exe))
    if game_running():
        raise LaunchError('Graveyard Keeper 2 jest juz uruchomiony.')
    _process = subprocess.Popen([str(exe)], cwd=str(game), shell=False,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, close_fds=True,
                                creationflags=getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0))
    return _process
