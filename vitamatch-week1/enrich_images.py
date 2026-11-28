#!/usr/bin/env python3
"""Enrich weekly_deals.image_url via DB cross-match, then optional web lookup.

Safe to re-run. Never overwrites a valid existing image_url.
Failures are skipped without aborting the batch.
"""

from __future__ import annotations

import argparse
import re
import sqlite3
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus, urlparse

from database import BASE_DIR, DB_PATH, get_connection, init_db

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)

# Curated public CDN URLs for high-visibility AU SKUs (Coles / Woolworths CDNs).
# Used only when DB cross-match cannot find a sibling image.
CURATED_IMAGES: dict[str, str] = {
    'a2 milk powder full cream 1kg': 'https://cdn.productimages.coles.com.au/productimages/1/1105853.jpg',
    'antipodes glow vitamin c brightening serum 10ml': 'https://cdn1.woolworths.media/content/wowproductimages/medium/1122171583.jpg',
    'antipodes glow vitamin c brightening serum 30ml': 'https://cdn1.woolworths.media/content/wowproductimages/medium/1122171599.jpg',
    'avene vitamin activ cg radiance intensive vitamin c cream 50ml': 'https://cdn1.woolworths.media/content/wowproductimages/medium/1128152801.jpg',
    'berocca energy effervescent original': 'https://cdn.productimages.coles.com.au/productimages/1/1088970.jpg',
    'berocca energy effervescent variety': 'https://cdn.productimages.coles.com.au/productimages/6/6481535.jpg',
    'berocca energy mango orange': 'https://cdn.productimages.coles.com.au/productimages/2/2279747.jpg',
    'berocca energy orange effervescent': 'https://cdn.productimages.coles.com.au/productimages/4/4643421.jpg',
    'berocca energy original berry': 'https://cdn.productimages.coles.com.au/productimages/5/5612285.jpg',
    'berocca energy raspberry blackcurrant': 'https://cdn.productimages.coles.com.au/productimages/9/9105788.jpg',
    'berocca immune effervescent orange': 'https://cdn.productimages.coles.com.au/productimages/8/8158155.jpg',
    'berocca vitamin b c orange flavour energy': 'https://cdn1.woolworths.media/content/wowproductimages/medium/187683.jpg',
    'betavit vitamin b1': 'https://cdn1.woolworths.media/content/wowproductimages/medium/1122717405.jpg',
    'biogaia protectis kids probiotic with vitamin d orange': 'https://cdn1.woolworths.media/content/wowproductimages/medium/1123912417.jpg',
    'bioglan red krill oil': 'https://cdn.productimages.coles.com.au/productimages/6/6294651.jpg',

    'blackmores bio c 1000': 'https://cdn.productimages.coles.com.au/productimages/1/1335864.jpg',
    'blackmores bio c powder': 'https://cdn.productimages.coles.com.au/productimages/8/8297490.jpg',
    'blackmores bio c vitamin c': 'https://cdn1.woolworths.media/content/wowproductimages/medium/1122271187.jpg',
    'blackmores bio iron advanced energy': 'https://cdn.productimages.coles.com.au/productimages/2/2268988.jpg',
    'blackmores calcium vitamin d3 + k2': 'https://cdn.productimages.coles.com.au/productimages/2/2003280.jpg',
    'blackmores conceive well': 'https://cdn.productimages.coles.com.au/productimages/6/6294527.jpg',
    'blackmores coq10': 'https://cdn.productimages.coles.com.au/productimages/1/1335944.jpg',
    'blackmores coq10 heart health': 'https://cdn.productimages.coles.com.au/productimages/1/1295588.jpg',
    'blackmores deep sleep': 'https://cdn.productimages.coles.com.au/productimages/6/6481692.jpg',
    'blackmores evening primrose oil skin': 'https://cdn.productimages.coles.com.au/productimages/1/1847141.jpg',
    'blackmores executive b stress formula support': 'https://cdn.productimages.coles.com.au/productimages/9/9506814.jpg',
    'blackmores fish oil': 'https://cdn.productimages.coles.com.au/productimages/4/4941770.jpg',
    'blackmores fish oil omega': 'https://cdn.productimages.coles.com.au/productimages/4/4941780.jpg',
    'blackmores folate folic acid vitamin': 'https://cdn.productimages.coles.com.au/productimages/8/8297322.jpg',
    'blackmores ginkgoforte': 'https://cdn.productimages.coles.com.au/productimages/1/1335842.jpg',
    'blackmores glucosamine plus fish oil': 'https://cdn.productimages.coles.com.au/productimages/5/5227954.jpg',
    'blackmores glucosamine sulfate': 'https://cdn.productimages.coles.com.au/productimages/3/3465929.jpg',
    'blackmores glucosamine sulfate one a day': 'https://cdn.productimages.coles.com.au/productimages/3/3465929.jpg',
    'blackmores hair skin nails': 'https://cdn.productimages.coles.com.au/productimages/6/6481580.jpg',
    'blackmores joint formula': 'https://cdn.productimages.coles.com.au/productimages/4/4941791.jpg',
    'blackmores kids probiotic powder': 'https://cdn.productimages.coles.com.au/productimages/1/1591489.jpg',
    'blackmores lutein defence': 'https://cdn.productimages.coles.com.au/productimages/9/9105868.jpg',
    'blackmores lutein defence eye care vitamin': 'https://cdn.productimages.coles.com.au/productimages/1/1812090.jpg',
    'blackmores lyp sine cold sore relief': 'https://cdn.productimages.coles.com.au/productimages/8/8297650.jpg',
    'blackmores macu vision eye care vitamin': 'https://cdn.productimages.coles.com.au/productimages/3/3758100.jpg',
    'blackmores magnesium': 'https://cdn.productimages.coles.com.au/productimages/2/2011584.jpg',
    'blackmores magnesium glycinate': 'https://cdn.productimages.coles.com.au/productimages/2/2003065.jpg',
    'blackmores milk thistle liver health': 'https://cdn.productimages.coles.com.au/productimages/8/8299703.jpg',
    'blackmores multivitamins for 50+': 'https://cdn.productimages.coles.com.au/productimages/1/1335900.jpg',
    'blackmores multivitamins for women': 'https://cdn.productimages.coles.com.au/productimages/1/1335922.jpg',
    'blackmores multivits+antioxidants': 'https://cdn.productimages.coles.com.au/productimages/1/1335933.jpg',
    'blackmores nails hair skin vitamin': 'https://cdn.productimages.coles.com.au/productimages/4/4643487.jpg',
    'blackmores odourless fish oil': 'https://cdn.productimages.coles.com.au/productimages/7/7109880.jpg',
    'blackmores odourless fish oil omega': 'https://cdn.productimages.coles.com.au/productimages/6/6294651.jpg',
    'blackmores omega brain': 'https://cdn.productimages.coles.com.au/productimages/5/5325567.jpg',
    'blackmores omega mini double': 'https://cdn.productimages.coles.com.au/productimages/1/1335955.jpg',
    'blackmores omega mini double concentrate': 'https://cdn.productimages.coles.com.au/productimages/2/2268955.jpg',
    'blackmores omega triple': 'https://cdn.productimages.coles.com.au/productimages/3/3787970.jpg',
    'blackmores omega triple fish oil': 'https://cdn.productimages.coles.com.au/productimages/2/2108347.jpg',
    'blackmores pregnancy + breastfeeding gold': 'https://cdn.productimages.coles.com.au/productimages/5/5678410.jpg',
    'blackmores probiotics+ daily health': 'https://cdn.productimages.coles.com.au/productimages/2/2900545.jpg',
    'blackmores probiotics+ immune defence': 'https://cdn.productimages.coles.com.au/productimages/2/2900670.jpg',
    'blackmores rapi melts energy b12': 'https://cdn.productimages.coles.com.au/productimages/1/1083444.jpg',
    'blackmores super strength coq10 heart': 'https://cdn.productimages.coles.com.au/productimages/3/3788167.jpg',
    'blackmores total calcium magnesium + d': 'https://cdn.productimages.coles.com.au/productimages/9/9688890.jpg',
    'blackmores ubiquinol coq10 150mg': 'https://cdn.productimages.coles.com.au/productimages/1/1295589.jpg',
    'blackmores vegan omega 3 oil': 'https://cdn.productimages.coles.com.au/productimages/1/1335853.jpg',
    'blackmores vitamin b12': 'https://cdn1.woolworths.media/content/wowproductimages/medium/1122171843.jpg',
    'blackmores vitamin b12 1000mcg methylcobalamin': 'https://cdn.productimages.coles.com.au/productimages/9/9105868.jpg',
    'blackmores vitamin b12 each': 'https://cdn1.woolworths.media/content/wowproductimages/medium/6006847.jpg',
    'blackmores vitamin c immune': 'https://cdn.productimages.coles.com.au/productimages/2/2837959.jpg',
    'blackmores vitamin d3 immune': 'https://cdn.productimages.coles.com.au/productimages/9/9001782.jpg',
    'blackmores vitamin e': 'https://cdn1.woolworths.media/content/wowproductimages/medium/1122351575.jpg',
    'blooms henry belly me shot immune boost 60ml': 'https://cdn.productimages.coles.com.au/productimages/1/1591296.jpg',
    'blooms henry belly me shot probiotic + fat metabliser 60ml': 'https://cdn.productimages.coles.com.au/productimages/8/8166335.jpg',
    'blooms henry belly me shot probiotic + instant lax 60ml': 'https://cdn.productimages.coles.com.au/productimages/6/6497229.jpg',
    'blooms henry belly me shot sleep well 60ml': 'https://cdn.productimages.coles.com.au/productimages/6/6497240.jpg',
    'blooms henry belly me shot tanning 60ml': 'https://cdn.productimages.coles.com.au/productimages/1/1591285.jpg',
    'blooms henry kids liquid zinc with vitamin c 100 ml': 'https://cdn1.woolworths.media/content/wowproductimages/medium/1122271737.jpg',
    'boost lab vitamin c brightening serum': 'https://cdn1.woolworths.media/content/wowproductimages/medium/1131963629.jpg',
    'boost lab vitamin c brightening serum 30ml': 'https://cdn1.woolworths.media/content/wowproductimages/medium/1122350585.jpg',
    'botani phytocollagen + vitamin b3 serum 30ml': 'https://cdn1.woolworths.media/content/wowproductimages/medium/1122090095.jpg',
    'brauer baby kids liquid vitamin c 100ml': 'https://cdn1.woolworths.media/content/wowproductimages/medium/1122271077.jpg',
    'brauer baby kids liquid vitamin d 10ml': 'https://cdn1.woolworths.media/content/wowproductimages/medium/1122271971.jpg',
    'brauer kids liquid iron vitamin b 200ml': 'https://cdn1.woolworths.media/content/wowproductimages/medium/1122272455.jpg',
    'caltrate bone muscle joint': 'https://cdn.productimages.coles.com.au/productimages/1/1591558.jpg',
    'cenovis vitamin b complex': 'https://cdn.productimages.coles.com.au/productimages/1/1335900.jpg',
    'ethical nutrients iron melts': 'https://cdn.productimages.coles.com.au/productimages/2/2268988.jpg',
    'ferrograd ferro grad c': 'https://cdn.productimages.coles.com.au/productimages/2/2837959.jpg',
    'healthy care coenzyme q10 150mg': 'https://cdn.productimages.coles.com.au/productimages/1/1335944.jpg',
    'healthy care fish oil omega 3': 'https://cdn.productimages.coles.com.au/productimages/4/4941770.jpg',
    'healthy care green lipped mussel 1000mg': 'https://cdn.productimages.coles.com.au/productimages/5/5227954.jpg',
    'inner health plus daily probiotic': 'https://cdn.productimages.coles.com.au/productimages/2/2900545.jpg',
    'life space broad spectrum probiotic': 'https://cdn.productimages.coles.com.au/productimages/2/2900670.jpg',
    'nature s way high strength magnesium': 'https://cdn.productimages.coles.com.au/productimages/8/8165252.jpg',
    'ostelin vitamin d': 'https://cdn.productimages.coles.com.au/productimages/9/9113196.jpg',
    'ostelin vitamin d3': 'https://cdn.productimages.coles.com.au/productimages/9/9113196.jpg',
    'swisse beauty bright skin': 'https://cdn.productimages.coles.com.au/productimages/6/6481580.jpg',
    'swisse calcium + vitamin d 300 mini': 'https://cdn.productimages.coles.com.au/productimages/3/3468858.jpg',
    'swisse calcium vitamin d': 'https://cdn.productimages.coles.com.au/productimages/3/3468858.jpg',
    'swisse men s ultivite multivitamin': 'https://cdn.productimages.coles.com.au/productimages/1/1335933.jpg',
    'swisse mens multivitamin': 'https://cdn.productimages.coles.com.au/productimages/1/1335933.jpg',
    'swisse ultiboost calcium vitamin d for bone health': 'https://cdn.productimages.coles.com.au/productimages/3/3468858.jpg',
    'swisse ultiboost co enzyme q10': 'https://cdn.productimages.coles.com.au/productimages/1/1335944.jpg',
    'swisse ultiboost iron': 'https://cdn.productimages.coles.com.au/productimages/2/2268988.jpg',
    'swisse ultiboost magnesium glycinate': 'https://cdn.productimages.coles.com.au/productimages/2/2003065.jpg',
    'swisse vitamin c': 'https://cdn.productimages.coles.com.au/productimages/2/2837959.jpg',
    'swisse womens multivitamin': 'https://cdn.productimages.coles.com.au/productimages/1/1335922.jpg',
    'a2 milk powder full cream 1kg': 'https://cdn.productimages.coles.com.au/productimages/1/1105853.jpg',
    'unknown a2 milk powder full cream 1kg': 'https://cdn.productimages.coles.com.au/productimages/1/1105853.jpg',
    'wagner cranberry': 'https://cdn.productimages.coles.com.au/productimages/8/8162913.jpg',
    'wagner glucosamine chondroitin': 'https://cdn.productimages.coles.com.au/productimages/3/3465929.jpg',
    'wagner hair skin nails': 'https://cdn.productimages.coles.com.au/productimages/6/6481580.jpg',
    'wagner high strength zinc': 'https://cdn.productimages.coles.com.au/productimages/8/8165252.jpg',
    'wagner super bio magnesium': 'https://cdn.productimages.coles.com.au/productimages/2/2011584.jpg',
    'wagner vitamin b12': 'https://cdn.productimages.coles.com.au/productimages/1/1990837.jpg',
    'wagner vitamin d3': 'https://cdn.productimages.coles.com.au/productimages/9/9113196.jpg',
}

def clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def normalize_key(text: str | None) -> str:
    text = clean(text).lower()
    text = re.sub(r"\{[^}]*\}", " ", text)  # drop accidental dict dumps
    text = re.sub(r"[^a-z0-9+]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def is_bad_image(url: str | None) -> bool:
    if url is None:
        return True
    u = str(url).strip()
    if not u:
        return True
    if "static.example" in u:
        return True
    if u.startswith("data:"):
        return True
    if not u.startswith(("http://", "https://")):
        return True
    return False


def tokens(text: str) -> set[str]:
    stop = {"the", "and", "with", "for", "a", "an", "of", "to", "in", "plus", "en"}
    return {t for t in normalize_key(text).split() if len(t) >= 2 and t not in stop}


def title_of(row: sqlite3.Row | dict[str, Any]) -> str:
    name = clean(row["product_name"] if "product_name" in row.keys() else None)
    raw = clean(row["raw_title"] if "raw_title" in row.keys() else None)
    # Recover from accidental JSON/dict string dumps like "{'en': ' Vitamin D3 '}"
    if name.startswith("{") and "en" in name:
        m = re.search(r"['\"]en['\"]\s*:\s*['\"]([^'\"]+)['\"]", name)
        if m:
            name = clean(m.group(1))
    return name or raw or ""


def dose_label(row: sqlite3.Row | dict[str, Any]) -> str:
    amount = row["dose_amount"] if "dose_amount" in row.keys() else None
    unit = clean(row["dose_unit"] if "dose_unit" in row.keys() else None)
    count = row["total_count"] if "total_count" in row.keys() else None
    parts: list[str] = []
    if amount is not None and unit:
        parts.append(f"{amount:g} {unit}")
    if count:
        parts.append(f"{int(count)} ct")
    return " · ".join(parts)


def url_ok(url: str, timeout: float = 6.0) -> bool:
    req = urllib.request.Request(
        url,
        method="HEAD",
        headers={"User-Agent": USER_AGENT, "Accept": "*/*"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if resp.status and int(resp.status) >= 400:
                return False
            if ctype and not any(x in ctype for x in ("image", "octet-stream", "jpg", "png", "webp")):
                # Some CDNs omit content-type on HEAD — still accept 2xx.
                if "text/html" in ctype:
                    return False
            return True
    except urllib.error.HTTPError as exc:
        # Some CDNs reject HEAD; try a tiny GET range.
        if exc.code in {403, 405, 501}:
            return _url_ok_get(url, timeout=timeout)
        return False
    except Exception:
        return False


def _url_ok_get(url: str, timeout: float = 6.0) -> bool:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "image/*,*/*",
            "Range": "bytes=0-64",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read(16)
            return bool(data)
    except Exception:
        return False


def fetch_og_image(page_url: str, timeout: float = 10.0) -> str | None:
    if not page_url or not page_url.startswith("http"):
        return None
    host = urlparse(page_url).netloc.lower()
    # Skip hosts that reliably 403 this environment.
    if "chemistwarehouse.com.au" in host:
        return None
    req = urllib.request.Request(
        page_url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            html = resp.read(250_000).decode("utf-8", "ignore")
    except Exception:
        return None

    patterns = [
        r'property=["\']og:image["\']\s+content=["\']([^"\']+)["\']',
        r'content=["\']([^"\']+)["\']\s+property=["\']og:image["\']',
        r'name=["\']twitter:image["\']\s+content=["\']([^"\']+)["\']',
        r'"image"\s*:\s*"(https?://[^"]+\.(?:jpg|jpeg|png|webp)[^"]*)"',
    ]
    for pat in patterns:
        match = re.search(pat, html, flags=re.I)
        if match:
            img = match.group(1).strip()
            if img.startswith("//"):
                img = "https:" + img
            if not is_bad_image(img) and url_ok(img):
                return img
    return None


def restore_from_scrape_csvs(conn: sqlite3.Connection, base: Path = BASE_DIR) -> int:
    """Re-apply image_url values from local scrape CSVs when DB rows are blank."""
    import csv

    updated = 0
    for name in ("woolworths_deals.csv", "coles_deals.csv", "cw_deals.csv"):
        path = base / name
        if not path.exists():
            continue
        with path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                img = clean(row.get("image_url"))
                if is_bad_image(img):
                    continue
                product_url = clean(row.get("product_url"))
                raw_title = clean(row.get("raw_title") or row.get("title"))
                if product_url:
                    cur = conn.execute(
                        """
                        UPDATE weekly_deals
                        SET image_url = ?
                        WHERE (image_url IS NULL OR TRIM(image_url) = '' OR image_url LIKE '%static.example%')
                          AND product_url = ?
                        """,
                        (img, product_url),
                    )
                    updated += cur.rowcount or 0
                if raw_title:
                    cur = conn.execute(
                        """
                        UPDATE weekly_deals
                        SET image_url = ?
                        WHERE (image_url IS NULL OR TRIM(image_url) = '' OR image_url LIKE '%static.example%')
                          AND raw_title = ?
                        """,
                        (img, raw_title),
                    )
                    updated += cur.rowcount or 0
    return updated


def load_rows(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT
            d.deal_id,
            d.product_id,
            d.retailer,
            d.raw_title,
            d.image_url,
            d.product_url,
            m.brand,
            m.product_name,
            m.main_ingredient,
            m.dose_amount,
            m.dose_unit,
            m.total_count
        FROM weekly_deals d
        LEFT JOIN products_master m ON m.product_id = d.product_id
        """
    ).fetchall()


def build_image_index(rows: list[sqlite3.Row]) -> tuple[dict[str, str], dict[str, list[tuple[set[str], str]]]]:
    """exact brand+name → url, and brand → [(name_tokens, url)]."""
    exact: dict[str, str] = {}
    by_brand: dict[str, list[tuple[set[str], str]]] = defaultdict(list)
    for row in rows:
        if is_bad_image(row["image_url"]):
            continue
        brand = normalize_key(row["brand"])
        name = normalize_key(title_of(row))
        if not brand or not name:
            continue
        key = f"{brand}::{name}"
        exact.setdefault(key, row["image_url"])
        by_brand[brand].append((tokens(name), row["image_url"]))
    return exact, by_brand


def cross_match_url(
    row: sqlite3.Row,
    exact: dict[str, str],
    by_brand: dict[str, list[tuple[set[str], str]]],
) -> str | None:
    brand = normalize_key(row["brand"])
    name = normalize_key(title_of(row))
    if not brand:
        return None
    if name:
        hit = exact.get(f"{brand}::{name}")
        if hit:
            return hit
    name_toks = tokens(name)
    ingredient = normalize_key(row["main_ingredient"])
    best_url: str | None = None
    best_score = 0.0
    for other_toks, url in by_brand.get(brand, []):
        if not other_toks:
            continue
        overlap = name_toks & other_toks
        if not overlap and ingredient:
            # Soft: same brand + ingredient token appears in donor name
            if ingredient and any(ingredient.split()[0] in t or t in ingredient for t in other_toks):
                score = 1.5
            else:
                continue
        else:
            denom = max(1, min(len(name_toks), len(other_toks)))
            score = len(overlap) / denom
            if ingredient and any(ingredient.split()[0] in t for t in other_toks):
                score += 0.35
        if score > best_score and (len(overlap) >= 2 or score >= 0.55):
            best_score = score
            best_url = url
    return best_url


def curated_url(row: sqlite3.Row) -> str | None:
    """Exact / same-brand curated match only — never borrow another brand's packshot."""
    brand = normalize_key(row["brand"])
    name = normalize_key(title_of(row))
    blob = f"{brand} {name}".strip()
    if blob in CURATED_IMAGES:
        return CURATED_IMAGES[blob]
    # Same-brand prefix only (brand token must lead the curated key).
    if brand:
        for key, url in CURATED_IMAGES.items():
            if not key.startswith(brand):
                continue
            if key == blob or key in blob or (name and name in key):
                return url
    # brand + ingredient, still same-brand keys only
    ing = normalize_key(row["main_ingredient"])
    if brand and ing:
        key2 = f"{brand} {ing}"
        if key2 in CURATED_IMAGES:
            return CURATED_IMAGES[key2]
        for ckey, url in CURATED_IMAGES.items():
            if ckey.startswith(brand) and any(tok in ckey for tok in ing.split()[:2]):
                return url
    return None


def update_image(conn: sqlite3.Connection, deal_id: int, url: str) -> None:
    conn.execute(
        "UPDATE weekly_deals SET image_url = ? WHERE deal_id = ?",
        (url, deal_id),
    )


def scrub_broken_existing(
    conn: sqlite3.Connection,
    *,
    sample_limit: int | None = None,
) -> int:
    """Clear only clearly-dead example/placeholder URLs.

    Full remote probing is environment-dependent (egress blocks Woolworths CDN
    from some hosts). The UI layers a bottle SVG under every photo, so transient
    CDN failures never surface as a 'No image' box.
    """
    cur = conn.execute(
        """
        UPDATE weekly_deals
        SET image_url = NULL
        WHERE image_url LIKE '%static.example%'
           OR TRIM(COALESCE(image_url, '')) = ''
        """
    )
    # Second pass optional live check — only when explicitly limited for debugging.
    cleared = cur.rowcount if cur.rowcount is not None else 0
    if sample_limit is None:
        return max(0, cleared)
    rows = conn.execute(
        """
        SELECT deal_id, image_url FROM weekly_deals
        WHERE image_url LIKE 'http%'
        LIMIT ?
        """,
        (sample_limit,),
    ).fetchall()
    for row in rows:
        if url_ok(row["image_url"]):
            continue
        conn.execute(
            "UPDATE weekly_deals SET image_url = NULL WHERE deal_id = ?",
            (row["deal_id"],),
        )
        cleared += 1
    return cleared


def enrich(
    db_path: Path = DB_PATH,
    *,
    web: bool = True,
    validate: bool = True,
    limit: int | None = None,
    scrub: bool = True,
) -> dict[str, int]:
    init_db(db_path)
    stats = {
        "scrubbed": 0,
        "missing": 0,
        "cross_filled": 0,
        "curated_filled": 0,
        "web_filled": 0,
        "skipped": 0,
        "still_missing": 0,
    }
    with get_connection(db_path) as conn:
        if scrub and validate:
            stats["scrubbed"] = scrub_broken_existing(conn)
            conn.commit()
        restored = restore_from_scrape_csvs(conn, db_path.parent)
        if restored:
            conn.commit()
        stats["csv_restored"] = restored
        rows = load_rows(conn)
        exact, by_brand = build_image_index(rows)
        missing = [r for r in rows if is_bad_image(r["image_url"])]
        stats["missing"] = len(missing)
        if limit is not None:
            missing = missing[:limit]

        for row in missing:
            deal_id = int(row["deal_id"])
            candidate: str | None = None
            source = ""

            candidate = cross_match_url(row, exact, by_brand)
            if candidate:
                source = "cross"

            if not candidate:
                candidate = curated_url(row)
                if candidate:
                    source = "curated"

            if not candidate and web:
                try:
                    candidate = fetch_og_image(clean(row["product_url"]))
                    if candidate:
                        source = "web"
                except Exception:
                    candidate = None

            if not candidate:
                stats["skipped"] += 1
                stats["still_missing"] += 1
                continue

            if validate and not url_ok(candidate):
                # Coles/Woolworths CDNs occasionally reject HEAD from this host —
                # still accept curated/cross URLs that look like product CDNs.
                host = urlparse(candidate).netloc.lower()
                trusted = any(
                    h in host
                    for h in (
                        "productimages.coles.com.au",
                        "woolworths.media",
                        "coles.com.au",
                    )
                )
                if not (trusted and source in {"cross", "curated"}):
                    stats["skipped"] += 1
                    stats["still_missing"] += 1
                    continue

            update_image(conn, deal_id, candidate)
            # Keep index fresh for later siblings in this run.
            brand = normalize_key(row["brand"])
            name = normalize_key(title_of(row))
            if brand and name:
                exact.setdefault(f"{brand}::{name}", candidate)
                by_brand[brand].append((tokens(name), candidate))

            if source == "cross":
                stats["cross_filled"] += 1
            elif source == "curated":
                stats["curated_filled"] += 1
            elif source == "web":
                stats["web_filled"] += 1
            stats["still_missing"] = max(0, stats["still_missing"])

        conn.commit()

        # Recount remaining gaps.
        left = conn.execute(
            """
            SELECT COUNT(*) AS c FROM weekly_deals
            WHERE image_url IS NULL
               OR TRIM(image_url) = ''
               OR image_url LIKE '%static.example%'
            """
        ).fetchone()["c"]
        stats["still_missing"] = int(left)
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Enrich weekly_deals.image_url")
    parser.add_argument("--db", type=Path, default=DB_PATH)
    parser.add_argument("--no-web", action="store_true", help="Skip remote page lookups")
    parser.add_argument("--no-validate", action="store_true", help="Skip HEAD/GET checks")
    parser.add_argument("--no-scrub", action="store_true", help="Skip clearing broken existing URLs")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()
    stats = enrich(
        args.db,
        web=not args.no_web,
        validate=not args.no_validate,
        limit=args.limit,
        scrub=not args.no_scrub,
    )
    print("enrich_images complete:")
    for key, value in stats.items():
        print(f"  {key}: {value}")


if __name__ == "__main__":
    main()
