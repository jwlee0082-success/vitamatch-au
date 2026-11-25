#!/usr/bin/env python3
"""Compare vitamin deal prices across Chemist Warehouse, Coles, and Woolworths."""

from __future__ import annotations

import argparse
import csv
import re
import sqlite3
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from database import BASE_DIR, DB_PATH, get_connection, init_db

OUTPUT_CSV = BASE_DIR / "price_comparison.csv"
RETAILERS = ("Chemist Warehouse", "Coles", "Woolworths")


@dataclass
class Offer:
    retailer: str
    sale_price: float
    regular_price: float | None
    discount_pct: float | None
    unit_price: float | None
    product_url: str | None
    raw_title: str | None
    deal_id: int | None


@dataclass
class ProductGroup:
    match_key: str
    product_ids: set[str] = field(default_factory=set)
    brand: str = ""
    product_name: str = ""
    main_ingredient: str | None = None
    dose_amount: float | None = None
    dose_unit: str | None = None
    total_count: int | None = None
    health_tags: str | None = None
    offers: dict[str, Offer] = field(default_factory=dict)


def clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def to_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def to_int(value: Any) -> int | None:
    num = to_float(value)
    if num is None:
        return None
    return int(num)


def normalize_name(name: str | None) -> str:
    text = clean(name).lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return clean(text)


def soft_match_key(
    brand: str | None,
    product_name: str | None,
    main_ingredient: str | None,
    dose_amount: float | None,
    dose_unit: str | None,
    total_count: int | None,
) -> str:
    """Fallback grouping key when exact product_id differs across retailers."""
    brand_n = normalize_name(brand) or "unknown"
    ingredient_n = normalize_name(main_ingredient)
    name_n = normalize_name(product_name)
    # Prefer ingredient+dose when available; otherwise brand+name
    identity = ingredient_n or name_n or "item"
    dose = ""
    if dose_amount is not None and dose_unit:
        dose = f"{dose_amount:g}{str(dose_unit).lower()}"
    count = str(total_count) if total_count else ""
    return "|".join([brand_n, identity, dose, count])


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


def load_joined_rows(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return list(
        conn.execute(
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
                d.deal_id,
                d.retailer,
                d.raw_title,
                d.regular_price,
                d.sale_price,
                d.discount_pct,
                d.product_url
            FROM products_master m
            JOIN weekly_deals d ON d.product_id = m.product_id
            WHERE d.sale_price IS NOT NULL
            ORDER BY m.brand, m.product_name, d.retailer, d.sale_price
            """
        )
    )


def build_groups(rows: list[sqlite3.Row]) -> list[ProductGroup]:
    # First pick the cheapest offer per (product_id, retailer)
    best_by_pid_retailer: dict[tuple[str, str], sqlite3.Row] = {}
    for row in rows:
        retailer = clean(row["retailer"])
        if retailer not in RETAILERS:
            continue
        sale = to_float(row["sale_price"])
        if sale is None:
            continue
        key = (row["product_id"], retailer)
        prev = best_by_pid_retailer.get(key)
        if prev is None or sale < float(prev["sale_price"]):
            best_by_pid_retailer[key] = row

    # Map soft keys → groups, merging product_ids that share soft attributes
    groups: dict[str, ProductGroup] = {}
    pid_to_soft: dict[str, str] = {}

    for (product_id, retailer), row in best_by_pid_retailer.items():
        brand = clean(row["brand"])
        product_name = clean(row["product_name"])
        ingredient = clean(row["main_ingredient"]) or None
        dose_amount = to_float(row["dose_amount"])
        dose_unit = clean(row["dose_unit"]) or None
        total_count = to_int(row["total_count"])
        soft = soft_match_key(
            brand, product_name, ingredient, dose_amount, dose_unit, total_count
        )
        pid_to_soft[product_id] = soft

        group = groups.get(soft)
        if group is None:
            group = ProductGroup(
                match_key=soft,
                brand=brand,
                product_name=product_name,
                main_ingredient=ingredient,
                dose_amount=dose_amount,
                dose_unit=dose_unit,
                total_count=total_count,
                health_tags=clean(row["health_tags"]) or None,
            )
            groups[soft] = group

        group.product_ids.add(product_id)
        # Prefer a richer product_name if current is shorter
        if len(product_name) > len(group.product_name):
            group.product_name = product_name
        if not group.main_ingredient and ingredient:
            group.main_ingredient = ingredient
        if group.dose_amount is None and dose_amount is not None:
            group.dose_amount = dose_amount
            group.dose_unit = dose_unit
        if group.total_count is None and total_count is not None:
            group.total_count = total_count

        sale = float(row["sale_price"])
        regular = to_float(row["regular_price"])
        discount = to_float(row["discount_pct"])
        if discount is None and regular and regular > 0 and sale < regular:
            discount = round((1 - sale / regular) * 100, 2)

        offer = Offer(
            retailer=retailer,
            sale_price=sale,
            regular_price=regular,
            discount_pct=discount,
            unit_price=unit_price(sale, group.total_count or total_count, dose_amount),
            product_url=row["product_url"],
            raw_title=row["raw_title"],
            deal_id=row["deal_id"],
        )
        existing = group.offers.get(retailer)
        if existing is None or offer.sale_price < existing.sale_price:
            group.offers[retailer] = offer

    return list(groups.values())


def summarize_group(group: ProductGroup) -> dict[str, Any]:
    offers = group.offers
    sale_prices = {r: o.sale_price for r, o in offers.items()}
    if not sale_prices:
        return {}

    best_retailer = min(sale_prices, key=sale_prices.get)
    min_sale = sale_prices[best_retailer]
    max_sale = max(sale_prices.values())
    save_amount = round(max_sale - min_sale, 2) if len(sale_prices) > 1 else 0.0
    save_pct = (
        round((save_amount / max_sale) * 100, 2)
        if len(sale_prices) > 1 and max_sale > 0
        else 0.0
    )

    # Best unit price retailer (when computable)
    unit_prices = {
        r: o.unit_price for r, o in offers.items() if o.unit_price is not None
    }
    best_unit_retailer = (
        min(unit_prices, key=unit_prices.get) if unit_prices else None
    )
    min_unit_price = unit_prices.get(best_unit_retailer) if best_unit_retailer else None

    max_discount = None
    max_discount_retailer = None
    for r, o in offers.items():
        if o.discount_pct is None:
            continue
        if max_discount is None or o.discount_pct > max_discount:
            max_discount = o.discount_pct
            max_discount_retailer = r

    row: dict[str, Any] = {
        "match_key": group.match_key,
        "product_ids": ",".join(sorted(group.product_ids)),
        "brand": group.brand,
        "product_name": group.product_name,
        "main_ingredient": group.main_ingredient,
        "dose_amount": group.dose_amount,
        "dose_unit": group.dose_unit,
        "total_count": group.total_count,
        "health_tags": group.health_tags,
        "retailer_count": len(offers),
        "best_retailer": best_retailer,
        "min_sale_price": min_sale,
        "max_sale_price": max_sale,
        "save_amount_vs_max": save_amount,
        "save_pct_vs_max": save_pct,
        "best_unit_retailer": best_unit_retailer,
        "min_unit_price": min_unit_price,
        "max_discount_pct": max_discount,
        "max_discount_retailer": max_discount_retailer,
    }

    for retailer in RETAILERS:
        prefix = {
            "Chemist Warehouse": "cw",
            "Coles": "coles",
            "Woolworths": "woolworths",
        }[retailer]
        offer = offers.get(retailer)
        row[f"{prefix}_sale_price"] = offer.sale_price if offer else None
        row[f"{prefix}_regular_price"] = offer.regular_price if offer else None
        row[f"{prefix}_discount_pct"] = offer.discount_pct if offer else None
        row[f"{prefix}_unit_price"] = offer.unit_price if offer else None
        row[f"{prefix}_product_url"] = offer.product_url if offer else None

    return row


COMPARISON_FIELDS = [
    "match_key",
    "product_ids",
    "brand",
    "product_name",
    "main_ingredient",
    "dose_amount",
    "dose_unit",
    "total_count",
    "health_tags",
    "retailer_count",
    "best_retailer",
    "min_sale_price",
    "max_sale_price",
    "save_amount_vs_max",
    "save_pct_vs_max",
    "best_unit_retailer",
    "min_unit_price",
    "max_discount_pct",
    "max_discount_retailer",
    "cw_sale_price",
    "cw_regular_price",
    "cw_discount_pct",
    "cw_unit_price",
    "cw_product_url",
    "coles_sale_price",
    "coles_regular_price",
    "coles_discount_pct",
    "coles_unit_price",
    "coles_product_url",
    "woolworths_sale_price",
    "woolworths_regular_price",
    "woolworths_discount_pct",
    "woolworths_unit_price",
    "woolworths_product_url",
]


def write_csv(rows: list[dict[str, Any]], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COMPARISON_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    return path


def fmt_money(value: Any) -> str:
    num = to_float(value)
    if num is None:
        return "-"
    return f"${num:.2f}"


def fmt_pct(value: Any) -> str:
    num = to_float(value)
    if num is None:
        return "-"
    return f"{num:.1f}%"


def print_table(title: str, rows: list[dict[str, Any]], columns: list[tuple[str, str, int]]) -> None:
    print(f"\n{title}")
    print("-" * 100)
    header = "  ".join(label.ljust(width) for _, label, width in columns)
    print(header)
    print("-" * 100)
    for row in rows:
        cells = []
        for key, _, width in columns:
            val = row.get(key)
            if key.endswith("_price") or key in {
                "min_sale_price",
                "max_sale_price",
                "save_amount_vs_max",
                "min_unit_price",
            }:
                text = fmt_money(val) if "unit" not in key else (
                    f"${float(val):.4f}" if to_float(val) is not None else "-"
                )
                if key == "min_unit_price" and to_float(val) is not None:
                    text = f"${float(val):.4f}"
            elif key.endswith("_pct") or key in {"save_pct_vs_max", "max_discount_pct"}:
                text = fmt_pct(val)
            else:
                text = "-" if val is None else str(val)
            cells.append(text[:width].ljust(width))
        print("  ".join(cells))


def print_insights(rows: list[dict[str, Any]]) -> None:
    multi = [r for r in rows if (r.get("retailer_count") or 0) >= 2]
    print("\n=== Price comparison insights ===")
    print(f"Products compared: {len(rows)}")
    print(f"Multi-retailer matches: {len(multi)}")

    # Best retailer win counts among multi-retailer products
    if multi:
        wins: dict[str, int] = defaultdict(int)
        for row in multi:
            wins[row["best_retailer"]] += 1
        print("Lowest-price wins (multi-retailer only):")
        for retailer, count in sorted(wins.items(), key=lambda x: (-x[1], x[0])):
            print(f"  - {retailer}: {count}")

    # Top 10 largest absolute savings vs max among multi-retailer
    top_save = sorted(
        multi,
        key=lambda r: (r.get("save_amount_vs_max") or 0, r.get("save_pct_vs_max") or 0),
        reverse=True,
    )[:10]
    print_table(
        "Top 10 savings vs highest retailer price",
        top_save,
        [
            ("brand", "Brand", 14),
            ("product_name", "Product", 28),
            ("best_retailer", "Best", 18),
            ("min_sale_price", "Min", 8),
            ("max_sale_price", "Max", 8),
            ("save_amount_vs_max", "Save $", 8),
            ("save_pct_vs_max", "Save %", 8),
        ],
    )

    # Top 10 by discount pct (any product)
    discounted = [
        r for r in rows if r.get("max_discount_pct") is not None
    ]
    top_disc = sorted(
        discounted,
        key=lambda r: r.get("max_discount_pct") or 0,
        reverse=True,
    )[:10]
    print_table(
        "Top 10 highest discount %",
        top_disc,
        [
            ("brand", "Brand", 14),
            ("product_name", "Product", 28),
            ("max_discount_retailer", "Retailer", 18),
            ("max_discount_pct", "Discount", 10),
            ("min_sale_price", "Sale", 8),
            ("best_retailer", "Best overall", 18),
        ],
    )

    # Top 10 lowest unit prices (capsule/tablet)
    with_unit = [r for r in rows if r.get("min_unit_price") is not None]
    top_unit = sorted(with_unit, key=lambda r: r.get("min_unit_price") or 1e9)[:10]
    print_table(
        "Top 10 lowest unit price (per capsule/tablet when count known)",
        top_unit,
        [
            ("brand", "Brand", 14),
            ("product_name", "Product", 28),
            ("best_unit_retailer", "Retailer", 18),
            ("min_unit_price", "Unit $", 10),
            ("total_count", "Count", 7),
            ("min_sale_price", "Pack $", 8),
        ],
    )


def compare_prices(db_path: Path = DB_PATH, output: Path = OUTPUT_CSV) -> list[dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = load_joined_rows(conn)

    groups = build_groups(rows)
    comparisons = [summarize_group(g) for g in groups]
    comparisons = [c for c in comparisons if c]
    comparisons.sort(
        key=lambda r: (
            -(r.get("retailer_count") or 0),
            -(r.get("save_amount_vs_max") or 0),
            r.get("brand") or "",
            r.get("product_name") or "",
        )
    )
    write_csv(comparisons, output)
    return comparisons


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compare supplement prices across AU retailers."
    )
    parser.add_argument("--db", type=Path, default=DB_PATH)
    parser.add_argument(
        "--output",
        type=Path,
        default=OUTPUT_CSV,
        help=f"CSV output path (default: {OUTPUT_CSV})",
    )
    args = parser.parse_args()

    rows = compare_prices(db_path=args.db, output=args.output)
    print(f"Wrote {len(rows)} comparison rows → {args.output}")
    print_insights(rows)


if __name__ == "__main__":
    main()
