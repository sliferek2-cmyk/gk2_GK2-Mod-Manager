"""Offline tests of Live Sync; no requests to GitHub or changes to the game."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import live_sync
import manager
import menu


class LiveSyncTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.cache=Path(self.temp.name)/'cache.json'
        self.data=dict(schema=1,commit='a'*40,synced_at='2026-12-12T00:00:00+00:00',
                       catalog=copy.deepcopy(manager.LOCAL_CAT),
                       packages=json.loads(menu.CATALOG.read_text(encoding='utf-8')),
                       repos=['gk2_new_mod','gk2_itemsarea'])
        self.addCleanup(setattr,manager,'CAT',manager.LOCAL_CAT)

    def test_pinned_pair_and_discovery(self):
        ref=dict(ref='refs/heads/main',object=dict(type='commit',sha='a'*40))
        responses=[ref,self.data['catalog'],self.data['packages'],
                   [dict(name='gk2_new_mod',full_name=live_sync.OWNER+'/gk2_new_mod',private=False,archived=False),
                    dict(name='gk2_private',full_name=live_sync.OWNER+'/gk2_private',private=True,archived=False),
                    dict(name='gk2_other',full_name='someone/gk2_other',private=False,archived=False)]]
        with patch.object(live_sync,'get_json',side_effect=responses) as get:
            snapshot=live_sync.refresh(menu.validate_catalog,self.cache)
        self.assertIn('/'+'a'*40+'/catalog.json',get.call_args_list[1].args[0])
        self.assertIn('/'+'a'*40+'/packages.json',get.call_args_list[2].args[0])
        self.assertEqual(snapshot['repos'],['gk2_new_mod'])
        self.assertEqual(live_sync.read_cache(menu.validate_catalog,self.cache),snapshot)
        discovery=live_sync.discovered(snapshot)[0]
        self.assertEqual(menu.status(Path(self.temp.name),discovery,'',[],[]),('NOWE REPO - BRAK MANIFESTU',False))

    def test_failure_does_not_replace_cache(self):
        live_sync.write_cache(self.data,self.cache)
        old=self.cache.read_bytes()
        with patch.object(live_sync,'fetch_snapshot',side_effect=ValueError('bad catalog')):
            with self.assertRaises(ValueError):live_sync.refresh(menu.validate_catalog,self.cache)
        self.assertEqual(self.cache.read_bytes(),old)

    def test_invalid_cached_pair_rejected(self):
        self.data['packages']['packages'][0]['commit']='main'
        live_sync.write_cache(self.data,self.cache)
        self.assertIsNone(live_sync.read_cache(menu.validate_catalog,self.cache))

    def test_unsupported_game_catalog_rejected(self):
        self.data['catalog']['game_build']='new build'
        with self.assertRaises(menu.Refuse):live_sync.validate_snapshot(self.data,menu.validate_catalog)

    def test_confirmation_bound_to_exact_manifest(self):
        packages=menu.apply_snapshot(self.data)
        p=packages[0]
        token=menu.selection_token(p)
        self.assertEqual(menu.checked_selection(packages,[[p['id'],token]]),[p])
        p['commit']='b'*40
        with self.assertRaises(menu.Refuse):menu.checked_selection(packages,[[p['id'],token]])
        discovery=next(p for p in packages if p['kind']=='discovery')
        with self.assertRaises(menu.Refuse):menu.checked_selection(packages,[[discovery['id'],menu.selection_token(discovery)]])

    def test_offline_uses_last_valid_snapshot(self):
        live_sync.write_cache(self.data,self.cache)
        with patch.object(live_sync,'CACHE',self.cache),patch.object(live_sync,'refresh',side_effect=OSError('offline')):
            packages,message=menu.sync_catalog()
        self.assertIn('offline',message)
        self.assertTrue(any(p['kind']=='discovery' for p in packages))

    def test_bulk_stops_on_failed_upgrade(self):
        packages=self.data['packages']['packages'][:2]
        with patch.object(menu,'available_upgrades',return_value=packages),patch.object(menu,'run_action',return_value=False) as run:
            self.assertFalse(menu.run_upgrade_all(Path(self.temp.name),packages))
            run.assert_called_once_with(Path(self.temp.name),packages[0],approved=True,upgrade_only=True)

    def test_bulk_refuses_unapproved_or_new_install(self):
        packages=self.data['packages']['packages'][:2]
        with patch.object(menu,'available_upgrades',return_value=packages[:1]),patch.object(menu,'run_action') as run:
            with self.assertRaises(menu.Refuse):menu.run_upgrade_all(Path(self.temp.name),packages)
            run.assert_not_called()


if __name__=='__main__':unittest.main()
