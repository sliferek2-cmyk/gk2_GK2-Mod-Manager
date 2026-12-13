"""Native Tk interface for the GK2 catalog. All writes require user action."""
import argparse
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import tempfile
from urllib.request import Request, build_opener
import webbrowser

import manager
import menu
import game_launch
import save_icon
import manager_logo
import self_update
from manager_version import VERSION

ROOT = Path(__file__).resolve().parent
SCREEN_SOURCE = 'https://store.playstation.com/concept/10018528'
STEAM_SOURCE = 'https://store.steampowered.com/app/4358690/'
SCREEN_URLS = (
    'https://image.api.playstation.com/vulcan/ap/rnd/202604/0915/df663606be010f0aad41d0daded871f2bfd4fd977a372030.jpg',
    'https://image.api.playstation.com/vulcan/ap/rnd/202604/0915/2b0695161ca7e0367bd177f2ec3a6f43cdb11b43c1202b2e.jpg',
    'https://image.api.playstation.com/vulcan/ap/rnd/202604/0915/f3d9d83eed4f8bb9a65a9bc69e9846493275bd4a37d6d7a9.jpg',
)
BG = '#181e1c'; PANEL = '#252e29'; LINE = '#3e4c40'; TEXT = '#eef0e4'
MUTED = '#b3bfae'; GOLD = '#d7b574'; GREEN = '#a8cf8d'; RED = '#edb09d'


def child_env():
    env = dict(os.environ)
    for key in ('PYTHONHOME', 'PYTHONPATH', 'PYTHONOPTIMIZE', 'PYTHONSTARTUP'):
        env.pop(key, None)
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    return env


def get_screen(index):
    """Fetch only fixed official store screenshots after the user opts in.

    Use Windows System.Drawing to resize JPEG to PNG without pip or Pillow.
    No remote code, no persistence, and no screenshot in the public repo.
    """
    if os.name != 'nt':
        raise RuntimeError('Podgląd online jest dostępny na Windows. Otwórz oficjalną galerię.')
    url = SCREEN_URLS[index]
    with build_opener(menu.NoRedirect()).open(Request(url, headers={'User-Agent':'GK2-Mod-Manager/0.2.0'}), timeout=15) as response:
        data = response.read(8 * 1024 * 1024 + 1)
    if len(data) > 8 * 1024 * 1024 or not data.startswith(b'\xff\xd8'):
        raise RuntimeError('Nieprawidłowy obraz ze sklepu.')
    with tempfile.TemporaryDirectory(prefix='gk2-screen-') as td:
        src = Path(td)/'source.jpg'; dst = Path(td)/'thumb.png'
        src.write_bytes(data)
        env = child_env(); env['GK2_IMAGE_INPUT'] = str(src); env['GK2_IMAGE_OUTPUT'] = str(dst)
        script = """$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.Drawing; $im=[Drawing.Image]::FromFile($env:GK2_IMAGE_INPUT); try { if ($im.Width -gt 8192 -or $im.Height -gt 8192) {throw 'Image too large'}; $w=[Math]::Min(460,$im.Width); $h=[Math]::Max(1,[int]($im.Height*$w/$im.Width)); $bm=[System.Drawing.Bitmap]::new($im,[System.Drawing.Size]::new($w,$h)); try {$bm.Save($env:GK2_IMAGE_OUTPUT,[Drawing.Imaging.ImageFormat]::Png)} finally {$bm.Dispose()} } finally {$im.Dispose()}"""
        ps = str(Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe')
        subprocess.run([ps,'-NoProfile','-NonInteractive','-Command',script],env=env,check=True,
                       stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=30,
                       creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        return dst.read_bytes()


class Window:
    def __init__(self, tk, ttk, dialogs, root, game, packages):
        self.tk,self.ttk,self.dialogs=tk,ttk,dialogs
        self.root,self.game,self.packages=root,game,packages
        self.events=queue.Queue(); self.busy=False; self.loading_image=False; self.online_images_approved=False; self.index=0
        self.states={}; self.selected=None; self.image=None; self.closed=False; self.manager_release=None
        root.title('GK2 Mod Manager • '+VERSION+' | Live Sync'); root.configure(bg=BG)
        root.geometry('1190x850'); root.minsize(1000,740)
        root.columnconfigure(0,weight=1); root.rowconfigure(2,weight=1)
        root.protocol('WM_DELETE_WINDOW',self.close)
        style=ttk.Style(root); style.theme_use('clam')
        style.configure('Treeview',background=PANEL,fieldbackground=PANEL,foreground=TEXT,rowheight=34,borderwidth=0,font=('Segoe UI',11))
        style.configure('Treeview.Heading',background=LINE,foreground=TEXT,font=('Segoe UI',10,'bold'),relief='flat')
        style.map('Treeview',background=[('selected','#495e49')],foreground=[('selected',TEXT)])
        style.configure('Horizontal.TProgressbar',troughcolor=BG,background=GOLD,borderwidth=0)
        head=tk.Frame(root,bg=BG);head.grid(row=0,column=0,sticky='ew',padx=24,pady=(16,8))
        banner=tk.Frame(head,bg=BG);banner.pack(anchor='w')
        self.label(banner,'GRAVEYARD KEEPER 2  /  NARZĘDZIA SPOŁECZNOŚCI',GOLD,10,True).pack(anchor='w')
        self.label(banner,'GK2 Mod Manager',TEXT,27,True).pack(anchor='w',pady=(3,1))
        self.label(banner,'Katalog modyfikacji  •  Bezpieczna instalacja  •  Kontrola zgodności',MUTED,11).pack(anchor='w')
        self.game_label=self.label(head,str(game),MUTED,9); self.game_label.pack(anchor='w',pady=(7,0))
        bar=tk.Frame(root,bg=PANEL);bar.grid(row=1,column=0,sticky='ew',padx=24,pady=(0,10))
        self.launch_btn=self.button(bar,'Uruchom grę',self.launch_game,primary=True);self.launch_btn.pack(side='right',padx=12,pady=8)
        self.refresh_btn=self.button(bar,'Odśwież',self.refresh);self.refresh_btn.pack(side='right',padx=(0,2),pady=8)
        self.sync_btn=self.button(bar,'Live Sync • GitHub',lambda:self.refresh(sync=True));self.sync_btn.pack(side='right',padx=(0,2),pady=8)
        game_status=tk.Frame(bar,bg=PANEL);game_status.pack(side='left',fill='x',expand=True,padx=14)
        self.variant=self.label(game_status,'Odczyt wersji gry…',GOLD,12,True,PANEL);self.variant.pack(anchor='w')
        self.dup=self.label(game_status,'',MUTED,10,False,PANEL);self.dup.pack(anchor='w')
        body=tk.Frame(root,bg=BG);body.grid(row=2,column=0,sticky='nsew',padx=24)
        body.columnconfigure(0,weight=5,minsize=510);body.columnconfigure(1,weight=4,minsize=405);body.rowconfigure(0,weight=1)
        left=tk.Frame(body,bg=PANEL);left.grid(row=0,column=0,sticky='nsew',padx=(0,12))
        # Reserve the natural height of both action rows. Only the two
        # scrollable areas share the space left when the window shrinks.
        left.columnconfigure(0,weight=1)
        left.rowconfigure(1,weight=2,uniform='catalog')
        left.rowconfigure(2,weight=1,uniform='catalog')
        self.label(left,'DOSTĘPNE MODYFIKACJE',GOLD,11,True,PANEL).grid(row=0,column=0,sticky='w',padx=14,pady=12)
        listing=tk.Frame(left,bg=PANEL);listing.grid(row=1,column=0,sticky='nsew',padx=12,pady=(0,8))
        self.tree=ttk.Treeview(listing,columns=('name','version','status'),show='headings',selectmode='browse',height=2)
        for col,name,w in [('name','Modyfikacja',148),('version','Wersja',88),('status','Stan / zgodność',275)]:
            self.tree.heading(col,text=name); self.tree.column(col,width=w,minwidth=60,stretch=col=='status')
        tree_scroll=ttk.Scrollbar(listing,command=self.tree.yview);self.tree.configure(yscrollcommand=tree_scroll.set)
        tree_scroll.pack(side='right',fill='y');self.tree.pack(side='left',fill='both',expand=True); self.tree.bind('<<TreeviewSelect>>',self.select)
        self.tree.tag_configure('ready',foreground=GREEN);self.tree.tag_configure('blocked',foreground=RED)
        description_panel=tk.Frame(left,bg=PANEL)
        description_panel.grid(row=2,column=0,sticky='nsew',padx=12,pady=(1,3))
        self.description=tk.Text(description_panel,width=1,height=3,wrap='word',bg=PANEL,fg=TEXT,
                                 font=('Segoe UI',11),bd=0,highlightthickness=0,padx=3,pady=0)
        description_scroll=ttk.Scrollbar(description_panel,command=self.description.yview)
        self.description.insert('1.0','Wybierz pozycję z listy.')
        self.description.configure(state='disabled',yscrollcommand=description_scroll.set)
        description_scroll.pack(side='right',fill='y')
        self.description.pack(side='left',fill='both',expand=True)
        self.detail=self.label(left,'',MUTED,10,False,PANEL,wrap=480);self.detail.grid(row=3,column=0,sticky='ew',padx=14,pady=(0,10))
        controls=tk.Frame(left,bg=PANEL);controls.grid(row=4,column=0,sticky='ew',padx=12,pady=(0,8))
        self.install_btn=self.button(controls,'Zainstaluj wybrany mod',self.install,primary=True);self.install_btn.pack(side='left',fill='x',expand=True)
        self.repo_btn=self.button(controls,'Repozytorium',self.open_repo);self.repo_btn.pack(side='right',padx=(8,0))
        self.upgrade_all_btn=self.button(left,'Aktualizuj wszystkie zatwierdzone',self.upgrade_all)
        self.upgrade_all_btn.grid(row=5,column=0,sticky='ew',padx=12,pady=(0,10))

        # At larger font scales, give the banner's space to the catalog
        # before the list loses its last visible rows. Keep the game path.
        def fit_banner(event):
            if banner.winfo_manager():
                if event.height < left.winfo_reqheight():
                    banner.pack_forget()
            elif event.height >= left.winfo_reqheight()+banner.winfo_reqheight():
                banner.pack(anchor='w',before=self.game_label)
        body.bind('<Configure>',fit_banner)
        right=tk.Frame(body,bg=PANEL);right.grid(row=0,column=1,sticky='nsew')
        self.label(right,'ŚWIAT GRAVEYARD KEEPER 2',GOLD,11,True,PANEL).pack(anchor='w',padx=14,pady=12)
        self.gallery=tk.Label(right,text='Wczytywanie logo…',font=('Segoe UI',12),fg=MUTED,bg='#111814',height=5,wraplength=365,justify='center')
        self.gallery.pack(fill='both',expand=True,padx=14,pady=(0,8))
        gbar=tk.Frame(right,bg=PANEL);gbar.pack(fill='x',padx=14)
        self.button(gbar,'‹',lambda:self.show_image(-1)).pack(side='left')
        self.button(gbar,'Pokaż screeny',lambda:self.show_image(0),primary=True).pack(side='left',fill='x',expand=True,padx=8)
        self.button(gbar,'›',lambda:self.show_image(1)).pack(side='right')
        self.gallery_caption=self.label(right,'Obraz z lokalnych plików gry',MUTED,9,False,PANEL,wrap=365)
        self.gallery_caption.pack(anchor='w',padx=14,pady=(8,1))
        default_bar=tk.Frame(right,bg=PANEL);default_bar.pack(fill='x',padx=14,pady=(4,4))
        self.button(default_bar,'Przywróć logo',self.load_default_image,primary=True).pack(side='left',fill='x',expand=True)
        self.button(default_bar,'SaveIcon.png',self.load_save_icon).pack(side='right',padx=(8,0))
        gallery_links=tk.Frame(right,bg=PANEL);gallery_links.pack(fill='x',padx=14,pady=(4,10))
        self.button(gallery_links,'Galeria wydawcy',lambda:webbrowser.open(SCREEN_SOURCE)).pack(side='left',fill='x',expand=True)
        self.button(gallery_links,'Własny PNG',self.local_image).pack(side='right',padx=(8,0))
        foot=tk.Frame(root,bg=BG);foot.grid(row=3,column=0,sticky='ew',padx=24,pady=(10,5))
        self.report_btn=self.button(foot,'Pełna weryfikacja gry i duplikatów',self.report,primary=True);self.report_btn.pack(side='left')
        self.button(foot,'Otwórz raporty',self.open_reports).pack(side='left',padx=8)
        self.button(foot,'Zakończ',self.close).pack(side='right')
        self.update_manager_btn=self.button(foot,'Aktualizacje Managera',self.manager_update_click);self.update_manager_btn.pack(side='right',padx=8)
        self.progress=ttk.Progressbar(root,mode='indeterminate');self.progress.grid(row=4,column=0,sticky='ew',padx=24,pady=(1,4))
        logpanel=tk.Frame(root,bg=PANEL);logpanel.grid(row=5,column=0,sticky='ew',padx=24,pady=(0,12))
        self.log=tk.Text(logpanel,height=4,bg='#111814',fg=MUTED,font=('Consolas',9),relief='flat',wrap='word',state='disabled')
        scrollbar=ttk.Scrollbar(logpanel,command=self.log.yview);self.log.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right',fill='y');self.log.pack(side='left',fill='both',expand=True,padx=8,pady=8)
        self.root.after(70,self.poll)
        self.write('Gotowy. Wybierz modyfikację lub wykonaj pełną weryfikację.\n')
        self.load_default_image()
        self.refresh(sync=True)

    def label(self,parent,text,color=TEXT,size=11,bold=False,bg=BG,wrap=0):
        return self.tk.Label(parent,text=text,fg=color,bg=bg,font=('Segoe UI',size,'bold' if bold else 'normal'),anchor='w',justify='left',wraplength=wrap)

    def button(self,parent,text,command,primary=False):
        return self.tk.Button(parent,text=text,command=command,bg=GOLD if primary else LINE,fg=BG if primary else TEXT,
                              activebackground='#efd299' if primary else '#566b56',activeforeground=BG if primary else TEXT,
                              disabledforeground='#939a90',font=('Segoe UI',10,'bold' if primary else 'normal'),relief='flat',bd=0,padx=13,pady=9,cursor='hand2')

    def write(self,text):
        self.log.configure(state='normal'); self.log.insert('end',text)
        if int(self.log.index('end-1c').split('.')[0])>1600:self.log.delete('1.0','300.0')
        self.log.see('end');self.log.configure(state='disabled')

    def set_busy(self,yes):
        self.busy=yes
        for b in (self.refresh_btn,self.sync_btn,self.report_btn,self.launch_btn,self.update_manager_btn):b.configure(state='disabled' if yes else 'normal')
        if yes:self.progress.start(12)
        else:self.progress.stop();self.progress.configure(value=0)
        self.select()

    def launch_game(self):
        if self.busy:return
        self.set_busy(True)
        self.write('\n--- Uruchamianie gry ---\n')
        def work():
            try:
                process=game_launch.launch(self.game)
                self.events.put(('log','Uruchomiono proces gry (PID '+str(process.pid)+'). Zamknij grę przed instalacją modów.\n'))
            except Exception as exc:self.events.put(('error',str(exc)))
            finally:self.events.put(('done',False))
        threading.Thread(target=work,daemon=True).start()

    def refresh(self,sync=False):
        if self.busy:return
        self.set_busy(True)
        if sync:self.write('\n--- Live Sync: sprawdzanie GitHuba ---\n')
        def work():
            try:
                if sync:
                    packages,message=menu.sync_catalog()
                    self.events.put(('log',message+'\n'))
                else:
                    packages=menu.load_packages()
                sha,records,errors=menu.inventory(self.game)
                states={p['id']:menu.status(self.game,p,sha,records,errors) for p in packages}
                dup=sum(len(v) for v in manager.duplicates(records).values())
                self.events.put(('inventory',(packages,sha,states,dup,len(errors))))
                if sync:self.check_manager_release()
            except Exception as exc:self.events.put(('error',str(exc)))
            finally:self.events.put(('done',False))
        threading.Thread(target=work,daemon=True).start()

    def check_manager_release(self):
        try:
            release=self_update.check_update()
            self.events.put(('manager_release',release))
        except Exception as exc:
            self.events.put(('manager_release_error',str(exc)))

    def manager_update_click(self):
        if self.busy:return
        release=self.manager_release
        if release is None:
            self.set_busy(True)
            self.write('Sprawdzanie wersji Managera na GitHubie...\n')
            def check():
                try:self.check_manager_release()
                finally:self.events.put(('done',False))
            threading.Thread(target=check,daemon=True).start()
            return
        prompt='Manager '+VERSION+' → '+release['version']+'\nCommit: '+release['commit'][:12]+'\n\n'+release.get('notes','')+'\n\nPobrać i zweryfikować nową wersję, zachować kopię starych plików i uruchomić Managera ponownie? Zamknij inne okna Managera. Pliki gry i zapisów nie będą zmieniane.'
        if not self.dialogs.askyesno('Aktualizacja Managera',prompt,parent=self.root):return
        self.set_busy(True)
        self.write('Pobieranie i weryfikacja nowej wersji Managera...\n')
        def work():
            try:
                backup=self_update.apply_release(release)
                self.events.put(('manager_updated',(release['version'],str(backup))))
            except Exception as exc:
                self.events.put(('error',str(exc)))
                self.events.put(('done',False))
        threading.Thread(target=work,daemon=True).start()

    def select(self,event=None):
        ids=self.tree.selection(); self.selected=next((p for p in self.packages if ids and p['id']==ids[0]),None)
        p=self.selected
        upgradeable=any(allowed and label.startswith(menu.UPGRADE_PREFIX) for label,allowed in self.states.values())
        self.upgrade_all_btn.configure(state='normal' if upgradeable and not self.busy else 'disabled')
        if p:
            label,allowed=self.states.get(p['id'],('Odczyt…',False))
            if self.description.get('1.0','end-1c')!=p['description']:
                self.description.configure(state='normal')
                self.description.delete('1.0','end')
                self.description.insert('1.0',p['description'])
                self.description.yview_moveto(0)
                self.description.configure(state='disabled')
            self.detail.configure(text=label+('  |  commit '+p['commit'][:12] if p['commit'] else ''))
            action_text = 'Uruchom backup ZIP' if p['kind']=='tool' else ('Aktualizuj wybrany mod' if label.startswith(menu.UPGRADE_PREFIX) else 'Zainstaluj wybrany mod')
            self.install_btn.configure(text=action_text,state='normal' if allowed and not self.busy else 'disabled')
            self.repo_btn.configure(state='normal')
        else:
            self.install_btn.configure(state='disabled');self.repo_btn.configure(state='disabled')

    def open_repo(self):
        if self.selected:webbrowser.open('https://github.com/'+menu.OWNER+'/'+self.selected['repo'])

    def open_reports(self):
        path=ROOT/'raporty';path.mkdir(exist_ok=True)
        if os.name=='nt':os.startfile(str(path))
        else:self.dialogs.showinfo('Raporty',str(path),parent=self.root)

    def install(self):
        p=self.selected
        if self.busy or not p or not self.states.get(p['id'],('',False))[1]:return
        if p['kind']=='tool':
            prompt='Zamknąłeś grę i GOG Galaxy? Backup zostanie zapisany poza katalogiem gry (domyślnie D:\\GK2_Backups). Uruchomić narzędzie?'
        else:
            prompt='Zamknąłeś grę i GOG Galaxy oraz wykonałeś pełny backup gry i zapisów?\n\nInstalować '+p['name']+' '+p['version']+' z przypiętego commitu '+p['commit'][:12]+'?'
        if menu.stock_upgrade.is_file_upgrade(p) and self.states[p['id']][0].startswith(menu.UPGRADE_PREFIX):
            prompt += '\n\nStary DLL zostanie zarchiwizowany w mody/_kopie_pluginow/'+p['assembly']+'-<wersja>-<id>, poza BepInEx. Konfiguracja pozostanie bez zmian. Przy błędzie menedżer spróbuje przywrócić poprzedni DLL.'
        if menu.is_csm(p):
            prompt += '\n\nJeśli wykryto zatwierdzoną starszą wersję, jej folder zostanie przeniesiony do mody/_kopie_pluginow/GK2.CSM... poza BepInEx. Konfiguracja pozostanie. Przy błędzie menedżer spróbuje przywrócić poprzedni mod.'
        if not self.dialogs.askyesno('Potwierdź wybraną operację',prompt,parent=self.root):return
        self.run_child([str(ROOT/'entry.py'),'--action',p['id'],str(self.game),'--approved','--selection-token',menu.selection_token(p)],True)

    def upgrade_all(self):
        if self.busy:return
        selected=[p for p in self.packages if self.states.get(p['id'],('',False))[1] and self.states[p['id']][0].startswith(menu.UPGRADE_PREFIX)]
        if not selected:return
        text='\n'.join(p['name']+' — '+self.states[p['id']][0]+' ('+p['commit'][:12]+')' for p in selected)
        prompt='Zamknij grę i GOG Galaxy oraz wykonaj backup. Zaktualizować poniższe mody?\n\n'+text+'\n\nStare DLL zostaną zarchiwizowane zgodnie z polityką każdego moda. Po błędzie kolejne aktualizacje zostaną zatrzymane.'
        if not self.dialogs.askyesno('Aktualizuj wszystkie',prompt,parent=self.root):return
        chosen=[[p['id'],menu.selection_token(p)] for p in selected]
        self.run_child([str(ROOT/'entry.py'),'--upgrade-all',str(self.game),'--selection',json.dumps(chosen),'--approved'],True)

    def report(self):
        if not self.busy:self.run_child([str(ROOT/'manager.py'),str(self.game)],False)

    def run_child(self,args,refresh):
        self.set_busy(True);self.write('\n--- Rozpoczęto operację ---\n')
        def work():
            try:
                cmd=[sys.executable,'-E','-s','-B','-u','-X','utf8']+args
                with subprocess.Popen(cmd,cwd=str(ROOT),env=child_env(),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                      text=True,encoding='utf-8',errors='replace',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)) as process:
                    for line in process.stdout:self.events.put(('log',line))
                    code=process.wait()
                self.events.put(('log','--- Zakończono (kod '+str(code)+') ---\n'))
                if code:self.events.put(('notice','Operacja nie została potwierdzona. Sprawdź komunikaty.'))
            except Exception as exc:self.events.put(('error',str(exc)))
            finally:self.events.put(('done',refresh))
        threading.Thread(target=work,daemon=True).start()

    def display_logo(self, image):
        """Show the saved Manager logo and retain the Tk image reference."""
        self.image = image
        self.gallery.configure(image=self.image, text='', height=0)
        self.gallery_caption.configure(text='Logo Managera • lokalny PNG')

    def load_default_image(self):
        """Prefer the saved Manager logo; fall back to the original game preview."""
        if self.loading_image:
            self.write('Najpierw zakończ wczytywanie podglądu.\n')
            return
        try:
            self.display_logo(manager_logo.load_preview(self.tk, ROOT))
            self.write('Podgląd: wczytano '+manager_logo.LOGO_NAME+'\n')
            return
        except FileNotFoundError:
            pass
        except Exception as exc:
            self.write('Logo Managera: '+str(exc)+'\n')
        self.load_save_icon()

    def load_save_icon(self):
        if self.loading_image:
            self.write('Najpierw zakończ wczytywanie podglądu.\n')
            return
        try:
            self.image=save_icon.load_preview(self.tk,self.game)
            self.gallery.configure(image=self.image,text='',height=0)
            self.gallery_caption.configure(text='SaveIcon.png • lokalny plik gry')
            self.write('Podgląd: wczytano '+str(save_icon.RELATIVE_PATH)+'\n')
        except Exception as exc:
            self.image=None
            self.gallery.configure(image='',text='Nie można wczytać SaveIcon.png.\nSprawdź folder StreamingAssets gry.',height=5)
            self.gallery_caption.configure(text='Brak lokalnego podglądu')
            self.write('SaveIcon.png: '+str(exc)+'\n')

    def local_image(self):
        """Show a temporary PNG/GIF or persist a PNG as the default after consent."""
        if self.loading_image:return
        from tkinter import filedialog
        name=filedialog.askopenfilename(parent=self.root,title='Wybierz logo lub własny obraz',filetypes=[('Zrzut PNG','*.png'),('Obraz GIF','*.gif')])
        if not name:return
        try:
            if Path(name).suffix.lower()=='.png' and self.dialogs.askyesno(
                    'Domyślne logo', 'Ustawić ten PNG jako domyślne logo Managera także po restarcie?',
                    parent=self.root):
                self.display_logo(manager_logo.store_logo(self.tk, name, ROOT))
                self.write('Zapisano logo Managera.\n')
                return
            if Path(name).stat().st_size>16*1024*1024:raise ValueError('Plik jest zbyt duży.')
            image=self.tk.PhotoImage(file=name)
            factor=max(1,(image.width()+459)//460,(image.height()+259)//260)
            self.image=image.subsample(factor,factor)
            self.gallery.configure(image=self.image,text='',height=0)
            self.gallery_caption.configure(text='Własny obraz • '+Path(name).name)
        except Exception as exc:self.dialogs.showerror('Nie można otworzyć obrazu',str(exc),parent=self.root)

    def show_image(self,delta):
        if self.loading_image:return
        if not self.online_images_approved:
            if not self.dialogs.askyesno('Oficjalne screeny','Pobrać zrzut ekranu z oficjalnego PlayStation Store? To opcjonalne połączenie internetowe.',parent=self.root):return
            self.online_images_approved=True
        self.index=(self.index+delta)%len(SCREEN_URLS);self.loading_image=True
        self.gallery.configure(text='Pobieranie oficjalnego screena…',image='',height=5)
        self.gallery_caption.configure(text='Oficjalne materiały: Lazy Bear Games / tinyBuild')
        def work():
            try:self.events.put(('image',get_screen(self.index)))
            except Exception as exc:self.events.put(('image_error',str(exc)))
        threading.Thread(target=work,daemon=True).start()

    def poll(self):
        if self.closed:return
        for _ in range(150):
            try:typ,data=self.events.get_nowait()
            except queue.Empty:break
            if typ=='inventory':
                self.packages,sha,self.states,dup,errors=data
                self.variant.configure(text=manager.CAT['variants'].get(sha,'NIEZNANA WERSJA DLL'),fg=GOLD if sha in manager.CAT['variants'] else RED)
                self.dup.configure(text='Duplikaty: '+str(dup)+'  |  Błędy skanu: '+str(errors),fg=RED if dup or errors else GREEN)
                previous=self.tree.selection();self.tree.delete(*self.tree.get_children())
                for p in self.packages:
                    label,allowed=self.states[p['id']]
                    tag='ready' if allowed or label.startswith('ZAINSTALOWANY') and 'NIEZGODNY' not in label else 'blocked'
                    self.tree.insert('', 'end',iid=p['id'],values=(p['name'],p['version'],label),tags=(tag,))
                if self.packages:self.tree.selection_set(previous[0] if previous and previous[0] in self.states else self.packages[0]['id'])
                self.select();self.write('SHA-256: '+sha+'\n')
            elif typ=='log':self.write(data)
            elif typ=='error':self.write('BŁĄD: '+data+'\n');self.dialogs.showerror('GK2 Mod Manager',data,parent=self.root)
            elif typ=='notice':self.write(data+'\n')
            elif typ=='manager_release_error':
                self.manager_release=None
                self.update_manager_btn.configure(text='Aktualizacje Managera')
                self.write('Manager: nie udało się sprawdzić aktualizacji: '+data+'\n')
            elif typ=='manager_release':
                self.manager_release=data
                self.update_manager_btn.configure(text='Manager '+data['version']+' — aktualizuj' if data else 'Aktualizacje Managera')
                self.write(('Dostępna wersja Managera: '+data['version'] if data else 'Nie wykryto nowszej wersji Managera.')+'\n')
            elif typ=='manager_updated':
                version,backup=data
                self.write('Zaktualizowano Managera do '+version+' | kopia: '+backup+'\n')
                self.dialogs.showinfo('Aktualizacja zakończona','Manager '+version+' zainstalowany.\nKopia: '+backup+'\nProgram uruchomi się ponownie.',parent=self.root)
                try:
                    import launcher
                    if launcher.start_gui([str(self.game)])!=0:raise RuntimeError('Nie udało się uruchomić nowej wersji.')
                except Exception as exc:
                    self.dialogs.showinfo('Uruchom ręcznie',str(exc)+'\nUruchom ponownie GK2-Mod-Manager.cmd.',parent=self.root)
                self.closed=True;self.root.destroy();return
            elif typ=='done':self.set_busy(False);self.refresh() if data else None
            elif typ=='image':
                self.loading_image=False
                try:
                    self.image=self.tk.PhotoImage(data=data,format='png');self.gallery.configure(image=self.image,text='',height=0)
                except Exception as exc:self.gallery.configure(text='Nie udało się wyświetlić screena. Otwórz galerię.',image='',height=5);self.write(str(exc)+'\n')
            elif typ=='image_error':
                self.loading_image=False;self.gallery.configure(text='Screen niedostępny.\nOtwórz oficjalną galerię poniżej.',image='',height=5);self.write('Podgląd: '+data+'\n')
        self.root.after(70,self.poll)

    def close(self):
        if self.busy:self.dialogs.showinfo('Trwa operacja','Poczekaj na zakończenie instalacji lub skanowania. Nie zamykaj procesu w trakcie zapisu DLL.',parent=self.root);return
        self.closed=True;self.root.destroy()


def main(console_fallback=True):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('game',nargs='?',type=Path);args=p.parse_args()
    try:
        import tkinter as tk
        from tkinter import ttk,messagebox
        root=tk.Tk()
    except Exception as exc:
        if not console_fallback:
            raise RuntimeError('Nie można otworzyć interfejsu Tk: ' + str(exc)) from exc
        print('Nie mozna otworzyc okna:',exc);return menu.main()
    try:
        game=manager.find_game(args.game);packages=menu.load_packages()
        Window(tk,ttk,messagebox,root,game,packages);root.mainloop();return 0
    except Exception as exc:
        messagebox.showerror('GK2 Mod Manager',str(exc),parent=root);root.destroy();return 1

if __name__=='__main__':sys.exit(main())
