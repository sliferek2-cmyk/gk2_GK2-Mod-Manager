"""GK2 Mod Manager 0.2.0: offline, read-only game compatibility report."""
import argparse
import collections
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import struct

from climeta import Metadata

ROOT = Path(__file__).resolve().parent
REL_DLL = Path('GraveyardKeeper2_Data/Managed/Assembly-CSharp.dll')
CAT = json.loads((ROOT/'catalog.json').read_text(encoding='utf-8'))
LIMIT = 256 * 1024 * 1024


def hash_file(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''): h.update(block)
    return h.hexdigest()


def is_game(path):
    return (path/'GraveyardKeeper2.exe').is_file() and (path/REL_DLL).is_file()


def find_game(explicit=None):
    candidates=(explicit.resolve(),) if explicit else (ROOT,*ROOT.parents)
    for p in candidates:
        if is_game(p): return p
    raise ValueError('Wypakuj caly ZIP do folderu mody w katalogu gry lub przeciagnij folder gry na Sprawdz-mody.cmd.')


def read_text(path, limit=8*1024*1024):
    with path.open('rb') as f:
        if path.stat().st_size>limit: f.seek(-limit,2)
        b=f.read(limit)
    if b.startswith((b'\xff\xfe',b'\xfe\xff')): return b.decode('utf-16','replace')
    return b.decode('utf-8-sig','replace')


def snapshot(path):
    if path.stat().st_size>LIMIT: raise ValueError('DLL exceeds size limit')
    m=Metadata(path)
    methods=sorted({k for group in CAT['groups'].values() for k in group})
    names=m.method_names()
    return {'schema':1,'sha256':hashlib.sha256(m.data).hexdigest(),
            'methods':m.fingerprints(methods),
            'candidates':{g:sorted(n for n in names if re.search(p,n,re.I)) for g,p in CAT['candidate_patterns'].items()},
            'quicksave_marker':'GK2QuickSaveDiagnostics' in m.types.values()}


def read_reference(path):
    if path.suffix.lower()=='.dll': return snapshot(path)
    obj=json.loads(path.read_text(encoding='utf-8-sig'))
    obj=obj.get('snapshot',obj)
    if not isinstance(obj,dict) or obj.get('schema')!=1 or not isinstance(obj.get('methods'),dict) or not isinstance(obj.get('candidates'),dict):
        raise ValueError('Nieprawidlowy plik odniesienia')
    return obj


def compare_methods(ref, now):
    result={}
    for group,keys in CAT['groups'].items():
        changed=[]; missing=[]; same=[]; added=[]; unknown=[]
        for k in keys:
            if k not in ref['methods'] or k not in now['methods']:
                unknown.append(k); continue
            old,new=ref['methods'][k],now['methods'][k]
            if old and not new: missing.append(k)
            elif new and not old: added.append(k)
            elif old!=new: changed.append(k)
            elif old: same.append(k)
            else: unknown.append(k)
        new_names=sorted(set(now['candidates'].get(group,[]))-set(ref['candidates'].get(group,[])))
        result[group]=dict(changed=changed,missing=missing,same=same,added=added,unknown=unknown,new_candidate_names=new_names)
    return result


def plugin_inventory(game):
    records=[]; errors=[]
    for role in ('plugins','patchers'):
        root=game/'BepInEx'/role
        if not root.is_dir(): continue
        root_real=root.resolve()
        def inside(path):
            try: return not path.is_symlink() and root_real in path.resolve().parents
            except (OSError,RuntimeError): return False
        for parent,dirs,names in os.walk(root,followlinks=False,onerror=lambda e:errors.append(str(e.__class__.__name__)+': scan directory')):
            base=Path(parent)
            dirs[:]=[n for n in dirs if inside(base/n)]
            for name in sorted(names):
                p=base/name
                if p.suffix.lower()!='.dll': continue
                if len(records)>=5000:
                    errors.append('Limit 5000 DLL: inventory incomplete'); return records,errors
                rec={'path':p.relative_to(game).as_posix(),'role':role,'plugins':[]}
                try:
                    if not inside(p): raise ValueError('external link skipped')
                    if p.stat().st_size>LIMIT: raise ValueError('DLL exceeds size limit')
                    rec['sha256']=hash_file(p)
                    m=Metadata(p); rec['assembly']=m.assembly; rec['plugins']=m.plugins()
                    rec['status']='metadata read'
                except (OSError,ValueError,IndexError,KeyError,OverflowError,UnicodeError,RecursionError,RuntimeError,struct.error) as exc:
                    rec['status']='unreadable/non-CLI: '+type(exc).__name__
                records.append(rec)
    return records,errors


def duplicates(records):
    ids=collections.defaultdict(list); hashes=collections.defaultdict(list); assemblies=collections.defaultdict(list)
    for r in records:
        if r['role']=='plugins':
            for p in r['plugins']: ids[p['guid'].lower()].append(r['path'])
        if r.get('sha256'): hashes[(r['role'],r['sha256'])].append(r['path'])
        if r.get('assembly'): assemblies[(r['role'],r['assembly'].lower())].append(r['path'])
    return {'plugin_guid':{k:v for k,v in ids.items() if len(v)>1},
            'identical_dll':{' / '.join(k):v for k,v in hashes.items() if len(v)>1},
            'assembly_name':{' / '.join(k):v for k,v in assemblies.items() if len(v)>1}}


def config_enabled(game,guid):
    p=game/'BepInEx/config'/f'{guid}.cfg'
    if not p.is_file(): return 'brak konfiguracji'
    try:
        key=CAT['plugins'].get(guid,{}).get('config_key','Wlaczony')
        matches=re.findall(r'^\s*'+re.escape(key)+r'\s*=\s*(true|false)\s*(?:[#;].*)?
        return matches[-1].lower() if matches else 'brak opcji '+key
    except OSError: return 'nie mozna odczytac'


def log_report(game):
    path=game/'BepInEx/LogOutput.log'
    if not path.is_file(): return {'present':False}
    try:
        text=read_text(path)
        # Do not publish raw log text, save GUIDs, or absolute paths.
        lines=text.splitlines()
        levels=collections.Counter(); sources=collections.Counter()
        for line in lines:
            m=re.match(r'^\[(Warning|Error|Fatal)\s*:\s*([^\]]+)\]',line,re.I)
            if m:
                levels[m[1].lower()]+=1; sources[m[2].strip()]+=1
        states={}
        for name in ('Smart Stock','Smart Porters'):
            loading=re.findall(r'Loading \[GK2 '+re.escape(name)+r' ([^\]]+)\]',text)
            active=bool(re.search(re.escape(name)+r' [\d.]+: aktywny; zgodny SHA256',text))
            blocked=bool(re.search(re.escape(name)+r' NIEAKTYWNY',text,re.I))
            states[name]={'loading_versions':loading,'active_marker':active,'blocked_marker':blocked}
        return {'present':True,'timestamp':datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec='seconds'),
                'tail_only':path.stat().st_size>8*1024*1024,'levels':dict(levels),'sources':dict(sources),'startup_markers':states}
    except OSError as exc: return {'present':True,'error':type(exc).__name__}


def notes_report(path):
    if not path or not path.is_file(): return {}
    text=read_text(path,1024*1024)
    return {g:[line.strip()[:300] for line in text.splitlines() if re.search(p,line,re.I)][:15] for g,p in CAT['notes_patterns'].items()}


def inspect_game(game,ref,notes=None):
    dll=game/REL_DLL
    current_sha=hash_file(dll)
    snap=None; parse_error=None; diff={}
    try:
        snap=snapshot(dll)
        if snap['sha256']!=current_sha: raise ValueError('DLL changed during scan')
        diff=compare_methods(ref,snap)
    except Exception as exc:
        parse_error=type(exc).__name__+': '+str(exc)[:180]
        snap=None
    records,errors=plugin_inventory(game)
    dup=duplicates(records)
    statuses={}
    for guid,info in CAT['plugins'].items():
        found=[(r,p) for r in records if r['role']=='plugins' for p in r['plugins'] if p['guid'].lower()==guid]
        if not found: status='NIE WYKRYTO ID (sprawdz nieodczytane DLL)'
        elif len(found)>1: status='KONFLIKT: zduplikowany GUID'
        elif found[0][1]['version']!=info['version']: status='WYMAGA ANALIZY: inna wersja moda'
        elif current_sha!=info['game_sha256']: status='NIEZGODNA ZNANA WERSJA: bramka SHA powinna zablokowac mod'
        else: status='ZGODNY SHA I WERSJA; nie jest to dowod poprawnego dzialania'
        statuses[info['name']]={'status':status,'versions':[p['version'] for r,p in found],
                                  'paths':[r['path'] for r,p in found],'config':config_enabled(game,guid)}
    variant=CAT['variants'].get(current_sha,'NIEZNANA WERSJA / MODYFIKACJA DLL')
    return {'schema':1,'manager':'0.2.0','created':datetime.now().astimezone().isoformat(timespec='seconds'),
            'game_sha256':current_sha,'game_variant':variant,'known_game':current_sha in CAT['variants'],
            'reference_sha256':ref.get('sha256'),'snapshot':snap,'method_error':parse_error,'method_changes':diff,
            'plugins':records,'scan_errors':errors,'duplicates':dup,'known_plugins':statuses,
            'legacy_quicksave_marker':snap.get('quicksave_marker') if snap else None,
            'native_review_required':current_sha not in CAT['variants'],
            'notes_hints':notes_report(notes),'log':log_report(game)}


def render(report):
    lines=['GK2 MOD MANAGER 0.2.0', 'Raport: '+report['created'], '',
           'Assembly-CSharp.dll SHA-256: '+report['game_sha256'],
           'Wariant: '+report['game_variant'], 'Wzorzec: '+str(report['reference_sha256']), '']
    if not report['known_game']: lines+=['UWAGA: nowa lub nieznana biblioteka. Nie instaluj starych patchy DLL.','']
    lines+=['MODS BepInEx:']
    for name,p in report['known_plugins'].items():
        lines+=['- '+name+': '+p['status'], '  wersje: '+', '.join(p['versions'])+' | Wlaczony: '+p['config']]
    lines+=['','STARSZE PATCHOWANIE DLL:']
    if report['known_game']:
        lines+=['- Zidentyfikowany wariant: '+report['game_variant'], '- Nie instaluj kilku niezaleznych bibliotek Assembly-CSharp.dll kolejno.']
    else: lines+=['- Nie mozna potwierdzic obecnosci ani braku funkcji F5/wody w nowej grze.']
    if report['legacy_quicksave_marker']: lines+=['- Wykryto typ GK2QuickSaveDiagnostics (slad starego patcha F5, nie dowod dzialania).']
    if all(report['known_plugins'].get(name,{}).get('paths') for name in ('Smart Stock','Smart Porters')):
        lines+=['- Smart Stock i Smart Porters modyfikuja trzy wspolne metody Porter. Znane wersje maja rozne zakresy; po aktualizacji zweryfikuj oba.']
    lines+=['','DUPLIKATY:']
    found=False
    for category,items in report['duplicates'].items():
        for k,paths in items.items():
            found=True; lines+=['- '+category+': '+k]+['  '+p for p in paths]
    if not found: lines+=['Brak wykrytych duplikatow w odczytanych DLL.']
    lines+=['','INWENTARZ DLL (tylko standardowe katalogi BepInEx):']
    for r in report['plugins']:
        attrs=', '.join(p['guid']+' '+p['version'] for p in r['plugins'])
        lines+=['- '+r['path']+' | '+(attrs or r.get('assembly') or r['status'])]
    if report['scan_errors']: lines+=report['scan_errors']
    lines+=['','METODY GRY:']
    if report['method_error']: lines+=['Analiza niepelna: '+report['method_error']]
    for group,d in report['method_changes'].items():
        lines+=['- '+group+': zmienione '+str(len(d['changed']))+', brak '+str(len(d['missing']))+', nowe '+str(len(d['added']))+', zgodne '+str(len(d['same']))+', nieustalone '+str(len(d['unknown']))]
        for label in ('changed','missing','added','unknown','new_candidate_names'):
            lines += ['  '+label+': '+k for k in d[label]]
    lines+=['','NATYWNE FUNKCJE: zmiana metody lub nazwy to tylko wskazowka, nie potwierdzenie funkcji.',
            'Domyslny wzorzec jest zmodyfikowany (QuickSave v2 + Water Fix); roznice F5/wody moga wynikac z usuniecia patcha.',
            'Sprawdz informacje o aktualizacji i test bez modow na kopii zapisu. Backup ZIP nie jest modem DLL.']
    for group,items in report['notes_hints'].items():
        if items: lines+=['  Informacje o aktualizacji - '+group]+['    '+x for x in items]
    log=report['log']; lines+=['','LOG BEPINEX:']
    if not log.get('present'): lines+=['Brak LogOutput.log.']
    elif log.get('error'): lines+=['Nie mozna odczytac logu.']
    else:
        lines+=['Czas logu: '+log['timestamp']+' (moze dotyczyc poprzedniego uruchomienia).', 'Ostrzezenia/bledy: '+json.dumps(log['levels'],ensure_ascii=False)]
        for name,state in log['startup_markers'].items(): lines+=['  '+name+': '+json.dumps(state,ensure_ascii=False)]
    lines+=['','Raport tylko do odczytu. Nie usunieto, nie wylaczono ani nie zmieniono plikow gry.','']
    return '\n'.join(lines)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('game',nargs='?',type=Path,help='Opcjonalny katalog gry')
    p.add_argument('--reference',type=Path,default=ROOT/'reference.json',help='Wczesniejszy DLL lub JSON raportu/wzorca')
    p.add_argument('--notes',type=Path,default=ROOT/'Informacje-o-aktualizacji.txt',help='Opcjonalny plik tekstowy changelogu')
    p.add_argument('--output',type=Path,default=ROOT/'raporty',help='Katalog raportow')
    args=p.parse_args()
    try:
        game=find_game(args.game)
        ref=read_reference(args.reference)
        report=inspect_game(game,ref,args.notes)
        args.output.mkdir(parents=True,exist_ok=True)
        stamp=datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        txt=args.output/('GK2-'+stamp+'.txt'); js=txt.with_suffix('.json')
        result=render(report)
        with txt.open('x',encoding='utf-8') as f: f.write(result)
        with js.open('x',encoding='utf-8') as f: json.dump(report,f,ensure_ascii=False,indent=2)
        print(result); print('Raport tekstowy:',txt); print('Raport JSON:',js)
        return 0
    except Exception as exc:
        print('BLAD:',exc,file=sys.stderr); return 1


if __name__=='__main__': sys.exit(main())
,read_text(p,65536),re.M|re.I)
        return matches[-1].lower() if matches else 'brak opcji Wlaczony'
    except OSError: return 'nie mozna odczytac'


def log_report(game):
    path=game/'BepInEx/LogOutput.log'
    if not path.is_file(): return {'present':False}
    try:
        text=read_text(path)
        # Do not publish raw log text, save GUIDs, or absolute paths.
        lines=text.splitlines()
        levels=collections.Counter(); sources=collections.Counter()
        for line in lines:
            m=re.match(r'^\[(Warning|Error|Fatal)\s*:\s*([^\]]+)\]',line,re.I)
            if m:
                levels[m[1].lower()]+=1; sources[m[2].strip()]+=1
        states={}
        for name in ('Smart Stock','Smart Porters'):
            loading=re.findall(r'Loading \[GK2 '+re.escape(name)+r' ([^\]]+)\]',text)
            active=bool(re.search(re.escape(name)+r' [\d.]+: aktywny; zgodny SHA256',text))
            blocked=bool(re.search(re.escape(name)+r' NIEAKTYWNY',text,re.I))
            states[name]={'loading_versions':loading,'active_marker':active,'blocked_marker':blocked}
        return {'present':True,'timestamp':datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec='seconds'),
                'tail_only':path.stat().st_size>8*1024*1024,'levels':dict(levels),'sources':dict(sources),'startup_markers':states}
    except OSError as exc: return {'present':True,'error':type(exc).__name__}


def notes_report(path):
    if not path or not path.is_file(): return {}
    text=read_text(path,1024*1024)
    return {g:[line.strip()[:300] for line in text.splitlines() if re.search(p,line,re.I)][:15] for g,p in CAT['notes_patterns'].items()}


def inspect_game(game,ref,notes=None):
    dll=game/REL_DLL
    current_sha=hash_file(dll)
    snap=None; parse_error=None; diff={}
    try:
        snap=snapshot(dll)
        if snap['sha256']!=current_sha: raise ValueError('DLL changed during scan')
        diff=compare_methods(ref,snap)
    except Exception as exc:
        parse_error=type(exc).__name__+': '+str(exc)[:180]
        snap=None
    records,errors=plugin_inventory(game)
    dup=duplicates(records)
    statuses={}
    for guid,info in CAT['plugins'].items():
        found=[(r,p) for r in records if r['role']=='plugins' for p in r['plugins'] if p['guid'].lower()==guid]
        if not found: status='NIE WYKRYTO ID (sprawdz nieodczytane DLL)'
        elif len(found)>1: status='KONFLIKT: zduplikowany GUID'
        elif found[0][1]['version']!=info['version']: status='WYMAGA ANALIZY: inna wersja moda'
        elif current_sha!=info['game_sha256']: status='NIEZGODNA ZNANA WERSJA: bramka SHA powinna zablokowac mod'
        else: status='ZGODNY SHA I WERSJA; nie jest to dowod poprawnego dzialania'
        statuses[info['name']]={'status':status,'versions':[p['version'] for r,p in found],
                                  'paths':[r['path'] for r,p in found],'config':config_enabled(game,guid)}
    variant=CAT['variants'].get(current_sha,'NIEZNANA WERSJA / MODYFIKACJA DLL')
    return {'schema':1,'manager':'0.2.0','created':datetime.now().astimezone().isoformat(timespec='seconds'),
            'game_sha256':current_sha,'game_variant':variant,'known_game':current_sha in CAT['variants'],
            'reference_sha256':ref.get('sha256'),'snapshot':snap,'method_error':parse_error,'method_changes':diff,
            'plugins':records,'scan_errors':errors,'duplicates':dup,'known_plugins':statuses,
            'legacy_quicksave_marker':snap.get('quicksave_marker') if snap else None,
            'native_review_required':current_sha not in CAT['variants'],
            'notes_hints':notes_report(notes),'log':log_report(game)}


def render(report):
    lines=['GK2 MOD MANAGER 0.2.0', 'Raport: '+report['created'], '',
           'Assembly-CSharp.dll SHA-256: '+report['game_sha256'],
           'Wariant: '+report['game_variant'], 'Wzorzec: '+str(report['reference_sha256']), '']
    if not report['known_game']: lines+=['UWAGA: nowa lub nieznana biblioteka. Nie instaluj starych patchy DLL.','']
    lines+=['MODS BepInEx:']
    for name,p in report['known_plugins'].items():
        lines+=['- '+name+': '+p['status'], '  wersje: '+', '.join(p['versions'])+' | Wlaczony: '+p['config']]
    lines+=['','STARSZE PATCHOWANIE DLL:']
    if report['known_game']:
        lines+=['- Zidentyfikowany wariant: '+report['game_variant'], '- Nie instaluj kilku niezaleznych bibliotek Assembly-CSharp.dll kolejno.']
    else: lines+=['- Nie mozna potwierdzic obecnosci ani braku funkcji F5/wody w nowej grze.']
    if report['legacy_quicksave_marker']: lines+=['- Wykryto typ GK2QuickSaveDiagnostics (slad starego patcha F5, nie dowod dzialania).']
    if all(p['paths'] for p in report['known_plugins'].values()):
        lines+=['- Smart Stock i Smart Porters modyfikuja trzy wspolne metody Porter. Znane wersje maja rozne zakresy; po aktualizacji zweryfikuj oba.']
    lines+=['','DUPLIKATY:']
    found=False
    for category,items in report['duplicates'].items():
        for k,paths in items.items():
            found=True; lines+=['- '+category+': '+k]+['  '+p for p in paths]
    if not found: lines+=['Brak wykrytych duplikatow w odczytanych DLL.']
    lines+=['','INWENTARZ DLL (tylko standardowe katalogi BepInEx):']
    for r in report['plugins']:
        attrs=', '.join(p['guid']+' '+p['version'] for p in r['plugins'])
        lines+=['- '+r['path']+' | '+(attrs or r.get('assembly') or r['status'])]
    if report['scan_errors']: lines+=report['scan_errors']
    lines+=['','METODY GRY:']
    if report['method_error']: lines+=['Analiza niepelna: '+report['method_error']]
    for group,d in report['method_changes'].items():
        lines+=['- '+group+': zmienione '+str(len(d['changed']))+', brak '+str(len(d['missing']))+', nowe '+str(len(d['added']))+', zgodne '+str(len(d['same']))+', nieustalone '+str(len(d['unknown']))]
        for label in ('changed','missing','added','unknown','new_candidate_names'):
            lines += ['  '+label+': '+k for k in d[label]]
    lines+=['','NATYWNE FUNKCJE: zmiana metody lub nazwy to tylko wskazowka, nie potwierdzenie funkcji.',
            'Domyslny wzorzec jest zmodyfikowany (QuickSave v2 + Water Fix); roznice F5/wody moga wynikac z usuniecia patcha.',
            'Sprawdz informacje o aktualizacji i test bez modow na kopii zapisu. Backup ZIP nie jest modem DLL.']
    for group,items in report['notes_hints'].items():
        if items: lines+=['  Informacje o aktualizacji - '+group]+['    '+x for x in items]
    log=report['log']; lines+=['','LOG BEPINEX:']
    if not log.get('present'): lines+=['Brak LogOutput.log.']
    elif log.get('error'): lines+=['Nie mozna odczytac logu.']
    else:
        lines+=['Czas logu: '+log['timestamp']+' (moze dotyczyc poprzedniego uruchomienia).', 'Ostrzezenia/bledy: '+json.dumps(log['levels'],ensure_ascii=False)]
        for name,state in log['startup_markers'].items(): lines+=['  '+name+': '+json.dumps(state,ensure_ascii=False)]
    lines+=['','Raport tylko do odczytu. Nie usunieto, nie wylaczono ani nie zmieniono plikow gry.','']
    return '\n'.join(lines)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('game',nargs='?',type=Path,help='Opcjonalny katalog gry')
    p.add_argument('--reference',type=Path,default=ROOT/'reference.json',help='Wczesniejszy DLL lub JSON raportu/wzorca')
    p.add_argument('--notes',type=Path,default=ROOT/'Informacje-o-aktualizacji.txt',help='Opcjonalny plik tekstowy changelogu')
    p.add_argument('--output',type=Path,default=ROOT/'raporty',help='Katalog raportow')
    args=p.parse_args()
    try:
        game=find_game(args.game)
        ref=read_reference(args.reference)
        report=inspect_game(game,ref,args.notes)
        args.output.mkdir(parents=True,exist_ok=True)
        stamp=datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        txt=args.output/('GK2-'+stamp+'.txt'); js=txt.with_suffix('.json')
        result=render(report)
        with txt.open('x',encoding='utf-8') as f: f.write(result)
        with js.open('x',encoding='utf-8') as f: json.dump(report,f,ensure_ascii=False,indent=2)
        print(result); print('Raport tekstowy:',txt); print('Raport JSON:',js)
        return 0
    except Exception as exc:
        print('BLAD:',exc,file=sys.stderr); return 1


if __name__=='__main__': sys.exit(main())
