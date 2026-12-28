"""Showing an uploaded file on screen.

Browsers show PDFs and most photos as they are, but not iPhone photos (HEIC) or scans
saved as TIFF or BMP. Those are turned into a JPEG for the screen; the file itself is
never changed.
"""
import io
from typing import Optional

from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

register_heif_opener()

SHOWN_AS_IS = {"application/pdf", "image/jpeg", "image/png", "image/gif", "image/webp", "image/avif"}
MAX_EDGE = 2600


def as_jpeg(path: str) -> Optional[bytes]:
    """The picture (the first page of a TIFF) as a JPEG, or None if it can't be opened."""
    try:
        with Image.open(path) as picture:
            upright = ImageOps.exif_transpose(picture).convert("RGB")
            upright.thumbnail((MAX_EDGE, MAX_EDGE))
            out = io.BytesIO()
            upright.save(out, "JPEG", quality=88)
            return out.getvalue()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return None
