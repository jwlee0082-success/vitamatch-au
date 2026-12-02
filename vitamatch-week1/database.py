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
    affiliate_url TEXT,
    scraped_at    TEXT
);
"""

CLICK_LOGS_DDL = """
CREATE TABLE IF NOT EXISTS click_logs (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    clicked_at    TEXT,
    product_name  TEXT,
    retailer      TEXT,
    sale_price    REAL,
    flow_type     TEXT,
    session_id    TEXT
);
"""

# Anonymous session Vision counters only — never stores name/email/account PII.
SESSION_SCAN_USAGE_DDL = """
CREATE TABLE IF NOT EXISTS session_scan_usage (
    session_id    TEXT PRIMARY KEY,
    call_count    INTEGER DEFAULT 0,
    updated_at    TEXT
);
"""

SCAN_CACHE_DDL = """
CREATE TABLE IF NOT EXISTS scan_cache (
    image_sha256  TEXT PRIMARY KEY,
    result_json   TEXT NOT NULL,
    created_at    TEXT,
    hit_count     INTEGER DEFAULT 0,
    last_hit_at   TEXT
);
"""

SCAN_USAGE_DDL = """
CREATE TABLE IF NOT EXISTS scan_usage (
    day_key       TEXT PRIMARY KEY,
    call_count    INTEGER DEFAULT 0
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
        "affiliate_url",
        "scraped_at",
        "price_verified_at",
    ],
    "click_logs": [
        "id",
        "clicked_at",
        "product_name",
        "retailer",
        "sale_price",
        "flow_type",
        "session_id",
    ],
    "scan_cache": [
        "image_sha256",
        "result_json",
        "created_at",
        "hit_count",
        "last_hit_at",
    ],
    "session_scan_usage": [
        "session_id",
        "call_count",
        "updated_at",
    ],
}


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, ddl_type: str) -> None:
    cols = {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl_type}")


def init_db(db_path: Path = DB_PATH) -> Path:
    """Create/migrate products_master, weekly_deals, click_logs, scan_cache.

    click_logs.session_id and session_scan_usage store only anonymous UUIDs —
    never names, emails, or account identifiers.
    """
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with get_connection(db_path) as conn:
        conn.execute(PRODUCTS_MASTER_DDL)
        conn.execute(WEEKLY_DEALS_DDL)
        conn.execute(CLICK_LOGS_DDL)
        conn.execute(SCAN_CACHE_DDL)
        conn.execute(SCAN_USAGE_DDL)
        conn.execute(SESSION_SCAN_USAGE_DDL)
        _ensure_column(conn, "weekly_deals", "affiliate_url", "TEXT")
        _ensure_column(conn, "weekly_deals", "price_verified_at", "TEXT")
        _ensure_column(conn, "click_logs", "session_id", "TEXT")
        conn.commit()
        # Clear packshots that belong to a different retailer's CDN than product_url.
        try:
            from offer_integrity import (
                coerce_retailer_to_url,
                image_matches_offer_retailer,
                retailer_from_product_url,
            )

            rows = conn.execute(
                "SELECT deal_id, retailer, product_url, image_url FROM weekly_deals"
            ).fetchall()
            for row in rows:
                deal_id = row["deal_id"]
                product_url = row["product_url"]
                url_retailer = retailer_from_product_url(product_url)
                if url_retailer and row["retailer"]:
                    labeled = coerce_retailer_to_url(row["retailer"], None)
                    if labeled and labeled != url_retailer:
                        conn.execute(
                            "UPDATE weekly_deals SET retailer = ? WHERE deal_id = ?",
                            (url_retailer, deal_id),
                        )
                img = row["image_url"]
                if img and not image_matches_offer_retailer(
                    img,
                    retailer=coerce_retailer_to_url(row["retailer"], product_url),
                    product_url=product_url,
                ):
                    conn.execute(
                        "UPDATE weekly_deals SET image_url = NULL WHERE deal_id = ?",
                        (deal_id,),
                    )
            conn.commit()
        except Exception:  # noqa: BLE001
            # Integrity scrub is best-effort; never block app boot.
            pass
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
    print(f"Success: created/migrated tables in {path}")
    print("  - products_master")
    print("  - weekly_deals (+ affiliate_url)")
    print("  - click_logs (+ anonymous session_id)")
    print("  - scan_cache")
    print("  - session_scan_usage (anonymous Vision counters)")

    if args.export_csv:
        exported = export_all_to_csv(db_path=args.db)
        print("CSV export:")
        for p in exported:
            print(f"  - {p}")


if __name__ == "__main__":
    main()
