#!/usr/bin/env python3
"""Scrape Chemist Warehouse vitamins deals into cw_deals.csv and vitamatch.db."""

from __future__ import annotations

import argparse
import random
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

from database import DB_PATH, init_db, insert_weekly_deals, save_deals_csv

BASE_DIR = Path(__file__).resolve().parent
CSV_PATH = BASE_DIR / "cw_deals.csv"

# Requested entry URL (currently 404 / Cloudflare). Real vitamins PLP is the fallback.
PRIMARY_URL = "https://www.chemistwarehouse.com.au/buy/vitamins"
FALLBACK_URL = (
    "https://www.chemistwarehouse.com.au/shop-online/81/vitamins-supplements"
)

RETAILER = "Chemist Warehouse"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

PRICE_RE = re.compile(r"\$\s*([0-9]+(?:\.[0-9]{2})?)")
PCT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%\s*off", re.I)
PRODUCT_ID_RE = re.compile(r"/buy/(\d+)", re.I)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def random_pause(lo: float = 1.5, hi: float = 3.5) -> None:
    time.sleep(random.uniform(lo, hi))


def parse_price(text: str | None) -> float | None:
    if not text:
        return None
    match = PRICE_RE.search(text.replace(",", ""))
    if not match:
        return None
    try:
        return float(match.group(1))
    except ValueError:
        return None


def extract_product_id(url: str) -> str:
    match = PRODUCT_ID_RE.search(url)
    if match:
        return match.group(1)
    # Stable fallback from path
    path = urlparse(url).path.strip("/").replace("/", "_")
    return path or url


def compute_discount_pct(
    regular: float | None,
    sale: float | None,
    labeled: float | None = None,
) -> float | None:
    if labeled is not None:
        return round(labeled, 2)
    if regular is None or sale is None or regular <= 0:
        return None
    if sale >= regular:
        return 0.0
    return round((1.0 - (sale / regular)) * 100.0, 2)


def apply_stealth(page: Any) -> None:
    try:
        from playwright_stealth import Stealth

        Stealth().apply_stealth_sync(page)
    except Exception:
        page.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
        )


def dismiss_cookies(page: Any) -> None:
    for sel in (
        "#onetrust-accept-btn-handler",
        "button:has-text('Accept All Cookies')",
        "button:has-text('Accept All')",
        "button:has-text('Accept')",
    ):
        try:
            loc = page.locator(sel).first
            if loc.count() and loc.is_visible():
                loc.click(timeout=2000)
                random_pause(0.8, 1.5)
                return
        except Exception:
            continue


def is_challenge_page(page: Any) -> bool:
    try:
        title = (page.title() or "").lower()
        body = page.locator("body").inner_text(timeout=2000)[:500].lower()
    except Exception:
        return False
    return (
        "just a moment" in title
        or "security verification" in body
        or "performing security verification" in body
    )


def wait_for_products(page: Any, timeout_s: float = 45.0) -> int:
    deadline = time.time() + timeout_s
    best = 0
    while time.time() < deadline:
        try:
            count = page.locator('a[href*="/buy/"]').count()
        except Exception:
            count = 0
        best = max(best, count)
        if count >= 5 and not is_challenge_page(page):
            return count
        page.wait_for_timeout(500)
    return best


def slow_scroll(page: Any, rounds: int = 8) -> None:
    """Scroll toward the bottom with human-like random waits."""
    for _ in range(rounds):
        try:
            page.mouse.wheel(0, random.randint(900, 1600))
        except Exception:
            try:
                page.evaluate("window.scrollBy(0, Math.floor(900 + Math.random() * 700))")
            except Exception:
                break
        random_pause(1.5, 3.5)


def parse_card_payload(raw: dict[str, Any], scraped_at: str) -> dict[str, Any] | None:
    try:
        href = (raw.get("href") or "").strip()
        if not href or "/buy/" not in href:
            return None

        text = raw.get("text") or ""
        title = (
            (raw.get("aria") or "").strip()
            or (raw.get("img_alt") or "").strip()
            or next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
        )
        if not title:
            return None

        prices = [float(p) for p in (raw.get("prices") or []) if p is not None]
        sale_price = prices[0] if prices else None
        regular_price = max(prices) if len(prices) >= 2 else None

        # " $17.50 Off RRP " style savings → reconstruct RRP when needed
        save_amount = raw.get("save_amount")
        if (
            sale_price is not None
            and save_amount is not None
            and (regular_price is None or regular_price <= sale_price)
        ):
            regular_price = round(sale_price + float(save_amount), 2)

        if regular_price is None:
            regular_price = sale_price

        labeled_pct = raw.get("discount_pct")
        discount_pct = compute_discount_pct(regular_price, sale_price, labeled_pct)

        image_url = raw.get("image_url") or None
        if image_url and image_url.startswith("//"):
            image_url = "https:" + image_url

        product_url = href
        if product_url.startswith("/"):
            product_url = urljoin("https://www.chemistwarehouse.com.au", product_url)

        return {
            "product_id": extract_product_id(product_url),
            "retailer": RETAILER,
            "raw_title": title[:500],
            "regular_price": regular_price,
            "sale_price": sale_price,
            "discount_pct": discount_pct,
            "image_url": image_url,
            "product_url": product_url,
            "scraped_at": scraped_at,
        }
    except Exception as exc:
        print(f"  ! skip card parse error: {exc}")
        return None


def extract_cards_from_dom(page: Any) -> list[dict[str, Any]]:
    """Pull visible product cards; resilient if some nodes are odd."""
    try:
        return page.evaluate(
            """() => {
              const anchors = [...document.querySelectorAll('a[href*="/buy/"]')];
              const seen = new Set();
              const cards = [];
              for (const a of anchors) {
                try {
                  const href = a.href;
                  if (!href || seen.has(href)) continue;
                  // Prefer product detail links like /buy/12345/...
                  if (!/\\/buy\\/\\d+/.test(href)) continue;
                  seen.add(href);

                  let el = a;
                  for (let i = 0; i < 8; i++) {
                    if (!el.parentElement) break;
                    el = el.parentElement;
                    const t = el.innerText || '';
                    if ((t.match(/\\$/g) || []).length >= 1 && t.length < 1200) break;
                  }

                  const text = el.innerText || '';
                  const img = el.querySelector('img');
                  const prices = [...text.matchAll(/\\$\\s*([0-9]+(?:\\.[0-9]{2})?)/g)]
                    .map(m => parseFloat(m[1].replace(',', '')));
                  const pctMatch = text.match(/(\\d+(?:\\.\\d+)?)\\s*%\\s*off/i);
                  const saveMatch = text.match(/(?:save|off(?:\\s+rrp)?)[^$]*\\$\\s*([0-9]+(?:\\.[0-9]{2})?)/i);

                  cards.push({
                    href,
                    aria: a.getAttribute('aria-label') || '',
                    img_alt: img ? (img.getAttribute('alt') || '') : '',
                    image_url: img ? (img.currentSrc || img.src || '') : '',
                    text: text.slice(0, 800),
                    prices,
                    discount_pct: pctMatch ? parseFloat(pctMatch[1]) : null,
                    save_amount: saveMatch ? parseFloat(saveMatch[1]) : null,
                  });
                } catch (err) {
                  // skip broken card
                }
              }
              return cards;
            }"""
        )
    except Exception as exc:
        print(f"  ! DOM extract failed: {exc}")
        return []


def deal_from_algolia_hit(hit: dict[str, Any], scraped_at: str) -> dict[str, Any] | None:
    try:
        object_id = str(hit.get("objectID") or hit.get("sku") or hit.get("id") or "")
        name = (
            hit.get("name")
            or hit.get("productName")
            or hit.get("title")
            or hit.get("displayName")
            or ""
        )
        if not name:
            return None

        sale = hit.get("salePrice") or hit.get("price") or hit.get("currentPrice")
        regular = (
            hit.get("retailPrice")
            or hit.get("rrp")
            or hit.get("wasPrice")
            or hit.get("listPrice")
            or sale
        )
        try:
            sale_f = float(sale) if sale is not None else None
        except (TypeError, ValueError):
            sale_f = None
        try:
            regular_f = float(regular) if regular is not None else sale_f
        except (TypeError, ValueError):
            regular_f = sale_f

        url = hit.get("url") or hit.get("productUrl") or hit.get("link") or ""
        if url and url.startswith("/"):
            url = urljoin("https://www.chemistwarehouse.com.au", url)
        if not url and object_id.isdigit():
            url = f"https://www.chemistwarehouse.com.au/buy/{object_id}"

        image = (
            hit.get("image")
            or hit.get("imageUrl")
            or hit.get("thumbnailImage")
            or hit.get("primaryImage")
            or ""
        )
        if isinstance(image, dict):
            image = image.get("url") or image.get("src") or ""
        if image and str(image).startswith("//"):
            image = "https:" + str(image)

        labeled = hit.get("discountPercentage") or hit.get("discount_pct")
        try:
            labeled_f = float(labeled) if labeled is not None else None
        except (TypeError, ValueError):
            labeled_f = None

        product_id = object_id or extract_product_id(url)
        return {
            "product_id": str(product_id),
            "retailer": RETAILER,
            "raw_title": str(name)[:500],
            "regular_price": regular_f,
            "sale_price": sale_f,
            "discount_pct": compute_discount_pct(regular_f, sale_f, labeled_f),
            "image_url": str(image) if image else None,
            "product_url": url or None,
            "scraped_at": scraped_at,
        }
    except Exception as exc:
        print(f"  ! skip Algolia hit: {exc}")
        return None


def merge_deals(*groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    for group in groups:
        for deal in group:
            key = deal.get("product_url") or deal.get("product_id")
            if not key:
                continue
            merged[str(key)] = deal
    return list(merged.values())


def click_next_page(page: Any) -> bool:
    for sel in (
        '[aria-label="next"]',
        'button[aria-label="Next"]',
        'a[aria-label="Next"]',
        'button:has-text("Next")',
    ):
        try:
            loc = page.locator(sel).first
            if not loc.count():
                continue
            disabled = loc.get_attribute("disabled")
            aria_disabled = loc.get_attribute("aria-disabled")
            if disabled is not None or aria_disabled == "true":
                return False
            loc.click(timeout=3000)
            random_pause(1.5, 3.5)
            return True
        except Exception:
            continue
    return False


def open_listing(page: Any, url: str) -> None:
    page.goto(url, wait_until="domcontentloaded", timeout=90000)
    random_pause(1.5, 3.0)
    dismiss_cookies(page)


def resolve_start_url(page: Any, preferred: str) -> str:
    """Open preferred URL; fall back to vitamins PLP when missing/challenged empty."""
    print(f"Opening {preferred}")
    open_listing(page, preferred)

    title = (page.title() or "").lower()
    needs_fallback = (
        "not found" in title
        or page.locator("text=Not Found").count() > 0
        or is_challenge_page(page)
    )

    if needs_fallback and preferred.rstrip("/") != FALLBACK_URL.rstrip("/"):
        if is_challenge_page(page):
            print("Cloudflare challenge on primary URL — waiting briefly…")
            wait_for_products(page, timeout_s=8)
        if (
            is_challenge_page(page)
            or "not found" in (page.title() or "").lower()
            or page.locator('a[href*="/buy/"]').count() == 0
        ):
            print(f"Falling back to {FALLBACK_URL}")
            open_listing(page, FALLBACK_URL)
            return FALLBACK_URL

    return page.url


def scrape_chemist_warehouse(
    start_url: str = PRIMARY_URL,
    max_pages: int = 5,
    headless: bool = True,
) -> list[dict[str, Any]]:
    scraped_at = utc_now_iso()
    deals: list[dict[str, Any]] = []
    algolia_deals: list[dict[str, Any]] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
            ],
        )
        context = browser.new_context(
            user_agent=USER_AGENT,
            viewport={"width": 1440, "height": 900},
            locale="en-AU",
            timezone_id="Australia/Sydney",
            extra_http_headers={
                "Accept-Language": "en-AU,en;q=0.9",
            },
        )
        page = context.new_page()
        apply_stealth(page)

        def on_response(response: Any) -> None:
            try:
                if "algolia.net" not in response.url or response.status != 200:
                    return
                payload = response.json()
                for result in payload.get("results") or []:
                    for hit in result.get("hits") or []:
                        deal = deal_from_algolia_hit(hit, scraped_at)
                        if deal:
                            algolia_deals.append(deal)
            except Exception:
                # Never fail the scrape because of one bad network payload
                return

        page.on("response", on_response)

        try:
            resolve_start_url(page, start_url)
            found = wait_for_products(page, timeout_s=55)
            print(f"Initial product links visible: {found}")
            if found == 0 and is_challenge_page(page):
                print(
                    "Still blocked by Cloudflare in this environment; "
                    "CSV/DB will be written with 0 rows."
                )

            for page_idx in range(max_pages):
                print(f"Collecting page {page_idx + 1}/{max_pages}…")
                slow_scroll(page, rounds=random.randint(5, 9))

                raw_cards = extract_cards_from_dom(page)
                page_deals: list[dict[str, Any]] = []
                for raw in raw_cards:
                    try:
                        deal = parse_card_payload(raw, scraped_at)
                        if deal:
                            page_deals.append(deal)
                    except Exception as exc:
                        print(f"  ! card error: {exc}")
                        continue

                deals = merge_deals(deals, page_deals, algolia_deals)
                print(
                    f"  cards parsed={len(page_deals)} "
                    f"algolia_hits={len(algolia_deals)} unique_total={len(deals)}"
                )

                if page_idx >= max_pages - 1:
                    break
                if not click_next_page(page):
                    print("No further pages.")
                    break
                wait_for_products(page, timeout_s=20)
        except PlaywrightTimeoutError as exc:
            print(f"Timeout during scrape (keeping partial results): {exc}")
        except Exception as exc:
            print(f"Scrape error (keeping partial results): {exc}")
        finally:
            context.close()
            browser.close()

    return merge_deals(deals, algolia_deals)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Scrape Chemist Warehouse vitamins into CSV + SQLite."
    )
    parser.add_argument(
        "--url",
        default=PRIMARY_URL,
        help=f"Start URL (default: {PRIMARY_URL})",
    )
    parser.add_argument("--max-pages", type=int, default=5)
    parser.add_argument("--headed", action="store_true", help="Run non-headless Chromium")
    parser.add_argument(
        "--db",
        type=Path,
        default=DB_PATH,
        help=f"SQLite path (default: {DB_PATH})",
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=CSV_PATH,
        help=f"CSV output path (default: {CSV_PATH})",
    )
    args = parser.parse_args()

    init_db(args.db)
    deals = scrape_chemist_warehouse(
        start_url=args.url,
        max_pages=max(1, args.max_pages),
        headless=not args.headed,
    )

    save_deals_csv(deals, args.csv)
    inserted = insert_weekly_deals(deals, db_path=args.db)

    print(f"Saved CSV: {args.csv}")
    print(f"Inserted into weekly_deals: {inserted}")
    print(f"Collected total deals: {len(deals)}")


if __name__ == "__main__":
    main()
