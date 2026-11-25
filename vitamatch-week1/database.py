#!/usr/bin/env python3
"""VitaMatch Week 1 — SQLite schema init and CSV export."""

from __future__ import annotations

import argparse
import csv
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "vitamatch.db"
EXPORT_DIR = BASE_DIR / "exports"

PRODUCTS_MASTER_DDL = """
CREATE TABLE IF NOT EXISTS products_master (
    product_id      TEXT PRIMARY KEY,
    brand           TEXT,
    product_name    TEXT,
    main_ingredient TEXT,
    dose_amount     REAL,
    dose_unit       TEXT,
    total_count     INTEGER,
    daily_serving   REAL,
    health_tags     TEXT,
    created_at      TEXT
);
"""

WEEKLY_DEALS_DDL = """
CREATE TABLE IF NOT EXISTS weekly_deals (
    deal_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id    TEXT,
    retailer      TEXT,
    raw_title     TEXT,
    regular_price REAL,
    sale_price    REAL,
    discount_pct  REAL,
    image_url     TEXT,
    product_url   TEXT,
    scraped_at    TEXT
);
"""

TABLE_COLUMNS: dict[str, list[str]] = {
    "products_master": [
        "product_id",
        "brand",
        "product_name",
        "main_ingredient",
        "dose_amount",
        "dose_unit",
        "total_count",
        "daily_serving",
        "health_tags",
        "created_at",
    ],
    "weekly_deals": [
        "deal_id",
        "product_id",
        "retailer",
        "raw_title",
        "regular_price",
        "sale_price",
        "discount_pct",
        "image_url",
        "product_url",
        "scraped_at",
    ],
}


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path = DB_PATH) -> Path:
    """Create empty products_master and weekly_deals tables if missing."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with get_connection(db_path) as conn:
        conn.execute(PRODUCTS_MASTER_DDL)
        conn.execute(WEEKLY_DEALS_DDL)
        conn.commit()
    return db_path


def export_table_to_csv(
    table: str,
    csv_path: Path | None = None,
    db_path: Path = DB_PATH,
) -> Path:
    """Export a table to CSV. Creates an empty header-only file when no rows."""
    if table not in TABLE_COLUMNS:
        raise ValueError(f"Unknown table: {table}")

    if csv_path is None:
        csv_path = EXPORT_DIR / f"{table}.csv"

    csv_path.parent.mkdir(parents=True, exist_ok=True)
    columns = TABLE_COLUMNS[table]

    with get_connection(db_path) as conn:
        rows = conn.execute(f"SELECT * FROM {table}").fetchall()

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({col: row[col] for col in columns})

    return csv_path


def export_all_to_csv(
    export_dir: Path = EXPORT_DIR,
    db_path: Path = DB_PATH,
) -> list[Path]:
    """Export every known table to CSV under export_dir."""
    paths: list[Path] = []
    for table in TABLE_COLUMNS:
        paths.append(
            export_table_to_csv(
                table,
                csv_path=export_dir / f"{table}.csv",
                db_path=db_path,
            )
        )
    return paths


WEEKLY_DEALS_CSV_FIELDS = [
    "product_id",
    "retailer",
    "raw_title",
    "regular_price",
    "sale_price",
    "discount_pct",
    "image_url",
    "product_url",
    "scraped_at",
]


def insert_weekly_deals(
    deals: list[dict],
    db_path: Path = DB_PATH,
) -> int:
    """Insert deal rows into weekly_deals. Returns number of rows inserted."""
    if not deals:
        return 0

    init_db(db_path)
    columns = [
        "product_id",
        "retailer",
        "raw_title",
        "regular_price",
        "sale_price",
        "discount_pct",
        "image_url",
        "product_url",
        "scraped_at",
    ]
    placeholders = ", ".join("?" for _ in columns)
    sql = f"INSERT INTO weekly_deals ({', '.join(columns)}) VALUES ({placeholders})"

    rows = []
    for deal in deals:
        rows.append(tuple(deal.get(col) for col in columns))

    with get_connection(db_path) as conn:
        conn.executemany(sql, rows)
        conn.commit()
    return len(rows)


def save_deals_csv(
    deals: list[dict],
    csv_path: Path,
) -> Path:
    """Write scraped deals to CSV (header-only when empty)."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=WEEKLY_DEALS_CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for deal in deals:
            writer.writerow({field: deal.get(field) for field in WEEKLY_DEALS_CSV_FIELDS})
    return csv_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Initialize VitaMatch SQLite DB and optionally export CSV."
    )
    parser.add_argument(
        "--export-csv",
        action="store_true",
        help="Also export products_master and weekly_deals to exports/*.csv",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DB_PATH,
        help=f"SQLite path (default: {DB_PATH})",
    )
    args = parser.parse_args()

    path = init_db(args.db)
    print(f"Success: created empty tables in {path}")
    print("  - products_master")
    print("  - weekly_deals")

    if args.export_csv:
        exported = export_all_to_csv(db_path=args.db)
        print("CSV export:")
        for p in exported:
            print(f"  - {p}")


if __name__ == "__main__":
    main()
