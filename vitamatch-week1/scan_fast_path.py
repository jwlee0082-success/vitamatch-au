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


def compress_image_for_scan(
    raw_bytes: bytes,
    max_side: int = 1400,
    quality: int = 82,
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
    return f"{mode}:{digest}"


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

    tokens = set(re.findall(r"[a-z0-9]{2,}", text_low))
    if not tokens:
        return [], 0.0

    scored: List[Tuple[float, Dict[str, Any]]] = []
    for p in rows:
        brand = str(p.get("brand", "")).lower()
        title = str(p.get("title", p.get("name", ""))).lower()
        nutrients = " ".join(str(x).lower() for x in (p.get("nutrients") or []))

        score = 0.0
        if brand and brand in text_low:
            score += 3.0
        for tok in tokens:
            if tok in nutrients:
                score += 2.0
            elif tok in title:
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
