"""Offline self-updater tests using synthetic, verified release files."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import self_update as u


def entry(name, content):
    return {'path':name,'size':len(content),
            'blob':hashlib.sha1(b'blob '+str(len(content)).encode('ascii')+b'\0'+content).hexdigest()}


class UpdateTests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root=Path(td.name)
        self.payload={name:('new '+name).encode() for name in u.REQUIRED}
        self.payload['manager_version.py']=b'VERSION = "9.0.0"\n'
        self.payload['new_module.py']=b'# new module\n'
        self.release={'schema':1,'owner':u.live_sync.OWNER,'repo':u.live_sync.MANAGER,
                      'version':'9.0.0','commit':'a'*40,'notes':'Test',
                      'files':[entry(n,v) for n,v in self.payload.items()]}
        self.old={name:('old '+name).encode() for name in u.REQUIRED}
        for name,value in self.old.items():
            (self.root/name).write_bytes(value)
        (self.root/'live-sync-cache.json').write_bytes(b'local cache')
        self.fetch=lambda release,f:self.payload[f['path']]

    def test_apply_and_backup(self):
        backup=u.apply_release(self.release,self.root,self.fetch)
        for name,value in self.payload.items():
            self.assertEqual((self.root/name).read_bytes(),value)
        for name,value in self.old.items():
            self.assertEqual((backup/'oryginaly'/name).read_bytes(),value)
        self.assertEqual((self.root/'live-sync-cache.json').read_bytes(),b'local cache')
        self.assertFalse((self.root/'.manager-update.lock').exists())

    def test_hash_failure_never_changes_originals(self):
        def bad(release,f):
            return b'wrong' if f['path']=='gui.py' else self.fetch(release,f)
        with self.assertRaises(u.UpdateError):
            u.apply_release(self.release,self.root,bad)
        for name,value in self.old.items():
            self.assertEqual((self.root/name).read_bytes(),value)
        self.assertFalse((self.root/'raporty').exists())

    def test_rollback_after_partial_write(self):
        original=u.os.replace
        def fail(src,dst):
            if Path(dst).name=='gui.py':
                raise OSError('simulated write error')
            return original(src,dst)
        with patch.object(u.os,'replace',side_effect=fail):
            with self.assertRaisesRegex(u.UpdateError,'cofnięta'):
                u.apply_release(self.release,self.root,self.fetch)
        for name,value in self.old.items():
            self.assertEqual((self.root/name).read_bytes(),value)
        self.assertFalse((self.root/'new_module.py').exists())

    def test_reject_unsafe_manifest(self):
        for name in ('../game.py','BepInEx/plugin.py','game.dll','con.py','live-sync-cache.json'):
            self.release['files'].append(entry(name,b'bad'))
            with self.assertRaises(u.UpdateError):u.validate(self.release)
            self.release['files'].pop()

    def test_downgrade_and_version_mismatch(self):
        self.release['version']=u.VERSION
        with self.assertRaises(u.UpdateError):u.apply_release(self.release,self.root,self.fetch)
        self.release['version']='9.1.0'
        with self.assertRaises(u.UpdateError):u.apply_release(self.release,self.root,self.fetch)

    def test_check_pins_manifest(self):
        ref={'ref':'refs/heads/main','object':{'type':'commit','sha':'b'*40}}
        with patch.object(u.live_sync,'get_json',side_effect=[ref,self.release]) as get:
            self.assertEqual(u.check_update()['version'],'9.0.0')
            self.assertTrue(get.call_args_list[1].args[0].endswith('/'+'b'*40+'/manager-release.json'))


if __name__=='__main__':unittest.main()
