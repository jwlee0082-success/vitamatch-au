#!/usr/bin/env python3
"""Locked single-SKU catalog for VitaMatch AU deal cards.

Every commercial field for a card must come from ONE SkuRecord:
sku_id, nutrient, brand, product_name, image_url, strength, unit_count,
unit_price_estimate, offline retailer/url, optional verified price, weekly flags.

Never combine image / name / price / URL from different sources at render time.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable

from database import DB_PATH, get_connection, init_db

# Wednesday weekly-deal highlight window (AU local intent — stamp is ISO date).
DEFAULT_DEAL_UPDATED_AT = "2026-11-26"

# Explicit loadable packshots keyed by sku_id (http CDN only — never cross-SKU bleed).
# Used when the offline retailer has no derivable CDN (e.g. Chemist Warehouse).
SKU_IMAGE_OVERRIDES: dict[str, str] = {
    # Public retailer CDNs verified for these exact SKUs / pack sizes.
    "blackmores-vitaminb12-100mcg-75-7452eaccd0": (
        "https://cdn1.woolworths.media/content/wowproductimages/medium/1122171843.jpg"
    ),
    "blackmores-bioironadvancedenergy-30-645fd867a6": (
        "https://cdn.productimages.coles.com.au/productimages/2/2268988.jpg"
    ),
    "blackmores-vitamind3immune-1000iu-200-b24a093cd7": (
        "https://cdn.productimages.coles.com.au/productimages/9/9001782.jpg"
    ),
    "blackmores-vitamincimmune-500mg-120-5ca275baa7": (
        "https://cdn.productimages.coles.com.au/productimages/2/2837959.jpg"
    ),
    "blackmores-coq10hearthealth-150mg-30-b0ab8e7ffc": (
        "https://cdn.productimages.coles.com.au/productimages/1/1295588.jpg"
    ),
}


@dataclass(frozen=True)
class SkuRecord:
    sku_id: str
    nutrient: str
    brand: str
    product_name: str
    image_url: str | None
    strength: str | None
    unit_count: int | None
    unit_price_estimate: float | None
    offline_retailer: str | None
    offline_product_url: str | None
    # Estimates from the same offline offer row — never shown as Price verified.
    sale_price_estimate: float | None = None
    regular_price_estimate: float | None = None
    discount_pct_estimate: float | None = None
    # Live affiliate-feed verification only.
    price_verified: bool = False
    price_verified_at: str | None = None
    verified_price: float | None = None
    verified_retailer: str | None = None
    verified_product_url: str | None = None
    # P4 — Wednesday weekly deals flag.
    is_weekly_deal: bool = False
    deal_updated_at: str | None = None
    raw_title: str | None = None
    health_tags: str | None = None
    dose_amount: float | None = None
    dose_unit: str | None = None
    affiliate_url: str | None = None

    def to_catalog_dict(self) -> dict[str, Any]:
        """Shape expected by recommend._to_recommendation / scoring."""
        price = (
            float(self.verified_price)
            if self.price_verified and self.verified_price is not None
            else float(self.sale_price_estimate or 0.0)
        )
        retailer = (
            self.verified_retailer
            if self.price_verified and self.verified_retailer
            else self.offline_retailer
        ) or "Store"
        product_url = (
            self.verified_product_url
            if self.price_verified and self.verified_product_url
            else self.offline_product_url
        )
        return {
            "product_id": self.sku_id,
            "sku_id": self.sku_id,
            "brand": self.brand,
            "product_name": self.product_name,
            "main_ingredient": self.nutrient,
            "nutrient": self.nutrient,
            "dose_amount": self.dose_amount,
            "dose_unit": self.dose_unit,
            "total_count": self.unit_count,
            "strength": self.strength,
            "daily_serving": None,
            "health_tags": self.health_tags,
            "best_retailer": retailer,
            "sale_price": price,
            "regular_price": self.regular_price_estimate,
            "discount_pct": self.discount_pct_estimate,
            "unit_price": self.unit_price_estimate,
            "unit_price_estimate": self.unit_price_estimate,
            "product_url": product_url,
            "image_url": self.image_url,
            "raw_title": self.raw_title or f"{self.brand} {self.product_name}",
            "affiliate_url": self.affiliate_url,
            "scraped_at": None,
            "price_verified": bool(self.price_verified),
            "price_verified_at": self.price_verified_at if self.price_verified else None,
            "is_weekly_deal": bool(self.is_weekly_deal),
            "deal_updated_at": self.deal_updated_at,
            "offline_retailer": self.offline_retailer,
            "offline_product_url": self.offline_product_url,
        }


def _clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def _to_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_int(value: Any) -> int | None:
    num = _to_float(value)
    return int(num) if num is not None else None


def _recover_text(text: str | None) -> str:
    value = _clean(text)
    if value.startswith("{") and ("en" in value or "ko" in value or "zh" in value):
        m = re.search(r"['\"]en['\"]\s*:\s*['\"]([^'\"]+)['\"]", value)
        if m:
            return _clean(m.group(1))
    return value


def _packshot_from_url(product_url: str | None) -> str | None:
    from recommend import retailer_packshot_from_product_url

    return retailer_packshot_from_product_url(product_url)


def _unit_price(
    sale: float | None,
    total_count: int | None,
    dose_amount: float | None,
) -> float | None:
    if sale is None:
        return None
    if total_count and total_count > 0:
        return round(sale / total_count, 4)
    if dose_amount and dose_amount > 0:
        return round(sale / dose_amount, 6)
    return None


def _strength_label(dose_amount: float | None, dose_unit: str | None) -> str | None:
    if dose_amount is None:
        return None
    unit = _clean(dose_unit)
    amount = f"{dose_amount:g}"
    return f"{amount}{unit}" if unit else amount


# Hand-picked Wednesday weekly deal SKU ids (rotated by deal_updated_at).
WEEKLY_DEAL_SKU_IDS: frozenset[str] = frozenset(
    {
        "swisse-ultiboostiron-30-d0c0ae639a",
        "blackmores-vitaminb12-100mcg-75-7452eaccd0",
        "blackmores-bioironadvancedenergy-30-645fd867a6",
        "blackmores-vitamind3immune-1000iu-200-b24a093cd7",
        "blackmores-vitamincimmune-500mg-120-5ca275baa7",
        "blackmores-coq10hearthealth-150mg-30-b0ab8e7ffc",
        "healthycare-fishoilomega3-1000mg-400-987ce6eb1f",
        "ultralifeeffervescen-magnesiumlemon-20-89ff9570ca",
        "wagner-highstrengthzinc-120-029435c3eb",
        "naturesown-vitaminb12vitaminbforenergy-1000mcg-60-6c00666162",
        "blackmores-magnesiumglycinate-100-57264f",
        "ostelin-kidsvitamindcalcium-90-738b45a35",
    }
)


def _sku_from_joined_row(row: Any) -> SkuRecord | None:
    """Build one locked SKU from a single products_master × weekly_deals join row."""
    from offer_integrity import (
        coerce_retailer_to_url,
        image_matches_offer_retailer,
        sanitize_offer_dict,
    )

    sale = _to_float(row["sale_price"])
    if sale is None:
        return None
    product_url = _clean(str(row["product_url"] or "")) or None
    if not product_url:
        return None
    brand = _recover_text(row["brand"])
    product_name = _recover_text(row["product_name"])
    if not brand and not product_name:
        return None
    nutrient = _recover_text(row["main_ingredient"]) or "Supplement"
    dose_amount = _to_float(row["dose_amount"])
    dose_unit = _clean(row["dose_unit"]) or None
    unit_count = _to_int(row["total_count"])
    image_url = _clean(str(row["image_url"] or "")) or None
    sku_id = _clean(str(row["product_id"] or ""))
    # Prefer packshot derived from THIS row's product_url (same offer).
    derived = _packshot_from_url(product_url)
    if derived:
        image_url = derived
    # Explicit SKU override when retailer CDN cannot be derived (still 1:1 mapped).
    if not image_url and sku_id in SKU_IMAGE_OVERRIDES:
        image_url = SKU_IMAGE_OVERRIDES[sku_id]
    retailer = coerce_retailer_to_url(row["retailer"], product_url)
    if image_url and not image_matches_offer_retailer(
        image_url, retailer=retailer, product_url=product_url
    ):
        # Keep override even when CDN host differs from offline retailer domain —
        # overrides are curated 1:1 SKU locks, not cross-product scrapes.
        if sku_id not in SKU_IMAGE_OVERRIDES or image_url != SKU_IMAGE_OVERRIDES.get(sku_id):
            image_url = derived
    if not image_url and sku_id in SKU_IMAGE_OVERRIDES:
        image_url = SKU_IMAGE_OVERRIDES[sku_id]
    # Live verification is never inferred from scrapes.
    verified_at = _clean(str(row["price_verified_at"] or "")) or None
    price_verified = False
    verified_price = None
    if verified_at:
        # Explicit column only — still require freshness via offer_integrity.
        from offer_integrity import is_price_verified

        price_verified = is_price_verified(verified_at)
        if price_verified:
            verified_price = sale
        else:
            verified_at = None

    affiliate_url = None
    if "affiliate_url" in row.keys():
        affiliate_url = _clean(str(row["affiliate_url"] or "")) or None

    sanitized = sanitize_offer_dict(
        {
            "best_retailer": retailer,
            "product_url": product_url,
            "image_url": image_url,
            "affiliate_url": affiliate_url,
            "price_verified_at": verified_at,
        }
    )
    if not sku_id:
        return None
    # Re-apply curated 1:1 overrides after sanitize (CDN host may differ from offline store).
    if sku_id in SKU_IMAGE_OVERRIDES:
        sanitized["image_url"] = SKU_IMAGE_OVERRIDES[sku_id]
    is_weekly = sku_id in WEEKLY_DEAL_SKU_IDS
    return SkuRecord(
        sku_id=sku_id,
        nutrient=nutrient,
        brand=brand or "Unknown",
        product_name=product_name or _recover_text(row["raw_title"]) or "Supplement",
        image_url=sanitized.get("image_url"),
        strength=_strength_label(dose_amount, dose_unit),
        unit_count=unit_count,
        unit_price_estimate=_unit_price(sale, unit_count, dose_amount),
        offline_retailer=sanitized.get("best_retailer") or retailer,
        offline_product_url=sanitized.get("product_url") or product_url,
        sale_price_estimate=sale,
        regular_price_estimate=_to_float(row["regular_price"]),
        discount_pct_estimate=_to_float(row["discount_pct"]),
        price_verified=price_verified,
        price_verified_at=verified_at if price_verified else None,
        verified_price=verified_price if price_verified else None,
        verified_retailer=(sanitized.get("best_retailer") if price_verified else None),
        verified_product_url=(sanitized.get("product_url") if price_verified else None),
        is_weekly_deal=is_weekly,
        deal_updated_at=DEFAULT_DEAL_UPDATED_AT if is_weekly else None,
        raw_title=_recover_text(row["raw_title"]) or None,
        health_tags=_clean(row["health_tags"]) or None,
        dose_amount=dose_amount,
        dose_unit=dose_unit,
        affiliate_url=sanitized.get("affiliate_url"),
    )


def build_locked_skus(db_path: Path = DB_PATH) -> list[SkuRecord]:
    """Load DB deals into locked SkuRecords (cheapest offline offer per sku_id)."""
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
              AND d.product_url IS NOT NULL
              AND TRIM(d.product_url) != ''
            ORDER BY m.product_id, d.sale_price ASC
            """
        ).fetchall()

    best: dict[str, SkuRecord] = {}
    by_url: dict[str, SkuRecord] = {}
    for row in rows:
        sku = _sku_from_joined_row(row)
        if sku is None:
            continue
        current = best.get(sku.sku_id)
        if current is None or float(sku.sale_price_estimate or 1e9) < float(
            current.sale_price_estimate or 1e9
        ):
            best[sku.sku_id] = sku
        # Collapse duplicate product_ids that share the same offline URL.
        url_key = (sku.offline_product_url or "").strip().lower()
        if url_key:
            prev = by_url.get(url_key)
            if prev is None or float(sku.sale_price_estimate or 1e9) < float(
                prev.sale_price_estimate or 1e9
            ):
                by_url[url_key] = sku

    # Prefer URL-unique set (drops dict-dump twin SKUs).
    if by_url:
        merged = {s.sku_id: s for s in by_url.values()}
        # Keep any no-url leftovers (should be rare).
        for sku in best.values():
            if not (sku.offline_product_url or "").strip():
                merged[sku.sku_id] = sku
        return sorted(merged.values(), key=lambda s: (s.nutrient.lower(), s.brand.lower()))
    return sorted(best.values(), key=lambda s: (s.nutrient.lower(), s.brand.lower()))


def get_locked_catalog(db_path: Path = DB_PATH) -> list[SkuRecord]:
    return build_locked_skus(db_path)


def get_catalog_dicts(db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    """Primary catalog entry used by recommend/app — locked fields only."""
    return [sku.to_catalog_dict() for sku in get_locked_catalog(db_path)]


def sku_by_id(sku_id: str, catalog: Iterable[SkuRecord] | None = None) -> SkuRecord | None:
    want = _clean(sku_id)
    for sku in catalog or get_locked_catalog():
        if sku.sku_id == want:
            return sku
    return None


def mark_weekly_deals(sku_ids: Iterable[str]) -> frozenset[str]:
    """Normalize a set of SKU ids for Wednesday weekly-deal highlighting."""
    return frozenset(_clean(s) for s in sku_ids if _clean(s))


def catalog_snapshot(db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    """Debug/export helper — plain dicts of SkuRecord fields."""
    return [asdict(sku) for sku in get_locked_catalog(db_path)]
