"""Safe, opt-in archive and rollback of explicitly approved plugin DLLs."""
import hashlib
from pathlib import Path
import re
import stat
import uuid


class ArchiveError(ValueError):
    pass


ASSEMBLY = 'GK2.GlobalStockManager'
GUID = 'pl.gk2.globalstockmanager'
NAMES = (ASSEMBLY.lower(), 'globalstockmanager')


def is_gsm(p):
    return (p.get('id'), p.get('kind'), p.get('guid'), p.get('assembly')) == (
        'global-stock-manager', 'bepinex', GUID, ASSEMBLY)


def is_itemsarea(p):
    return (p.get('id'), p.get('kind'), p.get('guid'), p.get('assembly')) == (
        'itemsarea', 'bepinex', 'pl.gk2.itemsarea', 'GK2.ItemsArea')


def is_smart_stock(p):
    return (p.get('id'), p.get('kind'), p.get('guid'), p.get('assembly')) == (
        'smart-stock', 'bepinex', 'pl.smartstock.gk2', 'GK2.SmartStock')


def is_zombie_guild(p):
    return (p.get('id'), p.get('kind'), p.get('guid'), p.get('assembly')) == (
        'zombie-guild', 'bepinex', 'pl.gk2.zombieguild', 'GK2.ZombieGuild')


def is_zombie_engineer(p):
    """Match only the approved F9 plugin identity, not the F7 guild."""
    return (p.get('id'), p.get('kind'), p.get('guid'), p.get('assembly')) == (
        'zombie-engineer', 'bepinex', 'pl.gk2.zombieengineer', 'GK2.ZombieEngineer')


def is_honey(p):
    """Match only the approved Honey GUID, assembly and package identity."""
    return (p.get('id'), p.get('kind'), p.get('guid'), p.get('assembly')) == (
        'honey', 'bepinex', 'pl.gk2.honey', 'GK2.Honey')


def is_file_upgrade(p):
    """Recognize plugins covered by the DLL-only archive and rollback policy."""
    return (is_gsm(p) or is_itemsarea(p) or is_smart_stock(p)
            or is_zombie_guild(p) or is_zombie_engineer(p) or is_honey(p))


def _version(v):
    if not isinstance(v, str) or not re.fullmatch(r'[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}', v):
        return None
    return tuple(map(int, v.split('.')))


def old_version(package, record):
    """Recognize a single approved old plugin, including the original ZIP layout."""
    if not is_file_upgrade(package) or record.get('role') != 'plugins':
        return None
    path = record.get('path', '')
    assembly = record.get('assembly', '').lower()
    names = NAMES if is_gsm(package) else (package['assembly'].lower(),)
    if not isinstance(path, str) or assembly not in names:
        return None
    parts = path.split('/')
    if (len(parts) < 3 or [v.lower() for v in parts[:2]] != ['bepinex', 'plugins']
            or parts[-1].lower() != assembly + '.dll'
            or any(not v or v in ('.', '..') or v.endswith(('.', ' '))
                   or re.search(r'[\\:\x00-\x1f<>|?*"]', v) for v in parts)):
        return None
    if not is_gsm(package) and path.lower() != 'bepinex/plugins/' + assembly + '/' + assembly + '.dll':
        return None
    plugins = record.get('plugins', [])
    if len(plugins) != 1 or plugins[0].get('guid', '').lower() != package['guid']:
        return None
    value = plugins[0].get('version')
    before, after = _version(value), _version(package.get('version'))
    if before is not None and after is not None and before < after and value in package.get('upgrade_from', []):
        return value
    return None


def _plain(path):
    try:
        st = path.lstat()
    except FileNotFoundError:
        return
    if stat.S_ISLNK(st.st_mode) or getattr(st, 'st_file_attributes', 0) & 0x400:
        raise ArchiveError('Dowiazanie lub punkt ponownej analizy: ' + str(path))


def _check_path(game, path):
    """Inspect every component, not only the DLL, before moving anything."""
    _plain(game)
    current = game
    for part in path.relative_to(game).parts:
        current = current / part
        _plain(current)


def _hash(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for data in iter(lambda: f.read(1024 * 1024), b''):
            h.update(data)
    return h.hexdigest()


def _paths(game, package, record):
    if old_version(package, record) is None:
        raise ArchiveError('Niezatwierdzona wersja lub sciezka pluginu.')
    source = game.joinpath(*record['path'].split('/'))
    assembly = package['assembly']
    target = game / 'BepInEx' / 'plugins' / assembly / (assembly + '.dll')
    for path in (source, target):
        _check_path(game, path)
    return source, target


def check_source(game, package, record):
    source, target = _paths(game, package, record)
    if not source.is_file():
        raise ArchiveError('Brak rozpoznanego starego DLL.')
    if source != target and target.exists():
        raise ArchiveError('Docelowy DLL juz istnieje. Sprawdz duplikaty.')
    if target.parent.exists() and not target.parent.is_dir():
        raise ArchiveError('Nieprawidlowy docelowy katalog pluginu.')
    return source


def archive(game, package, record):
    """Move only the recognized DLL; sidecars and configuration stay in place."""
    source = check_source(game, package, record)
    version = old_version(package, record)
    root = game / 'mody' / '_kopie_pluginow'
    for folder in (root.parent, root):
        _check_path(game, folder)
        folder.mkdir(exist_ok=True)
        _check_path(game, folder)
    backup = root / (package['assembly'] + '-' + version + '-' + uuid.uuid4().hex[:12])
    backup.mkdir()  # exclusive new directory; never overwrite a previous backup
    try:
        _check_path(game, backup)
        source = check_source(game, package, record)
        if not record.get('sha256') or _hash(source) != record['sha256']:
            raise ArchiveError('Stary DLL zmienil sie podczas przygotowania aktualizacji.')
        source.rename(backup / source.name)
    except Exception:
        try:
            backup.rmdir()
        except OSError:
            pass
        raise
    return backup


def restore(game, package, record, backup, work):
    """Restore the original DLL location; keep a failed new DLL for diagnosis."""
    source, target = _paths(game, package, record)
    root = game / 'mody' / '_kopie_pluginow'
    if backup.parent != root or not backup.name.startswith(package['assembly'] + '-'):
        raise ArchiveError('Nieprawidlowa lokalizacja kopii pluginu.')
    archived = backup / source.name
    for path in (archived, work):
        _check_path(game, path)
    if not archived.is_file() or not record.get('sha256') or _hash(archived) != record['sha256']:
        raise ArchiveError('Brak lub zmiana kopii starego DLL.')
    if not source.parent.is_dir() or (source != target and source.exists()):
        raise ArchiveError('Pierwotna lokalizacja DLL zmienila sie; zachowano kopie.')
    if target.exists():
        if not target.is_file():
            raise ArchiveError('Nieprawidlowy docelowy DLL; zachowano kopie.')
        failed = work / 'nieudana_instalacja'
        _check_path(game, failed)
        failed.mkdir()  # do not overwrite diagnostic files
        _check_path(game, failed)
        target.rename(failed / target.name)
    if source.exists():
        raise ArchiveError('Pierwotny DLL juz istnieje; nie nadpisano pliku.')
    archived.rename(source)
    try:
        backup.rmdir()
    except OSError:
        pass
