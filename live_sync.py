"""Read-only GitHub discovery and atomic cache of an approved, pinned catalog."""
import json
import os
from pathlib import Path
import re
import stat
import tempfile
from datetime import datetime, timezone
from urllib.request import Request, build_opener, HTTPRedirectHandler

OWNER = 'sliferek2-cmyk'
MANAGER = 'gk2_GK2-Mod-Manager'
ROOT = Path(__file__).resolve().parent
CACHE = ROOT / 'live-sync-cache.json'
LIMIT = 2 * 1024 * 1024
CACHE_LIMIT = 5 * LIMIT
REPO_RE = re.compile(r'gk2_[A-Za-z0-9_-]+', re.I)
COMMIT_RE = re.compile(r'[0-9a-f]{40}')


class SyncError(ValueError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise SyncError('Nieoczekiwane przekierowanie GitHub.')


def unique_pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise SyncError('Powtorzony klucz JSON: ' + key)
        result[key] = value
    return result


def decode(raw):
    return json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique_pairs)


def get_json(url):
    request = Request(url, headers={'User-Agent':'GK2-Mod-Manager/0.3.0',
                                    'Accept':'application/json', 'Accept-Encoding':'identity'})
    with build_opener(NoRedirect()).open(request, timeout=8) as response:
        if response.geturl() != url:
            raise SyncError('Nieoczekiwany adres odpowiedzi.')
        raw = response.read(LIMIT+1)
    if len(raw) > LIMIT:
        raise SyncError('Odpowiedz GitHub przekracza limit.')
    return decode(raw)


def no_link(path):
    try:
        s = path.lstat()
    except FileNotFoundError:
        return
    if stat.S_ISLNK(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 0x400:
        raise SyncError('Dowiazanie w katalogu cache: ' + str(path))


def repo_list():
    names = {}
    for page in range(1, 11):
        url = ('https://api.github.com/users/' + OWNER +
               '/repos?type=owner&per_page=100&page=' + str(page))
        rows = get_json(url)
        if not isinstance(rows, list) or len(rows) > 100:
            raise SyncError('Nieprawidlowa lista repozytoriow.')
        for row in rows:
            if not isinstance(row, dict):
                raise SyncError('Nieprawidlowy wpis repozytorium.')
            name = row.get('name')
            if not isinstance(name, str) or not REPO_RE.fullmatch(name):
                continue
            if row.get('full_name', '').lower() != (OWNER+'/'+name).lower():
                continue
            if row.get('private') is not False or row.get('archived') is not False:
                continue
            if name.lower() != MANAGER.lower():
                names[name.lower()] = name
        if len(rows) < 100:
            return sorted(names.values(), key=str.lower)
    raise SyncError('Lista repozytoriow przekracza limit stron.')


def validate_snapshot(data, validate_catalog):
    if not isinstance(data, dict) or data.get('schema') != 1:
        raise SyncError('Nieobslugiwany format cache Live Sync.')
    if not isinstance(data.get('commit'), str) or not COMMIT_RE.fullmatch(data['commit']):
        raise SyncError('Brak przypietego commitu katalogu.')
    if not isinstance(data.get('synced_at'), str) or len(data['synced_at']) > 64:
        raise SyncError('Nieprawidlowy czas synchronizacji.')
    repos = data.get('repos')
    if not isinstance(repos, list) or len(repos) > 1000:
        raise SyncError('Nieprawidlowa lista repozytoriow.')
    if any(not isinstance(n, str) or not REPO_RE.fullmatch(n) or len(n)>100 or
           n.lower()==MANAGER.lower() for n in repos):
        raise SyncError('Nieprawidlowe repozytorium.')
    if len({n.lower() for n in repos}) != len(repos):
        raise SyncError('Powtorzone repozytorium.')
    validate_catalog(data['catalog'], data['packages'])
    return data


def fetch_snapshot(validate_catalog):
    ref = get_json('https://api.github.com/repos/'+OWNER+'/'+MANAGER+'/git/ref/heads/main')
    if not isinstance(ref, dict) or ref.get('ref') != 'refs/heads/main':
        raise SyncError('Nieprawidlowe odwolanie main.')
    obj = ref.get('object', {})
    commit = obj.get('sha')
    if obj.get('type') != 'commit' or not isinstance(commit, str) or not COMMIT_RE.fullmatch(commit):
        raise SyncError('Nieprawidlowy commit main.')
    # Both files come from the same immutable commit, not independent main requests.
    base = 'https://raw.githubusercontent.com/'+OWNER+'/'+MANAGER+'/'+commit+'/'
    data = dict(schema=1, commit=commit, synced_at=datetime.now(timezone.utc).isoformat(),
                catalog=get_json(base+'catalog.json'), packages=get_json(base+'packages.json'),
                repos=repo_list())
    return validate_snapshot(data, validate_catalog)


def read_cache(validate_catalog, path=None):
    path = CACHE if path is None else Path(path)
    try:
        no_link(path)
        with path.open('rb') as f:
            raw = f.read(CACHE_LIMIT+1)
        if len(raw)>CACHE_LIMIT:
            raise SyncError('Cache jest zbyt duzy.')
        return validate_snapshot(decode(raw), validate_catalog)
    except Exception:
        # A corrupt or obsolete cache is never an installable catalog.
        return None


def write_cache(data, path=None):
    path = CACHE if path is None else Path(path)
    no_link(path.parent); no_link(path)
    raw = json.dumps(data, ensure_ascii=False, separators=(',',':')).encode('utf-8')
    if len(raw)>CACHE_LIMIT:
        raise SyncError('Cache jest zbyt duzy.')
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.live-sync-', suffix='.tmp', delete=False) as f:
            temp = Path(f.name)
            f.write(raw); f.flush(); os.fsync(f.fileno())
        no_link(path)
        os.replace(temp,path)
    finally:
        if temp is not None and temp.exists():
            temp.unlink()


def refresh(validate_catalog, path=None):
    # No disk change until BOTH catalogs and discovery pass validation.
    data = fetch_snapshot(validate_catalog)
    write_cache(data, path)
    return data


def discovered(data):
    packages = data['packages']['packages']
    known = {p['repo'].lower() for p in packages}
    used = {p['id'] for p in packages}
    result = []
    for name in data['repos']:
        if name.lower() in known:
            continue
        key = 'discovery-' + name.lower()
        while key in used:
            key = 'discovery-' + key
        used.add(key)
        result.append(dict(id=key, repo=name, name=name, version='—', kind='discovery',
                           commit='', description='Nowe repozytorium GitHub. Brak zatwierdzonego manifestu w katalogu Managera; instalacja zablokowana.'))
    return result
