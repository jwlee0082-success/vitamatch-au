#!/usr/bin/env python3
"""Approved online affiliate partners for VitaMatch AU (revenue track).

Only partners with enabled=True may appear in the Online buy section.
Offline Coles / Woolworths / Chemist Warehouse guides are NOT affiliates —
they use the separate local-store track.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence
from urllib.parse import quote_plus, urlparse


@dataclass(frozen=True)
class AffiliatePartner:
    partner_id: str
    retailer_name: str
    domains: tuple[str, ...]
    enabled: bool
    search_url_template: str  # must include {query}
    disclosure_short: str = "Affiliate partner"


AFFILIATE_PARTNERS: tuple[AffiliatePartner, ...] = (
    AffiliatePartner(
        partner_id="iherb",
        retailer_name="iHerb",
        domains=("iherb.com",),
        enabled=True,
        search_url_template="https://www.iherb.com/search?kw={query}",
    ),
    AffiliatePartner(
        partner_id="amazon_au",
        retailer_name="Amazon AU",
        domains=("amazon.com.au",),
        enabled=True,
        search_url_template="https://www.amazon.com.au/s?k={query}",
    ),
    AffiliatePartner(
        partner_id="aussie_health",
        retailer_name="Aussie Health Products",
        domains=("aussiehealthproducts.com.au",),
        enabled=True,
        search_url_template=(
            "https://www.aussiehealthproducts.com.au/search?q={query}"
        ),
    ),
    # Disabled by default — keep mapping ready without exposing in UI.
    AffiliatePartner(
        partner_id="pharmacy_online",
        retailer_name="Pharmacy Online",
        domains=("pharmacyonline.com.au",),
        enabled=False,
        search_url_template="https://www.pharmacyonline.com.au/search?q={query}",
    ),
)


def enabled_partners() -> list[AffiliatePartner]:
    return [p for p in AFFILIATE_PARTNERS if p.enabled]


def partner_by_id(partner_id: str | None) -> AffiliatePartner | None:
    key = (partner_id or "").strip().lower()
    if not key:
        return None
    for partner in AFFILIATE_PARTNERS:
        if partner.partner_id == key:
            return partner
    return None


def partner_by_retailer_name(name: str | None) -> AffiliatePartner | None:
    compact = "".join(ch for ch in (name or "").lower() if ch.isalnum())
    for partner in AFFILIATE_PARTNERS:
        want = "".join(ch for ch in partner.retailer_name.lower() if ch.isalnum())
        if compact and compact == want:
            return partner
    return None


def url_host(url: str | None) -> str:
    raw = (url or "").strip()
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


def partner_matches_url(partner: AffiliatePartner, url: str | None) -> bool:
    host = url_host(url)
    if not host:
        return False
    for domain in partner.domains:
        d = domain.lower()
        if host == d or host.endswith("." + d):
            return True
    return False


def build_partner_search_url(partner: AffiliatePartner, query: str) -> str:
    q = quote_plus((query or "").strip() or "vitamin")
    return partner.search_url_template.format(query=q)


def validate_outbound_affiliate(
    *,
    retailer_name: str | None,
    url: str | None,
) -> tuple[bool, AffiliatePartner | None]:
    """Return (ok, partner) only when enabled partner name matches URL domain."""
    partner = partner_by_retailer_name(retailer_name)
    if partner is None or not partner.enabled:
        return False, None
    if not partner_matches_url(partner, url):
        return False, None
    return True, partner


def affiliate_links_for_product(
    *,
    brand: str,
    product_name: str,
    partners: Sequence[AffiliatePartner] | None = None,
) -> list[dict[str, str]]:
    """Build validated search deep-links for every enabled partner."""
    query = f"{brand} {product_name}".strip()
    out: list[dict[str, str]] = []
    for partner in partners or enabled_partners():
        if not partner.enabled:
            continue
        url = build_partner_search_url(partner, query)
        ok, matched = validate_outbound_affiliate(
            retailer_name=partner.retailer_name,
            url=url,
        )
        if not ok or matched is None:
            continue
        out.append(
            {
                "partner_id": partner.partner_id,
                "retailer_name": partner.retailer_name,
                "product_url": url,
            }
        )
    return out
