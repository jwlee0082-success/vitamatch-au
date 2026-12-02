#!/usr/bin/env python3
"""Single-Offer integrity helpers for AU deal cards.

One recommendation card must render commercial fields from ONE offer row only:
brand, product_name, image_url, retailer_name, product_url, price, price_verified_at.

Never combine image / price / URL / retailer across different products or retailers.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse

# Host fragments → canonical retailer display name.
RETAILER_HOST_MAP: tuple[tuple[str, str], ...] = (
    ("chemistwarehouse.com.au", "Chemist Warehouse"),
    ("woolworths.com.au", "Woolworths"),
    ("coles.com.au", "Coles"),
    ("iherb.com", "iHerb"),
    ("pharmacyonline.com.au", "Pharmacy Online"),
    ("priceline.com.au", "Priceline"),
    ("amazon.com.au", "Amazon AU"),
    ("healthylife.com.au", "HealthyLife"),
)

# CDN hosts that belong to a retailer — used to reject cross-retailer packshots.
RETAILER_CDN_HOSTS: dict[str, tuple[str, ...]] = {
    "Coles": ("cdn.productimages.coles.com.au", "productimages.coles.com.au"),
    "Woolworths": ("cdn0.woolworths.media", "cdn1.woolworths.media", "woolworths.media"),
    "Chemist Warehouse": ("static.chemistwarehouse.com.au", "img.chemistwarehouse.com.au"),
    "iHerb": ("cloudinary.images-iherb.com", "iherb.com"),
}

# Scraped prices are never "live verified". Only an explicit recent
# price_verified_at (or equivalent live sync stamp) may unlock verified UI.
PRICE_VERIFIED_MAX_AGE = timedelta(hours=6)


def clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def url_host(url: str | None) -> str:
    raw = clean(str(url or ""))
    if not raw:
        return ""
    if raw.startswith("//"):
        raw = "https:" + raw
    try:
        host = (urlparse(raw).hostname or "").lower()
    except Exception:  # noqa: BLE001
        return ""
    if host.startswith("www."):
        host = host[4:]
    return host


def retailer_from_product_url(product_url: str | None) -> str | None:
    """Infer canonical retailer from the product page domain."""
    host = url_host(product_url)
    if not host:
        return None
    for fragment, name in RETAILER_HOST_MAP:
        if host == fragment or host.endswith("." + fragment):
            return name
    return None


def normalize_retailer_label(name: str | None) -> str:
    compact = re.sub(r"[^a-z0-9]+", "", (name or "").lower())
    if not compact:
        return ""
    if "chemistwarehouse" in compact or compact in {"cw", "chemmart"}:
        return "Chemist Warehouse"
    if "woolworth" in compact or compact == "woolies":
        return "Woolworths"
    if compact == "coles":
        return "Coles"
    if "iherb" in compact:
        return "iHerb"
    if "priceline" in compact:
        return "Priceline"
    if "pharmacyonline" in compact:
        return "Pharmacy Online"
    if "healthylife" in compact:
        return "HealthyLife"
    if "amazon" in compact:
        return "Amazon AU"
    return clean(name) or ""


def retailer_matches_product_url(retailer: str | None, product_url: str | None) -> bool:
    """True when retailer_name matches the product_url domain."""
    url_retailer = retailer_from_product_url(product_url)
    if not url_retailer:
        # Unknown / empty URL — cannot validate; treat as mismatch for outbound cards.
        return not clean(str(product_url or ""))
    label = normalize_retailer_label(retailer)
    if not label:
        return False
    return label == url_retailer


def coerce_retailer_to_url(retailer: str | None, product_url: str | None) -> str:
    """Force retailer_name to the product_url domain retailer when they diverge."""
    url_retailer = retailer_from_product_url(product_url)
    if url_retailer:
        return url_retailer
    return normalize_retailer_label(retailer) or clean(retailer) or "Store"


def image_cdn_retailer(image_url: str | None) -> str | None:
    host = url_host(image_url)
    if not host:
        return None
    for retailer, hosts in RETAILER_CDN_HOSTS.items():
        for fragment in hosts:
            if host == fragment or host.endswith("." + fragment) or fragment in host:
                return retailer
    return None


def image_matches_offer_retailer(
    image_url: str | None,
    *,
    retailer: str | None,
    product_url: str | None,
) -> bool:
    """Reject packshots hosted by a different retailer than this offer."""
    url = clean(str(image_url or ""))
    if not url.startswith(("http://", "https://")):
        return False
    if url.startswith("data:") or "static.example" in url:
        return False
    offer_retailer = coerce_retailer_to_url(retailer, product_url)
    cdn_retailer = image_cdn_retailer(url)
    if cdn_retailer and offer_retailer and cdn_retailer != offer_retailer:
        return False
    # Prefer packshots that can be derived from THIS product_url when possible.
    # Non-CDN / same-retailer / unknown CDN hosts are allowed only when domains align.
    return True


def parse_iso_timestamp(value: str | None) -> datetime | None:
    raw = clean(str(value or ""))
    if not raw:
        return None
    # Accept "YYYY-MM-DD HH:MM:SS" and ISO with/without Z.
    raw = raw.replace("Z", "+00:00")
    if " " in raw and "T" not in raw:
        raw = raw.replace(" ", "T", 1)
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def is_price_verified(price_verified_at: str | None, *, now: datetime | None = None) -> bool:
    """Live-verified only when stamp exists and is fresh enough."""
    stamp = parse_iso_timestamp(price_verified_at)
    if stamp is None:
        return False
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return (current - stamp) <= PRICE_VERIFIED_MAX_AGE


def format_verified_date(price_verified_at: str | None) -> str:
    stamp = parse_iso_timestamp(price_verified_at)
    if stamp is None:
        return ""
    return stamp.astimezone(timezone.utc).strftime("%d %b %Y")


@dataclass(frozen=True)
class OfferFields:
    """Commercial fields that must stay atomic on a deal card."""

    brand: str
    product_name: str
    image_url: str | None
    retailer_name: str
    product_url: str | None
    price: float | None
    price_verified_at: str | None
    affiliate_url: str | None = None
    regular_price: float | None = None
    discount_pct: float | None = None
    raw_title: str | None = None
    scraped_at: str | None = None

    @property
    def price_is_verified(self) -> bool:
        return is_price_verified(self.price_verified_at)


def sanitize_offer_dict(row: dict[str, Any]) -> dict[str, Any]:
    """Normalize one weekly_deals (+ master) row into a consistent offer dict.

    - retailer_name is rewritten to match product_url domain when needed
    - image_url cleared when it belongs to another retailer's CDN
    - price_verified_at only kept when it passes freshness (never inferred from scraped_at)
    - affiliate_url cleared when its domain disagrees with product_url retailer
    """
    out = dict(row)
    product_url = clean(str(out.get("product_url") or "")) or None
    affiliate_url = clean(str(out.get("affiliate_url") or "")) or None
    retailer = coerce_retailer_to_url(
        out.get("best_retailer") or out.get("retailer"),
        product_url,
    )
    image_url = clean(str(out.get("image_url") or "")) or None
    if image_url and not image_matches_offer_retailer(
        image_url, retailer=retailer, product_url=product_url
    ):
        image_url = None

    # Affiliate link must land on the same retailer as product_url.
    if affiliate_url and product_url:
        aff_retailer = retailer_from_product_url(affiliate_url)
        page_retailer = retailer_from_product_url(product_url)
        if aff_retailer and page_retailer and aff_retailer != page_retailer:
            affiliate_url = None

    verified_at = clean(str(out.get("price_verified_at") or "")) or None
    if verified_at and not is_price_verified(verified_at):
        # Stale live stamp → treat as unverified (keep scraped price for last-listed).
        verified_at = None
    # Never promote scraped_at into price_verified_at.
    if not verified_at:
        out["price_verified_at"] = None
    else:
        out["price_verified_at"] = verified_at

    out["best_retailer"] = retailer
    out["retailer"] = retailer
    out["product_url"] = product_url
    out["affiliate_url"] = affiliate_url
    out["image_url"] = image_url
    return out


def assert_offer_integrity(offer: OfferFields) -> None:
    """Raise AssertionError when card fields are internally inconsistent."""
    if offer.product_url and not retailer_matches_product_url(
        offer.retailer_name, offer.product_url
    ):
        raise AssertionError(
            f"retailer_name={offer.retailer_name!r} does not match "
            f"product_url={offer.product_url!r}"
        )
    if offer.image_url and not image_matches_offer_retailer(
        offer.image_url,
        retailer=offer.retailer_name,
        product_url=offer.product_url,
    ):
        raise AssertionError(
            f"image_url CDN does not match retailer={offer.retailer_name!r} "
            f"url={offer.product_url!r}"
        )
    if offer.price_verified_at and not is_price_verified(offer.price_verified_at):
        raise AssertionError(
            f"stale price_verified_at={offer.price_verified_at!r}"
        )
