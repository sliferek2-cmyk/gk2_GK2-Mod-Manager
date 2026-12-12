import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import stock_upgrade as upgrade


class StockUpgradeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.game = Path(temp.name)
        self.package = dict(id='global-stock-manager', kind='bepinex',
                            guid=upgrade.GUID, assembly=upgrade.ASSEMBLY,
                            version='0.1.5', upgrade_from=['0.1.0', '0.1.1', '0.1.2', '0.1.3', '0.1.4'])
        self.target = self.game / 'BepInEx/plugins/GK2.GlobalStockManager/GK2.GlobalStockManager.dll'
        self.work = self.game / 'mody/_manager_uruchomienia/test'
        self.work.mkdir(parents=True)
        self.config = self.game / 'BepInEx/config/pl.gk2.globalstockmanager.limits.tsv'
        self.config.parent.mkdir(parents=True)
        self.config.write_bytes(b'carrot\t50\n')

    def old_dll(self, path=None, assembly=None, version='0.1.4'):
        dll = self.target if path is None else self.game / path
        dll.parent.mkdir(parents=True, exist_ok=True)
        dll.write_bytes(b'old dll')
        return dll, dict(role='plugins', path=dll.relative_to(self.game).as_posix(),
                         assembly=assembly or upgrade.ASSEMBLY,
                         plugins=[dict(guid=upgrade.GUID, version=version)],
                         sha256=hashlib.sha256(dll.read_bytes()).hexdigest())

    def test_approved_versions_and_locations(self):
        for path, assembly in (
                ('BepInEx/plugins/GK2.GlobalStockManager/GK2.GlobalStockManager.dll', upgrade.ASSEMBLY),
                ('BepInEx/plugins/GlobalStockManager/GlobalStockManager.dll', 'GlobalStockManager'),
                ('BepInEx/plugins/GlobalStockManager.dll', 'GlobalStockManager'),
                ('BepInEx/plugins/Old mods/GK2.GlobalStockManager.dll', upgrade.ASSEMBLY)):
            for version in self.package['upgrade_from']:
                with self.subTest(path=path, version=version):
                    dll, record = self.old_dll(path, assembly, version)
                    self.assertEqual(upgrade.old_version(self.package, record), version)
                    self.assertEqual(upgrade.check_source(self.game, self.package, record), dll)
                    dll.unlink()

    def test_archive_canonical_preserves_other_files(self):
        dll, record = self.old_dll()
        sidecar = dll.with_suffix('.dll.bak'); sidecar.write_bytes(b'old backup')
        other = dll.parent / 'other.dll'; other.write_bytes(b'other plugin')
        backup = upgrade.archive(self.game, self.package, record)
        self.assertFalse(dll.exists())
        self.assertEqual(backup.parent, self.game / 'mody/_kopie_pluginow')
        self.assertEqual((backup/dll.name).read_bytes(), b'old dll')
        self.assertEqual(sidecar.read_bytes(), b'old backup')
        self.assertEqual(other.read_bytes(), b'other plugin')
        self.assertEqual(self.config.read_bytes(), b'carrot\t50\n')

    def test_restore_canonical_after_failed_install(self):
        dll, record = self.old_dll()
        backup = upgrade.archive(self.game, self.package, record)
        dll.write_bytes(b'failed new')
        upgrade.restore(self.game, self.package, record, backup, self.work)
        self.assertEqual(dll.read_bytes(), b'old dll')
        self.assertEqual((self.work/'nieudana_instalacja'/dll.name).read_bytes(), b'failed new')
        self.assertFalse(backup.exists())
        self.assertEqual(self.config.read_bytes(), b'carrot\t50\n')

    def test_restore_legacy_after_failed_install(self):
        dll, record = self.old_dll('BepInEx/plugins/GlobalStockManager/GlobalStockManager.dll', 'GlobalStockManager', '0.1.2')
        backup = upgrade.archive(self.game, self.package, record)
        self.target.parent.mkdir(parents=True); self.target.write_bytes(b'failed new')
        upgrade.restore(self.game, self.package, record, backup, self.work)
        self.assertEqual(dll.read_bytes(), b'old dll')
        self.assertFalse(self.target.exists())
        self.assertEqual((self.work/'nieudana_instalacja'/self.target.name).read_bytes(), b'failed new')
        self.assertEqual(self.config.read_bytes(), b'carrot\t50\n')

    def test_restore_when_compilation_never_created_target(self):
        dll, record = self.old_dll()
        backup = upgrade.archive(self.game, self.package, record)
        upgrade.restore(self.game, self.package, record, backup, self.work)
        self.assertEqual(dll.read_bytes(), b'old dll')
        self.assertFalse((self.work/'nieudana_instalacja').exists())

    def test_reject_unapproved_versions_and_identity(self):
        dll, record = self.old_dll()
        for version in ('0.0.9', '0.1.5', '0.1.6', 'malformed'):
            self.assertIsNone(upgrade.old_version(self.package, dict(record, plugins=[dict(guid=upgrade.GUID, version=version)])))
        for update in (dict(assembly='Unrelated'), dict(role='patchers'),
                       dict(plugins=[dict(guid='other', version='0.1.1')]),
                       dict(plugins=record['plugins']+[dict(guid='other', version='0.1.0')])):
            self.assertIsNone(upgrade.old_version(self.package, dict(record, **update)))
        self.assertIsNone(upgrade.old_version(dict(self.package, id='other'), record))
        self.assertTrue(dll.is_file())

    def test_reject_bad_paths(self):
        _, record = self.old_dll()
        for path in ('/BepInEx/plugins/GK2.GlobalStockManager.dll',
                     'BepInEx/plugins/../../GK2.GlobalStockManager.dll',
                     'BepInEx/plugins/.. /GK2.GlobalStockManager.dll',
                     'BepInEx/plugins/D:other/GK2.GlobalStockManager.dll',
                     'BepInEx/plugins/x\\y/GK2.GlobalStockManager.dll',
                     'BepInEx/plugins/Unrelated.dll',
                     'BepInEx/patchers/GK2.GlobalStockManager.dll'):
            self.assertIsNone(upgrade.old_version(self.package, dict(record, path=path)), path)

    def test_reject_changed_dll(self):
        dll, record = self.old_dll()
        dll.write_bytes(b'changed dll')
        with self.assertRaises(upgrade.ArchiveError):
            upgrade.archive(self.game, self.package, record)
        self.assertEqual(dll.read_bytes(), b'changed dll')
        self.assertEqual(list((self.game/'mody/_kopie_pluginow').iterdir()), [])

    def test_reject_occupied_target(self):
        dll, record = self.old_dll('BepInEx/plugins/GlobalStockManager.dll', 'GlobalStockManager')
        self.target.parent.mkdir(); self.target.write_bytes(b'unrecognized dll')
        with self.assertRaises(upgrade.ArchiveError):
            upgrade.archive(self.game, self.package, record)
        self.assertEqual(dll.read_bytes(), b'old dll')
        self.assertEqual(self.target.read_bytes(), b'unrecognized dll')

    def test_reject_link_in_archive_root(self):
        dll, record = self.old_dll()
        elsewhere = self.game / 'elsewhere'; elsewhere.mkdir()
        root = self.game/'mody/_kopie_pluginow'
        try:
            root.symlink_to(elsewhere, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest('symlinks unavailable')
        with self.assertRaises(upgrade.ArchiveError):
            upgrade.archive(self.game, self.package, record)
        self.assertTrue(dll.exists())
        self.assertEqual(list(elsewhere.iterdir()), [])

    def test_reject_link_in_source_path(self):
        dll, record = self.old_dll()
        elsewhere = self.game/'elsewhere'; dll.parent.rename(elsewhere)
        try:
            dll.parent.symlink_to(elsewhere, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest('symlinks unavailable')
        with self.assertRaises(upgrade.ArchiveError):
            upgrade.check_source(self.game, self.package, record)
        self.assertEqual((elsewhere/dll.name).read_bytes(), b'old dll')

    def test_rollback_does_not_overwrite_reappeared_legacy(self):
        dll, record = self.old_dll('BepInEx/plugins/GlobalStockManager.dll', 'GlobalStockManager')
        backup = upgrade.archive(self.game, self.package, record)
        dll.write_bytes(b'reappeared')
        self.target.parent.mkdir(); self.target.write_bytes(b'failed new')
        with self.assertRaises(upgrade.ArchiveError):
            upgrade.restore(self.game, self.package, record, backup, self.work)
        self.assertEqual(dll.read_bytes(), b'reappeared')
        self.assertEqual(self.target.read_bytes(), b'failed new')
        self.assertEqual((backup/dll.name).read_bytes(), b'old dll')

    def test_rollback_rejects_modified_archive(self):
        dll, record = self.old_dll()
        backup = upgrade.archive(self.game, self.package, record)
        (backup/dll.name).write_bytes(b'tampered')
        dll.write_bytes(b'failed new')
        with self.assertRaises(upgrade.ArchiveError):
            upgrade.restore(self.game, self.package, record, backup, self.work)
        self.assertEqual(dll.read_bytes(), b'failed new')


if __name__ == '__main__':
    unittest.main()
