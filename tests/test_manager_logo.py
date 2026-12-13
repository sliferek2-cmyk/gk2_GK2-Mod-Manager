"""Tests for the persistent local logo and its actual Tk decoding."""
import base64
import hashlib
import struct
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

import manager_logo
from manager_logo_asset import DEFAULT_PNG_BASE64


class ManagerLogoTests(unittest.TestCase):
    def setUp(self):
        """Create an isolated Manager directory and PNG source path."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root_dir = Path(temp.name)
        self.source = self.root_dir / 'source.png'
        self.target = self.root_dir / manager_logo.LOGO_NAME

    def real_tk(self):
        """Return a real Tk root or skip only if a display is unavailable."""
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(self.destroy_tk, root)
        self.tk_root = root
        root.withdraw()
        return root

    @staticmethod
    def destroy_tk(root):
        """Clean up Tk even when a test has already closed it."""
        try:
            root.destroy()
        except tk.TclError:
            pass

    def png(self):
        """Write a deterministic 720x240 PNG for real decoder tests."""
        self.real_tk()
        original = tk.PhotoImage(width=720, height=240)
        original.put('#123456', to=(0, 0, 720, 240))
        original.write(str(self.source), format='png')
        return self.source.read_bytes()

    def test_read_missing_invalid_and_oversized(self):
        """Reject absent, malformed, oversized and zero-dimension PNGs."""
        with self.assertRaises(FileNotFoundError):
            manager_logo.read_png(self.source)
        for data in (b'not PNG', manager_logo.PNG_HEADER + struct.pack('>II', 0, 1),
                     manager_logo.PNG_HEADER + struct.pack('>II', 100000, 100000)):
            self.source.write_bytes(data)
            with self.assertRaises(ValueError):
                manager_logo.read_png(self.source)
        self.source.write_bytes(b'x' * 33)
        with patch.object(manager_logo, 'MAX_BYTES', 32):
            with self.assertRaises(ValueError):
                manager_logo.read_png(self.source)

    def test_preview_and_round_trip(self):
        """Store exact bytes; reopen from a fresh Tk root like an app restart."""
        data = self.png()
        image = manager_logo.store_logo(tk, self.source, self.root_dir)
        self.assertEqual((image.width(), image.height()), (360, 120))
        self.assertEqual(image.get(0, 0), (18, 52, 86))
        self.assertEqual(self.target.read_bytes(), data)
        self.assertEqual(self.source.read_bytes(), data)
        self.source.unlink()
        self.tk_root.destroy()
        self.real_tk()
        loaded = manager_logo.load_preview(tk, self.root_dir)
        self.assertEqual((loaded.width(), loaded.height()), (360, 120))
        self.assertEqual(loaded.get(0, 0), (18, 52, 86))
        self.assertEqual(manager_logo.read_png(self.target), data)

    def test_failed_decode_keeps_previous_logo(self):
        """A truncated PNG with valid dimensions must not replace the logo."""
        data = self.png()
        manager_logo.store_logo(tk, self.source, self.root_dir)
        self.source.write_bytes(data[:24])
        with self.assertRaises(tk.TclError):
            manager_logo.store_logo(tk, self.source, self.root_dir)
        self.assertEqual(self.target.read_bytes(), data)

    def test_failed_replace_keeps_previous_logo_and_cleans_temp(self):
        """A failed atomic replacement must preserve the prior file."""
        data = self.png()
        manager_logo.store_logo(tk, self.source, self.root_dir)
        with patch.object(manager_logo.os, 'replace', side_effect=OSError('blocked')):
            with self.assertRaises(OSError):
                manager_logo.store_logo(tk, self.source, self.root_dir)
        self.assertEqual(self.target.read_bytes(), data)
        self.assertEqual(list(self.root_dir.glob('.manager-logo-*.tmp')), [])


    def test_bundled_asset_bytes(self):
        """Verify the generated artwork, dimensions and exact PNG digest."""
        data = base64.b64decode(DEFAULT_PNG_BASE64, validate=True)
        self.assertEqual(data[:16], manager_logo.PNG_HEADER)
        self.assertEqual(struct.unpack('>II', data[16:24]), (720, 240))
        self.assertEqual(hashlib.sha256(data).hexdigest(),
                         'c982e2af5b344a7e8af538490567637e306bbab238fb8e698d9953248c327f1c')

    def test_builtin_preview_without_game_or_local_file(self):
        """Decode the bundled artwork using real Tk without filesystem writes."""
        self.real_tk()
        image = manager_logo.load_builtin_preview(tk)
        self.assertEqual((image.width(), image.height()), (360, 120))
        preferred, custom = manager_logo.load_default_preview(tk, self.root_dir)
        self.assertFalse(custom)
        self.assertEqual(preferred.get(180, 60), image.get(180, 60))
        self.assertEqual(list(self.root_dir.iterdir()), [])

    def test_default_preview_preserves_custom_override(self):
        """Keep a consciously saved user logo instead of silently replacing it."""
        data = self.png()
        manager_logo.store_logo(tk, self.source, self.root_dir)
        image, custom = manager_logo.load_default_preview(tk, self.root_dir)
        self.assertTrue(custom)
        self.assertEqual(image.get(0, 0), (18, 52, 86))
        self.assertEqual(self.target.read_bytes(), data)

    def test_corrupt_custom_falls_back_to_builtin(self):
        """An invalid custom PNG must not prevent startup or be overwritten."""
        data = self.png()[:24]
        self.target.write_bytes(data)
        image, custom = manager_logo.load_default_preview(tk, self.root_dir)
        self.assertFalse(custom)
        self.assertEqual((image.width(), image.height()), (360, 120))
        self.assertEqual(self.target.read_bytes(), data)


if __name__ == '__main__':
    unittest.main()
