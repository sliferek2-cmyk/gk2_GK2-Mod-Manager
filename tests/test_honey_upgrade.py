"""Offline Honey upgrade tests: canonical identity, archive, rollback and config."""
import hashlib
from pathlib import Path
import tempfile
import unittest

import stock_upgrade as upgrade


class HoneyUpgradeTests(unittest.TestCase):
    def setUp(self):
        """Create a fake canonical Honey DLL and its existing config."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.game = Path(tmp.name)
        self.package = dict(id='honey', kind='bepinex', guid='pl.gk2.honey',
                            assembly='GK2.Honey', version='0.1.1', upgrade_from=['0.1.0'])
        self.dll = self.game/'BepInEx/plugins/GK2.Honey/GK2.Honey.dll'
        self.dll.parent.mkdir(parents=True)
        self.dll.write_bytes(b'old honey dll')
        self.record = dict(role='plugins', assembly='GK2.Honey',
                           path=self.dll.relative_to(self.game).as_posix(),
                           plugins=[dict(guid='pl.gk2.honey', version='0.1.0')],
                           sha256=hashlib.sha256(self.dll.read_bytes()).hexdigest())
        self.cfg = self.game/'BepInEx/config/pl.gk2.honey.cfg'
        self.cfg.parent.mkdir()
        self.cfg.write_bytes(b'[Honey]\nEnabled = true\nDiagnostics = false\n')
        self.original = self.cfg.read_bytes()
        self.work = self.game/'mody/_manager_uruchomienia/test'
        self.work.mkdir(parents=True)

    def test_identity_and_version(self):
        """Reject unknown versions, GUIDs, assemblies and noncanonical layouts."""
        self.assertTrue(upgrade.is_honey(self.package))
        self.assertEqual(upgrade.old_version(self.package, self.record), '0.1.0')
        for version in ('0.0.9', '0.1.1', '0.1.2', 'bad'):
            self.assertIsNone(upgrade.old_version(self.package, dict(self.record,
                plugins=[dict(guid='pl.gk2.honey', version=version)])))
        self.assertIsNone(upgrade.old_version(dict(self.package, guid='wrong'), self.record))
        self.assertIsNone(upgrade.old_version(dict(self.package, assembly='wrong'), self.record))
        self.assertIsNone(upgrade.old_version(self.package, dict(self.record,
            path='BepInEx/plugins/GK2.Honey.dll')))
        self.assertIsNone(upgrade.old_version(self.package, dict(self.record,
            plugins=self.record['plugins']*2)))

    def test_archive_and_restore(self):
        """The old DLL is restored after a simulated failed installation."""
        self.assertEqual(upgrade.check_source(self.game,self.package,self.record),self.dll)
        backup = upgrade.archive(self.game,self.package,self.record)
        self.assertFalse(self.dll.exists())
        self.assertEqual((backup/self.dll.name).read_bytes(),b'old honey dll')
        self.assertEqual(self.cfg.read_bytes(),self.original)
        self.dll.write_bytes(b'failed install')
        upgrade.restore(self.game,self.package,self.record,backup,self.work)
        self.assertEqual(self.dll.read_bytes(),b'old honey dll')
        self.assertEqual((self.work/'nieudana_instalacja'/self.dll.name).read_bytes(),b'failed install')
        self.assertEqual(self.cfg.read_bytes(),self.original)
        self.assertFalse(backup.exists())

    def test_modified_dll_not_moved(self):
        """A changed DLL must not pass the recorded hash check."""
        self.dll.write_bytes(b'changed dll')
        with self.assertRaises(upgrade.ArchiveError):
            upgrade.archive(self.game,self.package,self.record)
        self.assertEqual(self.dll.read_bytes(),b'changed dll')


if __name__ == '__main__':
    unittest.main()
