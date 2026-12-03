"""Affiliate URL builder + click logging for VitaMatch AU deals.

Click logs store only product/retailer/price metadata plus an anonymous
session_id (UUID). No name, email, or account data is collected.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from database import DB_PATH, get_connection, init_db

DEFAULT_AFFILIATE_TAG = "vitamatch_au"


def affiliate_tag() -> str:
    return (os.getenv("AFFILIATE_TAG") or DEFAULT_AFFILIATE_TAG).strip() or DEFAULT_AFFILIATE_TAG


def normalize_outbound_url(url: str | None) -> str:
    """Decode accidental HTML entities and require a real http(s) URL."""
    import html as _html

    raw = _html.unescape((url or "").strip())
    # Guard against double-encoded &amp;amp; left in pasted links.
    for _ in range(2):
        if "&amp;" not in raw.lower():
            break
        raw = _html.unescape(raw)
    if raw.startswith("//"):
        raw = "https:" + raw
    if not raw.startswith(("http://", "https://")):
        return ""
    parts = urlparse(raw)
    if not parts.netloc:
        return ""
    return raw


def build_affiliate_url(url: str | None, *, tag: str | None = None) -> str:
    """Append utm_source=vitamatch&aff_id={tag} via urlencode (never string + &amp;)."""
    raw = normalize_outbound_url(url)
    if not raw:
        return ""

    aff = (tag or affiliate_tag()).strip() or DEFAULT_AFFILIATE_TAG
    parts = urlparse(raw)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query["utm_source"] = "vitamatch"
    query["aff_id"] = aff
    return urlunparse(parts._replace(query=urlencode(query)))


def resolve_deal_url(
    product_url: str | None,
    affiliate_url: str | None = None,
) -> str:
    """Prefer affiliate_url only when it lands on the same retailer as product_url."""
    from offer_integrity import retailer_from_product_url

    product = normalize_outbound_url(product_url)
    affiliate = normalize_outbound_url(affiliate_url)
    preferred = product
    if affiliate:
        aff_r = retailer_from_product_url(affiliate)
        page_r = retailer_from_product_url(product) if product else None
        if not product or not page_r or not aff_r or aff_r == page_r:
            preferred = affiliate
        # else: affiliate points at a different store — keep product_url
    if not preferred:
        return ""
    return build_affiliate_url(preferred)


def log_click(
    *,
    product_name: str,
    retailer: str | None,
    sale_price: float | None,
    flow_type: str,
    session_id: str | None = None,
    db_path: Path = DB_PATH,
) -> int:
    """Insert a click_logs row keyed by anonymous session_id (no PII).

    Returns new row id (0 on failure).
    """
    init_db(db_path)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    anon = (session_id or "").strip() or None
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO click_logs (
                clicked_at, product_name, retailer, sale_price, flow_type, session_id
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                now,
                (product_name or "Unknown")[:240],
                (retailer or "")[:120] or None,
                float(sale_price) if sale_price is not None else None,
                (flow_type or "guide")[:64],
                (anon[:64] if anon else None),
            ),
        )
        conn.commit()
        return int(cur.lastrowid or 0)


def append_session_event(
    events: list[dict[str, Any]] | None,
    *,
    name: str,
    meta: dict[str, Any] | None = None,
    counters: dict[str, int] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Append a lightweight in-session funnel event (no PII) for conversion analysis."""
    bucket = list(events or [])
    counts = dict(counters or {})
    key = (name or "event").strip()[:64] or "event"
    counts[key] = int(counts.get(key) or 0) + 1
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    payload = {"ts": now, "event": key, "n": counts[key]}
    if meta:
        # Keep values JSON-friendly and short.
        clean_meta: dict[str, Any] = {}
        for k, v in list(meta.items())[:12]:
            if v is None:
                continue
            if isinstance(v, (int, float, bool)):
                clean_meta[str(k)[:40]] = v
            else:
                clean_meta[str(k)[:40]] = str(v)[:160]
        if clean_meta:
            payload["meta"] = clean_meta
    bucket.append(payload)
    # Cap memory — keep the newest 200 events.
    if len(bucket) > 200:
        bucket = bucket[-200:]
    return bucket, counts


def deal_link_meta(row: Any) -> dict[str, Any]:
    """Normalize deal fields from Recommendation or dict."""
    if isinstance(row, dict):
        return {
            "product_name": row.get("product_name") or row.get("raw_title") or "Supplement",
            "retailer": row.get("best_retailer") or row.get("retailer"),
            "sale_price": row.get("sale_price"),
            "product_url": row.get("product_url"),
            "affiliate_url": row.get("affiliate_url"),
        }
    return {
        "product_name": getattr(row, "product_name", None)
        or getattr(row, "raw_title", None)
        or "Supplement",
        "retailer": getattr(row, "best_retailer", None),
        "sale_price": getattr(row, "sale_price", None),
        "product_url": getattr(row, "product_url", None),
        "affiliate_url": getattr(row, "affiliate_url", None),
    }
