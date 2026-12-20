"""Bottle-scan speed + AU catalog match helpers.

- In-memory TTL cache (24h) keyed by image SHA-256, perceptual hash, and
  normalised search query.
- Extract AUST L / brand / actives from Vision JSON or OCR-like text.
- 3-tier AU catalog match: exact AUST L → fuzzy brand+name → ingredient/strength.
"""

from __future__ import annotations

import hashlib
import io
import re
import threading
import time
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Any, Callable, Iterable, Sequence

CACHE_TTL_SEC = 24 * 60 * 60
CACHE_MAX_ITEMS = 512
PHASH_HAMMING_MAX = 10
HIGH_CONFIDENCE = 0.78
CLOSE_GAP = 0.07
BOTTLE_VISION_TIMEOUT_SEC = 8
SEARCH_TIMEOUT_SEC = 2.5

_AUST_L_RE = re.compile(r"\bAUST\s*L\s*[:#.]?\s*(\d{4,8})\b", re.I)
_AUST_R_RE = re.compile(r"\bAUST\s*R\s*[:#.]?\s*(\d{4,8})\b", re.I)
_STRENGTH_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(mg|mcg|µg|ug|iu|g)\b", re.I)
_KNOWN_BRANDS: tuple[str, ...] = (
    "nature's own",
    "natures own",
    "ethical nutrients",
    "healthy care",
    "herbs of gold",
    "inner health",
    "blackmores",
    "cenovis",
    "swisse",
    "ostelin",
    "bioglan",
    "thompson's",
    "thompsons",
    "musashi",
    "caruso's",
    "carusos",
    "brauer",
    "elevit",
    "ferrograd",
    "centrum",
    "now foods",
    "life space",
)


def normalize_query(text: str | None) -> str:
    blob = re.sub(r"[^a-z0-9+]+", " ", (text or "").lower())
    return re.sub(r"\s+", " ", blob).strip()


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data or b"").hexdigest()


def image_phash(image_bytes: bytes) -> str:
    """64-bit average hash — similar bottle photos collide without exact bytes."""
    if not image_bytes:
        return ""
    try:
        from PIL import Image
    except ImportError:
        return ""
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            gray = img.convert("L").resize((8, 8), Image.Resampling.BILINEAR)
            pixels = list(gray.getdata())
    except Exception:  # noqa: BLE001
        return ""
    if not pixels:
        return ""
    avg = sum(pixels) / float(len(pixels))
    bits = 0
    for i, px in enumerate(pixels):
        if px >= avg:
            bits |= 1 << i
    return f"{bits:016x}"


def hamming_hex(a: str, b: str) -> int:
    if not a or not b or len(a) != len(b):
        return 64
    try:
        return bin(int(a, 16) ^ int(b, 16)).count("1")
    except ValueError:
        return 64


class TTLCache:
    """Process-local TTL map. Thread-safe enough for Streamlit reruns."""

    def __init__(self, *, ttl_sec: int = CACHE_TTL_SEC, max_items: int = CACHE_MAX_ITEMS) -> None:
        self.ttl_sec = int(ttl_sec)
        self.max_items = int(max_items)
        self._lock = threading.Lock()
        self._data: dict[str, tuple[float, Any]] = {}
        self._phash_index: dict[str, str] = {}

    def _purge_locked(self, now: float) -> None:
        dead = [k for k, (exp, _) in self._data.items() if exp <= now]
        for key in dead:
            self._data.pop(key, None)
        if len(self._data) > self.max_items:
            overflow = sorted(self._data.items(), key=lambda kv: kv[1][0])[
                : max(0, len(self._data) - self.max_items)
            ]
            for key, _ in overflow:
                self._data.pop(key, None)
        live_phash = {ph for ph, ck in self._phash_index.items() if ck in self._data}
        self._phash_index = {
            ph: ck for ph, ck in self._phash_index.items() if ph in live_phash
        }

    def get(self, key: str) -> Any | None:
        if not key:
            return None
        now = time.time()
        with self._lock:
            self._purge_locked(now)
            row = self._data.get(key)
            if not row:
                return None
            exp, value = row
            if exp <= now:
                self._data.pop(key, None)
                return None
            return value

    def put(self, key: str, value: Any, *, phash: str = "") -> None:
        if not key:
            return
        now = time.time()
        with self._lock:
            self._purge_locked(now)
            self._data[key] = (now + self.ttl_sec, value)
            if phash:
                self._phash_index[phash] = key

    def get_similar_phash(self, phash: str) -> Any | None:
        if not phash:
            return None
        now = time.time()
        with self._lock:
            self._purge_locked(now)
            best_key = ""
            best_dist = 65
            for other, cache_key in self._phash_index.items():
                dist = hamming_hex(phash, other)
                if dist < best_dist:
                    best_dist = dist
                    best_key = cache_key
            if best_key and best_dist <= PHASH_HAMMING_MAX:
                row = self._data.get(best_key)
                if row and row[0] > now:
                    return row[1]
        return None


SCAN_TTL = TTLCache()


def cache_get_scan(image_bytes: bytes) -> Any | None:
    digest = sha256_hex(image_bytes)
    hit = SCAN_TTL.get(f"sha:{digest}")
    if hit is not None:
        return hit
    phash = image_phash(image_bytes)
    similar = SCAN_TTL.get_similar_phash(phash)
    if similar is not None:
        return similar
    return None


def cache_put_scan(image_bytes: bytes, payload: Any) -> None:
    digest = sha256_hex(image_bytes)
    phash = image_phash(image_bytes)
    SCAN_TTL.put(f"sha:{digest}", payload, phash=phash)
    if phash:
        SCAN_TTL.put(f"phash:{phash}", payload, phash=phash)


def cache_get_query(query: str) -> Any | None:
    key = normalize_query(query)
    if len(key) < 2:
        return None
    return SCAN_TTL.get(f"q:{key}")


def cache_put_query(query: str, payload: Any) -> None:
    key = normalize_query(query)
    if len(key) < 2:
        return
    SCAN_TTL.put(f"q:{key}", payload)


def run_with_timeout(fn: Callable[[], Any], timeout_sec: float, default: Any = None) -> Any:
    """Best-effort timeout for catalog / search work. Never raises to the UI."""
    import concurrent.futures

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            fut = pool.submit(fn)
            return fut.result(timeout=max(0.2, float(timeout_sec)))
    except Exception:  # noqa: BLE001
        return default


@dataclass
class LabelExtract:
    aust_l: str = ""
    brand: str = ""
    product_name: str = ""
    ingredient: str = ""
    strength: str = ""
    raw_text: str = ""


@dataclass
class CatalogCandidate:
    sku_id: str
    brand: str
    product_name: str
    ingredient: str
    strength: str = ""
    score: float = 0.0
    tier: str = ""
    raw_title: str = ""
    total_count: int = 60
    sale_price: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "sku_id": self.sku_id,
            "brand": self.brand,
            "product_name": self.product_name,
            "ingredient": self.ingredient,
            "strength": self.strength,
            "score": round(float(self.score), 4),
            "tier": self.tier,
            "raw_title": self.raw_title,
            "total_count": int(self.total_count or 60),
            "sale_price": float(self.sale_price or 0.0),
        }


@dataclass
class MatchOutcome:
    best: CatalogCandidate | None = None
    candidates: list[CatalogCandidate] = field(default_factory=list)
    confidence: float = 0.0
    needs_pick: bool = False
    tier: str = ""


def extract_aust_l(text: str | None) -> str:
    blob = text or ""
    match = _AUST_L_RE.search(blob) or _AUST_R_RE.search(blob)
    return match.group(1) if match else ""


def extract_strength(text: str | None) -> str:
    match = _STRENGTH_RE.search(text or "")
    if not match:
        return ""
    num = match.group(1).replace(",", ".")
    unit = match.group(2).lower().replace("µg", "mcg").replace("ug", "mcg")
    if unit == "iu":
        unit = "IU"
    return f"{num}{unit}"


def extract_label_fields(
    *,
    vision: dict[str, Any] | None = None,
    ocr_text: str = "",
    scan_brand: str = "",
    scan_name: str = "",
    scan_ingredient: str = "",
    scan_strength: str = "",
    scan_aust_l: str = "",
) -> LabelExtract:
    data = vision or {}
    blob = " ".join(
        str(x)
        for x in (
            ocr_text,
            data.get("aust_l"),
            data.get("austl"),
            data.get("brand"),
            data.get("product_name"),
            data.get("main_ingredient"),
            data.get("strength"),
            scan_brand,
            scan_name,
            scan_ingredient,
            scan_strength,
            scan_aust_l,
        )
        if x
    )
    aust = (
        extract_aust_l(str(data.get("aust_l") or data.get("austl") or scan_aust_l or ""))
        or extract_aust_l(blob)
    )
    brand = str(data.get("brand") or scan_brand or "").strip()
    if not brand or brand.lower() in {"unknown", "supplement"}:
        blob_brand = blob.lower()
        for known in sorted(_KNOWN_BRANDS, key=len, reverse=True):
            if known in blob_brand:
                brand = known.replace("natures own", "nature's own").title()
                if known in {"nature's own", "natures own"}:
                    brand = "Nature's Own"
                break
    name = str(data.get("product_name") or data.get("name") or scan_name or "").strip()
    ingredient = str(
        data.get("main_ingredient") or data.get("ingredient") or scan_ingredient or ""
    ).strip()
    blob_l = blob.lower()
    if not ingredient or ingredient.lower() in {"supplement", "unknown"}:
        hints = (
            ("vitamin d", "Vitamin D"),
            ("d3", "Vitamin D"),
            ("vitamin c", "Vitamin C"),
            ("b12", "Vitamin B12"),
            ("magnesium", "Magnesium"),
            ("omega", "Omega-3"),
            ("fish oil", "Omega-3"),
            ("iron", "Iron"),
            ("zinc", "Zinc"),
            ("chromium", "Chromium"),
            ("coq10", "CoQ10"),
            ("probiotic", "Probiotic"),
            ("probiotics", "Probiotic"),
            ("lactobacillus", "Probiotic"),
            ("bifidobacterium", "Probiotic"),
            ("bifido", "Probiotic"),
            ("immune defence", "Probiotic"),
            ("immune defense", "Probiotic"),
        )
        for needle, label in hints:
            if needle in blob_l:
                ingredient = label
                break
    if not name:
        name = blob.strip()
    strength = str(data.get("strength") or scan_strength or "").strip() or extract_strength(
        f"{name} {ingredient} {blob}"
    )
    return LabelExtract(
        aust_l=aust,
        brand=brand,
        product_name=name,
        ingredient=ingredient,
        strength=strength,
        raw_text=blob,
    )


def _ratio(a: str, b: str) -> float:
    na, nb = normalize_query(a), normalize_query(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    return SequenceMatcher(None, na, nb).ratio()


def _row_blob(row: dict[str, Any]) -> str:
    return " ".join(
        str(row.get(k) or "")
        for k in (
            "brand",
            "product_name",
            "raw_title",
            "main_ingredient",
            "nutrient",
            "sku_id",
            "product_id",
            "health_tags",
            "strength",
        )
    )


def _candidate_from_row(row: dict[str, Any], *, score: float, tier: str) -> CatalogCandidate:
    sku = str(row.get("sku_id") or row.get("product_id") or "").strip()
    strength = str(row.get("strength") or "").strip()
    if not strength and row.get("dose_amount") not in (None, "") and row.get("dose_unit"):
        try:
            strength = f"{float(row['dose_amount']):g}{str(row['dose_unit']).strip()}"
        except (TypeError, ValueError):
            strength = f"{row.get('dose_amount')}{row.get('dose_unit')}".strip()
    total = row.get("total_count") or row.get("unit_count") or 60
    try:
        total_i = int(total)
    except (TypeError, ValueError):
        total_i = 60
    try:
        price = float(row.get("sale_price") or 0.0)
    except (TypeError, ValueError):
        price = 0.0
    return CatalogCandidate(
        sku_id=sku or normalize_query(f"{row.get('brand')} {row.get('product_name')}")[:48],
        brand=str(row.get("brand") or "Unknown"),
        product_name=str(row.get("product_name") or row.get("raw_title") or "Supplement"),
        ingredient=str(row.get("main_ingredient") or row.get("nutrient") or "Supplement"),
        strength=strength,
        score=score,
        tier=tier,
        raw_title=str(row.get("raw_title") or ""),
        total_count=max(total_i, 1),
        sale_price=price,
    )


def _score_row(extract: LabelExtract, row: dict[str, Any]) -> tuple[float, str]:
    blob = _row_blob(row)
    aust_hit = bool(extract.aust_l) and extract.aust_l in re.sub(r"\D+", "", blob)
    if not aust_hit and extract.aust_l:
        aust_hit = extract.aust_l in blob
    if aust_hit:
        return 0.99, "aust_l"

    brand_s = _ratio(extract.brand, str(row.get("brand") or ""))
    name_s = max(
        _ratio(extract.product_name, str(row.get("product_name") or "")),
        _ratio(extract.product_name, str(row.get("raw_title") or "")),
        _ratio(
            f"{extract.brand} {extract.product_name}",
            f"{row.get('brand') or ''} {row.get('product_name') or ''}",
        ),
    )
    ing_row = str(row.get("main_ingredient") or row.get("nutrient") or "")
    ing_s = _ratio(extract.ingredient, ing_row)
    if extract.ingredient and normalize_query(extract.ingredient) in normalize_query(
        f"{ing_row} {row.get('product_name') or ''} {row.get('raw_title') or ''}"
    ):
        ing_s = max(ing_s, 0.9)
    q_ing = normalize_query(
        f"{extract.ingredient} {extract.product_name} {extract.raw_text}"
    )
    r_ing = normalize_query(
        f"{ing_row} {row.get('product_name') or ''} {row.get('raw_title') or ''} {row.get('health_tags') or ''}"
    )
    probiotic_q = any(tok in q_ing for tok in ("probiotic", "lactobacillus", "bifido", "immune defence", "immune defense"))
    probiotic_r = any(tok in r_ing for tok in ("probiotic", "lactobacillus", "bifido"))
    if probiotic_q and probiotic_r:
        ing_s = max(ing_s, 0.92)
        name_s = max(name_s, _ratio(extract.product_name, str(row.get("product_name") or "")))
    strength_row = str(row.get("strength") or "") or extract_strength(blob)
    str_s = 0.0
    if extract.strength and strength_row:
        str_s = 1.0 if normalize_query(extract.strength) == normalize_query(strength_row) else 0.35
    elif extract.strength and extract.strength.lower().replace(" ", "") in blob.lower().replace(" ", ""):
        str_s = 0.85

    fuzzy = 0.42 * brand_s + 0.40 * name_s + 0.12 * ing_s + 0.06 * str_s
    # A typed/OCR brand must beat a same-ingredient SKU from another brand.
    brand_mismatch = bool(extract.brand) and brand_s < 0.55
    qblob = normalize_query(extract.raw_text or extract.product_name)
    rblob = normalize_query(blob)

    def _penalize(score: float) -> float:
        if brand_mismatch:
            score *= 0.45
        for extra in ("calcium", "k2", "magnesium", "zinc"):
            if extra in rblob and extra not in qblob and extra != normalize_query(extract.ingredient):
                score -= 0.10
        return max(score, 0.0)

    if brand_s >= 0.86 and name_s >= 0.72:
        return _penalize(max(fuzzy, 0.84)), "fuzzy"
    actives = 0.62 * ing_s + 0.23 * str_s + 0.15 * brand_s
    if ing_s >= 0.7 or (
        extract.ingredient
        and normalize_query(extract.ingredient)
        in normalize_query(f"{ing_row} {row.get('product_name') or ''}")
    ):
        score = max(actives, 0.56 + 0.18 * str_s + 0.1 * brand_s + 0.08 * name_s)
        return _penalize(score), "actives"
    best = max(fuzzy, actives)
    tier = "fuzzy" if fuzzy >= actives else "actives"
    return _penalize(best), tier


def match_au_catalog(
    extract: LabelExtract,
    catalog: Sequence[dict[str, Any]] | None,
    *,
    limit: int = 3,
) -> MatchOutcome:
    rows = list(catalog or [])
    if not rows:
        return MatchOutcome()
    scored: list[CatalogCandidate] = []
    seen: set[str] = set()
    ocr_blob = " ".join(
        x
        for x in (
            extract.raw_text,
            extract.brand,
            extract.product_name,
            extract.ingredient,
            extract.aust_l,
        )
        if x
    )
    try:
        from scan_fast_path import label_agrees_with_sku
    except Exception:  # noqa: BLE001
        label_agrees_with_sku = None  # type: ignore[assignment]
    for row in rows:
        if callable(label_agrees_with_sku) and ocr_blob.strip():
            if not label_agrees_with_sku(ocr_blob, row):
                continue
        score, tier = _score_row(extract, row)
        if score < 0.28:
            continue
        cand = _candidate_from_row(row, score=score, tier=tier)
        key = cand.sku_id.casefold()
        if key in seen:
            continue
        seen.add(key)
        scored.append(cand)
    scored.sort(key=lambda c: (-c.score, c.sale_price or 9e9, c.product_name))
    top = scored[: max(1, min(int(limit or 3), 3))]
    if not top:
        return MatchOutcome()
    best = top[0]
    second = top[1].score if len(top) > 1 else 0.0
    gap = best.score - second
    high = best.tier == "aust_l" or (
        best.score >= HIGH_CONFIDENCE and (gap >= CLOSE_GAP or len(top) == 1)
    )
    needs_pick = (not high) and len(top) >= 2
    return MatchOutcome(
        best=best,
        candidates=top,
        confidence=float(best.score),
        needs_pick=bool(needs_pick),
        tier=best.tier,
    )


def fast_catalog_from_hint(
    hint: str,
    catalog: Sequence[dict[str, Any]] | None,
) -> MatchOutcome:
    extract = extract_label_fields(ocr_text=hint, scan_name=hint, scan_brand="")
    # Filename / typed query: treat the whole string as product name.
    extract.product_name = extract.product_name or hint
    extract.raw_text = hint
    return match_au_catalog(extract, catalog, limit=3)
