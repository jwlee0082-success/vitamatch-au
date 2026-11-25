# VitaMatch Week 1 — Database Schema

호주 영양제 가격 비교 및 성분 추천 서비스용 SQLite 스키마입니다.  
DB 파일: `vitamatch.db` (이 폴더 기준)

## Overview

| Table             | Purpose                                              |
| ----------------- | ---------------------------------------------------- |
| `products_master` | 제품·성분·복용 정보 마스터                            |
| `weekly_deals`    | 리테일러별 주간 할인/가격 스크랩 결과                 |

관계는 `weekly_deals.product_id` → `products_master.product_id` (논리 FK)입니다.

---

## `products_master`

제품 단위 마스터. 브랜드, 주성분, 용량, 일일 섭취량, 건강 태그를 보관합니다.

| Column           | Type    | Constraints      | Description                                      |
| ---------------- | ------- | ---------------- | ------------------------------------------------ |
| `product_id`     | TEXT    | **PRIMARY KEY**  | 제품 고유 ID                                     |
| `brand`          | TEXT    |                  | 브랜드명                                         |
| `product_name`   | TEXT    |                  | 제품명                                           |
| `main_ingredient`| TEXT    |                  | 주성분                                           |
| `dose_amount`    | REAL    |                  | 1회/1정 기준 용량 수치                           |
| `dose_unit`      | TEXT    |                  | 용량 단위 (mg, mcg, IU, g 등)                    |
| `total_count`    | INTEGER |                  | 패키지 총 수량 (정/캡슐 수 등)                   |
| `daily_serving`  | REAL    |                  | 하루 권장 섭취량 (정/회 기준)                    |
| `health_tags`    | TEXT    |                  | 건강 태그 (쉼표 구분 문자열, 예: `energy,sleep`) |
| `created_at`     | TEXT    |                  | 생성 시각 (ISO-8601 권장)                        |

```sql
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
```

---

## `weekly_deals`

리테일러에서 수집한 주간 딜/가격 스냅샷입니다. 동일 `product_id`에 여러 리테일러·시점 행이 쌓일 수 있습니다.

| Column          | Type    | Constraints                         | Description                          |
| --------------- | ------- | ----------------------------------- | ------------------------------------ |
| `deal_id`       | INTEGER | **PRIMARY KEY AUTOINCREMENT**       | 딜 행 고유 ID                        |
| `product_id`    | TEXT    | → `products_master.product_id`      | 연결 제품 ID                         |
| `retailer`      | TEXT    |                                     | 판매처 (예: Chemist Warehouse)       |
| `raw_title`     | TEXT    |                                     | 스크랩 원문 상품 타이틀              |
| `regular_price` | REAL    |                                     | 정상가 (AUD)                         |
| `sale_price`    | REAL    |                                     | 할인가 (AUD)                         |
| `discount_pct`  | REAL    |                                     | 할인율 (%)                           |
| `image_url`     | TEXT    |                                     | 상품 이미지 URL                      |
| `product_url`   | TEXT    |                                     | 상품 페이지 URL                      |
| `scraped_at`    | TEXT    |                                     | 수집 시각 (ISO-8601 권장)            |

```sql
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
```

---

## CSV export

`database.py`는 각 테이블을 CSV로보낼 수 있습니다.

| Table             | Default CSV path              |
| ----------------- | ----------------------------- |
| `products_master` | `exports/products_master.csv` |
| `weekly_deals`    | `exports/weekly_deals.csv`    |

---

## Init

```bash
cd vitamatch-week1
python database.py
```

빈 테이블이 생성되고 성공 메시지가 출력됩니다.

---

## Chemist Warehouse scrape

```bash
cd vitamatch-week1
pip install -r requirements.txt
python -m playwright install chromium
python scrape_cw.py
```

- 기본 시작 URL: `https://www.chemistwarehouse.com.au/buy/vitamins`  
  (현재 404/차단이면 `shop-online/81/vitamins-supplements`로 자동 폴백)
- 결과 CSV: `cw_deals.csv`
- DB: `weekly_deals` (`retailer='Chemist Warehouse'`)

---

## Coles & Woolworths scrape

```bash
cd vitamatch-week1
python scrape_supermarkets.py
# or one retailer:
python scrape_supermarkets.py --retailer coles
python scrape_supermarkets.py --retailer woolworths
```

| Retailer    | Source                                                                 | CSV                     |
| ----------- | ---------------------------------------------------------------------- | ----------------------- |
| Coles       | `browse/health-beauty/vitamins-supplements` (`__NEXT_DATA__`) + search | `coles_deals.csv`       |
| Woolworths  | cookie warm-up + `/apis/ui/Search/products`                            | `woolworths_deals.csv`  |

Both insert into `weekly_deals` with `retailer='Coles'` / `retailer='Woolworths'`.

---

## Product normalization

```bash
cd vitamatch-week1
# optional: put OPENAI_API_KEY or GEMINI_API_KEY in .env
python normalize_products.py
python normalize_products.py --no-llm   # rules only
```

Parses `weekly_deals.raw_title` (imports CSV if DB empty), UPSERTs `products_master`, and rewrites `weekly_deals.product_id` to the normalized master id.

---

## Price comparison

```bash
cd vitamatch-week1
python compare_prices.py
```

Joins `products_master` × `weekly_deals`, groups by `product_id` / brand·ingredient·dose soft key, writes `price_comparison.csv`, and prints savings / discount / unit-price top 10.

---

## Recommendations

```bash
cd vitamatch-week1
python recommend.py
python recommend.py --health-goal "피로,면역" --max-price 30 --json --csv
```

`recommend_supplements(...)` filters by goals/ingredients/budget/retailer and ranks current lowest-price deals.

---

## Streamlit dashboard

```bash
cd vitamatch-week1
python3 -m streamlit run app.py --server.port 8501 --server.address 0.0.0.0
```

Open **http://localhost:8501** (port **8501**). Sidebar filters call `recommend_supplements` live; tabs cover recommendations, price comparison, and raw tables.
