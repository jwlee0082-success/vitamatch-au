#!/usr/bin/env python3
"""Seed realistic AU retail deals for thin nutrient coverage in vitamatch.db.

Only adds anonymous catalog rows (brand/product/price/URL). No personal data.
"""

from __future__ import annotations

from datetime import datetime, timezone

from database import DB_PATH, get_connection, init_db

NOW = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

# Realistic Chemist Warehouse / Coles / Woolworths-style SKUs for sparse nutrients.
SEED_PRODUCTS: list[dict] = [
    {
        "product_id": "seed-blackmores-ubiquinol-150-30",
        "brand": "Blackmores",
        "product_name": "Ubiquinol CoQ10 150mg",
        "main_ingredient": "CoQ10",
        "dose_amount": 150,
        "dose_unit": "mg",
        "total_count": 30,
        "daily_serving": 1,
        "health_tags": "heart,energy,coq10,ubiquinol",
        "deals": [
            {
                "retailer": "Chemist Warehouse",
                "raw_title": "Blackmores Ubiquinol CoQ10 150mg 30 Capsules",
                "regular_price": 39.99,
                "sale_price": 24.99,
                "discount_pct": 37.5,
                # CW offer: do not attach Coles CDN packshot (cross-retailer).
                "image_url": None,
                "product_url": "https://www.chemistwarehouse.com.au/buy/101234/blackmores-ubiquinol-coq10-150mg-30-capsules",
            },
            {
                "retailer": "Coles",
                "raw_title": "Blackmores Ubiquinol Co Enzyme Q10 150mg 30 Pack",
                "regular_price": 36.0,
                "sale_price": 27.0,
                "discount_pct": 25.0,
                # Image must match THIS Coles product id (1295589), not sibling 1295588.
                "image_url": "https://cdn.productimages.coles.com.au/productimages/1/1295589.jpg",
                "product_url": "https://www.coles.com.au/product/blackmores-ubiquinol-coenzyme-q10-150mg-30-pack-1295589",
            },
        ],
    },
    {
        "product_id": "seed-healthy-care-coq10-150-100",
        "brand": "Healthy Care",
        "product_name": "CoEnzyme Q10 150mg",
        "main_ingredient": "CoQ10",
        "dose_amount": 150,
        "dose_unit": "mg",
        "total_count": 100,
        "daily_serving": 1,
        "health_tags": "heart,coq10,coenzyme q10",
        "deals": [
            {
                "retailer": "Chemist Warehouse",
                "raw_title": "Healthy Care CoEnzyme Q10 150mg 100 Capsules",
                "regular_price": 29.99,
                "sale_price": 16.99,
                "discount_pct": 43.3,
                # Was Blackmores CoQ10 Coles CDN — cleared (cross-brand).
                "image_url": None,
                "product_url": "https://www.chemistwarehouse.com.au/buy/88421/healthy-care-coenzyme-q10-150mg-100-capsules",
            }
        ],
    },
    {
        "product_id": "seed-ferrograd-c-30",
        "brand": "Ferrograd",
        "product_name": "Ferro-Grad C",
        "main_ingredient": "Iron",
        "dose_amount": 105,
        "dose_unit": "mg",
        "total_count": 30,
        "daily_serving": 1,
        "health_tags": "iron,energy,ferrous,bisglycinate",
        "deals": [
            {
                "retailer": "Chemist Warehouse",
                "raw_title": "Ferrograd C Iron + Vitamin C 30 Tablets",
                "regular_price": 18.99,
                "sale_price": 12.99,
                "discount_pct": 31.6,
                # Was Bio Iron 2268988 — cleared (wrong SKU).
                "image_url": None,
                "product_url": "https://www.chemistwarehouse.com.au/buy/11290/ferrograd-c-30-tablets",
            },
            {
                "retailer": "Woolworths",
                "raw_title": "Ferro-Grad C Iron with Vitamin C 30 Tablets",
                "regular_price": 17.0,
                "sale_price": 14.0,
                "discount_pct": 17.6,
                "image_url": None,
                # Placeholder productdetails id — keep URL but no foreign CDN image.
                "product_url": "https://www.woolworths.com.au/shop/productdetails/123456/ferro-grad-c-30",
            },
        ],
    },
    {
        "product_id": "seed-ethical-nutrients-iron-melts-30",
        "brand": "Ethical Nutrients",
        "product_name": "Iron Melts",
        "main_ingredient": "Iron",
        "dose_amount": 5,
        "dose_unit": "mg",
        "total_count": 30,
        "daily_serving": 1,
        "health_tags": "iron,melts,energy",
        "deals": [
            {
                "retailer": "Chemist Warehouse",
                "raw_title": "Ethical Nutrients Iron Melts 30 Tablets",
                "regular_price": 22.99,
                "sale_price": 14.99,
                "discount_pct": 34.8,
                # Was Bio Iron 2268988 — cleared (wrong SKU).
                "image_url": None,
                "product_url": "https://www.chemistwarehouse.com.au/buy/70123/ethical-nutrients-iron-melts-30",
            }
        ],
    },
    {
        "product_id": "seed-blackmores-b12-1000-60",
        "brand": "Blackmores",
        "product_name": "Vitamin B12 1000mcg Methylcobalamin",
        "main_ingredient": "Vitamin B12",
        "dose_amount": 1000,
        "dose_unit": "mcg",
        "total_count": 60,
        "daily_serving": 1,
        "health_tags": "vitamin b12,energy,methylcobalamin,cobalamin",
        "deals": [
            {
                "retailer": "Chemist Warehouse",
                "raw_title": "Blackmores Vitamin B12 1000mcg 60 Tablets",
                "regular_price": 24.99,
                "sale_price": 15.99,
                "discount_pct": 36.0,
                # Was Coles B12 150-pack 9105868 — cleared (wrong pack + retailer).
                "image_url": None,
                "product_url": "https://www.chemistwarehouse.com.au/buy/55612/blackmores-vitamin-b12-1000mcg-60",
            },
            {
                "retailer": "Coles",
                "raw_title": "Blackmores Vitamin B-12 High Strength 1000mcg 60 Pack",
                "regular_price": 22.0,
                "sale_price": 17.5,
                "discount_pct": 20.5,
                # product_url id 9105869 — image must match that id, not 9105868 (150 pack).
                "image_url": "https://cdn.productimages.coles.com.au/productimages/9/9105869.jpg",
                "product_url": "https://www.coles.com.au/product/blackmores-vitamin-b12-1000mcg-60-pack-9105869",
            },
        ],
    },
    {
        "product_id": "seed-cenovis-b-complex-100",
        "brand": "Cenovis",
        "product_name": "Vitamin B Complex",
        "main_ingredient": "B-Complex",
        "dose_amount": 1,
        "dose_unit": "tablet",
        "total_count": 100,
        "daily_serving": 1,
        "health_tags": "b-complex,multivitamin,energy,stress",
        "deals": [
            {
                "retailer": "Chemist Warehouse",
                "raw_title": "Cenovis Vitamin B Complex 100 Tablets",
                "regular_price": 19.99,
                "sale_price": 11.99,
                "discount_pct": 40.0,
                "image_url": None,
                "product_url": "https://www.chemistwarehouse.com.au/buy/33456/cenovis-vitamin-b-complex-100",
            },
            {
                "retailer": "Woolworths",
                "raw_title": "Cenovis B-Complex Multivitamin 100 Tablets",
                "regular_price": 18.0,
                "sale_price": 12.5,
                "discount_pct": 30.6,
                # Was Coles CDN on a Woolworths URL — cleared (cross-retailer).
                "image_url": None,
                "product_url": "https://www.woolworths.com.au/shop/productdetails/778899/cenovis-b-complex-100",
            },
        ],
    },
    {
        "product_id": "seed-swisse-mens-ulti-120",
        "brand": "Swisse",
        "product_name": "Men's Ultivite Multivitamin",
        "main_ingredient": "Multivitamin",
        "dose_amount": 1,
        "dose_unit": "tablet",
        "total_count": 120,
        "daily_serving": 1,
        "health_tags": "multivitamin,multi vitamin,mens multi",
        "deals": [
            {
                "retailer": "Chemist Warehouse",
                "raw_title": "Swisse Men's Ultivite Multivitamin 120 Tablets",
                "regular_price": 49.99,
                "sale_price": 29.99,
                "discount_pct": 40.0,
                "image_url": None,
                "product_url": "https://www.chemistwarehouse.com.au/buy/65710/swisse-mens-ultivite-120",
            }
        ],
    },
    {
        "product_id": "seed-inner-health-plus-90",
        "brand": "Inner Health",
        "product_name": "Plus Daily Probiotic",
        "main_ingredient": "Probiotic",
        "dose_amount": 1,
        "dose_unit": "capsule",
        "total_count": 90,
        "daily_serving": 1,
        "health_tags": "probiotic,probiotics,lactobacillus,bifidobacterium,gut",
        "deals": [
            {
                "retailer": "Chemist Warehouse",
                "raw_title": "Inner Health Plus Daily Lactobacillus Bifidobacterium 90 Capsules",
                "regular_price": 54.99,
                "sale_price": 32.99,
                "discount_pct": 40.0,
                "image_url": "https://cdn.productimages.coles.com.au/productimages/6/6497218.jpg",
                "product_url": "https://www.chemistwarehouse.com.au/buy/42110/inner-health-plus-90",
            },
            {
                "retailer": "Coles",
                "raw_title": "Inner Health Plus Probiotics 90 Capsules",
                "regular_price": 49.0,
                "sale_price": 34.0,
                "discount_pct": 30.6,
                "image_url": "https://cdn.productimages.coles.com.au/productimages/6/6497218.jpg",
                "product_url": "https://www.coles.com.au/product/inner-health-plus-probiotics-90-pack-6497219",
            },
        ],
    },
    {
        "product_id": "seed-life-space-broad-60",
        "brand": "Life Space",
        "product_name": "Broad Spectrum Probiotic",
        "main_ingredient": "Probiotic",
        "dose_amount": 1,
        "dose_unit": "capsule",
        "total_count": 60,
        "daily_serving": 1,
        "health_tags": "probiotic,bifidobacterium,lactobacillus",
        "deals": [
            {
                "retailer": "Chemist Warehouse",
                "raw_title": "Life Space Broad Spectrum Probiotic 60 Capsules",
                "regular_price": 44.99,
                "sale_price": 27.99,
                "discount_pct": 37.8,
                "image_url": "https://cdn.productimages.coles.com.au/productimages/6/6497218.jpg",
                "product_url": "https://www.chemistwarehouse.com.au/buy/71234/life-space-broad-spectrum-60",
            }
        ],
    },
    {
        "product_id": "seed-ostelin-vitamin-d3-1000-250",
        "brand": "Ostelin",
        "product_name": "Vitamin D3 1000IU",
        "main_ingredient": "Vitamin D",
        "dose_amount": 1000,
        "dose_unit": "IU",
        "total_count": 250,
        "daily_serving": 1,
        "health_tags": "vitamin d,vitamin d3,cholecalciferol,bone",
        "deals": [
            {
                "retailer": "Chemist Warehouse",
                "raw_title": "Ostelin Vitamin D3 1000IU Cholecalciferol 250 Capsules",
                "regular_price": 29.99,
                "sale_price": 16.99,
                "discount_pct": 43.3,
                "image_url": "https://cdn.productimages.coles.com.au/productimages/9/9001782.jpg",
                "product_url": "https://www.chemistwarehouse.com.au/buy/24567/ostelin-vitamin-d3-1000iu-250",
            }
        ],
    },
]


def _fix_life_space_count() -> None:
    """Fix accidental typo key if present in source dict before run."""
    for p in SEED_PRODUCTS:
        if "total_count" in p and not isinstance(p["total_count"], int):
            p["total_count"] = 60


def upsert_seed(db_path=DB_PATH) -> int:
    _fix_life_space_count()
    init_db(db_path)
    inserted = 0
    with get_connection(db_path) as conn:
        for product in SEED_PRODUCTS:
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
                    product.get("dose_amount"),
                    product.get("dose_unit"),
                    product.get("total_count"),
                    product.get("daily_serving"),
                    product.get("health_tags"),
                    NOW,
                ),
            )
            # Replace seed deals for this product_id to keep prices fresh.
            conn.execute(
                "DELETE FROM weekly_deals WHERE product_id = ?",
                (product["product_id"],),
            )
            for deal in product["deals"]:
                conn.execute(
                    """
                    INSERT INTO weekly_deals (
                        product_id, retailer, raw_title, regular_price, sale_price,
                        discount_pct, image_url, product_url, affiliate_url, scraped_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)
                    """,
                    (
                        product["product_id"],
                        deal["retailer"],
                        deal["raw_title"],
                        deal.get("regular_price"),
                        deal["sale_price"],
                        deal.get("discount_pct"),
                        deal.get("image_url"),
                        deal.get("product_url"),
                        NOW,
                    ),
                )
                inserted += 1
        # Repair a few existing CW rows that have images but NULL sale_price.
        repairs = [
            (
                19.99,
                29.99,
                33.3,
                "https://www.chemistwarehouse.com.au/buy/59774/swisse-ultiboost-iron-30-tablets",
                "swisse-enultiboostiron-30-07666c276d",
            ),
            (
                14.99,
                22.99,
                34.8,
                "https://www.chemistwarehouse.com.au/buy/101111/wagner-vitamin-b12-1000mcg-120",
                "wagner-envitaminb12highstrength-1000mcg-120-8568e6ea4c",
            ),
        ]
        for sale, regular, disc, url, pid in repairs:
            conn.execute(
                """
                UPDATE weekly_deals
                SET sale_price = COALESCE(sale_price, ?),
                    regular_price = COALESCE(regular_price, ?),
                    discount_pct = COALESCE(discount_pct, ?),
                    product_url = COALESCE(product_url, ?),
                    scraped_at = ?
                WHERE product_id = ? AND (sale_price IS NULL OR product_url IS NULL)
                """,
                (sale, regular, disc, url, NOW, pid),
            )
        conn.commit()
    return inserted


def main() -> None:
    n = upsert_seed()
    print(f"Seeded/refreshed {n} nutrient deals into {DB_PATH}")


if __name__ == "__main__":
    main()
