# VitaMatch AU

Smart supplement guide for Australia: match symptoms to nutrients, compare Chemist Warehouse / Coles / Woolworths deals, and get a conversion-ordered purchase report (Best Price → Smart Save → dose/synergy → duty-free basket → share → A$7.99 Pass).

## Run locally

```bash
cd vitamatch-week1
python3 -m pip install -r requirements.txt
streamlit run app.py --server.port 3847
```

Open the URL Streamlit prints (default `http://localhost:3847`).

## Modes

- **Symptoms Guide** — pick concerns → nutrient plan → Best Price deals + AI purchase report
- **Scan Bottle** — photo / sample bottle → matched catalog deals

UI languages: English, 简体中文, 한국어.

## Notes

- Deal data comes from the local SQLite catalog (`normalize_products.py` / scrapers). Without it, the guide still runs but deals show empty-state copy.
- Optional Vision features read `GEMINI_API_KEY` when set; sample scans work without a key.
