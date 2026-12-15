"""Image preprocessing for MobileNetV2 - the SINGLE implementation used for both training and inference.

The training script (training/train_mobilenetv2.py) imports this module, so a photo is turned into
exactly the same tensor in Colab as in the API:

1. decode with Pillow, apply EXIF orientation, convert to 3-channel RGB (drops alpha / greyscale)
2. resize to ``input_size x input_size`` with bilinear interpolation (no crop, no padding)
3. float32, scale to [-1, 1] with ``x / 127.5 - 1`` - identical to
   ``tf.keras.applications.mobilenet_v2.preprocess_input``

This module only depends on Pillow and NumPy so it can run without TensorFlow.
"""

from __future__ import annotations

import io

import numpy as np
from PIL import Image, ImageOps

DEFAULT_INPUT_SIZE = 224
PREPROCESSING_ID = "mobilenet_v2"  # recorded in model_config.json; checked when a model is loaded
RESAMPLE = Image.Resampling.BILINEAR


def load_rgb(data: bytes) -> Image.Image:
    img = Image.open(io.BytesIO(data))
    img = ImageOps.exif_transpose(img)
    return img.convert("RGB")


def mobilenet_v2_scale(pixels: np.ndarray) -> np.ndarray:
    """Equivalent of tf.keras.applications.mobilenet_v2.preprocess_input (mode='tf')."""
    return pixels.astype(np.float32) / 127.5 - 1.0


def preprocess_pil(img: Image.Image, input_size: int = DEFAULT_INPUT_SIZE) -> np.ndarray:
    """Return a (input_size, input_size, 3) float32 array in [-1, 1]."""
    img = img.convert("RGB").resize((input_size, input_size), RESAMPLE)
    return mobilenet_v2_scale(np.asarray(img, dtype=np.uint8))


def preprocess_bytes(data: bytes, input_size: int = DEFAULT_INPUT_SIZE) -> np.ndarray:
    """Return a batch of one: shape (1, input_size, input_size, 3)."""
    return preprocess_pil(load_rgb(data), input_size)[np.newaxis, ...]
