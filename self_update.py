"""Opt-in Manager code updates from a pinned, owner-controlled release manifest."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
from urllib.request import Request, build_opener

import live_sync
from manager_version import VERSION

ROOT = Path(__file__).resolve().parent
BASE = 'https://raw.githubusercontent.com/' + live_sync.OWNER + '/' + live_sync.MANAGER + '/'
MAX_FILE = 2 * 1024 * 1024
MAX_TOTAL = 12 * 1024 * 1024
REQUIRED = frozenset(('manager_version.py','self_update.py','entry.py','gui.py','menu.py',
    'manager.py','launcher.py','climeta.py','game_launch.py','live_sync.py','stock_upgrade.py',
    'save_icon.py','catalog.json','packages.json','reference.json','GK2-Mod-Manager.cmd',
    'Sprawdz-mody.cmd','Zainstaluj-Pythona.cmd','Zainstaluj-Pythona.ps1'))
OTHER = frozenset(('README.md',))


class UpdateError(ValueError):
    pass


def version_key(value):
    if not isinstance(value, str) or not re.fullmatch(r'(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}', value):
        raise UpdateError('Nieprawidlowa wersja Managera.')
    return tuple(map(int,value.split('.')))


def safe_name(name):
    if not isinstance(name,str) or len(name)>100:
        return False
    if name in REQUIRED or name in OTHER:
        return True
    if not re.fullmatch(r'[a-z][a-z0-9_]*\.py',name):
        return False
    return name.split('.')[0] not in ('con','prn','aux','nul','com1','com2','com3','com4',
        'com5','com6','com7','com8','com9','lpt1','lpt2','lpt3','lpt4','lpt5','lpt6','lpt7','lpt8','lpt9')


def validate(release):
    if not isinstance(release,dict) or release.get('schema')!=1:
        raise UpdateError('Nieobslugiwany manifest aktualizacji.')
    if release.get('owner')!=live_sync.OWNER or release.get('repo')!=live_sync.MANAGER:
        raise UpdateError('Nieprawidlowe zrodlo aktualizacji.')
    version_key(release.get('version'))
    commit=release.get('commit')
    if not isinstance(commit,str) or not re.fullmatch(r'[0-9a-f]{40}',commit):
        raise UpdateError('Brak przypietego commitu.')
    notes=release.get('notes','')
    if not isinstance(notes,str) or len(notes)>4000:
        raise UpdateError('Nieprawidlowy opis aktualizacji.')
    entries=release.get('files')
    if not isinstance(entries,list) or not 1<=len(entries)<=150:
        raise UpdateError('Nieprawidlowa lista plikow.')
    names=set(); total=0
    for f in entries:
        if not isinstance(f,dict) or not safe_name(f.get('path')):
            raise UpdateError('Niedozwolona sciezka aktualizacji.')
        name=f['path'].lower()
        if name in names:
            raise UpdateError('Powtorzony plik aktualizacji.')
        names.add(name)
        if type(f.get('size')) is not int or not 0<=f['size']<=MAX_FILE:
            raise UpdateError('Nieprawidlowy rozmiar pliku.')
        if not isinstance(f.get('blob'),str) or not re.fullmatch(r'[0-9a-f]{40}',f['blob']):
            raise UpdateError('Nieprawidlowy hash pliku.')
        total+=f['size']
    if total>MAX_TOTAL or not {n.lower() for n in REQUIRED}.issubset(names):
        raise UpdateError('Niekompletny lub za duzy pakiet Managera.')
    return release


def check_update():
    # Fetch manifest at immutable main commit; package files are pinned separately.
    ref=live_sync.get_json('https://api.github.com/repos/'+live_sync.OWNER+'/'+live_sync.MANAGER+'/git/ref/heads/main')
    obj=ref.get('object',{})
    sha=obj.get('sha')
    if ref.get('ref')!='refs/heads/main' or obj.get('type')!='commit' or not isinstance(sha,str) or not re.fullmatch(r'[0-9a-f]{40}',sha):
        raise UpdateError('Nieprawidlowy commit katalogu.')
    release=validate(live_sync.get_json(BASE+sha+'/manager-release.json'))
    return release if version_key(release['version'])>version_key(VERSION) else None


def verify(data, entry):
    blob=hashlib.sha1(b'blob '+str(len(data)).encode('ascii')+b'\0'+data).hexdigest()
    if len(data)!=entry['size'] or blob!=entry['blob']:
        raise UpdateError('Niezgodny hash/rozmiar: '+entry['path'])
    return data


def download(release, entry):
    url=BASE+release['commit']+'/'+entry['path']
    req=Request(url,headers={'User-Agent':'GK2-Mod-Manager/'+VERSION,'Accept-Encoding':'identity'})
    with build_opener(live_sync.NoRedirect()).open(req,timeout=30) as response:
        if response.geturl()!=url:
            raise UpdateError('Nieoczekiwany adres pobierania.')
        return verify(response.read(entry['size']+1),entry)


def plain(path):
    try:
        s=path.lstat()
    except FileNotFoundError:
        return
    if stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&0x400:
        raise UpdateError('Dowiazanie/punkt ponownej analizy: '+str(path))


def apply_release(release, root=None, fetch=None):
    """Download and verify first, then replace only managed files, backing up originals.

    A failed write is rolled back; the backup/journal is retained. The caller
    must keep its Manager idle and close/restart it after success.
    """
    validate(release)
    if version_key(release['version'])<=version_key(VERSION):
        raise UpdateError('Aktualizacja nie jest nowsza.')
    root=ROOT if root is None else Path(root).absolute()
    fetch=download if fetch is None else fetch
    plain(root)
    if not (root/'entry.py').is_file() or not (root/'manager_version.py').is_file():
        raise UpdateError('Nie znaleziono katalogu Managera.')
    lock=root/'.manager-update.lock'
    plain(lock)
    fd=os.open(str(lock),os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    os.close(fd)
    try:
        payload={}
        for f in release['files']:
            payload[f['path']]=verify(fetch(release,f),f)
        expected=('VERSION = "'+release['version']+'"').encode('ascii')
        if expected not in [line.strip() for line in payload['manager_version.py'].splitlines()]:
            raise UpdateError('Wersja kodu nie odpowiada manifestowi.')
        # Only manager-root files; no DLL, save, game, mod or cache paths.
        reports=root/'raporty'; plain(reports); reports.mkdir(exist_ok=True)
        backups=reports/'kopie_managera'; plain(backups); backups.mkdir(exist_ok=True)
        backup=Path(tempfile.mkdtemp(prefix=VERSION+'-do-'+release['version']+'-',dir=str(backups)))
        originals=backup/'oryginaly'; originals.mkdir()
        entries=sorted(payload,key=lambda name:(name=='manager_version.py',name))
        existed={}
        for name in entries:
            dst=root/name; plain(dst)
            existed[name]=dst.exists()
            if existed[name]:
                if not dst.is_file():
                    raise UpdateError('Nie jest plikiem: '+str(dst))
                shutil.copy2(str(dst),str(originals/name))
        journal=backup/'manifest.json'
        journal.write_text(json.dumps({'from':VERSION,'to':release['version'],
            'commit':release['commit'],'existed':existed},ensure_ascii=False,indent=2),encoding='utf-8')
        changed=[]
        with tempfile.TemporaryDirectory(prefix='.manager-stage-',dir=str(root)) as td:
            stage=Path(td)
            for name in entries:
                (stage/name).write_bytes(payload[name])
            try:
                for name in entries:
                    dst=root/name; plain(dst)
                    os.replace(str(stage/name),str(dst))
                    changed.append(name)
            except Exception as exc:
                failed=[]
                for name in reversed(changed):
                    try:
                        dst=root/name; plain(dst)
                        if existed[name]:
                            shutil.copy2(str(originals/name),str(stage/name))
                            os.replace(str(stage/name),str(dst))
                        else:
                            dst.unlink()
                    except Exception:
                        failed.append(name)
                if failed:
                    raise UpdateError('Niepelne przywrocenie: '+', '.join(failed)+'. Kopia: '+str(backup)) from exc
                raise UpdateError('Aktualizacja cofnięta. Kopia: '+str(backup)) from exc
        return backup
    finally:
        lock.unlink()
