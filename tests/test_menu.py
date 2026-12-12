import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import manager
import menu


class MenuTests(unittest.TestCase):
    def setUp(self):
        self.packages=menu.load_packages()
        self.mods={p['id']:p for p in self.packages}

    def test_catalog(self):
        self.assertEqual(len(self.packages),7)
        self.assertEqual(len(self.mods),7)
        self.assertEqual(self.mods['smart-stock']['version'],'0.1.4')
        self.assertEqual(self.mods['smart-porters']['version'],'0.1.0')
        self.assertEqual(self.mods['city-shop-markers']['version'],'0.1.1')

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

    def test_traversal_catalog(self):
        data=json.loads(menu.CATALOG.read_text())
        data['packages'][0]['files'][0]['path']='../danger.py'
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'packages.json';p.write_text(json.dumps(data))
            with self.assertRaises(menu.Refuse):menu.load_packages(p)

if __name__=='__main__':unittest.main()
