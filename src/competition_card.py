"""Typography and personalization limits for all keepsakes."""
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from PIL import ImageFont

THEMES = {"forest": "松林邮局", "peach": "蜜桃花园", "night": "星空来信"}
NAME_LIMIT = 16
FONTS = {
    "brand": ("georgiab.ttf", "DejaVuSerif-Bold.ttf"),
    "caption": ("georgiai.ttf", "DejaVuSerif-Italic.ttf"),
    "label": ("arialbd.ttf", "DejaVuSans-Bold.ttf"),
}


@lru_cache(maxsize=5)
def _font_bytes(path):
    # Cache only shipped font data. A fresh FreeType face belongs to each draw.
    return path.read_bytes()


@lru_cache(maxsize=3)
def _source(style):
    # Resolve the fixed system path once per station, never cache a visitor's glyphs.
    windows, linux = FONTS[style]
    for path in (Path("/mnt/c/Windows/Fonts") / windows, Path("C:/Windows/Fonts") / windows,
                 Path("/usr/share/fonts/truetype/dejavu") / linux):
        if path.is_file():
            try:
                data = _font_bytes(path)
                ImageFont.truetype(BytesIO(data), 24)
                return data
            except OSError:
                continue
    return None


def _font(style, size):
    data = _source(style)
    return ImageFont.truetype(BytesIO(data), size) if data else ImageFont.load_default(size=size)


def _east_asian_font(size):
    # Prefer the host's fonts under WSL. No font files ship in the card.
    for filename in ("/mnt/c/Windows/Fonts/simkai.ttf", "C:/Windows/Fonts/simkai.ttf",
                     "/mnt/c/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/msyh.ttc",
                     "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
                     "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
                     "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"):
        if Path(filename).is_file():
            try:
                return ImageFont.truetype(filename, size)
            except OSError:
                continue
    return None


def _supports(face, text):
    # Unsupported code points share the font's missing glyph.
    probe = face.font_variant(size=24)
    missing = bytes(probe.getmask("\U0010ffff"))
    return all(bytes(probe.getmask(c)) != missing for c in text if not c.isascii())
