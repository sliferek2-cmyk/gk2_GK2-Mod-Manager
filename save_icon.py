"""Read the game's local SaveIcon.png without changing it or using the network."""
from pathlib import Path
import struct

RELATIVE_PATH = Path('GraveyardKeeper2_Data/StreamingAssets/SaveIcon.png')
MAX_BYTES = 16 * 1024 * 1024
MAX_PIXELS = 16 * 1024 * 1024


def load_preview(tk, game, max_width=360, max_height=350):
    path = Path(game) / RELATIVE_PATH
    if path.stat().st_size > MAX_BYTES:
        raise ValueError('SaveIcon.png jest zbyt duzy.')
    with path.open('rb') as stream:
        header = stream.read(24)
    if len(header) != 24 or header[:16] != b'\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR':
        raise ValueError('SaveIcon.png nie jest poprawnym PNG.')
    width, height = struct.unpack('>II', header[16:24])
    if not width or not height or width * height > MAX_PIXELS:
        raise ValueError('Nieprawidlowy rozmiar SaveIcon.png.')
    image = tk.PhotoImage(file=str(path), format='png')
    factor = max(1, (image.width() + max_width - 1) // max_width,
                 (image.height() + max_height - 1) // max_height)
    return image if factor == 1 else image.subsample(factor, factor)
