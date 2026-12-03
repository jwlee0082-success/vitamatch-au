#!/usr/bin/env python3
"""Approved online affiliate partners for VitaMatch AU (revenue track).

Only partners with is_active=True AND is_approved=True may appear in the
Online buy section. Offline Coles / Woolworths / Chemist Warehouse guides
are NOT affiliates — they use the separate local-store track.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse


@dataclass(frozen=True)
class AffiliatePartner:
    partner_id: str
    retailer_name: str
    domains: tuple[str, ...]
    # Legacy alias — prefer is_active + is_approved.
    enabled: bool
    search_base_url: str
    search_param: str
    is_active: bool = True
    is_approved: bool = False
    disclosure_short: str = "Affiliate partner"

    @property
    def is_live(self) -> bool:
        """Renderable in UI only when active and approved."""
        return bool(self.is_active and self.is_approved and self.enabled)


AFFILIATE_PARTNERS: tuple[AffiliatePartner, ...] = (
    AffiliatePartner(
        partner_id="iherb",
        retailer_name="iHerb",
        domains=("iherb.com",),
        enabled=True,
        is_active=True,
        is_approved=True,
        search_base_url="https://www.iherb.com/search",
        search_param="kw",
    ),
    # Mapped but not yet approved — Shop Amazon AU must stay hidden.
    AffiliatePartner(
        partner_id="amazon_au",
        retailer_name="Amazon AU",
        domains=("amazon.com.au",),
        enabled=True,
        is_active=True,
        is_approved=False,
        search_base_url="https://www.amazon.com.au/s",
        search_param="k",
    ),
    AffiliatePartner(
        partner_id="aussie_health",
        retailer_name="Aussie Health Products",
        domains=("aussiehealthproducts.com.au",),
        enabled=True,
        is_active=True,
        is_approved=True,
        search_base_url="https://www.aussiehealthproducts.com.au/search",
        search_param="q",
    ),
    AffiliatePartner(
        partner_id="pharmacy_online",
        retailer_name="Pharmacy Online",
        domains=("pharmacyonline.com.au",),
        enabled=False,
        is_active=False,
        is_approved=False,
        search_base_url="https://www.pharmacyonline.com.au/search",
        search_param="q",
    ),
)


def enabled_partners() -> list[AffiliatePartner]:
    """Partners that may be shown as Shop buttons."""
    return [p for p in AFFILIATE_PARTNERS if p.is_live]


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


def is_http_url(url: str | None) -> bool:
    raw = (url or "").strip()
    if not raw.startswith(("http://", "https://")):
        return False
    return bool(url_host(raw))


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
    """Build a search URL with urljoin + urlencode (never string-concat &amp;)."""
    q = (query or "").strip() or "vitamin"
    base = urljoin(partner.search_base_url, "")
    parts = urlparse(base)
    if not parts.scheme or not parts.netloc:
        return ""
    params = dict(parse_qsl(parts.query, keep_blank_values=True))
    params[partner.search_param] = q
    return urlunparse(parts._replace(query=urlencode(params)))


def validate_outbound_affiliate(
    *,
    retailer_name: str | None,
    url: str | None,
) -> tuple[bool, AffiliatePartner | None]:
    """Return (ok, partner) only when live partner name matches URL domain."""
    partner = partner_by_retailer_name(retailer_name)
    if partner is None or not partner.is_live:
        return False, None
    if not is_http_url(url):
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
    """Build validated search deep-links for every live (active+approved) partner."""
    query = f"{brand} {product_name}".strip()
    out: list[dict[str, str]] = []
    for partner in partners or enabled_partners():
        if not partner.is_live:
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
