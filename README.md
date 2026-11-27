# VitaMatch AU

Symptom-to-deal wellness guide for Australian pharmacies: pick concerns, see nutrient solutions, then match the cheapest AU retail deals with nearest-store Google Maps directions. UI in **简体中文 / 한국어 / English**.

Week 1 lives in `vitamatch-week1/` (Streamlit + SQLite).

## Features

- **English / 简体中文 / 한국어** language toggle (default: English; deep-link with `?lang=en|zh|ko`)
- **Symptoms → Solution → Recommend** flow (증상 → 플랜 → 추천)
- **拍照识保健品 / 병 촬영 인식 / Scan Bottle** mode (camera / upload / sample demo)
- Korean keyword mapping for popular AU pharmacy picks (밀크씨슬, 루테인, 초록입홍합, 비타민B, 프로바이오틱스, 오메가3·CoQ10, 마그네슘)
- Hero typewriter question and 2-column symptom tiles (5 concerns + Other)
- Nutrient solution cards from selected symptoms
- Lowest-price deal ranking with product images
- Location-aware nearest Coles / Woolworths / Chemist Warehouse via **browser GPS** or suburb/postcode (incl. Narre Warren South, Berwick, Clayton) — no silent Melbourne Central default; Maps links use destination-only so the device supplies origin
- Optional Vision APIs via `GEMINI_API_KEY` or `OPENAI_API_KEY` (demo works without keys; responses follow selected language)
- Affiliate links (`AFFILIATE_TAG`, default `vitamatch_au`) + anonymous `click_logs`
- Anonymous UUID `session_id` (no login / no PII) for scan limits + click tracking
- Vision cost controls: 4MB gate, 1024px/JPEG80 compress, SHA-256 `scan_cache`, session/daily limits, `gemini-2.5-flash` / `gpt-4o-mini`
- Trilingual Privacy & Disclaimer footer (health + affiliate disclosure); Korean gift tip notes the common ≤6-bottle Korea customs guidance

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

- UI copy lives in `vitamatch-week1/i18n.py` (`zh` / `ko` / `en`)
- Brand uses a two-tone capsule SVG logo and **Plus Jakarta Sans**
- Symptom choices are a 2-column card grid (no separate Select buttons)
