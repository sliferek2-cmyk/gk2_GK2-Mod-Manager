"""Exercise the upgrade transaction with mocked Windows installer and metadata."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import manager
import menu
import stock_upgrade


class StockMenuTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.game = Path(temp.name)
        self.package = dict(id='global-stock-manager', kind='bepinex',
                            guid=stock_upgrade.GUID, assembly=stock_upgrade.ASSEMBLY,
                            version='0.1.5', upgrade_from=['0.1.0', '0.1.1', '0.1.2', '0.1.3', '0.1.4'],
                            name='Global Stock Manager F6', description='test',
                            repo='gk2_Global-Stock-Manager', commit='a'*40,
                            files=[dict(path='Zbuduj-i-zainstaluj.cmd', size=0, blob='a'*40)])
        self.sha = menu.VERSIONS['c2']
        core = self.game / 'BepInEx/core'
        core.mkdir(parents=True)
        for name in ('BepInEx.dll', '0Harmony.dll'):
            (core/name).touch()
        self.target = self.game / 'BepInEx/plugins/GK2.GlobalStockManager/GK2.GlobalStockManager.dll'
        self.limits = self.game / 'BepInEx/config/pl.gk2.globalstockmanager.limits.tsv'
        self.limits.parent.mkdir()
        self.limits.write_bytes(b'carrot\t50\n')
        self.work = self.game / 'mody/_manager_uruchomienia/test'
        self.work.mkdir(parents=True)
        self.archive_root = self.game / 'mody/_kopie_pluginow'

    def record(self, dll, version, assembly=None):
        return dict(role='plugins', path=dll.relative_to(self.game).as_posix(),
                    assembly=assembly or self.package['assembly'],
                    plugins=[dict(guid=self.package['guid'], version=version)],
                    sha256=manager.hash_file(dll))

    def create_old(self, legacy=False):
        dll = self.game / 'BepInEx/plugins/GlobalStockManager/GlobalStockManager.dll' if legacy else self.target
        dll.parent.mkdir(parents=True, exist_ok=True)
        dll.write_bytes(b'old dll')
        return dll, self.record(dll, '0.1.1' if legacy else '0.1.4', 'GlobalStockManager' if legacy else None)

    def test_status_allows_approved_old_and_rejects_duplicate_or_wrong_sha(self):
        _, old = self.create_old(legacy=True)
        self.assertEqual(menu.status(self.game, self.package, self.sha, [old], []),
                         ('AKTUALIZACJA 0.1.1 -> 0.1.5', True))
        self.assertFalse(menu.status(self.game, self.package, 'unknown', [old], [])[1])
        self.assertFalse(menu.status(self.game, self.package, self.sha, [old, dict(old, path='BepInEx/plugins/copy.dll')], [])[1])
        self.assertFalse(menu.status(self.game, self.package, self.sha, [old], ['scan error'])[1])

    def test_catalog_accepts_upgrade_and_rejects_future_version(self):
        catalog = self.game / 'packages.json'
        data = dict(schema=1, owner=menu.OWNER, packages=[self.package])
        catalog.write_text(json.dumps(data))
        self.assertEqual(menu.load_packages(catalog), [self.package])
        for versions in (['0.1.5'], ['0.1.6'], ['bad'], ['0.1.1','0.1.1']):
            with self.subTest(versions=versions):
                self.package['upgrade_from'] = versions
                catalog.write_text(json.dumps(data))
                with self.assertRaises(menu.Refuse):
                    menu.load_packages(catalog)

    def test_transaction_success(self):
        self.transaction(legacy=False, result_code=0, valid=True)

    def test_transaction_legacy_success(self):
        self.transaction(legacy=True, result_code=0, valid=True)

    def test_transaction_rollback_on_installer_failure(self):
        self.transaction(legacy=True, result_code=1, valid=False)

    def test_transaction_rollback_on_verification_failure(self):
        self.transaction(legacy=False, result_code=0, valid=False)

    def transaction(self, legacy, result_code, valid):
        dll, old = self.create_old(legacy)
        sidecar = dll.with_suffix('.dll.bak')
        sidecar.write_bytes(b'sidecar')
        current = [old]
        def inventory(game):
            return self.sha, current[:], []
        def install(*args, **kwargs):
            self.assertFalse(dll.exists())
            self.assertEqual(self.limits.read_bytes(), b'carrot\t50\n')
            self.assertEqual(sidecar.read_bytes(), b'sidecar')
            self.target.parent.mkdir(parents=True, exist_ok=True)
            self.target.write_bytes(b'new dll')
            current[:] = [self.record(self.target, '0.1.5' if valid else '0.1.4')]
            return SimpleNamespace(returncode=result_code)
        win = SimpleNamespace(name='nt', environ={'SystemRoot': str(self.game)})
        with contextlib.redirect_stdout(io.StringIO()), patch.object(menu, 'os', win), \
             patch.object(menu, 'ensure_closed'), patch.object(menu, 'inventory', side_effect=inventory), \
             patch.object(menu, 'ensure_package', return_value=self.work), \
             patch.object(menu, 'stage_package', return_value=self.work), \
             patch.object(menu.subprocess, 'run', side_effect=install):
            if result_code:
                with self.assertRaises(menu.Refuse):
                    menu.run_action(self.game, self.package, approved=True)
            else:
                self.assertEqual(menu.run_action(self.game, self.package, approved=True), valid)
        self.assertEqual(self.limits.read_bytes(), b'carrot\t50\n')
        self.assertEqual(sidecar.read_bytes(), b'sidecar')
        if valid:
            self.assertEqual(self.target.read_bytes(), b'new dll')
            backups = list(self.archive_root.iterdir())
            self.assertEqual(len(backups), 1)
            self.assertEqual((backups[0]/dll.name).read_bytes(), b'old dll')
            self.assertFalse(self.work.exists())
            if legacy:
                self.assertFalse(dll.exists())
        else:
            self.assertEqual(dll.read_bytes(), b'old dll')
            if legacy:
                self.assertFalse(self.target.exists())
            self.assertEqual((self.work/'nieudana_instalacja'/self.target.name).read_bytes(), b'new dll')
            self.assertEqual(list(self.archive_root.iterdir()), [])

    def test_changed_plugin_during_download_blocks_before_archive(self):
        dll, old = self.create_old()
        changed = dict(old, sha256='different')
        win = SimpleNamespace(name='nt', environ={'SystemRoot': str(self.game)})
        with contextlib.redirect_stdout(io.StringIO()), patch.object(menu, 'os', win), \
             patch.object(menu, 'ensure_closed'), \
             patch.object(menu, 'inventory', side_effect=[(self.sha, [old], []), (self.sha, [changed], [])]), \
             patch.object(menu, 'ensure_package', return_value=self.work), \
             patch.object(menu, 'stage_package', return_value=self.work), \
             patch.object(menu.subprocess, 'run') as install:
            with self.assertRaises(menu.Refuse):
                menu.run_action(self.game, self.package, approved=True)
            install.assert_not_called()
        self.assertEqual(dll.read_bytes(), b'old dll')
        self.assertFalse(self.archive_root.exists())


if __name__ == '__main__':
    unittest.main()
