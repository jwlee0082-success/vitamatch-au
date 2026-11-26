# VitaMatch AU

English wellness guide: pick symptoms, see nutrient solutions, then match the cheapest AU retail deals with nearest-store Google Maps directions.

Week 1 lives in `vitamatch-week1/` (Streamlit + SQLite).

## Features

- **Symptoms → Solution → Recommend** flow
- Hero typewriter question and 2-column symptom tiles (5 concerns + Other)
- Nutrient solution cards from selected symptoms
- Lowest-price deal ranking with product images
- Nearest Coles / Woolworths / Chemist Warehouse branch + Google Maps link

## Run locally

```bash
cd vitamatch-week1
pip install -r requirements.txt
python3 database.py              # create tables if needed
python3 -m streamlit run app.py --server.port 8501
```

Open [http://localhost:8501](http://localhost:8501).

Deal recommendations need scraped/normalized data in `vitamatch.db`. Without it, Steps 1–2 still work; Step 3 shows an empty-state message.

Fill missing product photos (DB cross-match + curated CDN URLs):

```bash
cd vitamatch-week1
python3 enrich_images.py
```

Cards without a usable `image_url` render a branded supplement-bottle SVG (never a “No image” box).

## Layout notes

- UI copy is English only
- Brand uses a two-tone capsule SVG logo and **Plus Jakarta Sans**
- Symptom choices are a 2-column card grid (no separate Select buttons)
