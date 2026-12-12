"""Central GK2 menu. Only explicitly approved, pinned source packages are run."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import uuid
from urllib.parse import quote
from urllib.request import build_opener, HTTPRedirectHandler, Request

import manager
import stock_upgrade
import game_launch
import live_sync
from manager_version import VERSION

ROOT = Path(__file__).resolve().parent
OWNER = 'sliferek2-cmyk'
CATALOG = ROOT / 'packages.json'
VERSIONS = {
    'original': 'bebea4deae1e879bb3ff5231acb9ffb81c16a750972a76d51f6511ea3ffac116',
    'water': 'c6b80d04085261fc2ba9f59b8fbac6589e959a643780fa8a69a2c9ffdfba277b',
    'q1': '0c66f30b06cb7f22e0ddfa00229dad09544355e41f65e3f62fdaffc7d454bc96',
    'q2': '778a97b34dec230876a3bab1f66108c30621ef32b50a7bb70e76e44653a4241f',
    'c1': '8bcfd0a8497782bc680ae5184ae5cd43bab0b271fc6b3f71133bfd30cbace70f',
    'c2': '7f8170ceee77ca3750aae1532a989f696742ecccb16491090dffb3f52099dfa4',
}
BY_HASH = {v: k for k, v in VERSIONS.items()}
MAX_FILE = 2 * 1024 * 1024
MAX_TOTAL = 8 * 1024 * 1024
UPGRADE_PREFIX = 'AKTUALIZACJA '


class Refuse(Exception):
    pass


def is_csm(p):
    return (p.get('id'), p.get('kind'), p.get('guid'), p.get('assembly')) == (
        'city-shop-markers', 'bepinex', 'pl.mapshops.gk2', 'GK2.CityShopMarkers')


def version_key(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}', value):
        return None
    return tuple(map(int, value.split('.')))


def validate_packages(data, catalog):
    if not isinstance(data, dict) or not isinstance(data.get('packages'), list) or len(data['packages']) > 500:
        raise Refuse('Niepoprawny katalog pakietow.')
    if data['schema'] != 1 or data['owner'] != OWNER:
        raise Refuse('Nieobslugiwany katalog pakietow.')
    seen = set(); guids = set(); assemblies = set()
    for p in data['packages']:
        if not isinstance(p, dict) or not all(isinstance(p.get(k), str) for k in ('id','repo','commit','kind','name','version','description')):
            raise Refuse('Niepoprawne metadane pakietu.')
        if len(p['id'])>150 or len(p['repo'])>100 or len(p['name'])>200 or len(p['description'])>4000:
            raise Refuse('Metadane pakietu przekraczaja limit.')
        if p['id'] in seen or not re.fullmatch(r'[a-z0-9_-]+', p['id']):
            raise Refuse('Powtorzony lub niepoprawny identyfikator pakietu.')
        seen.add(p['id'])
        if not re.fullmatch(r'gk2_[A-Za-z0-9_-]+', p['repo']) or not re.fullmatch(r'[0-9a-f]{40}', p['commit']):
            raise Refuse('Pakiet nie ma przypietego repozytorium i commitu.')
        if p['kind'] not in ('bepinex', 'legacy', 'tool'):
            raise Refuse('Nieobslugiwany typ pakietu.')
        if p['kind'] == 'bepinex':
            if not isinstance(p.get('guid'), str) or not isinstance(p.get('assembly'), str) or p['guid'] in guids or p['assembly'].lower() in assemblies:
                raise Refuse('Powtorzony lub niepoprawny GUID/assembly.')
            guids.add(p['guid']); assemblies.add(p['assembly'].lower())
            meta = catalog['plugins'].get(p['guid'])
            if not meta or p['version'] != meta['version'] or not re.fullmatch(r'GK2\.[A-Za-z0-9]+', p['assembly']):
                raise Refuse('Katalog pluginow i zgodnosci wymagaja synchronizacji.')
        elif p['kind'] == 'legacy' and p['mode'] not in ('water', 'quicksave', 'combined'):
            raise Refuse('Nieobslugiwany wariant patcha.')
        if 'upgrade_from' in p:
            old = p['upgrade_from']
            target = version_key(p['version'])
            if (not (is_csm(p) or stock_upgrade.is_file_upgrade(p)) or target is None or not isinstance(old, list)
                    or any(version_key(v) is None or version_key(v) >= target for v in old)
                    or len(set(old)) != len(old)):
                raise Refuse('Niepoprawna lista zatwierdzonych aktualizacji.')
        files = p['files']
        if not isinstance(files, list) or not files or len(files) > 200:
            raise Refuse('Niepoprawna lista plikow.')
        names = set()
        for f in files:
            name = f['path']
            if not re.fullmatch(r'[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*', name) or any(x in ('.', '..') or x.endswith('.') for x in name.split('/')):
                raise Refuse('Niebezpieczna sciezka pakietu.')
            if name.lower() in names or (Path(name).suffix.lower() not in ('.py', '.cs', '.cmd', '.ps1', '.md', '.json', '.txt') and name not in ('.gitignore', '.gitattributes')):
                raise Refuse('Powtorzony lub niedozwolony plik pakietu.')
            names.add(name.lower())
            if type(f['size']) is not int or not 0 <= f['size'] <= MAX_FILE or not re.fullmatch(r'[0-9a-f]{40}', f['blob']):
                raise Refuse('Niepoprawny rozmiar lub hash pliku.')
        if sum(f['size'] for f in files) > MAX_TOTAL:
            raise Refuse('Pakiet przekracza limit rozmiaru.')
        entry = 'backup_gk2_zip.cmd' if p['kind'] == 'tool' else ('install.py' if p['kind'] == 'legacy' else 'zbuduj-i-zainstaluj.cmd')
        if entry not in names or (p['kind'] == 'legacy' and 'build.py' not in names):
            raise Refuse('Brak punktu wejscia pakietu.')
    return data['packages']


def validate_catalog(catalog, data):
    if not isinstance(catalog, dict) or catalog.get('schema') != 1:
        raise Refuse('Nieobslugiwany katalog zgodnosci.')
    # Legacy variant transitions are implemented in code. Never learn a new
    # binary patch policy from JSON on an older manager.
    if catalog.get('game_build') != manager.LOCAL_CAT['game_build'] or catalog.get('variants') != manager.LOCAL_CAT['variants']:
        raise Refuse('Nowy build/nowe warianty gry wymagaja aktualizacji Managera.')
    for key in ('plugins','groups','candidate_patterns','notes_patterns'):
        if not isinstance(catalog.get(key), dict) or len(catalog[key]) > 500:
            raise Refuse('Nieprawidlowy katalog: ' + key)
    for guid, meta in catalog['plugins'].items():
        if not re.fullmatch(r'[a-z0-9][a-z0-9._-]{0,149}',guid) or not isinstance(meta,dict):
            raise Refuse('Nieprawidlowy GUID.')
        if (not isinstance(meta.get('name'),str) or version_key(meta.get('version')) is None
                or meta.get('game_sha256') not in VERSIONS.values()
                or not isinstance(meta.get('group'),str) or meta['group'] not in catalog['groups']):
            raise Refuse('Nieprawidlowe metadane pluginu.')
        if 'config_key' in meta and (not isinstance(meta['config_key'],str) or len(meta['config_key'])>100):
            raise Refuse('Nieprawidlowy klucz konfiguracji.')
    for group, methods in catalog['groups'].items():
        if not isinstance(methods,list) or len(methods)>1000 or any(not isinstance(m,str) or len(m)>300 for m in methods):
            raise Refuse('Nieprawidlowa grupa metod.')
    for key in ('candidate_patterns','notes_patterns'):
        for group, pattern in catalog[key].items():
            if group not in catalog['groups'] or not isinstance(pattern,str) or len(pattern)>4000:
                raise Refuse('Nieprawidlowy wzorzec diagnostyczny.')
            re.compile(pattern)
    return validate_packages(data,catalog)


def apply_snapshot(snapshot):
    manager.CAT = snapshot['catalog']
    return snapshot['packages']['packages'] + live_sync.discovered(snapshot)


def load_packages(path=None):
    # Explicit paths are for local manifests/tests only. The GUI and its
    # child installer use the same validated snapshot; no network here.
    if path is not None:
        return validate_packages(json.loads(path.read_text(encoding='utf-8')), manager.LOCAL_CAT)
    snapshot = live_sync.read_cache(validate_catalog)
    if snapshot is not None:
        return apply_snapshot(snapshot)
    manager.CAT = manager.LOCAL_CAT
    return validate_packages(json.loads(CATALOG.read_text(encoding='utf-8')), manager.CAT)


def sync_catalog():
    try:
        snapshot = live_sync.refresh(validate_catalog)
        packages = apply_snapshot(snapshot)
        return packages, 'Live Sync: GitHub ' + snapshot['commit'][:12] + ' | pakiety: ' + str(len(snapshot['packages']['packages'])) + ' | nowe repo: ' + str(len(live_sync.discovered(snapshot)))
    except Exception as exc:
        packages = load_packages()
        return packages, 'Live Sync: tryb offline / katalog lokalny. ' + str(exc)[:250]


def selection_token(package):
    raw = json.dumps([package, manager.CAT], sort_keys=True, ensure_ascii=True,
                     separators=(',',':')).encode('ascii')
    return hashlib.sha256(raw).hexdigest()


def checked_selection(packages, chosen):
    by_id = {p['id']:p for p in packages}
    if not isinstance(chosen, list) or not chosen or len(chosen)>500:
        raise Refuse('Nieprawidlowa lista zatwierdzonych operacji.')
    result=[]; seen=set()
    for item in chosen:
        if not isinstance(item,list) or len(item)!=2 or not all(isinstance(x,str) for x in item):
            raise Refuse('Nieprawidlowe zatwierdzenie pakietu.')
        key, token = item
        p = by_id.get(key)
        if key in seen or p is None or p['kind']=='discovery' or selection_token(p)!=token:
            raise Refuse('Katalog zmienil sie od zatwierdzenia. Odswiez i wybierz ponownie.')
        seen.add(key); result.append(p)
    return result


def available_upgrades(game, packages):
    sha, records, errors = inventory(game)
    result=[]
    for p in packages:
        label, allowed = status(game,p,sha,records,errors)
        if allowed and label.startswith(UPGRADE_PREFIX):
            result.append(p)
    return result


def run_upgrade_all(game, packages):
    # Only existing, explicitly supported upgrades; no fresh installations.
    current = {p['id'] for p in available_upgrades(game,packages)}
    if not packages or current != {p['id'] for p in packages}:
        raise Refuse('Lista aktualizacji zmienila sie. Odswiez Managera.')
    for p in packages:
        if not run_action(game,p,approved=True,upgrade_only=True):
            print('Przerwano kolejne aktualizacje po niepowodzeniu: '+p['name'])
            return False
    return True


def blob_id(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode('ascii') + b'\x00' + data).hexdigest()


def verify_bytes(data, entry):
    if len(data) != entry['size'] or blob_id(data) != entry['blob']:
        raise Refuse('Niezgodny hash/rozmiar: ' + entry['path'])
    return data


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise Refuse('Nieoczekiwane przekierowanie podczas pobierania.')


def fetch_file(package, entry):
    url = 'https://raw.githubusercontent.com/{}/{}/{}/{}'.format(
        OWNER, package['repo'], package['commit'], quote(entry['path'], safe='/'))
    request = Request(url, headers={'User-Agent': 'GK2-Mod-Manager/0.2.0', 'Accept-Encoding': 'identity'})
    with build_opener(NoRedirect()).open(request, timeout=30) as response:
        if response.geturl() != url:
            raise Refuse('Nieoczekiwany adres odpowiedzi.')
        return verify_bytes(response.read(entry['size'] + 1), entry)


def no_link(path):
    """Reject symlinks and Windows reparse points in managed paths."""
    try:
        s = path.lstat()
    except FileNotFoundError:
        return
    if stat.S_ISLNK(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 0x400:
        raise Refuse('Dowiazanie/punkt ponownej analizy: ' + str(path))


def safe_dir(path, base):
    for name in path.relative_to(base).parts:
        base = base / name
        no_link(base)
        base.mkdir(exist_ok=True)
        no_link(base)
    return path


def cache_path(game, p):
    return game / 'mody' / '_manager_pakiety' / (p['repo'] + '-' + p['commit'][:12])


def verified_file(root, entry):
    p = root
    for part in entry['path'].split('/'):
        p = p / part
        no_link(p)
    if not p.is_file():
        raise Refuse('Brak pliku pakietu: ' + entry['path'])
    with p.open('rb') as handle:
        return verify_bytes(handle.read(entry['size'] + 1), entry)


def check_cache(root, package):
    no_link(root)
    if not root.is_dir():
        raise Refuse('Nieprawidlowy katalog pakietu.')
    # Extra files are never copied or executed; the run directory is fresh.
    for entry in package['files']:
        verified_file(root, entry)


def ensure_package(game, package):
    dest = cache_path(game, package)
    safe_dir(dest.parent, game)
    no_link(dest)
    if dest.exists():
        try:
            check_cache(dest, package)
        except (OSError, Refuse) as exc:
            raise Refuse('Pakiet lokalny nie przeszedl kontroli. Przenies go recznie: ' + str(dest) + ' (' + str(exc) + ')')
        print('Uzywam zweryfikowanego pakietu lokalnego.')
        return dest
    print('Pobieranie zatwierdzonego commitu:', package['commit'])
    staging = Path(tempfile.mkdtemp(prefix='.download-', dir=str(dest.parent)))
    try:
        for i, entry in enumerate(package['files'], 1):
            print('  [{}/{}] {}'.format(i, len(package['files']), entry['path']))
            data = fetch_file(package, entry)
            out = staging / entry['path']
            out.parent.mkdir(parents=True, exist_ok=True)
            with out.open('xb') as handle:
                handle.write(data)
        check_cache(staging, package)
        if dest.exists():
            raise Refuse('Pakiet zostal utworzony przez inny proces. Uruchom ponownie.')
        staging.rename(dest)
        return dest
    finally:
        if staging.exists():
            shutil.rmtree(staging)


def stage_package(game, package, cache):
    root = safe_dir(game / 'mody' / '_manager_uruchomienia', game)
    work = Path(tempfile.mkdtemp(prefix=package['repo'] + '-', dir=str(root)))
    try:
        for entry in package['files']:
            data = verified_file(cache, entry)
            path = work / entry['path']
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as handle:
                handle.write(data)
        check_cache(work, package)
        return work
    except Exception:
        shutil.rmtree(work)
        raise


def legacy_plan(mode, state):
    # (status, target). Never silently remove another known correction.
    if state is None:
        return 'NIEZGODNA WERSJA GRY', None
    if mode == 'water':
        if state in ('water', 'c1', 'c2'):
            return 'ZAINSTALOWANY', None
        if state == 'q1':
            return 'HISTORYCZNY F5 - wybierz GK2 Fixes', None
        return 'DOSTEPNY', {'original': 'water', 'q2': 'c2'}[state]
    if mode == 'quicksave':
        if state in ('q2', 'c2'):
            return 'ZAINSTALOWANY', None
        if state in ('water', 'c1'):
            return 'Wybierz GK2 Fixes (zachowaj Water Fix)', None
        return 'DOSTEPNY', 'q2'
    if mode == 'combined':
        return ('ZAINSTALOWANY', None) if state == 'c2' else ('DOSTEPNY', 'c2')
    raise Refuse('Nieznany wariant patcha.')


def inventory(game):
    sha = manager.hash_file(game / manager.REL_DLL)
    records, errors = manager.plugin_inventory(game)
    return sha, records, errors


def matching_plugin(p, records):
    guid = p['guid'].lower()
    assembly = p['assembly'].lower()
    return [r for r in records if r.get('assembly', '').lower() == assembly or
            Path(r['path']).name.lower() == assembly + '.dll' or
            any(v['guid'].lower() == guid for v in r['plugins'])]


def csm_upgrade_version(p, record):
    """Only a single, canonical, explicitly approved older CSM version."""
    if not is_csm(p) or record.get('role') != 'plugins':
        return None
    canonical = 'BepInEx/plugins/GK2.CityShopMarkers/GK2.CityShopMarkers.dll'
    if (record.get('path', '').lower() != canonical.lower()
            or record.get('assembly', '').lower() != p['assembly'].lower()):
        return None
    plugins = record.get('plugins', [])
    if len(plugins) != 1 or plugins[0].get('guid', '').lower() != p['guid']:
        return None
    version = plugins[0].get('version')
    old, target = version_key(version), version_key(p['version'])
    if old is not None and target is not None and old < target and version in p.get('upgrade_from', []):
        return version
    return None


def csm_folder(game, allow_empty=False):
    """Never move other mods, unknown sidecars, links or reparse points."""
    folder = game / 'BepInEx' / 'plugins' / 'GK2.CityShopMarkers'
    for path in (game / 'BepInEx', folder.parent, folder):
        no_link(path)
    if not folder.is_dir():
        raise Refuse('Nie znaleziono kanonicznego folderu City Shop Markers.')
    children = list(folder.iterdir())
    if not children and allow_empty:
        return folder
    if len(children) != 1 or children[0].name.lower() != 'gk2.cityshopmarkers.dll':
        raise Refuse('Folder CSM zawiera dodatkowe pliki; wykonaj aktualizacje recznie.')
    no_link(children[0])
    if not children[0].is_file():
        raise Refuse('Nieprawidlowy plik DLL City Shop Markers.')
    return folder


def backup_csm(game, package, record):
    version = csm_upgrade_version(package, record)
    if version is None:
        raise Refuse('Niezatwierdzona wersja CSM do aktualizacji.')
    folder = csm_folder(game)
    dll = next(folder.iterdir())
    if not record.get('sha256') or manager.hash_file(dll) != record['sha256']:
        raise Refuse('DLL CSM zmienil sie podczas przygotowania aktualizacji.')
    root = safe_dir(game / 'mody' / '_kopie_pluginow', game)
    backup = root / ('GK2.CSM' + version.replace('.', '') + '-' + uuid.uuid4().hex[:12])
    no_link(backup)
    if backup.exists():
        raise Refuse('Nazwa kopii zapasowej juz istnieje.')
    folder.rename(backup)  # same game volume; do not copy then delete
    return backup


def restore_csm(game, backup, work):
    """Restore the old folder without destroying any failed new DLL."""
    ensure_closed()
    for path in (game / 'mody', backup.parent, backup, game / 'BepInEx',
                 game / 'BepInEx' / 'plugins', work.parent, work):
        no_link(path)
    if not backup.is_dir():
        raise Refuse('Brak kopii poprzedniej wersji CSM.')
    folder = game / 'BepInEx' / 'plugins' / 'GK2.CityShopMarkers'
    no_link(folder)
    if folder.exists():
        csm_folder(game, allow_empty=True)
        failed = work / 'nieudana_instalacja'
        no_link(failed)
        if failed.exists():
            raise Refuse('Katalog diagnostyczny juz istnieje.')
        folder.rename(failed)
    backup.rename(folder)


def status(game, p, sha, records, errors):
    """Return display status and whether a selected action is safe to offer."""
    if p['kind'] == 'discovery':
        return 'NOWE REPO - BRAK MANIFESTU', False
    if p['kind'] == 'tool':
        return ('PAKIET LOKALNY' if cache_path(game, p).is_dir() else 'DO POBRANIA'), True
    if errors:
        return 'NIEPELNY SKAN DLL - wykonaj weryfikacje', False
    if any(manager.duplicates(records).values()):
        return 'WYKRYTO DUPLIKATY - sprawdz raport', False
    if p['kind'] == 'legacy':
        label, target = legacy_plan(p['mode'], BY_HASH.get(sha))
        if target is None:
            return label, False
        # Replacing the main DLL must not deactivate an installed known plugin.
        for guid, meta in manager.CAT['plugins'].items():
            if any(any(v['guid'].lower() == guid for v in r['plugins']) for r in records):
                if VERSIONS[target] != meta['game_sha256']:
                    return 'KONFLIKT SHA z ' + meta['name'], False
        return label, True
    info = manager.CAT['plugins'][p['guid']]
    found = matching_plugin(p, records)
    canonical = ('BepInEx/plugins/' + p['assembly'] + '/' + p['assembly'] + '.dll').lower()
    if len(found) > 1:
        return 'KONFLIKT - powielone DLL/GUID', False
    if found:
        r = found[0]
        exact = [v for v in r['plugins'] if v['guid'].lower() == p['guid'] and v['version'] == p['version']]
        if r['path'].lower() != canonical or len(exact) != 1 or r['role'] != 'plugins':
            old_version = stock_upgrade.old_version(p, r) if stock_upgrade.is_file_upgrade(p) else csm_upgrade_version(p, r)
            if old_version is None:
                return 'INNA LUB NIEROZPOZNANA KOPIA - sprawdz raport', False
            if sha != info['game_sha256']:
                return 'NIEZGODNA WERSJA GRY', False
            if not all((game / 'BepInEx' / 'core' / name).is_file() for name in ('BepInEx.dll', '0Harmony.dll')):
                return 'BRAK BEPINEX 5 / HARMONY', False
            try:
                if stock_upgrade.is_file_upgrade(p):
                    stock_upgrade.check_source(game, p, r)
                else:
                    csm_folder(game)
            except (OSError, Refuse, stock_upgrade.ArchiveError):
                return 'NIEBEZPIECZNY LUB NIESTANDARDOWY PLIK/FOLDER PLUGINU', False
            return UPGRADE_PREFIX + old_version + ' -> ' + p['version'], True
        if sha != info['game_sha256']:
            return 'ZAINSTALOWANY, NIEZGODNY SHA GRY', False
        enabled = manager.config_enabled(game, p['guid'])
        return ('ZAINSTALOWANY (Wlaczony=false)' if enabled == 'false' else 'ZAINSTALOWANY'), False
    if sha != info['game_sha256']:
        return 'NIEZGODNA WERSJA GRY', False
    if not all((game / 'BepInEx' / 'core' / name).is_file() for name in ('BepInEx.dll', '0Harmony.dll')):
        return 'BRAK BEPINEX 5 / HARMONY', False
    return 'DOSTEPNY', True


def ensure_closed():
    result = subprocess.run([str(Path(os.environ['SystemRoot'])/'System32/tasklist.exe'), '/FO', 'CSV', '/NH'], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, check=True)
    names = {r[0].lower() for r in csv.reader(io.StringIO(result.stdout.decode('utf-8', 'replace'))) if r}
    if not names or not any(n.endswith('.exe') for n in names):
        raise Refuse('Nie mozna sprawdzic uruchomionych procesow.')
    if names & {'graveyardkeeper2.exe', 'galaxyclient.exe'}:
        raise Refuse('Zamknij gre i GOG Galaxy (takze w zasobniku).')


def run_action(game, package, approved=False, upgrade_only=False):
    if os.name != 'nt':
        raise Refuse('Instalacja jest przeznaczona dla Windows.')
    ensure_closed()
    sha, records, errors = inventory(game)
    label, allowed = status(game, package, sha, records, errors)
    if not allowed or (upgrade_only and not label.startswith(UPGRADE_PREFIX)):
        raise Refuse(label)
    print('\nWybrano:', package['name'], package['version'])
    print(package['description'])
    print('Repozytorium: https://github.com/' + OWNER + '/' + package['repo'])
    print('Zatwierdzony commit:', package['commit'])
    print('Katalog gry:', game)
    print('Pliki zostana pobrane tylko w razie braku zweryfikowanej kopii lokalnej.')
    print('Backup ZIP tworzy archiwum; inne pozycje uruchamiaja instalator danego moda.')
    if package['kind'] != 'tool':
        print('Przed instalacja zrob pelny backup gry i zapisow.')
    upgrading = label.startswith(UPGRADE_PREFIX)
    if upgrading:
        print(label)
        if stock_upgrade.is_file_upgrade(package):
            print('Stary DLL trafi do mody/_kopie_pluginow/' + package['assembly'] + '-<wersja>-<id>; konfiguracja zostaje.')
        else:
            print('Poprzedni folder CSM zostanie przeniesiony do mody/_kopie_pluginow/GK2.CSM...; konfiguracja zostaje.')
        print('Przy nieudanej instalacji menedzer sprobuje przywrocic poprzednia wersje.')
    if not approved and input('Kontynuowac? Wpisz TAK: ').strip().upper() != 'TAK':
        print('Anulowano.'); return False
    cache = ensure_package(game, package)
    work = stage_package(game, package, cache)
    success = False
    backup = None
    backup_record = None
    try:
        ensure_closed()
        new_sha, new_records, new_errors = inventory(game)
        new_label, allowed = status(game, package, new_sha, new_records, new_errors)
        if new_sha != sha or not allowed or ((is_csm(package) or stock_upgrade.is_file_upgrade(package)) and new_label != label):
            raise Refuse('Stan gry zmienil sie podczas przygotowania: ' + new_label)
        if upgrading:
            before, current = matching_plugin(package, records), matching_plugin(package, new_records)
            if len(before) != 1 or len(current) != 1 or before[0] != current[0]:
                raise Refuse('Wykryto zmiane starego pluginu.')
            backup_record = current[0]
            if stock_upgrade.is_file_upgrade(package):
                backup = stock_upgrade.archive(game, package, backup_record)
            else:
                backup = backup_csm(game, package, backup_record)
            print('Kopia poprzedniej wersji:', backup)
        if package['kind'] == 'bepinex':
            for path in (game/'BepInEx', game/'BepInEx/plugins', game/'BepInEx/plugins'/package['assembly']):
                no_link(path)
        elif package['kind'] == 'legacy':
            for path in (game/'GraveyardKeeper2_Data', (game/manager.REL_DLL).parent, game/manager.REL_DLL):
                no_link(path)
        # Never pass a game pathname through a shell command string. CMD
        # launchers find the game via their own ancestor directories.
        if package['kind'] == 'legacy':
            cmd = [sys.executable, '-E', '-s', '-B', str(work / 'install.py'), '--mode', package['mode'], str(game)]
        else:
            name = 'Backup_GK2_ZIP.cmd' if package['kind'] == 'tool' else 'Zbuduj-i-zainstaluj.cmd'
            cmd = [str(Path(os.environ['SystemRoot']) / 'System32' / 'cmd.exe'), '/d', '/c', name]
        env = dict(os.environ)
        for key in ('PYTHONHOME', 'PYTHONPATH', 'PYTHONOPTIMIZE', 'PYTHONSTARTUP'):
            env.pop(key, None)
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        # GUI approval covers the existing installer prompts. The interactive
        # console mode still uses the original prompts and terminal.
        kwargs = {'input': ('TAK\n' if package['kind'] == 'legacy' else '\n\n'),
                  'text': True} if approved else {}
        result = subprocess.run(cmd, cwd=str(work), env=env, **kwargs)
        if result.returncode:
            raise Refuse('Instalator zakonczyl sie kodem ' + str(result.returncode))
        if package['kind'] != 'tool':
            a, b, c = inventory(game)
            final, _ = status(game, package, a, b, c)
            print('Stan po uruchomieniu instalatora:', final)
            if not final.startswith('ZAINSTALOWANY') or 'NIEZGODNY' in final:
                print('Nie potwierdzono instalacji; sprawdz raport i komunikaty instalatora.')
                return False
        else:
            print('Narzedzie zakonczylo prace. Sprawdz jego komunikat o weryfikacji ZIP.')
        success = True
        return True
    finally:
        if backup is not None and not success:
            try:
                if stock_upgrade.is_file_upgrade(package):
                    ensure_closed()
                    stock_upgrade.restore(game, package, backup_record, backup, work)
                    print('Przywrocono poprzedni plugin ' + package['assembly'] + '.')
                else:
                    restore_csm(game, backup, work)
                    print('Przywrocono poprzedni plugin City Shop Markers.')
            except (OSError, Refuse, stock_upgrade.ArchiveError, subprocess.SubprocessError) as exc:
                print('UWAGA: automatyczne przywrocenie nie powiodlo sie:', exc)
                print('Nie uruchamiaj gry do czasu sprawdzenia. Kopia poprzedniego pluginu:', backup)
        if success:
            try:
                shutil.rmtree(work)
            except OSError:
                print('Pozostal katalog roboczy:', work)
        else:
            print('Zachowano katalog roboczy do diagnostyki:', work)


def run_report(game):
    return subprocess.run([sys.executable, '-E', '-s', str(ROOT/'manager.py'), str(game)], cwd=str(ROOT)).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game', nargs='?', type=Path)
    args = parser.parse_args()
    try:
        game = manager.find_game(args.game)
        packages, sync_message = sync_catalog()
        print(sync_message)
        while True:
            sha, records, errors = inventory(game)
            print('\n' + '=' * 62)
            print('GK2 MOD MANAGER ' + VERSION + ' | ' + manager.CAT['variants'].get(sha, 'NIEZNANA WERSJA DLL'))
            print('Gra:', game)
            print('SHA-256:', sha)
            dup = manager.duplicates(records)
            print('Grupy duplikatow:', sum(len(v) for v in dup.values()), '| Bledy skanu:', len(errors))
            if sha not in manager.CAT['variants']:
                print('UWAGA: wymagana analiza aktualizacji; stare mody zablokowane.')
            print('\n1. Weryfikacja wersji gry, duplikatow, metod i logow')
            for i, p in enumerate(packages, 2):
                label, _ = status(game, p, sha, records, errors)
                print('{}. {} {} [{}]'.format(i, p['name'], p['version'], label))
                print('   ' + p['description'])
            launch_number = len(packages) + 2
            print('{}. Uruchom gre'.format(launch_number))
            print('{}. Live Sync - sprawdz GitHub'.format(launch_number+1))
            print('{}. Aktualizuj wszystkie zatwierdzone mody'.format(launch_number+2))
            print('0. Zakoncz')
            choice = input('\nWybierz numer: ').strip()
            if choice == '0':
                return 0
            try:
                if choice == '1':
                    run_report(game)
                elif choice == str(launch_number):
                    process = game_launch.launch(game)
                    print('Uruchomiono proces gry (PID {}). Zamknij gre przed instalacja modow.'.format(process.pid))
                elif choice == str(launch_number+1):
                    packages, sync_message = sync_catalog(); print(sync_message)
                elif choice == str(launch_number+2):
                    selected = available_upgrades(game, packages)
                    if not selected:
                        print('Brak zatwierdzonych aktualizacji.')
                    else:
                        for p in selected: print(p['name'], p['version'], p['commit'][:12])
                        print('Zamknij gre i GOG Galaxy. Zrob backup gry i zapisow.')
                        if input('Aktualizowac wszystkie wymienione? Wpisz TAK: ').strip().upper() == 'TAK':
                            run_upgrade_all(game,selected)
                elif choice.isdigit() and 2 <= int(choice) < len(packages) + 2:
                    run_action(game, packages[int(choice)-2])
                else:
                    print('Nieprawidlowy numer.'); continue
            except (OSError, ValueError, Refuse, subprocess.SubprocessError) as exc:
                print('BLAD / ZABLOKOWANO:', exc)
            input('\nEnter - powrot do menu')
    except (EOFError, KeyboardInterrupt):
        print('\nZakonczono.'); return 0
    except (OSError, ValueError, Refuse, KeyError) as exc:
        print('BLAD:', exc, file=sys.stderr); return 1


if __name__ == '__main__':
    sys.exit(main())
