# VitaMatch AU

English wellness guide: pick symptoms, see nutrient solutions, then match the cheapest AU retail deals with nearest-store Google Maps directions.

Week 1 lives in `vitamatch-week1/` (Streamlit + SQLite).

## Features

- **简体中文 / English** language toggle (default: 简体中文)
- **Symptoms → Solution → Recommend** flow
- **拍照识保健品 / Scan Bottle** mode (camera / upload / sample demo)
- Hero typewriter question and 2-column symptom tiles (5 concerns + Other)
- Nutrient solution cards from selected symptoms
- Lowest-price deal ranking with product images
- Nearest Coles / Woolworths / Chemist Warehouse branch + Google Maps link
- Optional Vision APIs via `GEMINI_API_KEY` or `OPENAI_API_KEY` (demo works without keys)
- Affiliate links (`AFFILIATE_TAG`, default `vitamatch_au`) + anonymous `click_logs`
- Anonymous UUID `session_id` (no login / no PII) for scan limits + click tracking
- Vision cost controls: 4MB gate, 1024px/JPEG80 compress, SHA-256 `scan_cache`, session/daily limits, `gemini-2.5-flash` / `gpt-4o-mini`
- Bilingual Privacy & Disclaimer footer (health + affiliate disclosure)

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
