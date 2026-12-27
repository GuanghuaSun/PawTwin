"""Shared field of view for gallery and query images."""

from PIL import Image


def center_crop(image: Image.Image) -> Image.Image:
    """Keep the original HSV baseline's integer rounding on each edge."""
    w, h = image.size
    dx, dy = w // 10, h // 10
    return image.crop((dx, dy, w - dx, h - dy))
