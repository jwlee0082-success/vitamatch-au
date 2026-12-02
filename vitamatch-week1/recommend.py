#!/usr/bin/env python3
"""Recommend supplements + best AU deals for Asian diaspora user profiles."""

from __future__ import annotations

import argparse
import csv
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

from database import BASE_DIR, DB_PATH, get_connection, init_db
from stores import NearestStore, find_nearest_store, resolve_user_location

DEFAULT_JSON = BASE_DIR / "recommendations.json"
DEFAULT_CSV = BASE_DIR / "recommendations.csv"

# Common AU-Asian shopper goals ↔ master health_tags / ingredients
GOAL_ALIASES: dict[str, set[str]] = {
    "피로": {"피로", "피로회복", "energy", "fatigue", "tired", "활력"},
    "면역": {"면역", "immune", "immunity", "cold", "flu", "감기"},
    "뼈건강": {"뼈건강", "bone", "bones", "vitamin d", "calcium", "골밀도"},
    "혈행": {"혈행", "혈관", "heart", "circulation", "omega", "cholesterol", "콜레스테롤"},
    "수면": {"수면", "sleep", "calm", "relax", "magnesium", "근육", "경련"},
    "관절": {"관절", "joint", "glucosamine", "turmeric", "초록입홍합", "green lipped"},
    "피부": {"피부", "skin", "hair", "nails", "collagen", "beauty", "탈모"},
    "두뇌": {"두뇌", "brain", "focus", "memory", "집중", "브레인포그"},
    "임신": {"임신", "pregnancy", "prenatal", "folate", "folic"},
    "장건강": {"장건강", "장", "gut", "probiotic", "digest", "유산균", "소화"},
    "간건강": {"간건강", "간", "liver", "milk thistle", "밀크씨슬", "실리마린"},
    "눈건강": {"눈건강", "눈", "시력", "lutein", "루테인", "eye", "vision"},
    "여성건강": {"여성건강", "women", "womens", "female"},
    "남성건강": {"남성건강", "men", "mens", "male"},
}

# Canonical nutrient → product-name / ingredient synonyms used on AU retail labels.
INGREDIENT_ALIASES: dict[str, set[str]] = {
    "vitamin d": {
        "vitamin d",
        "vitamin d3",
        "vit d",
        "vit d3",
        "d3",
        "cholecalciferol",
        "비타민d",
        "비타민 d",
    },
    "vitamin c": {
        "vitamin c",
        "vit c",
        "bio c",
        "ascorbic",
        "ascorbate",
        "비타민c",
        "비타민 c",
    },
    "vitamin b12": {
        "vitamin b12",
        "vitamin b-12",
        "vit b12",
        "b12",
        "b-12",
        "methylcobalamin",
        "cyanocobalamin",
        "cobalamin",
        "비타민b12",
        "비타민 b12",
    },
    "vitamin a": {"vitamin a", "vit a", "retinol", "beta carotene", "비타민a"},
    "multivitamin": {
        "multivitamin",
        "multi vitamin",
        "multi-vitamin",
        "multi vitamins",
        "mens multi",
        "womens multi",
        "women's multi",
        "종합비타민",
    },
    "b-complex": {
        "b-complex",
        "b complex",
        "bcomplex",
        "vitamin b complex",
        "vit b complex",
        "b group",
        "b-group",
        "vitamin b group",
    },
    "magnesium": {
        "magnesium",
        "magnesium glycinate",
        "magnesium citrate",
        "magnesium oxide",
        "mg glycinate",
        "마그네슘",
    },
    "omega-3": {
        "omega-3",
        "omega 3",
        "omega3",
        "fish oil",
        "fishoil",
        "krill",
        "epa",
        "dha",
        "오메가",
        "오메가3",
    },
    "iron": {
        "iron",
        "ferrous",
        "ferrous sulfate",
        "ferrous sulphate",
        "ferrous fumarate",
        "iron bisglycinate",
        "bisglycinate",
        "iron melts",
        "ferrograd",
        "ferro-grad",
        "철분",
    },
    "calcium": {
        "calcium",
        "calcium carbonate",
        "calcium citrate",
        "caltrate",
        "칼슘",
    },
    "probiotic": {
        "probiotic",
        "probiotics",
        "lactobacillus",
        "bifidobacterium",
        "bifido",
        "acidophilus",
        "sacchromyces",
        "saccharomyces",
        "프로바이오틱",
        "益生菌",
    },
    "collagen": {"collagen", "콜라겐", "胶原"},
    "coq10": {
        "coq10",
        "co-q10",
        "co q10",
        "coq 10",
        "coenzyme q10",
        "co enzyme q10",
        "co-enzyme q10",
        "ubiquinol",
        "ubiquinone",
        "코엔자임",
        "코큐텐",
    },
    "glucosamine": {
        "glucosamine",
        "glucosamine sulfate",
        "glucosamine sulphate",
        "gsm",
        "글루코사민",
    },
    "zinc": {"zinc", "zinc picolinate", "zinc citrate", "아연"},
    "milk thistle": {
        "milk thistle",
        "milkthistle",
        "silymarin",
        "silybum",
        "밀크씨슬",
        "밀크시슬",
        "실리마린",
        "奶蓟草",
    },
    "lutein": {
        "lutein",
        "zeaxanthin",
        "eye health",
        "루테인",
        "지아잔틴",
        "叶黄素",
    },
    "green lipped mussel": {
        "green lipped mussel",
        "green-lipped mussel",
        "greenlip",
        "perna canaliculus",
        "초록입홍합",
        "초록입 홍합",
        "绿唇贻贝",
    },
}

# Display / UI nutrient labels → one or more canonical INGREDIENT_ALIASES keys.
NUTRIENT_QUERY_MAP: dict[str, tuple[str, ...]] = {
    "vitamin b12": ("vitamin b12",),
    "iron": ("iron",),
    "coq10": ("coq10",),
    "vitamin c": ("vitamin c",),
    "vitamin d": ("vitamin d",),
    "zinc": ("zinc",),
    "calcium": ("calcium",),
    "magnesium": ("magnesium",),
    "glucosamine": ("glucosamine",),
    "omega-3": ("omega-3",),
    "omega-3 / fish oil": ("omega-3",),
    "probiotic": ("probiotic",),
    "probiotics": ("probiotic",),
    "collagen": ("collagen",),
    "vitamin a": ("vitamin a",),
    "multivitamin": ("multivitamin", "b-complex"),
    "b-complex": ("b-complex", "multivitamin"),
    "b-complex / multivitamin": ("b-complex", "multivitamin"),
    "milk thistle": ("milk thistle",),
    "lutein": ("lutein",),
    "green lipped mussel": ("green lipped mussel",),
}


@dataclass
class Recommendation:
    product_id: str
    brand: str
    product_name: str
    main_ingredient: str | None
    health_tags: str | None
    best_retailer: str
    sale_price: float
    regular_price: float | None
    discount_pct: float | None
    unit_price: float | None
    product_url: str | None
    image_url: str | None
    score: float
    reason: str
    raw_title: str | None = None
    affiliate_url: str | None = None
    # Live price verification stamp only — never copy scraped_at here.
    price_verified_at: str | None = None
    scraped_at: str | None = None
    # Nearest physical branch for best_retailer vs current user_location.
    nearest_store_name: str | None = None
    nearest_store_address: str | None = None
    nearest_distance_km: float | None = None
    nearest_walk_minutes: int | None = None
    nearest_drive_minutes: int | None = None
    nearest_maps_url: str | None = None


def clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def recover_text_field(text: str | None) -> str:
    """Recover accidental JSON/dict dumps like "{'en': ' Vitamin D3 '}"."""
    value = clean(text)
    if value.startswith("{") and ("en" in value or "ko" in value or "zh" in value):
        m = re.search(r"['\"]en['\"]\s*:\s*['\"]([^'\"]+)['\"]", value)
        if m:
            return clean(m.group(1))
        m = re.search(r"['\"]ko['\"]\s*:\s*['\"]([^'\"]+)['\"]", value)
        if m:
            return clean(m.group(1))
        m = re.search(r"['\"]zh['\"]\s*:\s*['\"]([^'\"]+)['\"]", value)
        if m:
            return clean(m.group(1))
    return value


def brand_key(brand: str | None) -> str:
    """Normalize brand for ownership checks (Nature's Own ≈ natures own)."""
    return re.sub(r"[^a-z0-9]+", "", (brand or "").lower())


def build_image_brand_index(
    products: Sequence[dict[str, Any]],
) -> dict[str, set[str]]:
    """Map each image_url → set of brand_keys that claim it in this catalog."""
    index: dict[str, set[str]] = {}
    for product in products:
        url = clean(str(product.get("image_url") or ""))
        if not url.startswith(("http://", "https://")) or "static.example" in url:
            continue
        key = brand_key(str(product.get("brand") or ""))
        if not key:
            continue
        index.setdefault(url, set()).add(key)
    return index


def build_image_sku_index(
    products: Sequence[dict[str, Any]],
) -> dict[str, set[str]]:
    """Map each image_url → set of product_ids that claim it (single-SKU lock)."""
    index: dict[str, set[str]] = {}
    for product in products:
        url = clean(str(product.get("image_url") or ""))
        if not url.startswith(("http://", "https://")) or "static.example" in url:
            continue
        pid = clean(str(product.get("product_id") or ""))
        if not pid:
            continue
        index.setdefault(url, set()).add(pid)
    return index


def image_belongs_to_product(
    image_url: str | None,
    *,
    brand: str | None,
    product_id: str | None = None,
    image_brands: dict[str, set[str]] | None = None,
    image_skus: dict[str, set[str]] | None = None,
) -> bool:
    """Reject photos shared across brands or SKUs (cross-product contamination)."""
    url = clean(str(image_url or ""))
    if not url.startswith(("http://", "https://")) or "static.example" in url:
        return False
    pid = clean(str(product_id or ""))
    if image_skus is not None:
        sku_owners = image_skus.get(url) or set()
        if len(sku_owners) >= 2:
            return False
        if sku_owners and pid and pid not in sku_owners:
            return False
    if image_brands is not None:
        owners = image_brands.get(url) or set()
        if len(owners) >= 2:
            # Contaminated CDN / curated reuse — never show on a deal card.
            return False
        bk = brand_key(brand)
        if owners and bk and bk not in owners:
            return False
    return True


def scrub_product_image(
    product: dict[str, Any],
    *,
    image_brands: dict[str, set[str]] | None = None,
    image_skus: dict[str, set[str]] | None = None,
) -> dict[str, Any]:
    """Return a copy with image_url cleared when it fails the single-SKU brand guard."""
    out = dict(product)
    url = out.get("image_url")
    if not image_belongs_to_product(
        url,
        brand=out.get("brand"),
        product_id=out.get("product_id"),
        image_brands=image_brands,
        image_skus=image_skus,
    ):
        out["image_url"] = None
    return out


def _normalize_image_key(text: str | None) -> str:
    blob = re.sub(r"\{[^}]*\}", " ", clean(text).lower())
    blob = re.sub(r"[^a-z0-9+]+", " ", blob)
    return re.sub(r"\s+", " ", blob).strip()


def coles_cdn_from_product_url(product_url: str | None) -> str | None:
    """Build a Coles packshot URL from the trailing numeric id in a Coles product link."""
    url = clean(str(product_url or ""))
    if not url or "coles.com.au" not in url.lower():
        return None
    m = re.search(r"/product/[^?\s#]*?-(\d{6,9})(?:[/?#]|$)", url, flags=re.I)
    if not m:
        m = re.search(r"-(\d{6,9})(?:[/?#]|$)", url)
    if not m:
        return None
    coles_id = m.group(1)
    return (
        f"https://cdn.productimages.coles.com.au/productimages/"
        f"{coles_id[0]}/{coles_id}.jpg"
    )


def woolworths_cdn_from_product_url(product_url: str | None) -> str | None:
    """Build a Woolworths packshot from /productdetails/{id}/… links."""
    url = clean(str(product_url or ""))
    if not url or "woolworths.com.au" not in url.lower():
        return None
    m = re.search(r"/productdetails/(\d{4,10})(?:/|$)", url, flags=re.I)
    if not m:
        return None
    wid = m.group(1)
    # Woolworths CDN zero-pads shorter catalog ids (e.g. 65398 → 065398).
    padded = wid if len(wid) >= 6 else wid.zfill(6)
    return (
        "https://cdn1.woolworths.media/content/wowproductimages/medium/"
        f"{padded}.jpg"
    )


def retailer_packshot_from_product_url(product_url: str | None) -> str | None:
    """Stable 1:1 packshot derived from this SKU's own retailer product page."""
    return (
        coles_cdn_from_product_url(product_url)
        or woolworths_cdn_from_product_url(product_url)
    )


def resolve_verified_image_url(
    *,
    product_id: str | None,
    brand: str | None,
    product_name: str | None,
    image_url: str | None,
    product_url: str | None = None,
    retailer: str | None = None,
    image_brands: dict[str, set[str]] | None = None,
    image_skus: dict[str, set[str]] | None = None,
) -> str | None:
    """Return a packshot from THIS offer only (product_url CDN or same-row image).

    Never falls back to curated cross-SKU maps — those previously mixed
    Bio Iron photos onto Swisse Ultiboost Iron cards, etc.
    """
    from offer_integrity import (
        coerce_retailer_to_url,
        image_matches_offer_retailer,
    )

    pid = clean(str(product_id or ""))
    offer_retailer = coerce_retailer_to_url(retailer, product_url)

    def _url_unique_to_sku(candidate: str | None) -> str | None:
        url = clean(str(candidate or ""))
        if not url.startswith(("http://", "https://")):
            return None
        # Never treat generated SVG / data-URI drawings as product photos.
        if url.startswith("data:"):
            return None
        if not image_matches_offer_retailer(
            url, retailer=offer_retailer, product_url=product_url
        ):
            return None
        if image_skus is not None:
            owners = image_skus.get(url) or set()
            if len(owners) >= 2:
                return None
            if owners and pid and pid not in owners:
                return None
        if image_brands is not None:
            brand_owners = image_brands.get(url) or set()
            bk = brand_key(brand)
            if brand_owners and bk and bk not in brand_owners:
                return None
            if len(brand_owners) >= 2:
                return None
        return url

    # 1) Prefer retailer CDN derived from THIS product's own link (true 1:1).
    derived = retailer_packshot_from_product_url(product_url)
    if derived and derived.startswith(("http://", "https://")):
        return derived

    # 2) Same-offer catalog URL only (unique to this product_id + same retailer CDN).
    owned = _url_unique_to_sku(image_url)
    if owned and image_belongs_to_product(
        owned,
        brand=brand,
        product_id=pid,
        image_brands=image_brands,
        image_skus=image_skus,
    ):
        return owned

    # No curated / soft cross-SKU fallbacks — missing photo → brand initial UI.
    return None


def to_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def to_int(value: Any) -> int | None:
    num = to_float(value)
    return int(num) if num is not None else None


def normalize_token(text: str) -> str:
    return clean(text).lower()


def normalize_match_blob(text: str | None) -> str:
    """Lowercase alphanumeric + CJK/Hangul blob for synonym matching (keeps spaces)."""
    return re.sub(
        r"[^a-z0-9\u4e00-\u9fff\uac00-\ud7a3]+",
        " ",
        (text or "").lower(),
    ).strip()


def alias_in_blob(alias: str, blob: str) -> bool:
    """Match nutrient aliases with word boundaries for short tokens (b12, d3, iron)."""
    a = normalize_match_blob(alias)
    if not a or not blob:
        return False
    # Short / code-like aliases need boundaries to avoid false positives.
    if len(a) <= 4 or a in {"iron", "zinc", "epa", "dha", "gsm", "multi"}:
        return bool(re.search(rf"(?<![a-z0-9]){re.escape(a)}(?![a-z0-9])", blob))
    return a in blob


def canonical_nutrients_for_query(query: str) -> tuple[str, ...]:
    token = normalize_token(query)
    if not token:
        return ()
    mapped = NUTRIENT_QUERY_MAP.get(token)
    if mapped:
        return mapped
    # Fuzzy: map known alias back to its canonical key(s).
    hits: list[str] = []
    for canonical, aliases in INGREDIENT_ALIASES.items():
        if token == canonical or token in {normalize_token(a) for a in aliases}:
            hits.append(canonical)
    if hits:
        return tuple(hits)
    return (token,)


def aliases_for_query(query: str) -> set[str]:
    aliases: set[str] = set()
    for key in canonical_nutrients_for_query(query):
        aliases.add(normalize_token(key))
        aliases |= {normalize_token(a) for a in INGREDIENT_ALIASES.get(key, {key})}
    if not aliases:
        aliases.add(normalize_token(query))
    return {a for a in aliases if a}


def product_match_blob(product: dict[str, Any]) -> str:
    return normalize_match_blob(
        " ".join(
            str(product.get(field) or "")
            for field in ("main_ingredient", "product_name", "raw_title", "health_tags")
        )
    )


def product_matches_query(product: dict[str, Any], query: str) -> bool:
    blob = product_match_blob(product)
    return any(alias_in_blob(alias, blob) for alias in aliases_for_query(query))


def expand_goals(goals: Sequence[str] | str | None) -> set[str]:
    if goals is None:
        return set()
    if isinstance(goals, str):
        parts = re.split(r"[,|/·;]+", goals)
    else:
        parts = list(goals)
    expanded: set[str] = set()
    for part in parts:
        token = normalize_token(part)
        if not token:
            continue
        expanded.add(token)
        for canonical, aliases in GOAL_ALIASES.items():
            if token == canonical or token in aliases:
                expanded.add(canonical)
                expanded |= {normalize_token(a) for a in aliases}
    return expanded


def expand_ingredients(items: Sequence[str] | str | None) -> set[str]:
    if items is None:
        return set()
    if isinstance(items, str):
        parts = re.split(r"[,|/·;]+", items)
    else:
        parts = list(items)
    expanded: set[str] = set()
    for part in parts:
        token = normalize_token(part)
        if not token:
            continue
        expanded |= aliases_for_query(token)
    return expanded


def unit_price(
    sale_price: float | None,
    total_count: int | None,
    dose_amount: float | None,
) -> float | None:
    if sale_price is None:
        return None
    if total_count and total_count > 0:
        return round(sale_price / total_count, 4)
    if dose_amount and dose_amount > 0:
        return round(sale_price / dose_amount, 6)
    return None


def load_catalog(db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    """One row per product_id with the current best (cheapest) deal.

    Commercial fields (retailer, price, url, image, affiliate) always come from
    the same weekly_deals row. Never borrow a photo from another retailer row.
    """
    from offer_integrity import sanitize_offer_dict

    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                m.product_id,
                m.brand,
                m.product_name,
                m.main_ingredient,
                m.dose_amount,
                m.dose_unit,
                m.total_count,
                m.daily_serving,
                m.health_tags,
                d.retailer,
                d.sale_price,
                d.regular_price,
                d.discount_pct,
                d.product_url,
                d.image_url,
                d.raw_title,
                d.affiliate_url,
                d.scraped_at,
                d.price_verified_at
            FROM products_master m
            JOIN weekly_deals d ON d.product_id = m.product_id
            WHERE d.sale_price IS NOT NULL
            ORDER BY m.product_id, d.sale_price ASC
            """
        ).fetchall()

    best: dict[str, dict[str, Any]] = {}
    for row in rows:
        pid = row["product_id"]
        sale = to_float(row["sale_price"])
        if sale is None:
            continue
        current = best.get(pid)
        image_url = clean(row["image_url"]) or None
        if image_url and "static.example" in image_url:
            image_url = None
        has_photo = bool(image_url and image_url.startswith(("http://", "https://")))
        current_photo = bool(
            current
            and current.get("image_url")
            and str(current["image_url"]).startswith(("http://", "https://"))
        )
        # Prefer cheaper; at the same price prefer a real product photo on THAT row.
        # Never mix fields across product_ids or across different deal rows.
        take = current is None or sale < current["sale_price"] or (
            sale == current["sale_price"] and has_photo and not current_photo
        )
        if not take:
            continue
        discount = to_float(row["discount_pct"])
        regular = to_float(row["regular_price"])
        if discount is None and regular and regular > 0 and sale < regular:
            discount = round((1 - sale / regular) * 100, 2)
        total_count = to_int(row["total_count"])
        dose_amount = to_float(row["dose_amount"])
        # All commercial fields come from this same weekly_deals row + master SKU.
        brand = recover_text_field(row["brand"])
        product_name = recover_text_field(row["product_name"])
        raw_title = recover_text_field(row["raw_title"])
        offer = sanitize_offer_dict(
            {
                "product_id": pid,
                "brand": brand,
                "product_name": product_name,
                "main_ingredient": recover_text_field(row["main_ingredient"]) or None,
                "dose_amount": dose_amount,
                "dose_unit": clean(row["dose_unit"]) or None,
                "total_count": total_count,
                "daily_serving": to_float(row["daily_serving"]),
                "health_tags": clean(row["health_tags"]) or None,
                "best_retailer": clean(row["retailer"]),
                "sale_price": sale,
                "regular_price": regular,
                "discount_pct": discount,
                "unit_price": unit_price(sale, total_count, dose_amount),
                "product_url": row["product_url"],
                "image_url": image_url,
                "raw_title": raw_title,
                "affiliate_url": (
                    (clean(row["affiliate_url"]) or None)
                    if "affiliate_url" in row.keys()
                    else None
                ),
                "scraped_at": (
                    (clean(row["scraped_at"]) or None)
                    if "scraped_at" in row.keys()
                    else None
                ),
                # Only an explicit live-sync stamp counts — never scraped_at.
                "price_verified_at": (
                    (clean(row["price_verified_at"]) or None)
                    if "price_verified_at" in row.keys()
                    else None
                ),
            }
        )
        best[pid] = offer

    catalog = list(best.values())
    # Collapse duplicate product_ids that share the same product_url (e.g. dict-dump
    # title variants) — keep the cheapest offer so cards never show a stale twin price.
    by_url: dict[str, dict[str, Any]] = {}
    uniqued: list[dict[str, Any]] = []
    for product in catalog:
        url_key = clean(str(product.get("product_url") or "")).lower()
        if not url_key:
            uniqued.append(product)
            continue
        prev = by_url.get(url_key)
        if prev is None:
            by_url[url_key] = product
            continue
        if float(product["sale_price"]) < float(prev["sale_price"]):
            by_url[url_key] = product
    uniqued.extend(by_url.values())

    image_brands = build_image_brand_index(uniqued)
    image_skus = build_image_sku_index(uniqued)
    return [
        scrub_product_image(p, image_brands=image_brands, image_skus=image_skus)
        for p in uniqued
    ]


def _tags_of(product: dict[str, Any]) -> set[str]:
    tags = {
        normalize_token(t)
        for t in re.split(r"[,|/]+", product.get("health_tags") or "")
        if clean(t)
    }
    ingredient = normalize_token(product.get("main_ingredient") or "")
    name = normalize_token(product.get("product_name") or "")
    blob = f"{ingredient} {name}"
    for canonical, aliases in GOAL_ALIASES.items():
        if any(a in blob for a in aliases if len(a) >= 3):
            tags.add(canonical)
    return tags


def _ingredient_tokens(product: dict[str, Any]) -> set[str]:
    tokens = set()
    blob = product_match_blob(product)
    if blob:
        tokens.add(blob)
        tokens |= set(blob.split())
    for canonical, aliases in INGREDIENT_ALIASES.items():
        if any(alias_in_blob(a, blob) for a in aliases):
            tokens.add(canonical)
            tokens |= {normalize_token(a) for a in aliases}
    return tokens


def _to_recommendation(product: dict[str, Any], score: float, reasons: list[str]) -> Recommendation:
    from offer_integrity import assert_offer_integrity, OfferFields, sanitize_offer_dict

    sale = to_float(product.get("sale_price"))
    if sale is None:
        raise KeyError("sale_price")
    pid = str(product.get("product_id") or "").strip()
    if not pid:
        raise KeyError("product_id")
    sanitized = sanitize_offer_dict(dict(product))
    brand = recover_text_field(str(sanitized.get("brand") or ""))
    product_name = recover_text_field(
        str(sanitized.get("product_name") or sanitized.get("raw_title") or "Supplement")
    )
    raw_title = recover_text_field(sanitized.get("raw_title"))
    retailer = str(sanitized.get("best_retailer") or "Store")
    product_url = sanitized.get("product_url")
    image_url = sanitized.get("image_url")
    price_verified_at = sanitized.get("price_verified_at")
    # Fail closed in debug/tests; production still renders after sanitize.
    try:
        assert_offer_integrity(
            OfferFields(
                brand=brand,
                product_name=product_name,
                image_url=image_url,
                retailer_name=retailer,
                product_url=product_url,
                price=sale,
                price_verified_at=price_verified_at,
                affiliate_url=sanitized.get("affiliate_url"),
                regular_price=to_float(sanitized.get("regular_price")),
                discount_pct=to_float(sanitized.get("discount_pct")),
                raw_title=raw_title or None,
                scraped_at=sanitized.get("scraped_at"),
            )
        )
    except AssertionError:
        # Drop inconsistent image / affiliate rather than mixing fields.
        image_url = None
        if sanitized.get("affiliate_url"):
            sanitized["affiliate_url"] = None
    return Recommendation(
        product_id=pid,
        brand=brand,
        product_name=product_name,
        main_ingredient=recover_text_field(sanitized.get("main_ingredient")) or None,
        health_tags=sanitized.get("health_tags"),
        best_retailer=retailer,
        sale_price=sale,
        regular_price=to_float(sanitized.get("regular_price")),
        discount_pct=to_float(sanitized.get("discount_pct")),
        unit_price=to_float(sanitized.get("unit_price")),
        product_url=product_url,
        image_url=image_url,
        score=score,
        reason="; ".join(reasons) if reasons else "Matched selected nutrient + current AU deal",
        raw_title=raw_title or None,
        affiliate_url=sanitized.get("affiliate_url"),
        price_verified_at=price_verified_at,
        scraped_at=sanitized.get("scraped_at"),
    )


def scrub_recommendation_image(
    rec: Recommendation,
    *,
    image_brands: dict[str, set[str]] | None,
    image_skus: dict[str, set[str]] | None = None,
) -> Recommendation:
    """Lock deal card photo to THIS offer's product_url / same-row image only."""
    verified = resolve_verified_image_url(
        product_id=rec.product_id,
        brand=rec.brand,
        product_name=rec.product_name,
        image_url=rec.image_url,
        product_url=rec.product_url,
        retailer=rec.best_retailer,
        image_brands=image_brands,
        image_skus=image_skus,
    )
    if verified == rec.image_url:
        return rec
    return Recommendation(
        product_id=rec.product_id,
        brand=rec.brand,
        product_name=rec.product_name,
        main_ingredient=rec.main_ingredient,
        health_tags=rec.health_tags,
        best_retailer=rec.best_retailer,
        sale_price=rec.sale_price,
        regular_price=rec.regular_price,
        discount_pct=rec.discount_pct,
        unit_price=rec.unit_price,
        product_url=rec.product_url,
        image_url=verified,
        score=rec.score,
        reason=rec.reason,
        raw_title=rec.raw_title,
        affiliate_url=rec.affiliate_url,
        price_verified_at=rec.price_verified_at,
        scraped_at=rec.scraped_at,
        nearest_store_name=rec.nearest_store_name,
        nearest_store_address=rec.nearest_store_address,
        nearest_distance_km=rec.nearest_distance_km,
        nearest_walk_minutes=rec.nearest_walk_minutes,
        nearest_drive_minutes=rec.nearest_drive_minutes,
        nearest_maps_url=rec.nearest_maps_url,
    )


def nearest_from_recommendation(row: Recommendation) -> NearestStore | None:
    """Rebuild a NearestStore from fields already attached to a Recommendation.

    Drops stale interstate attachments (>50 km) so Sydney never keeps a VIC card.
    """
    from stores import MAX_NEARBY_KM

    if not row.nearest_store_name or row.nearest_distance_km is None:
        return None
    try:
        km = float(row.nearest_distance_km)
    except (TypeError, ValueError):
        return None
    if km > float(MAX_NEARBY_KM):
        return None
    return NearestStore(
        retailer=row.best_retailer or "Store",
        name=row.nearest_store_name,
        address=row.nearest_store_address or "",
        distance_km=km,
        walk_minutes=int(row.nearest_walk_minutes or 1),
        drive_minutes=int(row.nearest_drive_minutes or 1),
        maps_url=row.nearest_maps_url or "",
    )


def _clear_nearest_fields(row: Recommendation) -> Recommendation:
    row.nearest_store_name = None
    row.nearest_store_address = None
    row.nearest_distance_km = None
    row.nearest_walk_minutes = None
    row.nearest_drive_minutes = None
    row.nearest_maps_url = None
    return row


def attach_nearest_store(
    row: Recommendation,
    user_location: Any,
    *,
    cache: dict[str, NearestStore | None] | None = None,
) -> Recommendation:
    """Attach the closest same-retailer branch within 50 km (or clear stale fields)."""
    resolve_user_location(user_location)  # validate / normalize
    retailer_key = row.best_retailer or "Store"
    nearest: NearestStore | None
    if cache is not None and retailer_key in cache:
        nearest = cache[retailer_key]
    else:
        nearest = find_nearest_store(retailer_key, user_location)
        if cache is not None:
            cache[retailer_key] = nearest
    if nearest is None:
        return _clear_nearest_fields(row)
    row.nearest_store_name = nearest.name
    row.nearest_store_address = nearest.address
    row.nearest_distance_km = nearest.distance_km
    row.nearest_walk_minutes = nearest.walk_minutes
    row.nearest_drive_minutes = nearest.drive_minutes
    row.nearest_maps_url = nearest.maps_url
    return row


def attach_nearest_stores(
    rows: Iterable[Recommendation],
    user_location: Any,
) -> list[Recommendation]:
    cache: dict[str, NearestStore | None] = {}
    return [attach_nearest_store(row, user_location, cache=cache) for row in rows]


def score_product(
    product: dict[str, Any],
    *,
    goals: set[str],
    prefer_ingredients: set[str],
    prefer_queries: Sequence[str] | None = None,
    max_price: float | None,
    prefer_retailer: str | None,
    min_discount_pct: float | None,
) -> tuple[float, list[str]]:
    reasons: list[str] = []
    score = 0.0

    tags = _tags_of(product)
    blob = product_match_blob(product)

    # Goal match
    goal_hits = []
    for goal in goals:
        canonical = None
        for key, aliases in GOAL_ALIASES.items():
            if goal == key or goal in aliases:
                canonical = key
                break
        target = canonical or goal
        if target in tags or any(goal in t for t in tags):
            goal_hits.append(canonical or goal)
    goal_label = {
        "피로": "energy",
        "면역": "immunity",
        "뼈건강": "bone health",
        "혈행": "circulation",
        "수면": "sleep",
        "관절": "joints",
        "피부": "skin",
        "두뇌": "focus",
        "임신": "pregnancy",
        "장건강": "gut health",
        "여성건강": "women's health",
        "남성건강": "men's health",
    }
    if goal_hits:
        score += 40 + 8 * (len(set(goal_hits)) - 1)
        pretty = sorted({goal_label.get(g, g) for g in goal_hits})
        reasons.append("Matches your goals: " + ", ".join(pretty))
    elif goals:
        soft = [g for g in goals if g in blob]
        if soft:
            score += 18
            reasons.append("Product name/ingredient matches your concern keywords")

    # Preferred ingredients — match via synonym-aware query list when available
    shown: list[str] = []
    if prefer_queries:
        for query in prefer_queries:
            if product_matches_query(product, query):
                for key in canonical_nutrients_for_query(query):
                    if key not in shown:
                        shown.append(key)
    elif prefer_ingredients:
        for canonical, aliases in INGREDIENT_ALIASES.items():
            if any(alias_in_blob(a, blob) for a in aliases) and (
                canonical in prefer_ingredients
                or any(normalize_token(a) in prefer_ingredients for a in aliases)
            ):
                shown.append(canonical)
    if shown:
        score += 45 + 6 * (len(shown) - 1)
        reasons.append("Contains preferred nutrients: " + ", ".join(shown[:4]))

    sale = product["sale_price"]
    discount = product.get("discount_pct") or 0.0

    # Budget fitness
    if max_price is not None:
        if sale <= max_price:
            score += 12 + max(0.0, (max_price - sale) / max_price * 8)
            reasons.append(f"Within budget (A${sale:.2f} ≤ A${max_price:.2f})")
        else:
            return -1.0, []

    # Discount attractiveness
    if discount >= 40:
        score += 20
        reasons.append(f"Strong discount {discount:.0f}% OFF")
    elif discount >= 25:
        score += 12
        reasons.append(f"Good discount {discount:.0f}% OFF")
    elif discount >= 10:
        score += 5

    if min_discount_pct is not None:
        if discount < min_discount_pct:
            return -1.0, []
        score += 8
        reasons.append(f"Meets discount filter (≥{min_discount_pct:.0f}%)")

    # Preferred retailer
    if prefer_retailer:
        if normalize_token(product["best_retailer"]) == normalize_token(prefer_retailer):
            score += 10
            reasons.append(f"Preferred retailer: {product['best_retailer']}")
        else:
            score -= 4

    # Unit-price value signal
    up = product.get("unit_price")
    if up is not None and up > 0:
        if up <= 0.08:
            score += 8
            reasons.append(f"Strong per-unit value (A${up:.4f}/ea)")
        elif up <= 0.15:
            score += 3

    # Light AU-Asian profile hints (non-medical)
    if "vitamin d" in blob or "뼈건강" in tags:
        score += 3
        reasons.append("Vitamin D / bone support — commonly useful for indoor city lifestyles")
    if alias_in_blob("iron", blob) or "여성건강" in tags:
        score += 2
    if "omega" in blob or "혈행" in tags:
        score += 2

    if not reasons:
        reasons.append("Included based on current deal pricing")

    return round(score, 2), reasons


def recommend_supplements(
    health_goal: Sequence[str] | str | None = None,
    prefer_ingredients: Sequence[str] | str | None = None,
    exclude_ingredients: Sequence[str] | str | None = None,
    max_price: float | None = None,
    retailer: str | None = None,
    min_discount_pct: float | None = None,
    limit: int = 10,
    db_path: Path = DB_PATH,
    catalog: list[dict[str, Any]] | None = None,
    require_ingredient_match: bool = True,
) -> list[Recommendation]:
    """
    Filter and rank supplements for an AU-based Asian shopper profile.

    When prefer_ingredients is set and require_ingredient_match is True, only
    products that synonym-match at least one preferred nutrient are returned.
    """
    goals = expand_goals(health_goal)
    if isinstance(prefer_ingredients, str):
        prefer_queries = [p for p in re.split(r"[,|/·;]+", prefer_ingredients) if clean(p)]
    elif prefer_ingredients is None:
        prefer_queries = []
    else:
        prefer_queries = [clean(p) for p in prefer_ingredients if clean(p)]
    prefer = expand_ingredients(prefer_queries)
    exclude = expand_ingredients(exclude_ingredients)
    products = catalog if catalog is not None else load_catalog(db_path)

    ranked: list[Recommendation] = []
    for product in products:
        if exclude and any(alias_in_blob(ex, product_match_blob(product)) for ex in exclude):
            continue

        if prefer_queries and require_ingredient_match:
            if not any(product_matches_query(product, q) for q in prefer_queries):
                continue

        score, reasons = score_product(
            product,
            goals=goals,
            prefer_ingredients=prefer,
            prefer_queries=prefer_queries,
            max_price=max_price,
            prefer_retailer=retailer,
            min_discount_pct=min_discount_pct,
        )
        if score < 0:
            continue
        if (goals or prefer) and score < 15:
            continue

        ranked.append(_to_recommendation(product, score, reasons))

    def _has_photo(rec: Recommendation) -> bool:
        url = (rec.image_url or "").strip()
        return bool(url) and "static.example" not in url and url.startswith(("http://", "https://"))

    ranked.sort(
        key=lambda r: (
            -r.score,
            r.sale_price,
            0 if _has_photo(r) else 1,
            r.brand,
            r.product_name,
        )
    )
    return ranked[: max(1, limit)]


def best_deal_for_nutrient(
    query: str,
    *,
    max_price: float | None = None,
    retailer: str | None = None,
    catalog: list[dict[str, Any]] | None = None,
    db_path: Path = DB_PATH,
) -> Recommendation | None:
    """Cheapest in-budget deal that synonym-matches a single nutrient query."""
    products = catalog if catalog is not None else load_catalog(db_path)
    retailer_n = normalize_token(retailer) if retailer else None
    candidates: list[dict[str, Any]] = []
    for product in products:
        sale = to_float(product.get("sale_price"))
        if sale is None:
            continue
        if max_price is not None and sale > max_price:
            continue
        if retailer_n and normalize_token(product.get("best_retailer")) != retailer_n:
            continue
        if product_matches_query(product, query):
            candidates.append(product)
    if not candidates:
        return None

    def _photo_rank(p: dict[str, Any]) -> int:
        url = (p.get("image_url") or "").strip()
        return 0 if url.startswith(("http://", "https://")) and "static.example" not in url else 1

    candidates.sort(
        key=lambda p: (
            float(p["sale_price"]),
            _photo_rank(p),
            normalize_token(p.get("brand")),
            normalize_token(p.get("product_name")),
        )
    )
    best = candidates[0]
    return _to_recommendation(
        best,
        score=90.0,
        reasons=[f"Best price for {clean(query)} (A${float(best['sale_price']):.2f})"],
    )


def recommend_for_selected_nutrients(
    nutrient_queries: Sequence[str],
    nutrient_labels: Sequence[str] | None = None,
    *,
    max_price: float | None = None,
    retailer: str | None = None,
    limit: int = 12,
    catalog: list[dict[str, Any]] | None = None,
    db_path: Path = DB_PATH,
    user_location: Any = None,
) -> tuple[list[tuple[str, Recommendation]], list[Recommendation]]:
    """
    Guarantee ≥1 cheapest deal per selected nutrient (when catalog coverage exists),
    then fill remaining slots with other matching deals sorted by sale price.

    When user_location is provided, each deal is annotated with the nearest real
    branch (distance km + walk/drive ETA) for its retailer.
    """
    products = catalog if catalog is not None else load_catalog(db_path)
    queries = [clean(q) for q in nutrient_queries if clean(q)]
    labels = list(nutrient_labels or [])
    while len(labels) < len(queries):
        labels.append(queries[len(labels)])

    per_nutrient: list[tuple[str, Recommendation]] = []
    seen_ids: set[str] = set()
    for label, query in zip(labels, queries):
        best = best_deal_for_nutrient(
            query,
            max_price=max_price,
            retailer=retailer,
            catalog=products,
            db_path=db_path,
        )
        if best is None:
            continue
        per_nutrient.append((label, best))
        seen_ids.add(best.product_id)

    # Additional matching deals (any selected nutrient), cheapest first.
    extras = recommend_supplements(
        prefer_ingredients=queries,
        max_price=max_price,
        retailer=retailer,
        limit=max(limit * 4, 40),
        catalog=products,
        db_path=db_path,
        require_ingredient_match=True,
    )
    extras_sorted = sorted(
        extras,
        key=lambda r: (
            r.sale_price,
            0
            if (r.image_url or "").startswith(("http://", "https://"))
            and "static.example" not in (r.image_url or "")
            else 1,
            -(r.discount_pct or 0),
            -float(r.score or 0),
            r.brand or "",
        ),
    )

    combined: list[Recommendation] = []
    for _, rec in per_nutrient:
        if rec.product_id not in {c.product_id for c in combined}:
            combined.append(rec)
    for rec in extras_sorted:
        if rec.product_id in seen_ids or rec.product_id in {c.product_id for c in combined}:
            continue
        combined.append(rec)
        if len(combined) >= max(limit, len(per_nutrient)):
            break

    # Ensure per-nutrient winners always appear even if limit is small.
    if len(combined) < len(per_nutrient):
        combined = [rec for _, rec in per_nutrient]

    combined = combined[: max(limit, len(per_nutrient))]
    # Guarantee photo/brand/title/price/url all belong to one SKU — drop
    # cross-brand / cross-SKU contaminated CDN images before UI render.
    image_brands = build_image_brand_index(products)
    image_skus = build_image_sku_index(products)
    per_nutrient = [
        (
            label,
            scrub_recommendation_image(
                rec, image_brands=image_brands, image_skus=image_skus
            ),
        )
        for label, rec in per_nutrient
    ]
    combined = [
        scrub_recommendation_image(
            rec, image_brands=image_brands, image_skus=image_skus
        )
        for rec in combined
    ]
    if user_location is not None:
        cache: dict[str, NearestStore | None] = {}
        per_nutrient = [
            (label, attach_nearest_store(rec, user_location, cache=cache))
            for label, rec in per_nutrient
        ]
        combined = attach_nearest_stores(combined, user_location)

    return per_nutrient, combined


def recommendations_to_dicts(rows: Iterable[Recommendation]) -> list[dict[str, Any]]:
    return [asdict(r) for r in rows]


def save_recommendations_json(rows: list[Recommendation], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(recommendations_to_dicts(rows), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


def save_recommendations_csv(rows: list[Recommendation], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(asdict(rows[0]).keys()) if rows else [
        "product_id",
        "brand",
        "product_name",
        "main_ingredient",
        "health_tags",
        "best_retailer",
        "sale_price",
        "regular_price",
        "discount_pct",
        "unit_price",
        "product_url",
        "score",
        "reason",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in recommendations_to_dicts(rows):
            writer.writerow(row)
    return path


def print_recommendations(title: str, rows: list[Recommendation]) -> None:
    print(f"\n=== {title} ===")
    if not rows:
        print("추천 결과가 없습니다. 조건을 완화해 보세요.")
        return
    for i, r in enumerate(rows, 1):
        disc = f"{r.discount_pct:.0f}%" if r.discount_pct is not None else "-"
        unit = f"A${r.unit_price:.4f}" if r.unit_price is not None else "-"
        print(
            f"{i}. [{r.brand}] {r.product_name}  "
            f"| {r.main_ingredient or '-'} | tags={r.health_tags or '-'} "
            f"| {r.best_retailer} A${r.sale_price:.2f} ({disc}) "
            f"| unit={unit} | score={r.score:.1f}"
        )
        print(f"   이유: {r.reason}")


SAMPLE_SCENARIOS = [
    {
        "name": "피로·면역 개선, 예산 $30 이하",
        "kwargs": {
            "health_goal": ["피로", "면역"],
            "max_price": 30.0,
            "limit": 5,
        },
    },
    {
        "name": "뼈건강·혈행, 50% 할인 중심",
        "kwargs": {
            "health_goal": ["뼈건강", "혈행"],
            "min_discount_pct": 40.0,
            "limit": 5,
        },
    },
    {
        "name": "마그네슘 선호 / 철분 제외, Coles 우선, 예산 $25",
        "kwargs": {
            "health_goal": "수면",
            "prefer_ingredients": "magnesium",
            "exclude_ingredients": "iron",
            "retailer": "Coles",
            "max_price": 25.0,
            "limit": 5,
        },
    },
]


def run_sample_scenarios(
    *,
    save_json: Path | None = None,
    save_csv: Path | None = None,
    db_path: Path = DB_PATH,
) -> dict[str, list[Recommendation]]:
    catalog = load_catalog(db_path)
    bundled: dict[str, list[Recommendation]] = {}
    flat: list[dict[str, Any]] = []

    for scenario in SAMPLE_SCENARIOS:
        rows = recommend_supplements(catalog=catalog, **scenario["kwargs"])
        bundled[scenario["name"]] = rows
        print_recommendations(scenario["name"], rows)
        for row in rows:
            payload = asdict(row)
            payload["scenario"] = scenario["name"]
            flat.append(payload)

    if save_json:
        save_json.parent.mkdir(parents=True, exist_ok=True)
        save_json.write_text(
            json.dumps(
                {
                    name: recommendations_to_dicts(rows)
                    for name, rows in bundled.items()
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        print(f"\nSaved JSON → {save_json}")

    if save_csv:
        save_csv.parent.mkdir(parents=True, exist_ok=True)
        fields = (
            ["scenario"] + list(asdict(next(iter(bundled.values()))[0]).keys())
            if any(bundled.values())
            else ["scenario"]
        )
        # stable fields even if empty
        if flat:
            fields = list(flat[0].keys())
        with save_csv.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            for row in flat:
                writer.writerow(row)
        print(f"Saved CSV  → {save_csv}")

    return bundled


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Recommend AU supermarket/pharmacy supplement deals."
    )
    parser.add_argument("--db", type=Path, default=DB_PATH)
    parser.add_argument("--health-goal", default=None, help="예: 피로,면역")
    parser.add_argument("--prefer", default=None, help="선호 성분")
    parser.add_argument("--exclude", default=None, help="제외 성분")
    parser.add_argument("--max-price", type=float, default=None)
    parser.add_argument("--retailer", default=None)
    parser.add_argument("--min-discount", type=float, default=None)
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument(
        "--json",
        nargs="?",
        const=str(DEFAULT_JSON),
        default=None,
        help="Save JSON (default path if flag present)",
    )
    parser.add_argument(
        "--csv",
        nargs="?",
        const=str(DEFAULT_CSV),
        default=None,
        help="Save CSV (default path if flag present)",
    )
    parser.add_argument(
        "--samples",
        action="store_true",
        help="Run built-in Asian AU shopper sample scenarios",
    )
    args = parser.parse_args()

    json_path = Path(args.json) if args.json else None
    csv_path = Path(args.csv) if args.csv else None

    # Default demo mode when executed directly without filters
    if args.samples or not any(
        [
            args.health_goal,
            args.prefer,
            args.exclude,
            args.max_price,
            args.retailer,
            args.min_discount,
        ]
    ):
        run_sample_scenarios(
            save_json=json_path or DEFAULT_JSON,
            save_csv=csv_path or DEFAULT_CSV,
            db_path=args.db,
        )
        return

    rows = recommend_supplements(
        health_goal=args.health_goal,
        prefer_ingredients=args.prefer,
        exclude_ingredients=args.exclude,
        max_price=args.max_price,
        retailer=args.retailer,
        min_discount_pct=args.min_discount,
        limit=args.limit,
        db_path=args.db,
    )
    print_recommendations("Custom recommendation", rows)
    if json_path:
        save_recommendations_json(rows, json_path)
        print(f"Saved JSON → {json_path}")
    if csv_path:
        save_recommendations_csv(rows, csv_path)
        print(f"Saved CSV  → {csv_path}")


if __name__ == "__main__":
    main()
