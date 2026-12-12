"""Regression coverage for the F9 identity and DLL archive/rollback."""
import hashlib
from pathlib import Path
import tempfile
import unittest

import stock_upgrade as upgrade


class EngineerUpgradeTests(unittest.TestCase):
    """Verify that F9 cannot accidentally replace another plugin."""

    def setUp(self):
        """Create an isolated game tree and approved package."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.game = Path(temp.name)
        self.package = dict(id='zombie-engineer', kind='bepinex',
                            guid='pl.gk2.zombieengineer', assembly='GK2.ZombieEngineer',
                            version='0.1.3', upgrade_from=['0.1.0', '0.1.1', '0.1.2'])
        self.dll = self.game / 'BepInEx/plugins/GK2.ZombieEngineer/GK2.ZombieEngineer.dll'
        self.dll.parent.mkdir(parents=True)
        self.dll.write_bytes(b'old engineer')
        self.work = self.game / 'mody/_manager_uruchomienia/test'
        self.work.mkdir(parents=True)
        self.cfg = self.game / 'BepInEx/config/pl.gk2.zombieengineer.cfg'
        self.cfg.parent.mkdir(parents=True)
        self.cfg.write_bytes(b'SelectedId = abc')

    def record(self, version='0.1.2'):
        """Return the inventory metadata expected by the archive policy."""
        return dict(role='plugins', path=self.dll.relative_to(self.game).as_posix(),
                    assembly=self.package['assembly'],
                    plugins=[dict(guid=self.package['guid'], version=version)],
                    sha256=hashlib.sha256(self.dll.read_bytes()).hexdigest())

    def test_identity(self):
        """Only the exact approved identity is eligible."""
        self.assertTrue(upgrade.is_zombie_engineer(self.package))
        self.assertTrue(upgrade.is_file_upgrade(self.package))
        for key in ('id', 'kind', 'guid', 'assembly'):
            self.assertFalse(upgrade.is_zombie_engineer(dict(self.package, **{key: 'other'})))

    def test_versions_and_path(self):
        """Permit only the three older versions in the canonical path."""
        for version in self.package['upgrade_from']:
            self.assertEqual(upgrade.old_version(self.package, self.record(version)), version)
        for version in ('0.0.9', '0.1.3', '0.1.4'):
            self.assertIsNone(upgrade.old_version(self.package, self.record(version)))
        self.assertIsNone(upgrade.old_version(self.package, dict(self.record(), path='BepInEx/plugins/GK2.ZombieEngineer.dll')))

    def test_archive_rollback(self):
        """Simulate a failed update and preserve F7 plus configuration."""
        guild = self.game / 'BepInEx/plugins/GK2.ZombieGuild/GK2.ZombieGuild.dll'
        guild.parent.mkdir()
        guild.write_bytes(b'guild')
        record = self.record()
        backup = upgrade.archive(self.game, self.package, record)
        self.assertFalse(self.dll.exists())
        self.dll.write_bytes(b'failed new')
        upgrade.restore(self.game, self.package, record, backup, self.work)
        self.assertEqual(self.dll.read_bytes(), b'old engineer')
        self.assertEqual(guild.read_bytes(), b'guild')
        self.assertEqual(self.cfg.read_bytes(), b'SelectedId = abc')
