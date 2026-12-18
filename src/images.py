from dataclasses import dataclass, field
from typing import List
import numpy as np
from PIL import Image, ImageOps
# ---
def require_images():
    if Image is None or np is None:
        raise ValueError("Install image support with py -m pip install numpy Pillow")


def rgba(path):
    require_images()
    with Image.open(path) as src:
        if getattr(src, "n_frames", 1) != 1:
            raise ValueError(f"Export a single frame or layer from {path}")
        if src.mode in ("I", "F") or src.mode.startswith("I;16"):
            raise ValueError("Convert high-precision data to 8-bit channels before cooking")
        return ImageOps.exif_transpose(src).convert("RGBA")


def checked_image(image):
    raw = serialize(image)
    if parse(raw) != image:
        raise ValueError("Image readback differs from the encoded data")
    print(f"{image.width} x {image.height}, format {image.fmt}, {len(image.mips)} image records")
    return raw
