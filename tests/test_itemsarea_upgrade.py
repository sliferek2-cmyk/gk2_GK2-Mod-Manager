"""ItemsArea upgrades are opt-in and preserve the original configuration."""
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


class ItemsAreaUpgradeTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.game=Path(temp.name)
        self.package=dict(id='itemsarea',kind='bepinex',guid='pl.gk2.itemsarea',assembly='GK2.ItemsArea',
                          version='0.1.2',upgrade_from=['0.1.0','0.1.1'],name='gk2_itemsarea',description='test',
                          repo='gk2_itemsarea',commit='a'*40,files=[dict(path='Zbuduj-i-zainstaluj.cmd',size=0,blob='a'*40)])
        self.sha=menu.VERSIONS['c2']
        core=self.game/'BepInEx/core';core.mkdir(parents=True)
        for name in ('BepInEx.dll','0Harmony.dll'):(core/name).touch()
        self.dll=self.game/'BepInEx/plugins/GK2.ItemsArea/GK2.ItemsArea.dll'
        self.dll.parent.mkdir(parents=True);self.dll.write_bytes(b'old dll')
        self.config=self.game/'BepInEx/config/pl.gk2.itemsarea.cfg'
        self.config.parent.mkdir();self.config.write_bytes(b'[Areas]\nSelectedZones = abc,def\n')
        self.original=self.config.read_bytes()
        self.old=self.record('0.1.1')
        self.work=self.game/'mody/_manager_uruchomienia/test';self.work.mkdir(parents=True)

    def record(self,version):
        return dict(role='plugins',path=self.dll.relative_to(self.game).as_posix(),assembly=self.package['assembly'],
                    plugins=[dict(guid=self.package['guid'],version=version)],sha256=manager.hash_file(self.dll))

    def test_catalog_accepts_only_approved_version(self):
        path=self.game/'packages.json'
        data=dict(schema=1,owner=menu.OWNER,packages=[self.package]);path.write_text(json.dumps(data))
        self.assertEqual(menu.load_packages(path),[self.package])
        for versions in (['0.1.2'],['0.1.3'],['bad'],['0.1.0','0.1.0']):
            self.package['upgrade_from']=versions;path.write_text(json.dumps(data))
            with self.assertRaises(menu.Refuse):menu.load_packages(path)

    def test_status_and_restrictions(self):
        p=self.package;r=self.old
        self.assertEqual(menu.status(self.game,p,self.sha,[r],[]),('AKTUALIZACJA 0.1.1 -> 0.1.2',True))
        self.assertFalse(menu.status(self.game,p,'wrong',[r],[])[1])
        self.assertFalse(menu.status(self.game,p,self.sha,[r],['scan error'])[1])
        self.assertFalse(menu.status(self.game,p,self.sha,[r,dict(r,path='BepInEx/plugins/copy.dll')],[])[1])
        for version in ('0.0.9','0.1.2','0.1.3','bad'):
            self.assertIsNone(stock_upgrade.old_version(p,dict(r,plugins=[dict(guid=p['guid'],version=version)])))
        self.assertIsNone(stock_upgrade.old_version(p,dict(r,path='BepInEx/plugins/GK2.ItemsArea.dll')))
        self.assertIsNone(stock_upgrade.old_version(p,dict(r,assembly='Unknown')))
        self.assertIsNone(stock_upgrade.old_version(p,dict(r,plugins=r['plugins']+[dict(guid='other',version='0.1.0')])))
        self.assertIsNone(stock_upgrade.old_version(dict(p,id='other'),r))

    def transaction(self,code,verified):
        current=[self.old]
        sidecar=self.dll.with_suffix('.dll.bak');sidecar.write_bytes(b'sidecar')
        def install(*args,**kwargs):
            self.assertFalse(self.dll.exists())
            self.assertEqual(self.config.read_bytes(),self.original)
            self.dll.write_bytes(b'new dll');current[:]=[self.record('0.1.2' if verified else '0.1.1')]
            return SimpleNamespace(returncode=code)
        win=SimpleNamespace(name='nt',environ={'SystemRoot':str(self.game)})
        with contextlib.redirect_stdout(io.StringIO()),patch.object(menu,'os',win),patch.object(menu,'ensure_closed'), \
             patch.object(menu,'inventory',side_effect=lambda game:(self.sha,current[:],[])), \
             patch.object(menu,'ensure_package',return_value=self.work),patch.object(menu,'stage_package',return_value=self.work), \
             patch.object(menu.subprocess,'run',side_effect=install):
            if code:
                with self.assertRaises(menu.Refuse):menu.run_action(self.game,self.package,approved=True)
            else:self.assertEqual(menu.run_action(self.game,self.package,approved=True),verified)
        self.assertEqual(self.config.read_bytes(),self.original)
        self.assertEqual(sidecar.read_bytes(),b'sidecar')
        backups=list((self.game/'mody/_kopie_pluginow').iterdir())
        if verified:
            self.assertEqual(self.dll.read_bytes(),b'new dll');self.assertEqual(len(backups),1)
            self.assertTrue(backups[0].name.startswith('GK2.ItemsArea-0.1.1-'))
            self.assertEqual((backups[0]/self.dll.name).read_bytes(),b'old dll')
        else:
            self.assertEqual(self.dll.read_bytes(),b'old dll');self.assertEqual(backups,[])
            self.assertEqual((self.work/'nieudana_instalacja'/self.dll.name).read_bytes(),b'new dll')

    def test_success(self):self.transaction(0,True)
    def test_rollback_on_error(self):self.transaction(1,False)
    def test_rollback_on_verification_failure(self):self.transaction(0,False)

    def test_changed_dll_rejected(self):
        self.dll.write_bytes(b'changed dll')
        with self.assertRaises(stock_upgrade.ArchiveError):stock_upgrade.archive(self.game,self.package,self.old)
        self.assertEqual(self.dll.read_bytes(),b'changed dll')
        self.assertEqual(self.config.read_bytes(),self.original)


if __name__=='__main__':unittest.main()
