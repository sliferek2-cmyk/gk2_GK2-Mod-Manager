import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import manager
from climeta import Metadata


class ManagerTests(unittest.TestCase):
    def test_reference(self):
        ref=manager.read_reference(manager.ROOT/'reference.json')
        self.assertIn(ref['sha256'],manager.CAT['variants'])
        self.assertTrue(all(ref['methods'].values()))
        self.assertEqual(len(ref['methods']),95)
        honey = manager.CAT['groups']['GK2 Honey']
        self.assertTrue(all(ref['methods'].get(key) for key in honey))
        self.assertTrue(set(honey) <= set(ref['candidates']['GK2 Honey']))
        self.assertIn('WorldZoneData::GetOrderForGardener', honey)
        group='Global Stock Manager'
        self.assertEqual(len(manager.CAT['groups'][group]),19)
        self.assertTrue(all(ref['methods'].get(key) for key in manager.CAT['groups'][group]))
        self.assertIn('ZombieHPActivity::UseTool',ref['candidates'][group])
        self.assertEqual(len(manager.CAT['groups']['gk2_itemsarea']),25)
        self.assertTrue(all(ref['methods'].get(key) for key in manager.CAT['groups']['gk2_itemsarea']))
        self.assertIn('BuildManager::OpenBuildingWindow',ref['candidates']['gk2_itemsarea'])
        self.assertEqual(len(manager.CAT['groups']['Smart Stock']),28)
        self.assertIn('CraftDefBase::SetIsFuelRelated',ref['candidates']['Smart Stock'])
        self.assertTrue(all(not d['changed'] and not d['missing'] and not d['new_candidate_names'] for d in manager.compare_methods(ref,ref).values()))

    def test_changes_and_missing(self):
        ref=manager.read_reference(manager.ROOT/'reference.json')
        now=json.loads(json.dumps(ref))
        a,b=manager.CAT['groups']['Smart Stock'][:2]
        now['methods'][a]=['different']; now['methods'][b]=[]
        now['candidates']['Smart Stock'].append('ZombieWgoData::NativeRestock')
        d=manager.compare_methods(ref,now)['Smart Stock']
        self.assertIn(a,d['changed']);self.assertIn(b,d['missing']);self.assertIn('ZombieWgoData::NativeRestock',d['new_candidate_names'])

    def test_guid_attribute(self):
        # Synthetic metadata records; no assembly execution and no game bytes.
        m=Metadata.__new__(Metadata)
        m.tables={12:[None,(35,11,1)],10:[None,(9,3,0)],1:[None,(0,1,2)]}
        m.string=lambda i:{1:'BepInPlugin',2:'BepInEx',3:'.ctor'}[i]
        fields=['pl.smartstock.gk2','GK2 Smart Stock','0.1.4']
        m.blob=lambda i:b'\x01\x00'+b''.join(bytes([len(s)])+s.encode() for s in fields)+b'\x00\x00'
        self.assertEqual(m.plugins(),[dict(zip(('guid','name','version'),fields))])

    def test_duplicates(self):
        p={'guid':'pl.smartstock.gk2','name':'GK2 Smart Stock','version':'0.1.4'}
        records=[dict(role='plugins',path=name,sha256='a',assembly='Same',plugins=[p]) for name in ('a.dll','b.dll')]
        d=manager.duplicates(records)
        self.assertEqual(d['plugin_guid'][p['guid']],['a.dll','b.dll'])
        self.assertEqual(len(d['identical_dll']),1);self.assertEqual(len(d['assembly_name']),1)

    def test_unknown_game_and_invalid_dll(self):
        with tempfile.TemporaryDirectory() as td:
            game=Path(td)/'Game'; dll=game/manager.REL_DLL;dll.parent.mkdir(parents=True)
            (game/'GraveyardKeeper2.exe').touch();dll.write_bytes(b'unknown')
            plugin=game/'BepInEx/plugins/bad.dll';plugin.parent.mkdir(parents=True);plugin.write_bytes(b'bad')
            source=game/'mody/tool/sub';source.mkdir(parents=True)
            with patch.object(manager,'ROOT',source):self.assertEqual(manager.find_game(),game)
            ref=manager.read_reference(manager.ROOT/'reference.json');r=manager.inspect_game(game,ref)
            self.assertFalse(r['known_game']);self.assertTrue(r['native_review_required']);self.assertIsNotNone(r['method_error']);self.assertEqual(len(r['plugins']),1)
            self.assertEqual(dll.read_bytes(),b'unknown'); self.assertEqual(plugin.read_bytes(),b'bad')

    def test_log(self):
        with tempfile.TemporaryDirectory() as td:
            game=Path(td); p=game/'BepInEx/LogOutput.log';p.parent.mkdir()
            p.write_text('[Info   :   BepInEx] Loading [GK2 Smart Stock 0.1.4]\n[Info   :GK2 Smart Stock] Smart Stock 0.1.4: aktywny; zgodny SHA256;\n[Warning:Test] warning\n[Error  :Test] error\n')
            r=manager.log_report(game)
            self.assertEqual(r['levels'],{'warning':1,'error':1});self.assertTrue(r['startup_markers']['Smart Stock']['active_marker'])


if __name__=='__main__':unittest.main()
