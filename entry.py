"""One bootstrap, three interfaces and the unchanged report arguments."""
import argparse
import os
from pathlib import Path
import sys


def main():
    if sys.argv[1:2] == ['--gui']:
        del sys.argv[1]
        if os.name == 'nt' and not any(a in ('-h', '--help') for a in sys.argv[1:]):
            from launcher import start_gui
            return start_gui(sys.argv[1:])
        from gui import main as launch
        return launch()
    if sys.argv[1:2] == ['--gui-window']:
        del sys.argv[1]
        from launcher import run_window
        return run_window()
    if sys.argv[1:2] == ['--menu']:
        del sys.argv[1]
        from menu import main as launch
        return launch()
    if sys.argv[1:2] == ['--action']:
        del sys.argv[1]
        import menu
        import manager
        p = argparse.ArgumentParser(description='Install an explicitly selected catalog package.')
        p.add_argument('package')
        p.add_argument('game', type=Path)
        p.add_argument('--approved', action='store_true')
        args = p.parse_args()
        try:
            game = manager.find_game(args.game)
            item = next((v for v in menu.load_packages() if v['id'] == args.package), None)
            if item is None:
                raise menu.Refuse('Nieznany pakiet.')
            return 0 if menu.run_action(game, item, approved=args.approved) else 2
        except (Exception, KeyboardInterrupt) as exc:
            print('BLAD / ZABLOKOWANO:', exc, file=sys.stderr)
            return 1
    from manager import main as report
    return report()


if __name__ == '__main__':
    sys.exit(main())
