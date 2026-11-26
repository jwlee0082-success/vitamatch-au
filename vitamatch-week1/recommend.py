#!/usr/bin/env python3
"""Recommend supplements + best AU deals for Asian diaspora user profiles."""

from __future__ import annotations

import argparse
import csv
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

from database import BASE_DIR, DB_PATH, get_connection, init_db

DEFAULT_JSON = BASE_DIR / "recommendations.json"
DEFAULT_CSV = BASE_DIR / "recommendations.csv"

# Common AU-Asian shopper goals ↔ master health_tags / ingredients
GOAL_ALIASES: dict[str, set[str]] = {
    "피로": {"피로", "energy", "fatigue", "tired"},
    "면역": {"면역", "immune", "immunity", "cold", "flu"},
    "뼈건강": {"뼈건강", "bone", "bones", "vitamin d", "calcium"},
    "혈행": {"혈행", "heart", "circulation", "omega", "cholesterol"},
    "수면": {"수면", "sleep", "calm", "relax", "magnesium"},
    "관절": {"관절", "joint", "glucosamine", "turmeric"},
    "피부": {"피부", "skin", "hair", "nails", "collagen", "beauty"},
    "두뇌": {"두뇌", "brain", "focus", "memory"},
    "임신": {"임신", "pregnancy", "prenatal", "folate", "folic"},
    "장건강": {"장건강", "gut", "probiotic", "digest"},
    "여성건강": {"여성건강", "women", "womens", "female"},
    "남성건강": {"남성건강", "men", "mens", "male"},
}

INGREDIENT_ALIASES: dict[str, set[str]] = {
    "vitamin d": {"vitamin d", "vitamin d3", "d3", "비타민d", "비타민 d"},
    "vitamin c": {"vitamin c", "bio c", "비타민c", "비타민 c"},
    "vitamin b12": {"vitamin b12", "b12", "비타민b12"},
    "multivitamin": {"multivitamin", "multi", "종합비타민"},
    "magnesium": {"magnesium", "마그네슘"},
    "omega-3": {"omega-3", "omega 3", "fish oil", "krill", "오메가"},
    "iron": {"iron", "철분"},
    "calcium": {"calcium", "칼슘"},
    "probiotic": {"probiotic", "프로바이오틱"},
    "collagen": {"collagen", "콜라겐"},
    "coq10": {"coq10", "coenzyme q10", "코엔자임"},
    "glucosamine": {"glucosamine", "글루코사민"},
    "zinc": {"zinc", "아연"},
}


@dataclass
class Recommendation:
    product_id: str
    brand: str
    product_name: str
    main_ingredient: str | None
    health_tags: str | None
    best_retailer: str
    sale_price: float
    regular_price: float | None
    discount_pct: float | None
    unit_price: float | None
    product_url: str | None
    image_url: str | None
    score: float
    reason: str
    raw_title: str | None = None
    affiliate_url: str | None = None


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
    return int(num) if num is not None else None


def normalize_token(text: str) -> str:
    return clean(text).lower()


def expand_goals(goals: Sequence[str] | str | None) -> set[str]:
    if goals is None:
        return set()
    if isinstance(goals, str):
        parts = re.split(r"[,|/·;]+", goals)
    else:
        parts = list(goals)
    expanded: set[str] = set()
    for part in parts:
        token = normalize_token(part)
        if not token:
            continue
        expanded.add(token)
        for canonical, aliases in GOAL_ALIASES.items():
            if token == canonical or token in aliases:
                expanded.add(canonical)
                expanded |= {normalize_token(a) for a in aliases}
    return expanded


def expand_ingredients(items: Sequence[str] | str | None) -> set[str]:
    if items is None:
        return set()
    if isinstance(items, str):
        parts = re.split(r"[,|/·;]+", items)
    else:
        parts = list(items)
    expanded: set[str] = set()
    for part in parts:
        token = normalize_token(part)
        if not token:
            continue
        expanded.add(token)
        for canonical, aliases in INGREDIENT_ALIASES.items():
            if token == canonical or token in aliases or any(
                token in a or a in token for a in aliases
            ):
                expanded.add(canonical)
                expanded |= {normalize_token(a) for a in aliases}
    return expanded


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


def load_catalog(db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    """One row per product_id with the current best (cheapest) deal."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                m.product_id,
                m.brand,
                m.product_name,
                m.main_ingredient,
                m.dose_amount,
                m.dose_unit,
                m.total_count,
                m.daily_serving,
                m.health_tags,
                d.retailer,
                d.sale_price,
                d.regular_price,
                d.discount_pct,
                d.product_url,
                d.image_url,
                d.raw_title,
                d.affiliate_url
            FROM products_master m
            JOIN weekly_deals d ON d.product_id = m.product_id
            WHERE d.sale_price IS NOT NULL
            ORDER BY m.product_id, d.sale_price ASC
            """
        ).fetchall()

    best: dict[str, dict[str, Any]] = {}
    for row in rows:
        pid = row["product_id"]
        sale = to_float(row["sale_price"])
        if sale is None:
            continue
        current = best.get(pid)
        image_url = clean(row["image_url"]) or None
        if image_url and "static.example" in image_url:
            image_url = None
        has_photo = bool(image_url and image_url.startswith(("http://", "https://")))
        current_photo = bool(
            current
            and current.get("image_url")
            and str(current["image_url"]).startswith(("http://", "https://"))
        )
        # Prefer cheaper; at the same price prefer a real product photo.
        take = current is None or sale < current["sale_price"] or (
            sale == current["sale_price"] and has_photo and not current_photo
        )
        if take:
            discount = to_float(row["discount_pct"])
            regular = to_float(row["regular_price"])
            if discount is None and regular and regular > 0 and sale < regular:
                discount = round((1 - sale / regular) * 100, 2)
            total_count = to_int(row["total_count"])
            dose_amount = to_float(row["dose_amount"])
            best[pid] = {
                "product_id": pid,
                "brand": clean(row["brand"]),
                "product_name": clean(row["product_name"]),
                "main_ingredient": clean(row["main_ingredient"]) or None,
                "dose_amount": dose_amount,
                "dose_unit": clean(row["dose_unit"]) or None,
                "total_count": total_count,
                "daily_serving": to_float(row["daily_serving"]),
                "health_tags": clean(row["health_tags"]) or None,
                "best_retailer": clean(row["retailer"]),
                "sale_price": sale,
                "regular_price": regular,
                "discount_pct": discount,
                "unit_price": unit_price(sale, total_count, dose_amount),
                "product_url": row["product_url"],
                "image_url": image_url,
                "raw_title": row["raw_title"],
                "affiliate_url": (
                    (clean(row["affiliate_url"]) or None)
                    if "affiliate_url" in row.keys()
                    else None
                ),
            }
    return list(best.values())


def _tags_of(product: dict[str, Any]) -> set[str]:
    tags = {
        normalize_token(t)
        for t in re.split(r"[,|/]+", product.get("health_tags") or "")
        if clean(t)
    }
    ingredient = normalize_token(product.get("main_ingredient") or "")
    name = normalize_token(product.get("product_name") or "")
    blob = f"{ingredient} {name}"
    for canonical, aliases in GOAL_ALIASES.items():
        if any(a in blob for a in aliases if len(a) >= 3):
            tags.add(canonical)
    return tags


def _ingredient_tokens(product: dict[str, Any]) -> set[str]:
    tokens = set()
    for field in ("main_ingredient", "product_name", "raw_title"):
        value = normalize_token(str(product.get(field) or ""))
        if value:
            tokens.add(value)
            tokens |= set(value.split())
    # expand known aliases present in product text
    blob = " ".join(tokens)
    for canonical, aliases in INGREDIENT_ALIASES.items():
        if any(a in blob for a in aliases):
            tokens.add(canonical)
            tokens |= {normalize_token(a) for a in aliases}
    return tokens


def score_product(
    product: dict[str, Any],
    *,
    goals: set[str],
    prefer_ingredients: set[str],
    max_price: float | None,
    prefer_retailer: str | None,
    min_discount_pct: float | None,
) -> tuple[float, list[str]]:
    reasons: list[str] = []
    score = 0.0

    tags = _tags_of(product)
    ingredients = _ingredient_tokens(product)

    # Goal match
    goal_hits = []
    for goal in goals:
        canonical = None
        for key, aliases in GOAL_ALIASES.items():
            if goal == key or goal in aliases:
                canonical = key
                break
        target = canonical or goal
        if target in tags or any(goal in t for t in tags):
            goal_hits.append(canonical or goal)
    goal_label = {
        "피로": "energy",
        "면역": "immunity",
        "뼈건강": "bone health",
        "혈행": "circulation",
        "수면": "sleep",
        "관절": "joints",
        "피부": "skin",
        "두뇌": "focus",
        "임신": "pregnancy",
        "장건강": "gut health",
        "여성건강": "women's health",
        "남성건강": "men's health",
    }
    if goal_hits:
        score += 40 + 8 * (len(set(goal_hits)) - 1)
        pretty = sorted({goal_label.get(g, g) for g in goal_hits})
        reasons.append("Matches your goals: " + ", ".join(pretty))
    elif goals:
        # soft text match
        blob = normalize_token(
            f"{product.get('product_name')} {product.get('main_ingredient')} {product.get('health_tags')}"
        )
        soft = [g for g in goals if g in blob]
        if soft:
            score += 18
            reasons.append("Product name/ingredient matches your concern keywords")

    # Preferred ingredients
    pref_hits = []
    for pref in prefer_ingredients:
        if pref in ingredients or any(pref in t for t in ingredients):
            pref_hits.append(pref)
    if pref_hits:
        score += 25
        # Prefer canonical English ingredient labels in user-facing reasons
        shown: list[str] = []
        for canonical in INGREDIENT_ALIASES:
            aliases = INGREDIENT_ALIASES[canonical]
            if any(
                pref == canonical or pref in aliases or canonical in pref
                for pref in pref_hits
            ):
                shown.append(canonical)
        if not shown:
            shown = [
                p
                for p in sorted(set(pref_hits))
                if all(ord(ch) < 128 for ch in p)
            ][:3]
        reasons.append("Contains preferred nutrients: " + ", ".join(shown[:4]))

    sale = product["sale_price"]
    discount = product.get("discount_pct") or 0.0

    # Budget fitness
    if max_price is not None:
        if sale <= max_price:
            # closer to mid-budget still ok; cheaper gets a bump
            score += 15 + max(0.0, (max_price - sale) / max_price * 10)
            reasons.append(f"Within budget (A${sale:.2f} ≤ A${max_price:.2f})")
        else:
            return -1.0, []

    # Discount attractiveness
    if discount >= 40:
        score += 20
        reasons.append(f"Strong discount {discount:.0f}% OFF")
    elif discount >= 25:
        score += 12
        reasons.append(f"Good discount {discount:.0f}% OFF")
    elif discount >= 10:
        score += 5

    if min_discount_pct is not None:
        if discount < min_discount_pct:
            return -1.0, []
        score += 8
        reasons.append(f"Meets discount filter (≥{min_discount_pct:.0f}%)")

    # Preferred retailer
    if prefer_retailer:
        if normalize_token(product["best_retailer"]) == normalize_token(prefer_retailer):
            score += 10
            reasons.append(f"Preferred retailer: {product['best_retailer']}")
        else:
            score -= 4

    # Unit-price value signal
    up = product.get("unit_price")
    if up is not None and up > 0:
        if up <= 0.08:
            score += 8
            reasons.append(f"Strong per-unit value (A${up:.4f}/ea)")
        elif up <= 0.15:
            score += 3

    # Light AU-Asian profile hints (non-medical)
    blob = normalize_token(
        f"{product.get('main_ingredient')} {product.get('product_name')} {product.get('health_tags')}"
    )
    if "vitamin d" in blob or "뼈건강" in tags:
        score += 3
        reasons.append("Vitamin D / bone support — commonly useful for indoor city lifestyles")
    if "iron" in blob or "여성건강" in tags:
        score += 2
    if "omega" in blob or "혈행" in tags:
        score += 2

    if not reasons:
        reasons.append("Included based on current deal pricing")

    return round(score, 2), reasons


def recommend_supplements(
    health_goal: Sequence[str] | str | None = None,
    prefer_ingredients: Sequence[str] | str | None = None,
    exclude_ingredients: Sequence[str] | str | None = None,
    max_price: float | None = None,
    retailer: str | None = None,
    min_discount_pct: float | None = None,
    limit: int = 10,
    db_path: Path = DB_PATH,
    catalog: list[dict[str, Any]] | None = None,
) -> list[Recommendation]:
    """
    Filter and rank supplements for an AU-based Asian shopper profile.

    Parameters
    ----------
    health_goal:
        Goals/tags such as 피로, 면역, 뼈건강, 혈행, sleep, immune, ...
    prefer_ingredients / exclude_ingredients:
        Ingredient preferences (English or Korean aliases).
    max_price:
        Maximum sale price in AUD.
    retailer:
        Preferred retailer name (Chemist Warehouse / Coles / Woolworths).
    min_discount_pct:
        Require at least this discount percentage.
    """
    goals = expand_goals(health_goal)
    prefer = expand_ingredients(prefer_ingredients)
    exclude = expand_ingredients(exclude_ingredients)
    products = catalog if catalog is not None else load_catalog(db_path)

    ranked: list[Recommendation] = []
    for product in products:
        ingredients = _ingredient_tokens(product)
        if exclude and any(
            ex in ingredients or any(ex in t for t in ingredients) for ex in exclude
        ):
            continue

        if retailer:
            # Soft prefer via scoring, but hard-filter only when exact match requested
            # through trailing '!' — keep soft by default.
            pass

        score, reasons = score_product(
            product,
            goals=goals,
            prefer_ingredients=prefer,
            max_price=max_price,
            prefer_retailer=retailer,
            min_discount_pct=min_discount_pct,
        )
        if score < 0:
            continue
        # Require some relevance when goals/preferences provided
        if (goals or prefer) and score < 15:
            continue

        ranked.append(
            Recommendation(
                product_id=product["product_id"],
                brand=product["brand"],
                product_name=product["product_name"],
                main_ingredient=product.get("main_ingredient"),
                health_tags=product.get("health_tags"),
                best_retailer=product["best_retailer"],
                sale_price=product["sale_price"],
                regular_price=product.get("regular_price"),
                discount_pct=product.get("discount_pct"),
                unit_price=product.get("unit_price"),
                product_url=product.get("product_url"),
                image_url=product.get("image_url"),
                score=score,
                reason="; ".join(reasons),
                raw_title=product.get("raw_title"),
                affiliate_url=product.get("affiliate_url"),
            )
        )

    def _has_photo(rec: Recommendation) -> bool:
        url = (rec.image_url or "").strip()
        return bool(url) and "static.example" not in url and url.startswith(("http://", "https://"))

    # Prefer real photos when score and price are otherwise equal.
    ranked.sort(
        key=lambda r: (
            -r.score,
            r.sale_price,
            0 if _has_photo(r) else 1,
            r.brand,
            r.product_name,
        )
    )
    return ranked[: max(1, limit)]


def recommendations_to_dicts(rows: Iterable[Recommendation]) -> list[dict[str, Any]]:
    return [asdict(r) for r in rows]


def save_recommendations_json(rows: list[Recommendation], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(recommendations_to_dicts(rows), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


def save_recommendations_csv(rows: list[Recommendation], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(asdict(rows[0]).keys()) if rows else [
        "product_id",
        "brand",
        "product_name",
        "main_ingredient",
        "health_tags",
        "best_retailer",
        "sale_price",
        "regular_price",
        "discount_pct",
        "unit_price",
        "product_url",
        "score",
        "reason",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in recommendations_to_dicts(rows):
            writer.writerow(row)
    return path


def print_recommendations(title: str, rows: list[Recommendation]) -> None:
    print(f"\n=== {title} ===")
    if not rows:
        print("추천 결과가 없습니다. 조건을 완화해 보세요.")
        return
    for i, r in enumerate(rows, 1):
        disc = f"{r.discount_pct:.0f}%" if r.discount_pct is not None else "-"
        unit = f"A${r.unit_price:.4f}" if r.unit_price is not None else "-"
        print(
            f"{i}. [{r.brand}] {r.product_name}  "
            f"| {r.main_ingredient or '-'} | tags={r.health_tags or '-'} "
            f"| {r.best_retailer} A${r.sale_price:.2f} ({disc}) "
            f"| unit={unit} | score={r.score:.1f}"
        )
        print(f"   이유: {r.reason}")


SAMPLE_SCENARIOS = [
    {
        "name": "피로·면역 개선, 예산 $30 이하",
        "kwargs": {
            "health_goal": ["피로", "면역"],
            "max_price": 30.0,
            "limit": 5,
        },
    },
    {
        "name": "뼈건강·혈행, 50% 할인 중심",
        "kwargs": {
            "health_goal": ["뼈건강", "혈행"],
            "min_discount_pct": 40.0,
            "limit": 5,
        },
    },
    {
        "name": "마그네슘 선호 / 철분 제외, Coles 우선, 예산 $25",
        "kwargs": {
            "health_goal": "수면",
            "prefer_ingredients": "magnesium",
            "exclude_ingredients": "iron",
            "retailer": "Coles",
            "max_price": 25.0,
            "limit": 5,
        },
    },
]


def run_sample_scenarios(
    *,
    save_json: Path | None = None,
    save_csv: Path | None = None,
    db_path: Path = DB_PATH,
) -> dict[str, list[Recommendation]]:
    catalog = load_catalog(db_path)
    bundled: dict[str, list[Recommendation]] = {}
    flat: list[dict[str, Any]] = []

    for scenario in SAMPLE_SCENARIOS:
        rows = recommend_supplements(catalog=catalog, **scenario["kwargs"])
        bundled[scenario["name"]] = rows
        print_recommendations(scenario["name"], rows)
        for row in rows:
            payload = asdict(row)
            payload["scenario"] = scenario["name"]
            flat.append(payload)

    if save_json:
        save_json.parent.mkdir(parents=True, exist_ok=True)
        save_json.write_text(
            json.dumps(
                {
                    name: recommendations_to_dicts(rows)
                    for name, rows in bundled.items()
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        print(f"\nSaved JSON → {save_json}")

    if save_csv:
        save_csv.parent.mkdir(parents=True, exist_ok=True)
        fields = (
            ["scenario"] + list(asdict(next(iter(bundled.values()))[0]).keys())
            if any(bundled.values())
            else ["scenario"]
        )
        # stable fields even if empty
        if flat:
            fields = list(flat[0].keys())
        with save_csv.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            for row in flat:
                writer.writerow(row)
        print(f"Saved CSV  → {save_csv}")

    return bundled


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Recommend AU supermarket/pharmacy supplement deals."
    )
    parser.add_argument("--db", type=Path, default=DB_PATH)
    parser.add_argument("--health-goal", default=None, help="예: 피로,면역")
    parser.add_argument("--prefer", default=None, help="선호 성분")
    parser.add_argument("--exclude", default=None, help="제외 성분")
    parser.add_argument("--max-price", type=float, default=None)
    parser.add_argument("--retailer", default=None)
    parser.add_argument("--min-discount", type=float, default=None)
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument(
        "--json",
        nargs="?",
        const=str(DEFAULT_JSON),
        default=None,
        help="Save JSON (default path if flag present)",
    )
    parser.add_argument(
        "--csv",
        nargs="?",
        const=str(DEFAULT_CSV),
        default=None,
        help="Save CSV (default path if flag present)",
    )
    parser.add_argument(
        "--samples",
        action="store_true",
        help="Run built-in Asian AU shopper sample scenarios",
    )
    args = parser.parse_args()

    json_path = Path(args.json) if args.json else None
    csv_path = Path(args.csv) if args.csv else None

    # Default demo mode when executed directly without filters
    if args.samples or not any(
        [
            args.health_goal,
            args.prefer,
            args.exclude,
            args.max_price,
            args.retailer,
            args.min_discount,
        ]
    ):
        run_sample_scenarios(
            save_json=json_path or DEFAULT_JSON,
            save_csv=csv_path or DEFAULT_CSV,
            db_path=args.db,
        )
        return

    rows = recommend_supplements(
        health_goal=args.health_goal,
        prefer_ingredients=args.prefer,
        exclude_ingredients=args.exclude,
        max_price=args.max_price,
        retailer=args.retailer,
        min_discount_pct=args.min_discount,
        limit=args.limit,
        db_path=args.db,
    )
    print_recommendations("Custom recommendation", rows)
    if json_path:
        save_recommendations_json(rows, json_path)
        print(f"Saved JSON → {json_path}")
    if csv_path:
        save_recommendations_csv(rows, csv_path)
        print(f"Saved CSV  → {csv_path}")


if __name__ == "__main__":
    main()
