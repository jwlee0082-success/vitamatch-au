#!/usr/bin/env python3
"""Scrape Coles and Woolworths vitamin/supplement deals into CSV + SQLite."""

from __future__ import annotations

import argparse
import http.cookiejar
import json
import logging
import random
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from database import DB_PATH, init_db, insert_weekly_deals, save_deals_csv

BASE_DIR = Path(__file__).resolve().parent
COLES_CSV = BASE_DIR / "coles_deals.csv"
WOOLWORTHS_CSV = BASE_DIR / "woolworths_deals.csv"

COLES_BROWSE_URL = (
    "https://www.coles.com.au/browse/health-beauty/vitamins-supplements"
)
COLES_SEARCH_URL = "https://www.coles.com.au/search/products"
WOOLWORTHS_HOME = "https://www.woolworths.com.au/"
WOOLWORTHS_SEARCH_PAGE = (
    "https://www.woolworths.com.au/shop/search/products?searchTerm={term}"
)
WOOLWORTHS_SEARCH_API = "https://www.woolworths.com.au/apis/ui/Search/products"

DESKTOP_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "Version/17.2 Mobile/15E148 Safari/604.1"
)

logger = logging.getLogger("scrape_supermarkets")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def compute_discount_pct(regular: float | None, sale: float | None) -> float | None:
    if regular is None or sale is None or regular <= 0:
        return None
    if sale >= regular:
        return 0.0
    return round((1.0 - (sale / regular)) * 100.0, 2)


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")


def pause(lo: float = 0.6, hi: float = 1.4) -> None:
    time.sleep(random.uniform(lo, hi))


class HttpClient:
    """urllib client with cookie jar, header variants, and retries."""

    def __init__(self, user_agent: str = DESKTOP_UA) -> None:
        self.cj = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cj)
        )
        self.user_agent = user_agent

    def set_user_agent(self, user_agent: str) -> None:
        self.user_agent = user_agent

    def request(
        self,
        url: str,
        *,
        method: str = "GET",
        data: bytes | None = None,
        headers: dict[str, str] | None = None,
        retries: int = 3,
        timeout: float = 30.0,
        accept: str = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    ) -> tuple[int, bytes, dict[str, str]]:
        last_error: Exception | None = None
        for attempt in range(1, retries + 1):
            req_headers = {
                "User-Agent": self.user_agent,
                "Accept": accept,
                "Accept-Language": "en-AU,en;q=0.9",
                "Cache-Control": "no-cache",
                "Pragma": "no-cache",
            }
            if headers:
                req_headers.update(headers)

            # Rotate lightly on retries to reduce WAF fingerprinting
            if attempt == 2:
                req_headers["User-Agent"] = (
                    MOBILE_UA if "Chrome" in self.user_agent else DESKTOP_UA
                )
            if attempt == 3:
                req_headers["Accept"] = (
                    "application/json, text/plain, */*"
                    if "json" in accept
                    else accept
                )

            req = urllib.request.Request(
                url, data=data, headers=req_headers, method=method
            )
            try:
                with self.opener.open(req, timeout=timeout) as resp:
                    body = resp.read()
                    status = getattr(resp, "status", 200) or 200
                    resp_headers = {k.lower(): v for k, v in resp.headers.items()}
                    if status >= 400:
                        logger.warning(
                            "HTTP %s for %s (attempt %s/%s)",
                            status,
                            url,
                            attempt,
                            retries,
                        )
                    return status, body, resp_headers
            except urllib.error.HTTPError as exc:
                last_error = exc
                err_body = b""
                try:
                    err_body = exc.read()
                except Exception:
                    pass
                logger.warning(
                    "HTTPError %s for %s (attempt %s/%s): %s | body[:180]=%r",
                    exc.code,
                    url,
                    attempt,
                    retries,
                    exc.reason,
                    err_body[:180],
                )
                if exc.code in {403, 429, 503} and attempt < retries:
                    pause(1.5 * attempt, 2.5 * attempt)
                    continue
                return exc.code or 0, err_body, {}
            except urllib.error.URLError as exc:
                last_error = exc
                logger.warning(
                    "URLError for %s (attempt %s/%s): %s",
                    url,
                    attempt,
                    retries,
                    exc.reason,
                )
                if attempt < retries:
                    pause(1.2 * attempt, 2.0 * attempt)
                    continue
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                logger.warning(
                    "Request failed for %s (attempt %s/%s): %s",
                    url,
                    attempt,
                    retries,
                    exc,
                )
                if attempt < retries:
                    pause(1.0, 2.0)
                    continue

        raise RuntimeError(f"Request failed for {url}: {last_error}")


def extract_next_data(html: str) -> dict[str, Any] | None:
    match = re.search(
        r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',
        html,
        re.S,
    )
    if not match:
        return None
    try:
        return json.loads(match.group(1))
    except json.JSONDecodeError as exc:
        logger.error("__NEXT_DATA__ JSON parse failed: %s", exc)
        return None


def coles_product_to_deal(item: dict[str, Any], scraped_at: str) -> dict[str, Any] | None:
    try:
        if item.get("_type") and item.get("_type") != "PRODUCT":
            return None
        product_id = str(item.get("id") or "").strip()
        if not product_id:
            return None

        brand = (item.get("brand") or "").strip()
        name = (item.get("name") or "").strip()
        size = (item.get("size") or "").strip()
        raw_title = " ".join(p for p in [brand, name, size] if p).strip() or name
        if not raw_title:
            return None

        pricing = item.get("pricing") or {}
        sale = pricing.get("now")
        regular = pricing.get("was")
        try:
            sale_f = float(sale) if sale is not None else None
        except (TypeError, ValueError):
            sale_f = None
        try:
            regular_f = float(regular) if regular not in (None, 0, 0.0) else None
        except (TypeError, ValueError):
            regular_f = None
        if sale_f is not None and regular_f is None:
            regular_f = sale_f

        image_url = None
        for img in item.get("imageUris") or []:
            uri = (img or {}).get("uri")
            if uri:
                if uri.startswith("http"):
                    image_url = uri
                else:
                    image_url = (
                        "https://cdn.productimages.coles.com.au/productimages"
                        + uri
                    )
                break

        slug = slugify(f"{brand}-{name}-{size}") or "product"
        product_url = f"https://www.coles.com.au/product/{slug}-{product_id}"

        return {
            "product_id": product_id,
            "retailer": "Coles",
            "raw_title": raw_title[:500],
            "regular_price": regular_f,
            "sale_price": sale_f,
            "discount_pct": compute_discount_pct(regular_f, sale_f),
            "image_url": image_url,
            "product_url": product_url,
            "scraped_at": scraped_at,
        }
    except Exception as exc:  # noqa: BLE001
        logger.warning("Coles card parse skipped: %s", exc)
        return None


def scrape_coles_via_http(
    client: HttpClient,
    *,
    max_pages: int,
    scraped_at: str,
) -> list[dict[str, Any]]:
    deals: list[dict[str, Any]] = []
    seen: set[str] = set()

    for page in range(1, max_pages + 1):
        url = f"{COLES_BROWSE_URL}?page={page}"
        logger.info("Coles HTTP browse page %s: %s", page, url)
        status, body, _ = client.request(url, retries=3)
        if status != 200 or not body:
            logger.error(
                "Coles browse failed page=%s HTTP=%s — trying search fallback",
                page,
                status,
            )
            break

        html = body.decode("utf-8", "replace")
        if "Access Denied" in html or "Just a moment" in html:
            logger.error(
                "Coles browse blocked (WAF/Cloudflare markers) page=%s HTTP=%s",
                page,
                status,
            )
            break

        next_data = extract_next_data(html)
        if not next_data:
            logger.error(
                "Coles selector/parse issue: __NEXT_DATA__ missing on page=%s",
                page,
            )
            break

        results = (
            ((next_data.get("props") or {}).get("pageProps") or {}).get(
                "searchResults"
            )
            or {}
        ).get("results") or []
        if not results:
            logger.warning(
                "Coles page=%s returned 0 results in searchResults.results", page
            )
            break

        page_count = 0
        for item in results:
            deal = coles_product_to_deal(item, scraped_at)
            if not deal:
                continue
            if deal["product_id"] in seen:
                continue
            seen.add(deal["product_id"])
            deals.append(deal)
            page_count += 1

        logger.info("Coles page=%s parsed=%s total=%s", page, page_count, len(deals))
        if page_count == 0:
            break
        pause(0.8, 1.6)

    if deals:
        return deals

    # Search fallback when browse is empty/blocked
    logger.info("Coles falling back to search endpoint")
    query = urllib.parse.urlencode({"q": "vitamins supplements", "page": 1})
    search_url = f"{COLES_SEARCH_URL}?{query}"
    status, body, _ = client.request(search_url, retries=3)
    if status != 200 or not body:
        logger.error("Coles search fallback failed HTTP=%s", status)
        return []

    next_data = extract_next_data(body.decode("utf-8", "replace"))
    if not next_data:
        logger.error("Coles search fallback: __NEXT_DATA__ missing (selector issue)")
        return []

    results = (
        ((next_data.get("props") or {}).get("pageProps") or {}).get("searchResults")
        or {}
    ).get("results") or []
    for item in results:
        deal = coles_product_to_deal(item, scraped_at)
        if deal and deal["product_id"] not in seen:
            seen.add(deal["product_id"])
            deals.append(deal)
    logger.info("Coles search fallback total=%s", len(deals))
    return deals


def scrape_coles_via_playwright(
    *,
    max_pages: int,
    scraped_at: str,
) -> list[dict[str, Any]]:
    """Optional browser fallback if HTTP is blocked."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        logger.error("Playwright not installed — cannot use Coles browser fallback")
        return []

    try:
        from playwright_stealth import Stealth

        stealth = Stealth()
    except Exception:
        stealth = None

    deals: list[dict[str, Any]] = []
    seen: set[str] = set()

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
        )
        context = browser.new_context(
            user_agent=DESKTOP_UA,
            viewport={"width": 1440, "height": 900},
            locale="en-AU",
            timezone_id="Australia/Sydney",
        )
        page = context.new_page()
        if stealth:
            stealth.apply_stealth_sync(page)

        try:
            for page_no in range(1, max_pages + 1):
                url = f"{COLES_BROWSE_URL}?page={page_no}"
                logger.info("Coles Playwright page %s: %s", page_no, url)
                resp = page.goto(url, wait_until="domcontentloaded", timeout=60000)
                status = resp.status if resp else 0
                page.wait_for_timeout(2000)
                if status and status >= 400:
                    logger.error("Coles Playwright HTTP=%s for %s", status, url)
                    break
                html = page.content()
                next_data = extract_next_data(html)
                if not next_data:
                    logger.error(
                        "Coles Playwright: __NEXT_DATA__ missing on page=%s",
                        page_no,
                    )
                    break
                results = (
                    ((next_data.get("props") or {}).get("pageProps") or {}).get(
                        "searchResults"
                    )
                    or {}
                ).get("results") or []
                page_count = 0
                for item in results:
                    deal = coles_product_to_deal(item, scraped_at)
                    if not deal or deal["product_id"] in seen:
                        continue
                    seen.add(deal["product_id"])
                    deals.append(deal)
                    page_count += 1
                logger.info(
                    "Coles Playwright page=%s parsed=%s total=%s",
                    page_no,
                    page_count,
                    len(deals),
                )
                if page_count == 0:
                    break
                pause(1.0, 2.0)
        finally:
            context.close()
            browser.close()

    return deals


def scrape_coles(max_pages: int = 3) -> list[dict[str, Any]]:
    """Collect Coles vitamin/supplement deals."""
    scraped_at = utc_now_iso()
    client = HttpClient(DESKTOP_UA)
    logger.info("Starting Coles scrape (max_pages=%s)", max_pages)

    try:
        deals = scrape_coles_via_http(client, max_pages=max_pages, scraped_at=scraped_at)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Coles HTTP scrape crashed: %s", exc)
        deals = []

    if not deals:
        logger.warning("Coles HTTP returned 0 deals — trying Playwright fallback")
        try:
            deals = scrape_coles_via_playwright(
                max_pages=max_pages, scraped_at=scraped_at
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Coles Playwright fallback failed: %s", exc)
            deals = []

    logger.info("Coles collected %s deals", len(deals))
    return deals


def woolworths_product_to_deal(
    item: dict[str, Any], scraped_at: str
) -> dict[str, Any] | None:
    try:
        # API nests products under Products[] sometimes as bundles
        if "Products" in item and isinstance(item.get("Products"), list):
            # bundle tile — flatten first child if present
            children = item.get("Products") or []
            if children and isinstance(children[0], dict):
                item = children[0]

        stockcode = item.get("Stockcode") or item.get("stockcode")
        if stockcode is None:
            return None
        product_id = str(stockcode)

        raw_title = (
            item.get("DisplayName")
            or item.get("Name")
            or item.get("Description")
            or ""
        )
        raw_title = re.sub(r"<[^>]+>", " ", str(raw_title))
        raw_title = re.sub(r"\s+", " ", raw_title).strip()
        if not raw_title:
            return None

        sale = item.get("Price")
        regular = item.get("WasPrice")
        try:
            sale_f = float(sale) if sale is not None else None
        except (TypeError, ValueError):
            sale_f = None
        try:
            regular_f = float(regular) if regular not in (None, 0, 0.0) else None
        except (TypeError, ValueError):
            regular_f = None
        if sale_f is not None and regular_f is None:
            regular_f = sale_f

        image_url = (
            item.get("MediumImageFile")
            or item.get("LargeImageFile")
            or item.get("SmallImageFile")
        )
        slug = item.get("UrlFriendlyName") or slugify(raw_title)
        product_url = (
            f"https://www.woolworths.com.au/shop/productdetails/{product_id}/{slug}"
        )

        return {
            "product_id": product_id,
            "retailer": "Woolworths",
            "raw_title": raw_title[:500],
            "regular_price": regular_f,
            "sale_price": sale_f,
            "discount_pct": compute_discount_pct(regular_f, sale_f),
            "image_url": image_url,
            "product_url": product_url,
            "scraped_at": scraped_at,
        }
    except Exception as exc:  # noqa: BLE001
        logger.warning("Woolworths card parse skipped: %s", exc)
        return None


def scrape_woolworths_via_api(
    *,
    max_pages: int,
    scraped_at: str,
    search_term: str = "vitamin",
) -> list[dict[str, Any]]:
    client = HttpClient(MOBILE_UA)
    deals: list[dict[str, Any]] = []
    seen: set[str] = set()

    # Warm cookies / Akamai bot manager tokens
    logger.info("Woolworths warming session cookies")
    home_status, home_body, _ = client.request(WOOLWORTHS_HOME, retries=3)
    if home_status != 200:
        logger.error(
            "Woolworths homepage warm-up failed HTTP=%s — WAF may be blocking this IP",
            home_status,
        )
    else:
        snippet = (home_body or b"")[:200].decode("utf-8", "replace")
        if "Access Denied" in snippet:
            logger.error(
                "Woolworths homepage returned Access Denied (Akamai/WAF). "
                "Will still attempt search API with alternate headers."
            )

    search_page = WOOLWORTHS_SEARCH_PAGE.format(
        term=urllib.parse.quote(search_term)
    )
    page_status, page_body, _ = client.request(search_page, retries=3)
    if page_status != 200:
        logger.error("Woolworths search page warm-up failed HTTP=%s", page_status)
    elif page_body and b"Access Denied" in page_body[:500]:
        logger.error("Woolworths search page Access Denied (WAF)")

    pause(0.5, 1.0)

    for page_number in range(1, max_pages + 1):
        payload = {
            "Filters": [],
            "IsSpecial": False,
            "Location": "",
            "PageNumber": page_number,
            "PageSize": 36,
            "SearchTerm": search_term,
            "SortType": "TraderRelevance",
            "IsHideUnavailableProducts": False,
        }
        logger.info(
            "Woolworths API search page=%s term=%r", page_number, search_term
        )
        status, body, headers = client.request(
            WOOLWORTHS_SEARCH_API,
            method="POST",
            data=json.dumps(payload).encode("utf-8"),
            accept="application/json, text/plain, */*",
            headers={
                "Content-Type": "application/json",
                "Origin": "https://www.woolworths.com.au",
                "Referer": search_page,
                "Request-Source": "WebApp",
                "x-requested-with": "XMLHttpRequest",
            },
            retries=3,
        )

        if status != 200 or not body:
            logger.error(
                "Woolworths API failed page=%s HTTP=%s content-type=%s",
                page_number,
                status,
                headers.get("content-type"),
            )
            # Desktop UA retry once per page
            client.set_user_agent(DESKTOP_UA)
            status, body, headers = client.request(
                WOOLWORTHS_SEARCH_API,
                method="POST",
                data=json.dumps(payload).encode("utf-8"),
                accept="application/json",
                headers={
                    "Content-Type": "application/json",
                    "Origin": "https://www.woolworths.com.au",
                    "Referer": search_page,
                    "Request-Source": "WebApp",
                },
                retries=2,
            )
            client.set_user_agent(MOBILE_UA)
            if status != 200 or not body:
                logger.error(
                    "Woolworths API desktop retry also failed page=%s HTTP=%s",
                    page_number,
                    status,
                )
                break

        try:
            data = json.loads(body.decode("utf-8", "replace"))
        except json.JSONDecodeError as exc:
            logger.error(
                "Woolworths API JSON parse failed page=%s: %s | body[:200]=%r",
                page_number,
                exc,
                body[:200],
            )
            break

        products = data.get("Products") or []
        if not products:
            logger.warning(
                "Woolworths API page=%s returned 0 Products (keys=%s)",
                page_number,
                list(data.keys()),
            )
            break

        page_count = 0
        for item in products:
            # Bundles contain nested Products lists
            candidates = [item]
            if isinstance(item, dict) and isinstance(item.get("Products"), list):
                candidates.extend(
                    [c for c in item["Products"] if isinstance(c, dict)]
                )
            for candidate in candidates:
                deal = woolworths_product_to_deal(candidate, scraped_at)
                if not deal or deal["product_id"] in seen:
                    continue
                seen.add(deal["product_id"])
                deals.append(deal)
                page_count += 1

        logger.info(
            "Woolworths page=%s parsed=%s total=%s (SearchResultsCount=%s)",
            page_number,
            page_count,
            len(deals),
            data.get("SearchResultsCount"),
        )
        if page_count == 0:
            break
        pause(0.8, 1.5)

    return deals


def scrape_woolworths(max_pages: int = 3) -> list[dict[str, Any]]:
    """Collect Woolworths vitamin/supplement deals."""
    scraped_at = utc_now_iso()
    logger.info("Starting Woolworths scrape (max_pages=%s)", max_pages)

    deals: list[dict[str, Any]] = []
    try:
        deals = scrape_woolworths_via_api(
            max_pages=max_pages,
            scraped_at=scraped_at,
            search_term="vitamin",
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Woolworths primary scrape crashed: %s", exc)

    if not deals:
        logger.warning(
            "Woolworths primary term returned 0 — retrying with 'vitamins supplements'"
        )
        try:
            deals = scrape_woolworths_via_api(
                max_pages=max_pages,
                scraped_at=scraped_at,
                search_term="vitamins supplements",
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Woolworths fallback term scrape failed: %s", exc)

    logger.info("Woolworths collected %s deals", len(deals))
    return deals


def persist_retailer(
    retailer: str,
    deals: list[dict[str, Any]],
    csv_path: Path,
    db_path: Path,
) -> None:
    save_deals_csv(deals, csv_path)
    inserted = insert_weekly_deals(deals, db_path=db_path)
    print(f"[{retailer}] Saved CSV: {csv_path}")
    print(f"[{retailer}] Inserted into weekly_deals: {inserted}")
    print(f"[{retailer}] Collected total deals: {len(deals)}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Scrape Coles & Woolworths vitamin deals into CSV + SQLite."
    )
    parser.add_argument(
        "--retailer",
        choices=["all", "coles", "woolworths"],
        default="all",
        help="Which retailer to scrape (default: all)",
    )
    parser.add_argument("--max-pages", type=int, default=3)
    parser.add_argument(
        "--db",
        type=Path,
        default=DB_PATH,
        help=f"SQLite path (default: {DB_PATH})",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s %(levelname)s %(message)s",
    )

    init_db(args.db)
    max_pages = max(1, args.max_pages)

    scrapers: list[tuple[str, Callable[[], list[dict[str, Any]]], Path]] = []
    if args.retailer in {"all", "coles"}:
        scrapers.append(("Coles", lambda: scrape_coles(max_pages), COLES_CSV))
    if args.retailer in {"all", "woolworths"}:
        scrapers.append(
            ("Woolworths", lambda: scrape_woolworths(max_pages), WOOLWORTHS_CSV)
        )

    grand_total = 0
    for name, fn, csv_path in scrapers:
        print(f"\n=== {name} ===")
        try:
            deals = fn()
        except Exception as exc:  # noqa: BLE001
            logger.exception("%s scrape failed hard: %s", name, exc)
            deals = []
        persist_retailer(name, deals, csv_path, args.db)
        grand_total += len(deals)

    print(f"\nAll done. Combined deals collected: {grand_total}")


if __name__ == "__main__":
    main()
