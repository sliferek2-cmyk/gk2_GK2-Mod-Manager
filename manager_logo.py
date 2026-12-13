"""Bundled and optional local Manager logos, without accessing game files."""
import base64
import os
from pathlib import Path
import struct
import tempfile

from manager_logo_asset import DEFAULT_PNG_BASE64

LOGO_NAME = 'manager-logo.png'
MAX_BYTES = 16 * 1024 * 1024
MAX_PIXELS = 16 * 1024 * 1024
PNG_HEADER = b'\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR'


def read_png(path):
    """Read a bounded PNG and reject invalid or oversized dimensions."""
    with Path(path).open('rb') as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError('Plik logo jest zbyt duzy.')
    if len(data) < 24 or data[:16] != PNG_HEADER:
        raise ValueError('Logo musi byc poprawnym PNG.')
    width, height = struct.unpack('>II', data[16:24])
    if not width or not height or width * height > MAX_PIXELS:
        raise ValueError('Nieprawidlowy rozmiar logo.')
    return data


def preview(tk, data, max_width=365, max_height=350):
    """Decode the PNG with Tk and preserve its aspect ratio."""
    image = tk.PhotoImage(data=base64.b64encode(data), format='png')
    factor = max(1, (image.width() + max_width - 1) // max_width,
                 (image.height() + max_height - 1) // max_height)
    return image if factor == 1 else image.subsample(factor, factor)


def load_preview(tk, root):
    """Load the local logo next to the Manager, not from the game."""
    return preview(tk, read_png(Path(root) / LOGO_NAME))



def load_builtin_preview(tk):
    """Decode the bundled PNG from the verified Manager update package."""
    return preview(tk, base64.b64decode(DEFAULT_PNG_BASE64, validate=True))


def load_default_preview(tk, root):
    """Prefer a deliberately saved local override, otherwise the bundled logo."""
    try:
        return load_preview(tk, root), True
    except (OSError, ValueError, tk.TclError):
        return load_builtin_preview(tk), False


def store_logo(tk, source, root):
    """Validate/decode before atomically saving original bytes; return preview."""
    data = read_png(source)
    image = preview(tk, data)
    target = Path(root) / LOGO_NAME
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=target.parent, prefix='.manager-logo-',
                                         suffix='.tmp', delete=False) as stream:
            temp = Path(stream.name)
            stream.write(data)
        os.replace(temp, target)
    finally:
        if temp is not None and temp.exists():
            temp.unlink()
    return image
