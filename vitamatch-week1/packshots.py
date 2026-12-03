"""Branded packshot tiles for deal cards when retailer CDN images are missing.

Generates calm mint/white product cards (PNG data URIs) — never a lone letter glyph.
"""

from __future__ import annotations

import base64
import hashlib
import io
import re
from functools import lru_cache
from typing import Any


def _clean(text: str | None, limit: int = 28) -> str:
    value = re.sub(r"\s+", " ", (text or "").strip())
    if len(value) > limit:
        value = value[: limit - 1].rstrip() + "…"
    return value


def _palette(nutrient: str | None) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    blob = (nutrient or "").lower()
    table = {
        "iron": ((122, 62, 62), (90, 40, 40)),
        "magnesium": ((47, 93, 80), (27, 58, 50)),
        "vitamin d": ((196, 163, 90), (139, 105, 20)),
        "vitamin c": ((224, 122, 95), (196, 92, 62)),
        "b12": ((107, 78, 155), (74, 50, 114)),
        "omega": ((30, 58, 95), (15, 39, 68)),
        "coq10": ((184, 107, 60), (140, 74, 36)),
        "zinc": ((91, 107, 122), (61, 74, 87)),
        "calcium": ((168, 181, 196), (126, 140, 155)),
        "probiotic": ((63, 94, 74), (42, 64, 51)),
    }
    for key, colors in table.items():
        if key in blob:
            return colors
    return ((15, 118, 110), (13, 148, 136))


@lru_cache(maxsize=512)
def packshot_png_data_uri(
    brand: str,
    product_name: str,
    nutrient: str = "",
) -> str:
    """Return a loadable PNG data URI — brand + product on a soft mint tile."""
    from PIL import Image, ImageDraw, ImageFont

    brand_t = _clean(brand or "VitaMatch", 18)
    product_t = _clean(product_name or nutrient or "Supplement", 32)
    accent, deep = _palette(nutrient or product_name)

    img = Image.new("RGB", (640, 640), (243, 250, 246))
    draw = ImageDraw.Draw(img)

    # Soft atmosphere wash
    for y in range(640):
        t = y / 639
        r = int(243 + (236 - 243) * t)
        g = int(250 + (253 - 250) * t)
        b = int(246 + (245 - 246) * t)
        draw.line([(0, y), (640, y)], fill=(r, g, b))

    # Outer mint frame
    draw.rounded_rectangle((48, 48, 592, 592), radius=40, fill=(255, 255, 255))
    draw.rounded_rectangle((48, 48, 592, 592), radius=40, outline=(204, 251, 241), width=3)

    # Bottle body (no letter glyph)
    cx = 320
    neck_top, neck_bot = 110, 170
    body_top, body_bot = 170, 420
    draw.rounded_rectangle(
        (cx - 38, neck_top, cx + 38, neck_bot),
        radius=10,
        fill=deep,
    )
    draw.rounded_rectangle(
        (cx - 90, body_top, cx + 90, body_bot),
        radius=36,
        fill=accent,
    )
    # Cap
    draw.rounded_rectangle(
        (cx - 48, 88, cx + 48, 118),
        radius=8,
        fill=(15, 23, 42),
    )
    # Label band on bottle
    draw.rounded_rectangle(
        (cx - 72, 240, cx + 72, 340),
        radius=12,
        fill=(255, 255, 255),
    )
    draw.rectangle((cx - 56, 268, cx + 56, 274), fill=accent)

    try:
        font_brand = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 36
        )
        font_prod = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 26
        )
        font_small = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18
        )
    except OSError:
        font_brand = ImageFont.load_default()
        font_prod = font_brand
        font_small = font_brand

    def _center_text(text: str, y: int, font: Any, fill: tuple[int, int, int]) -> None:
        bbox = draw.textbbox((0, 0), text, font=font)
        w = bbox[2] - bbox[0]
        draw.text(((640 - w) / 2, y), text, font=font, fill=fill)

    _center_text(brand_t, 450, font_brand, (15, 118, 110))
    # Wrap product onto up to two lines
    words = product_t.split()
    line1, line2 = product_t, ""
    if len(product_t) > 22 and len(words) > 1:
        mid = max(1, len(words) // 2)
        line1 = " ".join(words[:mid])
        line2 = " ".join(words[mid:])
    _center_text(line1, 500, font_prod, (15, 23, 42))
    if line2:
        _center_text(line2, 534, font_prod, (15, 23, 42))
    _center_text("VitaMatch", 575, font_small, (100, 116, 139))

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def packshot_cache_key(brand: str | None, product: str | None, nutrient: str | None) -> str:
    blob = f"{brand or ''}|{product or ''}|{nutrient or ''}".lower()
    return hashlib.sha1(blob.encode("utf-8")).hexdigest()[:16]
