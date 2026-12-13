"""Exercise the read-only Manager branding panel with real Tk widgets."""
from pathlib import Path
import tempfile
import tkinter as tk
import unittest
from unittest.mock import Mock, patch

import gui
import manager_logo


class LogoPanelTests(unittest.TestCase):
    def setUp(self):
        """Create an isolated panel without a game or network access."""
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(self.root.destroy)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.manager_root = Path(directory.name)
        self.panel = tk.Frame(self.root)
        self.panel.pack(fill='both', expand=True)
        self.window = gui.Window.__new__(gui.Window)
        self.window.tk = tk
        self.window.write = Mock()
        self.window.build_logo_panel(self.panel)

    def load_logo(self):
        """Load the logo from the isolated Manager location."""
        with patch.object(gui, 'ROOT', self.manager_root):
            self.window.load_default_image()
        self.root.update_idletasks()

    def test_only_three_labels_and_no_gallery_controls(self):
        """No buttons, arrows, dialog controls or empty control rows remain."""
        children = self.panel.winfo_children()
        self.assertEqual(len(children), 3)
        self.assertTrue(all(isinstance(widget, tk.Label) for widget in children))
        self.assertEqual(children[0]['text'], 'ŚWIAT GRAVEYARD KEEPER 2')
        self.assertEqual(self.window.gallery_caption['text'], 'Logo Managera • wbudowane')

    def test_logo_uses_available_space_and_remains_visible(self):
        """The logo stays proportional and the freed area expands with the panel."""
        self.load_logo()
        heights = []
        for geometry in ('405x240', '470x430', '600x580'):
            with self.subTest(geometry=geometry):
                self.root.geometry(geometry)
                self.root.update()
                image = self.window.image
                self.assertEqual((image.width(), image.height()), (360, 120))
                self.assertEqual(self.window.gallery['image'], str(image))
                self.assertTrue(self.window.gallery_caption.winfo_ismapped())
                self.assertGreaterEqual(self.window.gallery.winfo_width(), image.width())
                self.assertGreaterEqual(self.window.gallery.winfo_height(), image.height())
                heights.append(self.window.gallery.winfo_height())
        self.assertEqual(heights, sorted(set(heights)))
        self.assertEqual(list(self.manager_root.iterdir()), [])

    def test_existing_custom_logo_is_preserved(self):
        """Hiding the custom-image button does not delete a saved override."""
        path = self.manager_root / manager_logo.LOGO_NAME
        image = tk.PhotoImage(width=300, height=100)
        image.put('#123456', to=(0, 0, 300, 100))
        image.write(str(path), format='png')
        original = path.read_bytes()
        self.load_logo()
        self.assertEqual(self.window.gallery_caption['text'], 'Logo Managera • własny PNG')
        self.assertEqual(self.window.image.get(0, 0), (18, 52, 86))
        self.assertEqual(path.read_bytes(), original)

    def test_failed_logo_load_shows_error_without_controls(self):
        """A failed decode leaves an informative, noninteractive panel."""
        with patch.object(manager_logo, 'load_default_preview', side_effect=ValueError('bad PNG')):
            self.load_logo()
        self.assertIsNone(self.window.image)
        self.assertEqual(self.window.gallery_caption['text'], 'Logo niedostępne')
        self.assertEqual(len(self.panel.winfo_children()), 3)
        self.window.write.assert_called_once()


if __name__ == '__main__':
    unittest.main()
