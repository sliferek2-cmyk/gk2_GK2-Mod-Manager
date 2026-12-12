"""Offline tests of the newly approved Smart Stock archive path."""
import hashlib
from pathlib import Path
import tempfile
import unittest

import stock_upgrade as upgrade


class SmartStockUpgradeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.game = Path(temp.name)
        self.package = dict(id='smart-stock', kind='bepinex', guid='pl.smartstock.gk2',
                            assembly='GK2.SmartStock', version='0.1.5', upgrade_from=['0.1.4'])
        self.dll = self.game / 'BepInEx/plugins/GK2.SmartStock/GK2.SmartStock.dll'
        self.dll.parent.mkdir(parents=True)
        self.dll.write_bytes(b'old dll')
        self.record = dict(role='plugins', assembly=self.package['assembly'], path=self.dll.relative_to(self.game).as_posix(),
                           plugins=[dict(guid=self.package['guid'], version='0.1.4')],
                           sha256=hashlib.sha256(self.dll.read_bytes()).hexdigest())
        self.cfg = self.game / 'BepInEx/config/pl.smartstock.gk2.cfg'
        self.cfg.parent.mkdir()
        self.cfg.write_bytes(b'[SmartStock]\nWlaczony = true\nKlody = true\nKlodyZFabryki = true\n')
        self.original = self.cfg.read_bytes()
        self.sidecar = self.dll.with_suffix('.dll.bak')
        self.sidecar.write_bytes(b'sidecar')
        self.work = self.game / 'mody/_manager_uruchomienia/test'
        self.work.mkdir(parents=True)

    def test_exact_identity_and_approved_version(self):
        self.assertEqual(upgrade.old_version(self.package, self.record), '0.1.4')
        for version in ('0.1.3', '0.1.5', '0.1.6', 'bad'):
            self.assertIsNone(upgrade.old_version(self.package, dict(self.record, plugins=[dict(guid=self.package['guid'], version=version)])))
        self.assertIsNone(upgrade.old_version(dict(self.package, id='other'), self.record))
        self.assertIsNone(upgrade.old_version(dict(self.package, kind='tool'), self.record))
        self.assertIsNone(upgrade.old_version(self.package, dict(self.record, assembly='wrong')))
        self.assertIsNone(upgrade.old_version(self.package, dict(self.record, plugins=[dict(guid='wrong', version='0.1.4')])))
        self.assertIsNone(upgrade.old_version(self.package, dict(self.record, plugins=self.record['plugins']*2)))

    def test_canonical_path_only(self):
        for path in ('BepInEx/plugins/GK2.SmartStock.dll', 'BepInEx/plugins/other/GK2.SmartStock.dll',
                     'BepInEx/plugins/../GK2.SmartStock/GK2.SmartStock.dll', 'BepInEx/patchers/GK2.SmartStock/GK2.SmartStock.dll'):
            self.assertIsNone(upgrade.old_version(self.package, dict(self.record, path=path)))
        self.assertEqual(upgrade.check_source(self.game, self.package, self.record), self.dll)

    def test_archive_preserves_configuration(self):
        backup = upgrade.archive(self.game, self.package, self.record)
        self.assertEqual(backup.parent, self.game / 'mody/_kopie_pluginow')
        self.assertTrue(backup.name.startswith('GK2.SmartStock-0.1.4-'))
        self.assertEqual((backup / self.dll.name).read_bytes(), b'old dll')
        self.assertFalse(self.dll.exists())
        self.assertEqual(self.cfg.read_bytes(), self.original)
        self.assertEqual(self.sidecar.read_bytes(), b'sidecar')

    def test_restore_keeps_failed_install(self):
        backup = upgrade.archive(self.game, self.package, self.record)
        self.dll.write_bytes(b'failed install')
        upgrade.restore(self.game, self.package, self.record, backup, self.work)
        self.assertEqual(self.dll.read_bytes(), b'old dll')
        self.assertEqual((self.work / 'nieudana_instalacja' / self.dll.name).read_bytes(), b'failed install')
        self.assertFalse(backup.exists())
        self.assertEqual(self.cfg.read_bytes(), self.original)
        self.assertEqual(self.sidecar.read_bytes(), b'sidecar')

    def test_changed_dll_not_moved(self):
        self.dll.write_bytes(b'changed dll')
        with self.assertRaises(upgrade.ArchiveError):
            upgrade.archive(self.game, self.package, self.record)
        self.assertEqual(self.dll.read_bytes(), b'changed dll')

    def test_existing_upgrade_policies_unchanged(self):
        for package in (dict(id='itemsarea', kind='bepinex', guid='pl.gk2.itemsarea', assembly='GK2.ItemsArea'),
                        dict(id='global-stock-manager', kind='bepinex', guid=upgrade.GUID, assembly=upgrade.ASSEMBLY)):
            package.update(version='0.1.2', upgrade_from=['0.1.1'])
            assembly = package['assembly']
            record = dict(role='plugins', assembly=assembly, path='BepInEx/plugins/'+assembly+'/'+assembly+'.dll',
                          plugins=[dict(guid=package['guid'], version='0.1.1')])
            self.assertEqual(upgrade.old_version(package, record), '0.1.1')
            self.assertEqual(upgrade.old_version(package, dict(record, path='BepInEx/plugins/'+assembly+'.dll')),
                             '0.1.1' if upgrade.is_gsm(package) else None)


if __name__ == '__main__':
    unittest.main()
