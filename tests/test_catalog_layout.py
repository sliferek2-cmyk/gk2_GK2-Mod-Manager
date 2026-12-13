"""Real Tk layout checks without network access or a game installation."""
from pathlib import Path
import tempfile
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

import gui
import menu


class CatalogLayoutTests(unittest.TestCase):
    def make_window(self, dpi=96):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        root.tk.call('tk', 'scaling', dpi / 72)
        packages = menu.load_packages(menu.CATALOG)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.manager_root = Path(temp.name)
        with patch.object(gui, 'ROOT', self.manager_root), patch.object(gui.Window, 'refresh'), \
                patch.object(root, 'after'):
            window = gui.Window(tk, ttk, None, root, Path('GK2'), packages)
        window.variant.configure(text='QuickSave v2 + Water Fix (GK2 Fixes)')
        window.dup.configure(text='Duplikaty: 0  |  Błędy skanu: 0')
        for package in packages:
            key = package['id']
            window.states[key] = ('DOSTĘPNY', True)
            window.tree.insert('', 'end', iid=key, values=(package['name'], package['version'], 'DOSTĘPNY'))
        return window

    def select(self, window, key):
        window.tree.selection_set(key)
        window.root.update()
        window.tree.see(key)
        window.root.update_idletasks()
        self.assertEqual(window.selected['id'], key)

    def actions(self, window):
        buttons = (window.install_btn, window.repo_btn, window.upgrade_all_btn)
        for button in buttons + (window.sync_btn, window.refresh_btn, window.launch_btn):
            self.assertTrue(button.winfo_ismapped(), button['text'])
            self.assertEqual(button.winfo_height(), button.winfo_reqheight(), button['text'])
            self.assertGreaterEqual(button.winfo_width(), button.winfo_reqwidth(), button['text'])
        self.assertLess(window.install_btn.winfo_rooty() + window.install_btn.winfo_height(),
                        window.upgrade_all_btn.winfo_rooty())
        self.assertLess(window.upgrade_all_btn.winfo_rooty() + window.upgrade_all_btn.winfo_height(),
                        window.report_btn.winfo_rooty())
        return [(b.winfo_rootx(), b.winfo_rooty(), b.winfo_width(), b.winfo_height()) for b in buttons]

    def test_short_long_and_installed_mod_keep_the_same_buttons(self):
        window = self.make_window()
        for geometry in ('1190x850', '1000x740', '1440x960'):
            with self.subTest(geometry=geometry):
                window.root.geometry(geometry)
                self.select(window, 'quicksave')
                expected = self.actions(window)
                for status, allowed in [('DOSTĘPNY', True), ('ZAINSTALOWANY', False),
                                        (menu.UPGRADE_PREFIX + '0.3.0 -> 0.4.0', True)]:
                    window.states['zombie-engineer'] = (status, allowed)
                    self.select(window, 'zombie-engineer')
                    self.assertEqual(self.actions(window), expected)
                    self.assertEqual(str(window.install_btn['state']), 'normal' if allowed else 'disabled')

    def test_long_description_scroll_and_selection_reset(self):
        window = self.make_window()
        window.root.geometry('1000x740')
        long_text = 'Opis z polskimi znakami ąęść. ' * 200 + 'Koniec.'
        next(p for p in window.packages if p['id'] == 'zombie-engineer')['description'] = long_text
        self.select(window, 'quicksave')
        expected = self.actions(window)
        self.select(window, 'zombie-engineer')
        self.assertEqual(self.actions(window), expected)
        text = window.description
        self.assertEqual(str(text['state']), 'disabled')
        self.assertEqual(text.get('1.0', 'end-1c'), long_text)
        # Tk measures wrapped lines asynchronously, especially in Tk 9.
        text.tk.call(str(text), 'sync')
        self.assertLess(text.yview()[1], 1)
        text.yview_moveto(1)
        window.root.update_idletasks()
        self.assertGreater(text.yview()[0], 0)
        self.assertAlmostEqual(text.yview()[1], 1)
        self.select(window, 'quicksave')
        self.assertEqual(text.get('1.0', 'end-1c'), window.selected['description'])
        self.assertEqual(text.yview()[0], 0)

    def test_minimum_window_with_large_fonts_keeps_list_and_actions(self):
        window = self.make_window(dpi=144)
        window.root.geometry('1000x740')
        self.select(window, 'zombie-engineer')
        self.actions(window)
        self.assertTrue(window.tree.bbox('zombie-engineer'))
        self.assertIsNotNone(window.description.dlineinfo('1.0'))

    def test_bundled_logo_at_start_without_game(self):
        """The real window starts with its bundled logo and restores it without game files."""
        window = self.make_window()
        self.assertEqual((window.image.width(), window.image.height()), (360, 120))
        self.assertEqual(window.gallery_caption['text'], 'Logo Managera • wbudowane')
        self.assertFalse(hasattr(window, 'load_save_icon'))
        self.assertEqual(list(self.manager_root.iterdir()), [])
        window.gallery.configure(image='', text='Temporary preview', height=5)
        with patch.object(gui, 'ROOT', self.manager_root):
            window.load_default_image()
        self.assertEqual((window.image.width(), window.image.height()), (360, 120))
        self.assertEqual(window.gallery_caption['text'], 'Logo Managera • wbudowane')
        self.assertEqual(window.gallery['text'], '')
        self.assertEqual(list(self.manager_root.iterdir()), [])
