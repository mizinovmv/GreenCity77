"""Cyrillic typography shared by the procedural coastal signs."""

from functools import lru_cache

from PIL import ImageFont


@lru_cache(maxsize=64)
def face(size, serif=False):
    name = 'DejaVuSerif-Bold.ttf' if serif else 'DejaVuSans-Bold.ttf'
    return ImageFont.truetype(name, size)


def fit(text, width, height, max_size, *, serif=False):
    """Fit the actual Cyrillic ink bounds inside the reserved sign area."""
    low, high = 1, max_size
    while low < high:
        size = (low + high + 1) // 2
        x0, y0, x1, y1 = face(size, serif).getbbox(text)
        if x1 - x0 <= width and y1 - y0 <= height:
            low = size
        else:
            high = size - 1
    return face(low, serif)


def draw_centered(draw, center, text, *, font, fill, stroke_width=0):
    """Center the visible glyphs, including accents and Cyrillic descenders."""
    x0, y0, x1, y1 = font.getbbox(text)
    x, y = center
    draw.text((x - (x0 + x1) / 2, y - (y0 + y1) / 2), text,
              font=font, fill=fill, stroke_width=stroke_width)
