import json
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import manager
import menu


class MenuTests(unittest.TestCase):
    def setUp(self):
        self.packages=menu.load_packages(menu.CATALOG)
        self.mods={p['id']:p for p in self.packages}

    def test_catalog(self):
        self.assertEqual(len(self.packages),12)
        self.assertEqual(len(self.mods),12)
        self.assertEqual(self.mods['smart-stock']['version'],'0.1.6')
        self.assertEqual(self.mods['smart-porters']['version'],'0.1.0')
        self.assertEqual(self.mods['city-shop-markers']['version'],'0.1.3')
        self.assertEqual(self.mods['global-stock-manager']['version'],'0.1.5')
        self.assertEqual(self.mods['global-stock-manager']['guid'],'pl.gk2.globalstockmanager')
        self.assertEqual(self.mods['itemsarea']['version'],'0.1.2')
        self.assertEqual(self.mods['itemsarea']['guid'],'pl.gk2.itemsarea')
        self.assertEqual(self.mods['zombie-guild']['version'],'0.1.5')
        self.assertEqual(self.mods['zombie-guild']['guid'],'pl.gk2.zombieguild')
        self.assertEqual(self.mods['zombie-guild']['assembly'],'GK2.ZombieGuild')
        engineer = self.mods['zombie-engineer']
        self.assertEqual(engineer['version'], '0.4.1')
        self.assertEqual(engineer['guid'], 'pl.gk2.zombieengineer')
        self.assertEqual(engineer['assembly'], 'GK2.ZombieEngineer')
        self.assertEqual(engineer['repo'], 'gk2_zombiinzyn')
        self.assertEqual({f['path'] for f in engineer['files'] if f['path'].endswith('.cs')},
                         {'src/ZombieEngineer.cs', 'src/Deliveries.cs', 'src/Porters.cs', 'src/Leaves.cs', 'src/EngineerList.cs'})
        self.assertIn('Install.ps1', {f['path'] for f in engineer['files']})

    def test_honey_live_sync_and_installation(self):
        p = self.mods['honey']
        self.assertEqual((p['repo'], p['version'], p['guid'], p['assembly']),
                         ('gk2_honey', '0.1.1', 'pl.gk2.honey', 'GK2.Honey'))
        self.assertEqual({f['path'] for f in p['files']},
                         {'Install.ps1', 'README.md', 'Zbuduj-i-zainstaluj.cmd', 'src/Harvest.cs', 'src/Honey.cs', 'src/DemandCycle.cs'})
        data = dict(catalog=manager.LOCAL_CAT, packages=dict(packages=self.packages), repos=['gk2_honey'])
        self.assertEqual(menu.live_sync.discovered(data), [])
        sha = menu.VERSIONS['c2']
        with tempfile.TemporaryDirectory() as td:
            game = Path(td)
            self.assertFalse(menu.status(game, p, sha, [], [])[1])
            core = game/'BepInEx/core'
            core.mkdir(parents=True)
            for name in ('BepInEx.dll', '0Harmony.dll'):
                (core/name).touch()
            self.assertFalse(menu.status(game, p, menu.VERSIONS['original'], [], [])[1])
            self.assertEqual(menu.status(game, p, sha, [], []), ('DOSTEPNY', True))
            rec = dict(role='plugins', path='BepInEx/plugins/GK2.Honey/GK2.Honey.dll',
                       assembly=p['assembly'], plugins=[dict(guid=p['guid'], version=p['version'])], sha256='x')
            self.assertEqual(menu.status(game, p, sha, [rec], []), ('ZAINSTALOWANY', False))
            self.assertFalse(menu.status(game, p, sha, [rec, dict(rec, path='BepInEx/plugins/copy.dll')], [])[1])

    def test_itemsarea_status(self):
        p=self.mods['itemsarea'];sha=menu.VERSIONS['c2']
        with tempfile.TemporaryDirectory() as td:
            game=Path(td)
            self.assertFalse(menu.status(game,p,sha,[],[])[1])
            core=game/'BepInEx/core';core.mkdir(parents=True)
            for name in ('BepInEx.dll','0Harmony.dll'):(core/name).touch()
            self.assertEqual(menu.status(game,p,sha,[],[]),('DOSTEPNY',True))
            self.assertFalse(menu.status(game,p,menu.VERSIONS['original'],[],[])[1])
            rec=dict(role='plugins',path='BepInEx/plugins/GK2.ItemsArea/GK2.ItemsArea.dll',assembly=p['assembly'],
                     plugins=[dict(guid=p['guid'],version=p['version'])],sha256='x')
            self.assertEqual(menu.status(game,p,sha,[rec],[]),('ZAINSTALOWANY',False))
            self.assertFalse(menu.status(game,p,sha,[rec,dict(rec,path='BepInEx/plugins/copy.dll')],[])[1])

    def test_global_stock_manager_status(self):
        p=self.mods['global-stock-manager'];sha=menu.VERSIONS['c2']
        with tempfile.TemporaryDirectory() as td:
            game=Path(td)
            self.assertFalse(menu.status(game,p,sha,[],[])[1])
            core=game/'BepInEx/core';core.mkdir(parents=True)
            for name in ('BepInEx.dll','0Harmony.dll'):(core/name).touch()
            self.assertEqual(menu.status(game,p,sha,[],[]),('DOSTEPNY',True))
            self.assertFalse(menu.status(game,p,menu.VERSIONS['original'],[],[])[1])
            rec=dict(role='plugins',path='BepInEx/plugins/GK2.GlobalStockManager/GK2.GlobalStockManager.dll',assembly=p['assembly'],plugins=[dict(guid=p['guid'],version=p['version'])],sha256='x')
            self.assertEqual(menu.status(game,p,sha,[rec],[]),('ZAINSTALOWANY',False))
            legacy=dict(rec,path='BepInEx/plugins/GlobalStockManager/GlobalStockManager.dll',assembly='GlobalStockManager')
            self.assertFalse(menu.status(game,p,sha,[legacy],[])[1])
            self.assertFalse(menu.status(game,p,sha,[rec,legacy],[])[1])
            config=game/'BepInEx/config';config.mkdir()
            (config/(p['guid']+'.cfg')).write_text('[General]\nEnabled = false\n')
            self.assertEqual(manager.config_enabled(game,p['guid']),'false')
            self.assertIn('false',menu.status(game,p,sha,[rec],[])[0])

    def test_legacy_conflict_matrix(self):
        self.assertEqual(menu.legacy_plan('quicksave','c2'),('ZAINSTALOWANY',None))
        self.assertIsNone(menu.legacy_plan('quicksave','water')[1])
        self.assertEqual(menu.legacy_plan('water','q2')[1],'c2')
        self.assertEqual(menu.legacy_plan('combined','original')[1],'c2')
        for mode in ('water','quicksave','combined'):
            self.assertIsNone(menu.legacy_plan(mode,None)[1])

    def test_pinned_blob(self):
        b=b'hello\n';entry={'path':'test.py','size':len(b),'blob':menu.blob_id(b)}
        self.assertEqual(menu.verify_bytes(b,entry),b)
        with self.assertRaises(menu.Refuse):menu.verify_bytes(b'jello\n',entry)
        with self.assertRaises(menu.Refuse):menu.verify_bytes(b+b'x',entry)

    def test_cached_package_and_stage(self):
        data=b'test source\n'
        package=dict(repo='gk2_test',commit='a'*40,files=[dict(path='test.py',size=len(data),blob=menu.blob_id(data))])
        with tempfile.TemporaryDirectory() as td:
            game=Path(td)
            with patch.object(menu,'fetch_file',return_value=data) as fetch:
                cache=menu.ensure_package(game,package);self.assertEqual(fetch.call_count,1)
                self.assertEqual(menu.ensure_package(game,package),cache);self.assertEqual(fetch.call_count,1)
            (cache/'untrusted.py').write_text('not approved')
            work=menu.stage_package(game,package,cache)
            self.assertEqual((work/'test.py').read_bytes(),data)
            self.assertFalse((work/'untrusted.py').exists())
            (cache/'test.py').write_bytes(b'tampered')
            with self.assertRaises(menu.Refuse):menu.ensure_package(game,package)

    def test_honey_and_smart_stock_latest_upgrade(self):
        """Both current installed versions are offered as explicit safe upgrades."""
        for mod, old in (('honey', '0.1.0'), ('smart-stock', '0.1.5')):
            p = self.mods[mod]
            self.assertIn(old, p['upgrade_from'])
            with self.subTest(mod=mod), tempfile.TemporaryDirectory() as td:
                game = Path(td)
                core = game/'BepInEx/core'
                core.mkdir(parents=True)
                for name in ('BepInEx.dll', '0Harmony.dll'):
                    (core/name).touch()
                dll = game/'BepInEx/plugins'/p['assembly']/(p['assembly']+'.dll')
                dll.parent.mkdir(parents=True)
                dll.write_bytes(b'old dll')
                record = dict(role='plugins', path=dll.relative_to(game).as_posix(),
                              assembly=p['assembly'], plugins=[dict(guid=p['guid'], version=old)],
                              sha256=manager.hash_file(dll))
                self.assertEqual(menu.status(game,p,menu.VERSIONS['c2'],[record],[]),
                                 ('AKTUALIZACJA '+old+' -> '+p['version'], True))
                self.assertFalse(menu.status(game,p,menu.VERSIONS['c2'],
                                 [record,dict(record,path='BepInEx/plugins/copy.dll')],[])[1])

    def test_smart_stock_upgrade_status(self):
        p=self.mods['smart-stock'];sha=menu.VERSIONS['c2']
        with tempfile.TemporaryDirectory() as td:
            game=Path(td)
            core=game/'BepInEx/core';core.mkdir(parents=True)
            for name in ('BepInEx.dll','0Harmony.dll'):(core/name).touch()
            dll=game/'BepInEx/plugins/GK2.SmartStock/GK2.SmartStock.dll'
            dll.parent.mkdir(parents=True);dll.write_bytes(b'old dll')
            record=dict(role='plugins',path=dll.relative_to(game).as_posix(),assembly=p['assembly'],
                        plugins=[dict(guid=p['guid'],version='0.1.4')],sha256=manager.hash_file(dll))
            self.assertEqual(menu.status(game,p,sha,[record],[]),('AKTUALIZACJA 0.1.4 -> 0.1.6',True))
            self.assertFalse(menu.status(game,p,'unknown',[record],[])[1])
            self.assertFalse(menu.status(game,p,sha,[record,dict(record,path='BepInEx/plugins/copy.dll')],[])[1])
            self.assertFalse(menu.status(game,p,sha,[dict(record,path='BepInEx/plugins/GK2.SmartStock.dll')],[])[1])

    def test_plugin_status(self):
        p=self.mods['smart-stock'];sha=menu.VERSIONS['c2']
        with tempfile.TemporaryDirectory() as td:
            game=Path(td)
            self.assertFalse(menu.status(game,p,sha,[],[])[1])
            core=game/'BepInEx/core';core.mkdir(parents=True)
            for f in ('BepInEx.dll','0Harmony.dll'):(core/f).touch()
            self.assertTrue(menu.status(game,p,sha,[],[])[1])
            self.assertFalse(menu.status(game,p,'unknown',[],[])[1])
            rec=dict(role='plugins',path='BepInEx/plugins/GK2.SmartStock/GK2.SmartStock.dll',assembly=p['assembly'],plugins=[dict(guid=p['guid'],version=p['version'])],sha256='x')
            self.assertEqual(menu.status(game,p,sha,[rec],[]),('ZAINSTALOWANY',False))
            other=dict(rec,path='BepInEx/plugins/old.dll')
            self.assertFalse(menu.status(game,p,sha,[rec,other],[])[1])
            self.assertIn('DUPLIKAT',menu.status(game,p,sha,[rec,other],[])[0])
            self.assertFalse(menu.status(game,p,sha,[],['scan error'])[1])

    def test_legacy_cannot_invalidate_known_plugin(self):
        p=self.mods['smart-stock'];rec=dict(role='plugins',path='p.dll',assembly=p['assembly'],plugins=[dict(guid=p['guid'],version=p['version'])])
        with tempfile.TemporaryDirectory() as td:
            game=Path(td)
            self.assertFalse(menu.status(game,self.mods['quicksave'],menu.VERSIONS['original'],[rec],[])[1])
            self.assertTrue(menu.status(game,self.mods['gk2-fixes'],menu.VERSIONS['original'],[rec],[])[1])

    def test_csm_upgrade_status_backup_and_restore(self):
        p=self.mods['city-shop-markers']; sha=menu.VERSIONS['c2']
        with tempfile.TemporaryDirectory() as td:
            game=Path(td)
            core=game/'BepInEx/core';core.mkdir(parents=True)
            for name in ('BepInEx.dll','0Harmony.dll'):(core/name).touch()
            folder=game/'BepInEx/plugins/GK2.CityShopMarkers';folder.mkdir(parents=True)
            dll=folder/'GK2.CityShopMarkers.dll';dll.write_bytes(b'old dll')
            config=game/'BepInEx/config';config.mkdir()
            cfg=config/'pl.mapshops.gk2.cfg';cfg.write_text('Wlaczony = true')
            record=dict(role='plugins',path=dll.relative_to(game).as_posix(),assembly=p['assembly'],
                        plugins=[dict(guid=p['guid'],version='0.1.2')],sha256=manager.hash_file(dll))
            self.assertEqual(menu.status(game,p,sha,[record],[]),('AKTUALIZACJA 0.1.2 -> 0.1.3',True))
            for version in ('0.0.1','0.1.3','0.1.4','bad'):
                other=dict(record,plugins=[dict(guid=p['guid'],version=version)])
                self.assertFalse(menu.status(game,p,sha,[other],[])[1])
            self.assertFalse(menu.status(game,p,'unknown',[record],[])[1])
            self.assertFalse(menu.status(game,p,sha,[record,dict(record,path='BepInEx/plugins/copy.dll')],[])[1])
            other=dict(record,path='BepInEx/plugins/other.dll')
            self.assertFalse(menu.status(game,p,sha,[other],[])[1])
            extra=folder/'another.txt';extra.touch()
            self.assertFalse(menu.status(game,p,sha,[record],[])[1])
            extra.unlink()
            with self.assertRaises(menu.Refuse):menu.backup_csm(game,p,dict(record,sha256='bad'))
            backup=menu.backup_csm(game,p,record)
            self.assertTrue(backup.name.startswith('GK2.CSM012-'))
            self.assertEqual(backup.parent,game/'mody/_kopie_pluginow')
            self.assertEqual((backup/dll.name).read_bytes(),b'old dll')
            self.assertFalse(folder.exists())
            self.assertEqual(cfg.read_text(),'Wlaczony = true')
            work=game/'mody/_manager_uruchomienia/test';work.mkdir(parents=True)
            folder.mkdir();dll.write_bytes(b'failed new dll')
            with patch.object(menu,'ensure_closed'):
                menu.restore_csm(game,backup,work)
            self.assertEqual(dll.read_bytes(),b'old dll')
            self.assertEqual((work/'nieudana_instalacja'/dll.name).read_bytes(),b'failed new dll')
            self.assertFalse(backup.exists())
            self.assertEqual(cfg.read_text(),'Wlaczony = true')

    def test_csm_upgrade_installer_transaction(self):
        p=self.mods['city-shop-markers']; sha=menu.VERSIONS['c2']
        for result_code, verification_ok in ((0, True),(1, False),(0, False)):
            with self.subTest(result_code=result_code, verification_ok=verification_ok):
                with tempfile.TemporaryDirectory() as td:
                    game=Path(td)
                    core=game/'BepInEx/core';core.mkdir(parents=True)
                    for name in ('BepInEx.dll','0Harmony.dll'):(core/name).touch()
                    folder=game/'BepInEx/plugins/GK2.CityShopMarkers';folder.mkdir(parents=True)
                    dll=folder/'GK2.CityShopMarkers.dll';dll.write_bytes(b'old dll')
                    cfg=game/'BepInEx/config/pl.mapshops.gk2.cfg';cfg.parent.mkdir();cfg.write_text('Wlaczony = true')
                    old=dict(role='plugins',path=dll.relative_to(game).as_posix(),assembly=p['assembly'],
                             plugins=[dict(guid=p['guid'],version='0.1.2')],sha256=manager.hash_file(dll))
                    new=dict(old,plugins=[dict(guid=p['guid'],version=p['version'] if verification_ok else '0.1.2')])
                    work=game/'mody/_manager_uruchomienia/test';work.mkdir(parents=True)
                    def install(*args,**kwargs):
                        self.assertFalse(folder.exists())
                        folder.mkdir();dll.write_bytes(b'new dll')
                        return SimpleNamespace(returncode=result_code)
                    win=SimpleNamespace(name='nt',environ={'SystemRoot':str(game)})
                    with patch.object(menu,'os',win), patch.object(menu,'ensure_closed'), \
                         patch.object(menu,'ensure_package',return_value=work), patch.object(menu,'stage_package',return_value=work), \
                         patch.object(menu,'inventory',side_effect=[(sha,[old],[]),(sha,[old],[]),(sha,[new],[])]), \
                         patch.object(menu.subprocess,'run',side_effect=install):
                        if result_code:
                            with self.assertRaises(menu.Refuse):menu.run_action(game,p,approved=True)
                        else:
                            self.assertEqual(menu.run_action(game,p,approved=True),verification_ok)
                    self.assertEqual(cfg.read_text(),'Wlaczony = true')
                    if verification_ok:
                        self.assertEqual(dll.read_bytes(),b'new dll')
                        self.assertFalse(work.exists())
                        backups=list((game/'mody/_kopie_pluginow').iterdir())
                        self.assertEqual(len(backups),1)
                        self.assertEqual((backups[0]/dll.name).read_bytes(),b'old dll')
                    else:
                        self.assertEqual(dll.read_bytes(),b'old dll')
                        self.assertEqual((work/'nieudana_instalacja'/dll.name).read_bytes(),b'new dll')

    def test_first_backup_zip_download_does_not_block_install(self):
        p=self.mods['backup-zip']; sha=menu.VERSIONS['c2']
        with tempfile.TemporaryDirectory() as td:
            game=Path(td)
            work=game/'mody/_manager_uruchomienia/test';work.mkdir(parents=True)
            def download(*args):
                cache=menu.cache_path(game,p);cache.mkdir(parents=True);return cache
            win=SimpleNamespace(name='nt',environ={'SystemRoot':str(game)})
            with patch.object(menu,'os',win), patch.object(menu,'ensure_closed'), \
                 patch.object(menu,'ensure_package',side_effect=download), patch.object(menu,'stage_package',return_value=work), \
                 patch.object(menu,'inventory',return_value=(sha,[],[])), \
                 patch.object(menu.subprocess,'run',return_value=SimpleNamespace(returncode=0)) as run:
                self.assertTrue(menu.run_action(game,p,approved=True))
                run.assert_called_once()

    def test_csm_upgrade_catalog_rejects_future_or_other_package(self):
        data=json.loads(menu.CATALOG.read_text())
        pkg=next(p for p in data['packages'] if p['id']=='city-shop-markers')
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'packages.json'
            pkg['upgrade_from']=['0.1.4']
            path.write_text(json.dumps(data))
            with self.assertRaises(menu.Refuse):menu.load_packages(path)
            pkg['upgrade_from']=['0.1.2']
            next(p for p in data['packages'] if p['id']=='smart-porters')['upgrade_from']=['0.1.0']
            path.write_text(json.dumps(data))
            with self.assertRaises(menu.Refuse):menu.load_packages(path)

    def test_traversal_catalog(self):
        data=json.loads(menu.CATALOG.read_text())
        data['packages'][0]['files'][0]['path']='../danger.py'
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'packages.json';p.write_text(json.dumps(data))
            with self.assertRaises(menu.Refuse):menu.load_packages(p)

if __name__=='__main__':unittest.main()
