#!/usr/bin/env python3
"""Normalize scraped deal titles into products_master and relink weekly_deals."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import os
import re
import sqlite3
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from database import BASE_DIR, DB_PATH, get_connection, init_db

logger = logging.getLogger("normalize_products")

CSV_SOURCES = [
    BASE_DIR / "cw_deals.csv",
    BASE_DIR / "coles_deals.csv",
    BASE_DIR / "woolworths_deals.csv",
]

KNOWN_BRANDS = [
    "Nature's Way",
    "Natures Way",
    "Blackmores",
    "Swisse",
    "Ostelin",
    "Bioglan",
    "Wagner",
    "Centrum",
    "Elevit",
    "Caruso's",
    "Carusos",
    "BioCeuticals",
    "Vitaceuticals",
    "Healthy Care",
    "Ethical Nutrients",
    "Thompson's",
    "Thompsons",
    "Fusion",
    "Herbs of Gold",
    "Nature's Own",
    "Natures Own",
    "Cenovis",
    "Macro",
    "Blooms",
    "Brauer",
    "Sanderson",
    "MicrOrganics",
    "Life-Space",
    "Life Space",
    "Inner Health",
    "Comvita",
    "Manuka Health",
    "Always Pure Organics",
    "Musashi",
    "Athlean",
    "Bulk Nutrients",
    "Go Healthy",
    "Good Health",
    "Natural Life",
    "Palmers",
    "Palmers Skin Success",
]

INGREDIENT_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bvitamin\s*d3?\b", re.I), "Vitamin D"),
    (re.compile(r"\bvitamin\s*c\b|\bbio[\s-]?c\b", re.I), "Vitamin C"),
    (re.compile(r"\bvitamin\s*b[\s-]?12\b|\bb12\b", re.I), "Vitamin B12"),
    (re.compile(r"\bvitamin\s*b[\s-]?complex\b|\bb[\s-]?complex\b", re.I), "Vitamin B Complex"),
    (re.compile(r"\bmultivitamin|\bmulti[\s-]?vit", re.I), "Multivitamin"),
    (re.compile(r"\bmagnesium(?:\s+glycinate|\s+citrate|\s+oxide)?\b", re.I), "Magnesium"),
    (re.compile(r"\bomega[\s-]?3\b|\bfish\s+oil\b|\bkrill\s+oil\b", re.I), "Omega-3"),
    (re.compile(r"\bglucosamine\b", re.I), "Glucosamine"),
    (re.compile(r"\bturmeric\b|\bcurcumin\b", re.I), "Turmeric"),
    (re.compile(r"\bprobiotic", re.I), "Probiotic"),
    (re.compile(r"\bcollagen\b", re.I), "Collagen"),
    (re.compile(r"\biron\b|\bferro", re.I), "Iron"),
    (re.compile(r"\bzinc\b", re.I), "Zinc"),
    (re.compile(r"\bcalcium\b", re.I), "Calcium"),
    (re.compile(r"\bco[\s-]?enzyme\s*q10\b|\bcoq10\b|\bubiquinol\b", re.I), "CoQ10"),
    (re.compile(r"\bfolic\s+acid\b|\bfolate\b", re.I), "Folic Acid"),
    (re.compile(r"\bashwagandha\b", re.I), "Ashwagandha"),
    (re.compile(r"\blysine\b", re.I), "Lysine"),
    (re.compile(r"\bechinacea\b", re.I), "Echinacea"),
    (re.compile(r"\bhair\s+skin\s*(?:&|and)\s*nails\b", re.I), "Hair Skin Nails"),
]

HEALTH_TAG_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"immun|echinacea|cold|flu|defence|defense", re.I), "면역"),
    (re.compile(r"energy|fatigue|tired|b[\s-]?complex|iron|coq10|co[\s-]?enzyme", re.I), "피로"),
    (re.compile(r"joint|glucosamine|turmeric|curcumin|arthritis", re.I), "관절"),
    (re.compile(r"bone|calcium|vitamin\s*d|osteo", re.I), "뼈건강"),
    (re.compile(r"heart|circulation|omega|krill|fish\s+oil|blood", re.I), "혈행"),
    (re.compile(r"sleep|calm|relax|magnesium|ashwagandha|melatonin", re.I), "수면"),
    (re.compile(r"skin|hair|nail|collagen|beauty", re.I), "피부"),
    (re.compile(r"brain|focus|memory|omega", re.I), "두뇌"),
    (re.compile(r"pregnan|prenatal|elevit|folic|folate", re.I), "임신"),
    (re.compile(r"probiotic|gut|digest", re.I), "장건강"),
    (re.compile(r"\bwomens?\b|\bfemale\b", re.I), "여성건강"),
    (re.compile(r"\bmens?\b|\bmale\b", re.I), "남성건강"),
]

DOSE_RE = re.compile(
    r"(?P<amount>\d+(?:\.\d+)?)\s*(?P<unit>mcg|ug|μg|mg|g|iu|IU|µg)\b",
    re.I,
)
COUNT_RE = re.compile(
    r"(?P<count>\d+)\s*(?:pack|pk|tablets?|tabs?|capsules?|caps?|softgels?|gummies|chewables?)\b",
    re.I,
)
DAILY_RE = re.compile(
    r"(?:one[\s-]?a[\s-]?day|1[\s-]?a[\s-]?day|daily|once\s+daily)",
    re.I,
)
PACK_SIZE_ONLY_RE = re.compile(
    r"\b(?P<count>\d+)\s*(?:tablets?|tabs?|capsules?|caps?|softgels?|gummies)\b",
    re.I,
)


def load_env_files() -> None:
    """Load .env from week1 folder or repo root if present."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        load_dotenv = None  # type: ignore

    candidates = [
        BASE_DIR / ".env",
        BASE_DIR.parent / ".env",
        Path.cwd() / ".env",
    ]
    for path in candidates:
        if path.is_file():
            if load_dotenv:
                load_dotenv(path, override=False)
                logger.info("Loaded env from %s", path)
            else:
                for line in path.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, val = line.split("=", 1)
                    os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))
                logger.info("Loaded env (manual) from %s", path)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def clean_space(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def normalize_brand(brand: str | None) -> str:
    brand = clean_space(brand or "")
    if not brand:
        return "Unknown"
    aliases = {
        "natures way": "Nature's Way",
        "nature's way": "Nature's Way",
        "natures own": "Nature's Own",
        "nature's own": "Nature's Own",
        "carusos": "Caruso's",
        "caruso's": "Caruso's",
        "thompsons": "Thompson's",
        "thompson's": "Thompson's",
        "life space": "Life-Space",
    }
    key = brand.lower()
    return aliases.get(key, brand.title() if brand.islower() else brand)


def normalize_unit(unit: str | None) -> str | None:
    if not unit:
        return None
    u = unit.strip().lower().replace("μ", "u").replace("µ", "u")
    mapping = {
        "mcg": "mcg",
        "ug": "mcg",
        "µg": "mcg",
        "mg": "mg",
        "g": "g",
        "iu": "IU",
    }
    return mapping.get(u, unit)


def make_product_id(
    brand: str,
    product_name: str,
    dose_amount: float | None,
    dose_unit: str | None,
    total_count: int | None,
) -> str:
    """Stable id so similar products collapse into one master row."""
    brand_n = re.sub(r"[^a-z0-9]+", "", (brand or "unknown").lower())
    name_n = re.sub(r"[^a-z0-9]+", "", (product_name or "product").lower())
    dose_n = ""
    if dose_amount is not None and dose_unit:
        dose_n = f"{dose_amount:g}{normalize_unit(dose_unit) or ''}".lower()
    count_n = str(total_count) if total_count else "x"
    basis = f"{brand_n}|{name_n}|{dose_n}|{count_n}"
    digest = hashlib.sha1(basis.encode("utf-8")).hexdigest()[:10]
    slug = "-".join(p for p in [brand_n[:20] or "unk", name_n[:40] or "item", dose_n, count_n] if p)
    slug = re.sub(r"-+", "-", slug).strip("-")[:80]
    return f"{slug}-{digest}"


def detect_brand(title: str) -> str:
    lowered = title.lower()
    # Longer brands first
    for brand in sorted(KNOWN_BRANDS, key=len, reverse=True):
        if brand.lower() in lowered:
            return normalize_brand(brand)
    # First 1–3 capitalized tokens as heuristic
    tokens = title.split()
    guess: list[str] = []
    for tok in tokens[:3]:
        if re.match(r"^[A-Z][A-Za-z'&.-]*$", tok) and tok.lower() not in {
            "the",
            "and",
            "with",
            "for",
        }:
            guess.append(tok)
        else:
            break
    return normalize_brand(" ".join(guess) if guess else "Unknown")


def detect_ingredient(title: str) -> str | None:
    for pattern, label in INGREDIENT_PATTERNS:
        if pattern.search(title):
            return label
    return None


def detect_health_tags(title: str, ingredient: str | None) -> str:
    tags: list[str] = []
    blob = f"{title} {ingredient or ''}"
    # Avoid "women" triggering the "men" tag.
    blob_for_men = re.sub(r"\bwomens?\b", " ", blob, flags=re.I)
    for pattern, tag in HEALTH_TAG_RULES:
        haystack = blob_for_men if tag == "남성건강" else blob
        if pattern.search(haystack) and tag not in tags:
            tags.append(tag)
    return ",".join(tags)


def strip_noise_for_name(title: str, brand: str) -> str:
    text = title
    if brand and brand != "Unknown":
        text = re.sub(re.escape(brand), "", text, count=1, flags=re.I)
    text = DOSE_RE.sub(" ", text)
    text = COUNT_RE.sub(" ", text)
    text = PACK_SIZE_ONLY_RE.sub(" ", text)
    text = re.sub(
        r"\b(?:tablets?|tabs?|capsules?|caps?|softgels?|gummies|chewables?|pack|pk)\b",
        " ",
        text,
        flags=re.I,
    )
    text = re.sub(r"\b(?:exclusive\s+size|value\s+pack|bonus|new)\b", " ", text, flags=re.I)
    return clean_space(text)


def parse_with_rules(raw_title: str) -> dict[str, Any]:
    title = clean_space(raw_title)
    brand = detect_brand(title)
    ingredient = detect_ingredient(title)

    dose_amount = None
    dose_unit = None
    # Prefer dose that looks like strength, not pack count confusion:
    # scan all dose matches; skip if followed closely by tablet/capsule words without strength context
    for match in DOSE_RE.finditer(title):
        amount = float(match.group("amount"))
        unit = normalize_unit(match.group("unit"))
        # Heuristic: IU/mcg/mg/g are doses; if amount is huge (>=100) and unit mg near "tablets", still ok
        dose_amount = amount
        dose_unit = unit
        # Prefer first reasonable strength dose
        if unit in {"mg", "mcg", "IU", "g"}:
            break

    total_count = None
    count_match = COUNT_RE.search(title) or PACK_SIZE_ONLY_RE.search(title)
    if count_match:
        try:
            total_count = int(count_match.group("count"))
        except (TypeError, ValueError):
            total_count = None

    # Avoid mistaking dose mg for count
    if (
        total_count is not None
        and dose_amount is not None
        and total_count == int(dose_amount)
        and dose_unit in {"mg", "mcg", "IU"}
    ):
        # If the only number is the dose, clear count unless pack word exists
        if not re.search(r"\b(?:tablets?|capsules?|pack|pk|gummies)\b", title, re.I):
            total_count = None

    product_name = strip_noise_for_name(title, brand)
    if not product_name:
        product_name = ingredient or title

    daily_serving = 1.0 if DAILY_RE.search(title) else None
    health_tags = detect_health_tags(title, ingredient)

    return {
        "brand": brand,
        "product_name": product_name[:200],
        "main_ingredient": ingredient,
        "dose_amount": dose_amount,
        "dose_unit": dose_unit,
        "total_count": total_count,
        "daily_serving": daily_serving,
        "health_tags": health_tags,
        "source": "rules",
    }


def _merge_llm_over_rules(rules: dict[str, Any], llm: dict[str, Any]) -> dict[str, Any]:
    out = dict(rules)
    for key in (
        "brand",
        "product_name",
        "main_ingredient",
        "dose_amount",
        "dose_unit",
        "total_count",
        "daily_serving",
        "health_tags",
    ):
        val = llm.get(key)
        if val is None or val == "" or val == []:
            continue
        if key in {"dose_amount", "daily_serving"}:
            try:
                out[key] = float(val)
            except (TypeError, ValueError):
                continue
        elif key == "total_count":
            try:
                out[key] = int(float(val))
            except (TypeError, ValueError):
                continue
        elif key == "dose_unit":
            out[key] = normalize_unit(str(val))
        elif key == "brand":
            out[key] = normalize_brand(str(val))
        elif key == "health_tags":
            if isinstance(val, list):
                out[key] = ",".join(str(x).strip() for x in val if str(x).strip())
            else:
                out[key] = clean_space(str(val).replace("，", ","))
        else:
            out[key] = clean_space(str(val))
    out["source"] = "llm+" + str(rules.get("source") or "rules")
    return out


LLM_SYSTEM = (
    "You extract structured supplement product fields from Australian retail titles. "
    "Return ONLY compact JSON with keys: brand, product_name, main_ingredient, "
    "dose_amount (number|null), dose_unit (mg|mcg|IU|g|null), total_count (int|null), "
    "daily_serving (number|null), health_tags (comma-separated Korean tags like "
    "면역,피로,관절,뼈건강,혈행,수면,피부,두뇌,임신,장건강 when relevant). "
    "product_name should exclude brand and pack count."
)


def call_openai(raw_title: str, api_key: str) -> dict[str, Any] | None:
    try:
        from openai import OpenAI
    except ImportError:
        logger.warning("openai package missing — skip OpenAI")
        return None

    client = OpenAI(api_key=api_key)
    try:
        resp = client.chat.completions.create(
            model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": LLM_SYSTEM},
                {"role": "user", "content": f"raw_title: {raw_title}"},
            ],
        )
        content = resp.choices[0].message.content or "{}"
        return json.loads(content)
    except Exception as exc:  # noqa: BLE001
        logger.warning("OpenAI failed for %r: %s", raw_title[:80], exc)
        return None


def call_gemini(raw_title: str, api_key: str) -> dict[str, Any] | None:
    model = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": f"{LLM_SYSTEM}\n\nraw_title: {raw_title}\nJSON:",
                    }
                ]
            }
        ],
        "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = (
            data.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "{}")
        )
        # Strip fences if present
        text = text.strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*", "", text)
            text = re.sub(r"\s*```$", "", text)
        return json.loads(text)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Gemini failed for %r: %s", raw_title[:80], exc)
        return None


def enrich_title(raw_title: str, use_llm: bool = True) -> dict[str, Any]:
    rules = parse_with_rules(raw_title)
    if not use_llm:
        return rules

    openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not openai_key and not gemini_key:
        return rules

    llm_data = None
    if openai_key:
        llm_data = call_openai(raw_title, openai_key)
    if llm_data is None and gemini_key:
        llm_data = call_gemini(raw_title, gemini_key)
    if not llm_data:
        return rules
    return _merge_llm_over_rules(rules, llm_data)


def load_deals_from_db(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return list(
        conn.execute(
            """
            SELECT deal_id, product_id, retailer, raw_title, regular_price, sale_price,
                   discount_pct, image_url, product_url, scraped_at
            FROM weekly_deals
            WHERE raw_title IS NOT NULL AND TRIM(raw_title) != ''
            ORDER BY deal_id
            """
        )
    )


def load_deals_from_csv() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in CSV_SOURCES:
        if not path.is_file():
            continue
        with path.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for i, row in enumerate(reader):
                title = clean_space(row.get("raw_title") or "")
                if not title:
                    continue
                rows.append(
                    {
                        "deal_id": None,
                        "csv_key": f"{path.name}:{i}",
                        "product_id": row.get("product_id"),
                        "retailer": row.get("retailer"),
                        "raw_title": title,
                        "regular_price": row.get("regular_price"),
                        "sale_price": row.get("sale_price"),
                        "discount_pct": row.get("discount_pct"),
                        "image_url": row.get("image_url"),
                        "product_url": row.get("product_url"),
                        "scraped_at": row.get("scraped_at"),
                    }
                )
    return rows


def ensure_deals_loaded(conn: sqlite3.Connection) -> int:
    """If weekly_deals empty, import available CSVs."""
    count = conn.execute("SELECT COUNT(*) AS n FROM weekly_deals").fetchone()["n"]
    if count > 0:
        return count

    imported = 0
    for path in CSV_SOURCES:
        if not path.is_file():
            continue
        with path.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if not clean_space(row.get("raw_title") or ""):
                    continue
                conn.execute(
                    """
                    INSERT INTO weekly_deals (
                        product_id, retailer, raw_title, regular_price, sale_price,
                        discount_pct, image_url, product_url, scraped_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row.get("product_id"),
                        row.get("retailer"),
                        row.get("raw_title"),
                        row.get("regular_price"),
                        row.get("sale_price"),
                        row.get("discount_pct"),
                        row.get("image_url"),
                        row.get("product_url"),
                        row.get("scraped_at"),
                    ),
                )
                imported += 1
        logger.info("Imported %s rows from %s", imported, path.name)
    conn.commit()
    return conn.execute("SELECT COUNT(*) AS n FROM weekly_deals").fetchone()["n"]


def upsert_product(conn: sqlite3.Connection, product: dict[str, Any]) -> None:
    conn.execute(
        """
        INSERT INTO products_master (
            product_id, brand, product_name, main_ingredient,
            dose_amount, dose_unit, total_count, daily_serving,
            health_tags, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(product_id) DO UPDATE SET
            brand=excluded.brand,
            product_name=excluded.product_name,
            main_ingredient=excluded.main_ingredient,
            dose_amount=excluded.dose_amount,
            dose_unit=excluded.dose_unit,
            total_count=excluded.total_count,
            daily_serving=excluded.daily_serving,
            health_tags=excluded.health_tags
        """,
        (
            product["product_id"],
            product["brand"],
            product["product_name"],
            product["main_ingredient"],
            product["dose_amount"],
            product["dose_unit"],
            product["total_count"],
            product["daily_serving"],
            product["health_tags"],
            product["created_at"],
        ),
    )


def normalize_all(
    db_path: Path = DB_PATH,
    *,
    use_llm: bool = True,
    limit: int | None = None,
    sleep_s: float = 0.0,
) -> dict[str, Any]:
    init_db(db_path)
    conn = get_connection(db_path)
    ensure_deals_loaded(conn)
    deals = load_deals_from_db(conn)
    if limit is not None:
        deals = deals[:limit]

    created_at = utc_now_iso()
    master_by_id: dict[str, dict[str, Any]] = {}
    linked = 0
    cache: dict[str, dict[str, Any]] = {}

    for deal in deals:
        raw_title = clean_space(deal["raw_title"])
        if not raw_title:
            continue

        cache_key = raw_title.lower()
        if cache_key in cache:
            parsed = cache[cache_key]
        else:
            try:
                parsed = enrich_title(raw_title, use_llm=use_llm)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Enrich failed, rules only for %r: %s", raw_title[:80], exc)
                parsed = parse_with_rules(raw_title)
            cache[cache_key] = parsed
            if use_llm and sleep_s > 0 and parsed.get("source", "").startswith("llm"):
                time.sleep(sleep_s)

        product_id = make_product_id(
            parsed["brand"],
            parsed["product_name"],
            parsed.get("dose_amount"),
            parsed.get("dose_unit"),
            parsed.get("total_count"),
        )
        product = {
            "product_id": product_id,
            "brand": parsed["brand"],
            "product_name": parsed["product_name"],
            "main_ingredient": parsed.get("main_ingredient"),
            "dose_amount": parsed.get("dose_amount"),
            "dose_unit": parsed.get("dose_unit"),
            "total_count": parsed.get("total_count"),
            "daily_serving": parsed.get("daily_serving"),
            "health_tags": parsed.get("health_tags") or "",
            "created_at": created_at,
            "source": parsed.get("source"),
            "raw_title": raw_title,
        }
        master_by_id[product_id] = product
        upsert_product(conn, product)
        conn.execute(
            "UPDATE weekly_deals SET product_id = ? WHERE deal_id = ?",
            (product_id, deal["deal_id"]),
        )
        linked += 1

    conn.commit()

    samples = list(master_by_id.values())[:5]
    result = {
        "master_count": len(master_by_id),
        "linked_deals": linked,
        "samples": samples,
        "llm_enabled": bool(
            os.environ.get("OPENAI_API_KEY") or os.environ.get("GEMINI_API_KEY")
        )
        and use_llm,
    }
    conn.close()
    return result


def print_report(result: dict[str, Any]) -> None:
    print("\n=== Normalize products ===")
    print(f"LLM enabled: {result['llm_enabled']}")
    print(f"Normalized master products: {result['master_count']}")
    print(f"Linked weekly_deals rows: {result['linked_deals']}")
    print("\nSample 5:")
    for i, p in enumerate(result["samples"], 1):
        print(
            f"{i}. [{p['brand']}] {p['product_name']} | "
            f"ingredient={p.get('main_ingredient')} | "
            f"dose={p.get('dose_amount')} {p.get('dose_unit')} | "
            f"count={p.get('total_count')} | "
            f"daily={p.get('daily_serving')} | "
            f"tags={p.get('health_tags')} | "
            f"id={p['product_id']}"
        )
        print(f"   raw: {p.get('raw_title')}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Normalize weekly_deals titles into products_master."
    )
    parser.add_argument("--db", type=Path, default=DB_PATH)
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="Force rules-only parsing even if API keys exist",
    )
    parser.add_argument("--limit", type=int, default=None, help="Process only N deals")
    parser.add_argument(
        "--sleep",
        type=float,
        default=0.15,
        help="Sleep seconds between successful LLM calls",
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
    load_env_files()

    result = normalize_all(
        db_path=args.db,
        use_llm=not args.no_llm,
        limit=args.limit,
        sleep_s=max(0.0, args.sleep),
    )
    print_report(result)


if __name__ == "__main__":
    main()
