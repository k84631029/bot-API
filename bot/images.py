"""Game pictures the owner uploads: made small before they are stored.

Any PNG, JPEG or WebP up to UPLOAD_MAX is turned the right way up (phone
photos), shrunk to fit MAX_SIZE, saved as WebP and stripped of everything but
the pixels (no location, no camera details). A picture with absurd dimensions
is refused before it is decoded, so a tiny file can't exhaust the server.
"""
from __future__ import annotations

import io
import warnings

UPLOAD_MAX = 8 * 1024 * 1024
MAX_SIZE = (600, 800)  # the cards are 3:4; this is sharp on any screen
LOGO_SIZE = (900, 300)  # the store's logo: wide, about 44px tall in the header, sharp at 3x
BANNER_SIZE = (1600, 800)  # the home page's offers: 2:1, sharp across a wide screen
MAX_PIXELS = 40_000_000  # the owner's; a customer's picture has its own, lower one (manualpay.PROOF_PIXELS)
QUALITY = 82
FORMATS = ("PNG", "JPEG", "WEBP")  # the only readers Pillow may use: the rest are never reached


class BadImage(ValueError):
    pass


def compress(data: bytes, max_size: tuple[int, int] = MAX_SIZE, trim: bool = False, quality: int = QUALITY,
             kind: str = "WEBP", max_pixels: int = MAX_PIXELS) -> bytes:
    """WebP bytes (or kind="JPEG", for Telegram), or BadImage with the reason in Arabic. trim: cut the
    see-through margins. max_pixels: opening takes memory by the dimensions, not by the file's size."""
    from PIL import Image, ImageOps, UnidentifiedImageError

    if len(data) > UPLOAD_MAX:
        raise BadImage(f"الصورة كبيرة. أقصى حجم {UPLOAD_MAX // (1024 * 1024)} ميجا.")
    try:
        with warnings.catch_warnings():  # we refuse big pictures ourselves, just below
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data), formats=FORMATS) as probe:
                if probe.format not in FORMATS:
                    raise BadImage("الصورة لازم تكون PNG أو JPG أو WebP.")
                width, height = probe.size
        if width * height > max_pixels or not width or not height:
            raise BadImage("أبعاد الصورة كبيرة جداً.")
        with Image.open(io.BytesIO(data), formats=FORMATS) as image:
            image.seek(0)  # an animated picture: its first frame
            image = ImageOps.exif_transpose(image)
            image = image.convert("RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB")
            if trim and image.mode == "RGBA":
                box = image.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
                if box:
                    image = image.crop(box)
            image.thumbnail(max_size, Image.Resampling.LANCZOS)
            out = io.BytesIO()
            if kind == "JPEG":
                image.convert("RGB").save(out, "JPEG", quality=quality)
            else:
                image.save(out, "WEBP", quality=quality, method=6)  # no exif/icc passed on: stripped
            return out.getvalue()
    except BadImage:
        raise
    except Image.DecompressionBombError:
        raise BadImage("أبعاد الصورة كبيرة جداً.") from None
    except (UnidentifiedImageError, OSError, ValueError):
        raise BadImage("ما قدرت أقرأ الصورة. جرّب صورة PNG أو JPG ثانية.") from None
