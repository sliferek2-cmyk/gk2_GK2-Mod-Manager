"""One bootstrap, three interfaces and the unchanged report arguments."""
import argparse
import json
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
    if sys.argv[1:2] == ['--upgrade-all']:
        del sys.argv[1]
        import menu
        import manager
        p = argparse.ArgumentParser(description='Upgrade explicitly approved installed plugins.')
        p.add_argument('game',type=Path)
        p.add_argument('--selection',required=True)
        p.add_argument('--approved',action='store_true')
        args=p.parse_args()
        try:
            if not args.approved:raise menu.Refuse('Brak potwierdzenia aktualizacji.')
            game=manager.find_game(args.game)
            selected=menu.checked_selection(menu.load_packages(),json.loads(args.selection))
            return 0 if menu.run_upgrade_all(game,selected) else 2
        except (Exception, KeyboardInterrupt) as exc:
            print('BLAD / ZABLOKOWANO:',exc,file=sys.stderr);return 1
    if sys.argv[1:2] == ['--action']:
        del sys.argv[1]
        import menu
        import manager
        p = argparse.ArgumentParser(description='Install an explicitly selected catalog package.')
        p.add_argument('package')
        p.add_argument('game', type=Path)
        p.add_argument('--approved', action='store_true')
        p.add_argument('--selection-token')
        args = p.parse_args()
        try:
            game = manager.find_game(args.game)
            packages=menu.load_packages()
            if args.selection_token:
                item=menu.checked_selection(packages,[[args.package,args.selection_token]])[0]
            else:
                item = next((v for v in packages if v['id'] == args.package and v['kind']!='discovery'), None)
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
