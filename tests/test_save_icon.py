import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import Mock
import save_icon


class SaveIconTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.game = Path(self.temp.name) / 'GOG Games' / 'Graveyard Keeper 2'
        self.path = self.game / save_icon.RELATIVE_PATH
        self.path.parent.mkdir(parents=True)

    def test_exact_path_and_missing_file(self):
        widget = Mock()
        with self.assertRaises(FileNotFoundError):
            save_icon.load_preview(widget, self.game)
        widget.PhotoImage.assert_not_called()

    def test_invalid_png(self):
        self.path.write_bytes(b'not a png')
        widget = Mock()
        with self.assertRaises(ValueError):
            save_icon.load_preview(widget, self.game)
        widget.PhotoImage.assert_not_called()

    def test_real_tk_preserves_image(self):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        root.withdraw()
        original = tk.PhotoImage(width=720, height=400)
        original.put('#123456', to=(0, 0, 720, 400))
        original.write(str(self.path), format='png')
        before = self.path.read_bytes()
        shown = save_icon.load_preview(tk, self.game)
        self.assertEqual((shown.width(), shown.height()), (360, 200))
        self.assertEqual(shown.get(0, 0), (18, 52, 86))
        self.assertEqual(self.path.read_bytes(), before)


if __name__ == '__main__':
    unittest.main()
