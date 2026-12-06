"""Decode sanitized source PNGs using the gray64-v1 pixel contract."""

import io

import numpy as np
from PIL import Image


def canonical_pixels(source_png: bytes) -> np.ndarray:
    if not source_png or len(source_png) > 16 * 1024 * 1024:
        raise ValueError("Missing or oversized source PNG")
    with Image.open(io.BytesIO(source_png)) as image:
        if image.format != "PNG" or image.mode not in {"L", "RGB"} or getattr(image, "n_frames", 1) != 1:
            raise ValueError("Expected sanitized single-frame L/RGB PNG")
        if min(image.size) < 64 or max(image.size) > 2048:
            raise ValueError("Unsupported source dimensions")
        if image.info.get("icc_profile") or image.getexif():
            raise ValueError("Source must be sanitized of color profiles and EXIF")
        image = image.convert("L")
        if image.size != (64, 64):
            image = image.resize((64, 64), Image.Resampling.BILINEAR)
        return np.array(image, dtype=np.uint8)
