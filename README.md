# VitaMatch

Customize your own nutrition supplements. VitaMatch is a web app that helps you build a personal daily vitamin and supplement blend from your goals, diet, activity, and stress profile.

This project is fully independent — it does not share code, config, or data with any other VitaMatch or healthcare repos.

## Features

- Goal-based recommendations (energy, sleep, immunity, focus, fitness, skin)
- Lifestyle filters for diet, activity, and stress
- Dose-tunable ingredient blend (add, remove, adjust)
- Named monthly pack summary with sample pricing

## Run locally

```bash
npm install
npm run dev -- -p 3847
```

Open [http://localhost:3847](http://localhost:3847).

## Scripts

| Command        | Description              |
| -------------- | ------------------------ |
| `npm run dev`  | Start the Next.js dev server |
| `npm run build`| Production build         |
| `npm run start`| Serve the production build |
| `npm run lint` | Run ESLint               |

## Week 1 database (`vitamatch-week1/`)

SQLite schema and init for AU supplement price comparison / ingredient recommendation:

```bash
cd vitamatch-week1
python3 database.py              # create empty tables in vitamatch.db
python3 database.py --export-csv # also write exports/*.csv
pip install -r requirements.txt
python3 -m playwright install chromium
python3 scrape_cw.py             # Chemist Warehouse vitamins → cw_deals.csv + weekly_deals
python3 scrape_supermarkets.py   # Coles + Woolworths → CSV + weekly_deals
python3 normalize_products.py    # raw_title → products_master + relink deals
python3 compare_prices.py        # cross-retailer price comparison CSV + insights
python3 recommend.py             # goal-based deal recommendations (+ JSON/CSV)
cd vitamatch-week1
python3 -m streamlit run app.py --server.port 8501 --server.address 0.0.0.0
```

Streamlit demo (**port 8501**): VitaMatch AU curation & lowest-price matching dashboard.

See `vitamatch-week1/schema.md` for table definitions.

## Notes

- Formulas are computed in the browser. Nothing is saved to a server.
- Content is educational sample data, not medical advice.
