"""Start the Windows GUI without keeping the bootstrap console alive."""
from datetime import datetime
from pathlib import Path
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parent


def start_gui(args):
    try:
        log = ROOT / 'raporty' / 'uruchomienie-gui.log'
        log.parent.mkdir(parents=True, exist_ok=True)
        command = [sys.executable, '-E', '-s', '-B', '-u', '-X', 'utf8',
                   str(ROOT / 'entry.py'), '--gui-window', *args]
        with log.open('ab') as stream:
            stream.write(('\n--- GUI ' + datetime.now().isoformat(timespec='seconds') + ' ---\n').encode('utf-8'))
            stream.flush()
            subprocess.Popen(command, cwd=str(ROOT), stdin=subprocess.DEVNULL,
                             stdout=stream, stderr=subprocess.STDOUT, close_fds=True,
                             creationflags=subprocess.CREATE_NO_WINDOW)
        # Do not wait: the CMD can exit while the independent GUI is running.
        return 0
    except (OSError, ValueError) as exc:
        print('BLAD uruchomienia GUI:', exc, file=sys.stderr)
        return 1


def show_start_error(exc):
    import ctypes
    message = ('Nie można uruchomić okna GK2 Mod Manager.\n\n' + str(exc) +
               '\n\nUruchom Sprawdz-mody.cmd --menu.\n'
               'Szczegóły: raporty/uruchomienie-gui.log')
    ctypes.windll.user32.MessageBoxW(None, message, 'GK2 Mod Manager', 0x10)


def run_window():
    try:
        from gui import main
        return main(console_fallback=False)
    except Exception as exc:
        traceback.print_exc()
        try:
            show_start_error(exc)
        except Exception:
            traceback.print_exc()
        return 1
