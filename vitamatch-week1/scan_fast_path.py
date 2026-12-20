"""Fast bottle-scan path: compress, 24h TTL cache, AUST L / keyword catalog match.

Designed so a cache hit or high-confidence catalog match can skip a second
Vision/LLM call and return a 4-block result immediately.
"""

from __future__ import annotations

import hashlib
import io
import re
import time
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image

# TTL 24h in-memory cache (process lifetime; ~0.01s hits).
_SCAN_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}
_CACHE_TTL_SEC = 60 * 60 * 24

AUST_L_RE = re.compile(r"\bAUST\s*L\s*(\d{5,7})\b", re.IGNORECASE)
# Also accept AUST L with optional punctuation and AUST R digits.
_AUST_L_LOOSE_RE = re.compile(r"\bAUST\s*[LR]\s*[:#.]?\s*(\d{4,8})\b", re.IGNORECASE)

FAST_MATCH_MIN_CONF = 0.75

# Label aliases so PROBIOTICS+ / IMMUNE DEFENCE resolve to probiotic SKUs.
_TOKEN_ALIASES: Dict[str, Tuple[str, ...]] = {
    "probiotics": ("probiotic", "probiotics", "lactobacillus", "bifidobacterium", "bifido"),
    "probiotic": ("probiotic", "probiotics", "lactobacillus", "bifidobacterium", "bifido"),
    "lactobacillus": ("probiotic", "lactobacillus"),
    "bifidobacterium": ("probiotic", "bifidobacterium", "bifido"),
    "bifido": ("probiotic", "bifidobacterium"),
    "defence": ("defence", "defense", "immune"),
    "defense": ("defence", "defense", "immune"),
    "immune": ("immune", "defence", "defense"),
}


# Phrase aliases so a crushed label still lands on the Blackmores probiotic SKU.
BLACKMORES_PROBIOTIC_ALIASES: Tuple[str, ...] = (
    "probiotics+ immune defence",
    "probiotics immune defence",
    "probiotics+ immune defense",
    "probiotics immune defense",
    "probiotics+ daily health",
    "blackmores probiotics",
    "blackmores probiotic",
)


def expand_scan_tokens(text: str, *, as_sku: bool = False) -> set[str]:
    raw = set(re.findall(r"[a-z0-9]{2,}", (text or "").lower().replace("+", " ")))
    out = set(raw)
    blob = (text or "").lower()
    probiotic_hit = (
        "probiotic" in blob
        or "lactobacillus" in blob
        or "bifido" in blob
        or any(alias.replace("+", " ") in blob.replace("+", " ") for alias in BLACKMORES_PROBIOTIC_ALIASES)
    )
    if probiotic_hit:
        out.update({"probiotic", "probiotics", "lactobacillus", "bifidobacterium", "bifido"})
    if as_sku:
        # SKU side: only fold probiotic spellings. Do not map every "Immune" SKU onto Defence.
        return out
    for tok in raw:
        out.update(_TOKEN_ALIASES.get(tok, ()))
    if "immune" in blob and ("defence" in blob or "defense" in blob or probiotic_hit):
        out.update({"immune", "defence", "defense"})
        if probiotic_hit or "defence" in blob or "defense" in blob:
            out.update({"probiotic", "probiotics"})
    return out


def label_agrees_with_sku(ocr_text: str, row: Dict[str, Any]) -> bool:
    """Hard gate: OCR brand and distinctive product tokens must appear on the SKU."""
    text_low = (ocr_text or "").lower()
    if not text_low.strip():
        return False
    generic_only = set(re.findall(r"[a-z0-9]{2,}", text_low)) <= {
        "unknown",
        "supplement",
        "bottle",
        "jpg",
        "jpeg",
        "png",
        "image",
        "photo",
    }
    if generic_only:
        return False
    brand = str(row.get("brand") or "").strip().lower()
    title = " ".join(
        str(row.get(k) or "")
        for k in ("title", "name", "product_name", "raw_title", "main_ingredient", "nutrient")
    ).lower()
    nutrients = " ".join(str(x).lower() for x in (row.get("nutrients") or []))
    sku_blob = f"{brand} {title} {nutrients} {row.get('health_tags') or ''}".lower()
    known_brands = (
        "blackmores",
        "swisse",
        "cenovis",
        "nature's own",
        "natures own",
        "inner health",
        "life space",
        "life-space",
        "ostelin",
        "wagner",
    )
    ocr_brands = [b for b in known_brands if b in text_low]
    if brand and brand not in {"unknown", "supplement"}:
        brand_on_label = brand in text_low or brand.replace("'", "") in text_low.replace("'", "")
        if ocr_brands and not brand_on_label:
            # Label named a brand — never lock a different brand's SKU.
            return False
        if not brand_on_label and ocr_brands:
            return False
    ocr_tokens = expand_scan_tokens(text_low)
    sku_tokens = expand_scan_tokens(sku_blob, as_sku=True)
    sku_blob_plus = sku_blob.replace("+", " ")
    ocr_plus = text_low.replace("+", " ")
    # Phrase alias: Blackmores Probiotics+ Immune Defence must not land on Vitamin D3 Immune.
    if any(alias.replace("+", " ") in ocr_plus for alias in BLACKMORES_PROBIOTIC_ALIASES):
        if "probiotic" not in sku_blob_plus and "lactobacillus" not in sku_blob_plus:
            return False
        if "immune" in ocr_plus or "defence" in ocr_plus or "defense" in ocr_plus:
            if "immune" not in sku_blob_plus and "defence" not in sku_blob_plus and "defense" not in sku_blob_plus:
                return False
    distinctive = {
        t
        for t in ocr_tokens
        if t
        not in {
            "the",
            "and",
            "with",
            "for",
            "capsules",
            "tablets",
            "bottle",
            "jpg",
            "jpeg",
            "png",
            "blackmores",
            "swisse",
            "cenovis",
            "unknown",
            "supplement",
        }
        and len(t) >= 4
    }
    if not distinctive:
        return bool(brand and brand in text_low)
    hits = distinctive & sku_tokens
    # At least one distinctive product token (probiotic, magnesium, immune…) must land.
    return bool(hits)


def compress_image_for_scan(
    raw_bytes: bytes,
    max_side: int = 1600,
    quality: int = 86,
) -> bytes:
    """Shrink 3–8MB phone photos toward ~150–350KB to cut upload/OCR latency."""
    if not raw_bytes:
        return b""
    with Image.open(io.BytesIO(raw_bytes)) as img:
        img = img.convert("RGB")
        w, h = img.size
        longest = max(w, h)
        if longest > max_side:
            scale = max_side / float(longest)
            img = img.resize(
                (max(1, int(w * scale)), max(1, int(h * scale))),
                Image.Resampling.LANCZOS,
            )
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=int(quality), optimize=True)
        return buf.getvalue()


def image_cache_key(image_bytes: bytes, mode: str = "bottle") -> str:
    """SHA-256 key for an identical photo hit."""
    digest = hashlib.sha256(image_bytes or b"").hexdigest()[:24]
    # gate1 busts cached wrong-SKU locks from the pre-hard-gate matcher.
    return f"{mode}:gate1:{digest}"


def get_cached_scan(key: str) -> Optional[Dict[str, Any]]:
    item = _SCAN_CACHE.get(key)
    if not item:
        return None
    ts, payload = item
    if time.time() - ts > _CACHE_TTL_SEC:
        _SCAN_CACHE.pop(key, None)
        return None
    return payload


def set_cached_scan(key: str, payload: Dict[str, Any]) -> None:
    _SCAN_CACHE[key] = (time.time(), payload)


def extract_aust_l(text: str) -> Optional[str]:
    blob = text or ""
    m = AUST_L_RE.search(blob) or _AUST_L_LOOSE_RE.search(blob)
    return m.group(1) if m else None


def catalog_row_for_fast_match(row: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize locked-catalog / recommend dicts onto the fast-match schema."""
    title = str(
        row.get("title")
        or row.get("raw_title")
        or row.get("product_name")
        or row.get("name")
        or ""
    )
    nutrients = row.get("nutrients")
    if not nutrients:
        ing = row.get("main_ingredient") or row.get("nutrient") or row.get("ingredient")
        nutrients = [ing] if ing else []
    tags = str(row.get("health_tags") or "")
    if tags:
        nutrients = list(nutrients) + [t.strip() for t in re.split(r"[,|/]+", tags) if t.strip()]
    aust = str(row.get("aust_l") or row.get("austl") or "")
    if not aust:
        found = extract_aust_l(f"{title} {row.get('product_name') or ''}")
        aust = found or ""
    out = dict(row)
    out["title"] = title
    out["name"] = str(row.get("product_name") or row.get("name") or title)
    out["brand"] = str(row.get("brand") or "")
    out["nutrients"] = list(nutrients) if isinstance(nutrients, (list, tuple)) else [nutrients]
    out["aust_l"] = aust
    return out


def match_catalog_fast(
    ocr_text: str,
    catalog: List[Dict[str, Any]],
    top_k: int = 3,
) -> Tuple[List[Dict[str, Any]], float]:
    """
    1st: exact AUST L (confidence 0.98) — skip a heavy LLM re-call.
    2nd: brand + nutrient/keyword weighted score.
    """
    text_low = (ocr_text or "").lower()
    aust_l = extract_aust_l(ocr_text)
    rows = [catalog_row_for_fast_match(p) for p in (catalog or []) if isinstance(p, dict)]

    if aust_l:
        exact = [
            p
            for p in rows
            if aust_l in str(p.get("aust_l", "")) or aust_l in str(p.get("title", ""))
        ]
        if exact:
            return exact[:top_k], 0.98

    tokens = expand_scan_tokens(text_low)
    if not tokens:
        return [], 0.0

    scored: List[Tuple[float, Dict[str, Any]]] = []
    for p in rows:
        if not label_agrees_with_sku(ocr_text, p):
            continue
        brand = str(p.get("brand", "")).lower()
        title = str(p.get("title", p.get("name", ""))).lower()
        nutrients = " ".join(str(x).lower() for x in (p.get("nutrients") or []))
        sku_tokens = expand_scan_tokens(f"{brand} {title} {nutrients}", as_sku=True)

        score = 0.0
        if brand and brand in text_low:
            score += 3.0
        for tok in tokens:
            if tok in nutrients or tok in sku_tokens and tok in {
                "probiotic",
                "probiotics",
                "lactobacillus",
                "bifidobacterium",
            }:
                score += 2.0
            elif tok in title or tok in sku_tokens:
                score += 1.0
        # Prefer a brand hit so "Swisse Magnesium" does not lose to another magnesium SKU.
        if brand and brand not in text_low and score > 0:
            score *= 0.45
        if score > 0:
            scored.append((score, p))

    scored.sort(key=lambda x: x[0], reverse=True)
    if not scored:
        return [], 0.0

    top_score = scored[0][0]
    second = scored[1][0] if len(scored) > 1 else 0.0
    confidence = min(0.92, top_score / 8.0)
    # Close runners-up stay below the auto-lock line so the UI can ask for a tap.
    if second > 0 and (top_score - second) < 1.5 and confidence >= FAST_MATCH_MIN_CONF:
        confidence = min(confidence, 0.74)
    return [item[1] for item in scored[:top_k]], round(confidence, 2)


def log_scan_perf(
    *,
    upload_ms: float,
    ocr_ms: float,
    catalog_ms: float,
    total_ms: float,
    cache_hit: bool,
    conf: float,
) -> None:
    print(
        "[SCAN_PERF] "
        f"upload_ms={upload_ms:.1f} ocr_ms={ocr_ms:.1f} catalog_ms={catalog_ms:.1f} "
        f"total_ms={total_ms:.1f} cache_hit={1 if cache_hit else 0} conf={conf:.2f}",
        flush=True,
    )
