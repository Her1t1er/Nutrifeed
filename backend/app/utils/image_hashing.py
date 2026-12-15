"""Perceptual hashing and simple quality metrics (NumPy + Pillow; no OpenCV needed)."""

from __future__ import annotations

import numpy as np
from PIL import Image


def dhash(img: Image.Image, size: int = 8) -> str:
    """64-bit difference hash, as 16 hex characters. Near-duplicate photos have a small Hamming distance."""
    gray = img.convert("L").resize((size + 1, size), Image.Resampling.LANCZOS)
    px = np.asarray(gray, dtype=np.int16)
    bits = (px[:, 1:] > px[:, :-1]).flatten()
    value = 0
    for b in bits:
        value = (value << 1) | int(b)
    return f"{value:016x}"


def hamming(a: str, b: str) -> int:
    return (int(a, 16) ^ int(b, 16)).bit_count()


def quality_metrics(img: Image.Image) -> dict[str, float]:
    """Brightness (mean grey 0-255) and sharpness (variance of a Laplacian) on a 512px-max copy."""
    gray = img.convert("L")
    gray.thumbnail((512, 512))
    a = np.asarray(gray, dtype=np.float64)
    lap = (-4 * a[1:-1, 1:-1] + a[:-2, 1:-1] + a[2:, 1:-1] + a[1:-1, :-2] + a[1:-1, 2:])
    return {"brightness": round(float(a.mean()), 2), "sharpness": round(float(lap.var()), 2),
            "width": float(img.width), "height": float(img.height)}
