"""Upload validation and sanitisation for meal photographs.

Checks: declared type, magic bytes, size, Pillow decode + verify, decompression-bomb limit, dimensions.
The accepted image is re-encoded without metadata, which removes EXIF data such as GPS location.
"""

from __future__ import annotations

import hashlib
import io
import warnings
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import get_settings
from app.core.errors import FileTooLarge, InvalidImage, UnsupportedImageFormat
from app.utils.image_hashing import dhash

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"}
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/jpg", "image/pjpeg", "image/png"}
_MAGIC = {"JPEG": (b"\xff\xd8\xff",), "PNG": (b"\x89PNG\r\n\x1a\n",)}


@dataclass(frozen=True)
class ValidatedImage:
    data: bytes          # sanitised, re-encoded bytes (what gets stored and analysed)
    content_type: str
    extension: str
    width: int
    height: int
    sha256: str
    perceptual_hash: str


def _detect_format(data: bytes) -> str | None:
    for fmt, prefixes in _MAGIC.items():
        if any(data.startswith(p) for p in prefixes):
            return fmt
    return None


def validate_and_sanitize(data: bytes, filename: str | None, content_type: str | None) -> ValidatedImage:
    settings = get_settings()
    if not data:
        raise InvalidImage("The uploaded file is empty.")
    if len(data) > settings.max_upload_bytes:
        raise FileTooLarge(f"Images must be {settings.max_upload_mb:g} MB or smaller.")

    ext = ("." + filename.rsplit(".", 1)[-1].lower()) if filename and "." in filename else ""
    if ext and ext not in ALLOWED_EXTENSIONS:
        raise UnsupportedImageFormat()
    if content_type and content_type.lower() not in ALLOWED_CONTENT_TYPES and content_type != "application/octet-stream":
        raise UnsupportedImageFormat()

    fmt = _detect_format(data)
    if fmt is None:
        raise UnsupportedImageFormat()

    Image.MAX_IMAGE_PIXELS = settings.max_image_pixels
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as probe:
                if probe.format != fmt:
                    raise InvalidImage("The file content does not match an accepted image type.")
                probe.verify()  # structural integrity check
            img = Image.open(io.BytesIO(data))
            img.load()  # full decode (catches truncated files)
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise InvalidImage("The image dimensions are too large.") from exc
    except InvalidImage:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise InvalidImage("The image is damaged or could not be read.") from exc

    img = ImageOps.exif_transpose(img)  # respect camera orientation before discarding EXIF
    if min(img.size) < settings.min_image_dimension:
        raise InvalidImage(f"The image is too small. Use a photo at least "
                           f"{settings.min_image_dimension}x{settings.min_image_dimension} pixels.")
    img = img.convert("RGB")
    max_dim = settings.stored_image_max_dimension
    if max(img.size) > max_dim:
        img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

    out = io.BytesIO()
    img.save(out, format="JPEG", quality=90, optimize=True)  # no exif/icc passed -> metadata stripped
    clean = out.getvalue()
    return ValidatedImage(data=clean, content_type="image/jpeg", extension=".jpg", width=img.width,
                          height=img.height, sha256=hashlib.sha256(clean).hexdigest(), perceptual_hash=dhash(img))
