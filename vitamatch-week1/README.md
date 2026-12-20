# VitaMatch AU

Smart supplement guide for Australia: match symptoms to nutrients, compare Chemist Warehouse / Coles / Woolworths deals, and get a conversion-ordered purchase report (Best Price → Smart Save → dose/synergy → duty-free basket → share → A$7.99 Pass).

## Run locally

```bash
cd vitamatch-week1
python3 -m pip install -r requirements.txt
streamlit run app.py --server.port 3847 --server.address 127.0.0.1
```

Open the URL Streamlit prints (default `http://localhost:3847`).

## Railway

Root directory: `vitamatch-week1`. Start command (also in `Procfile`):

```bash
streamlit run app.py --server.port $PORT --server.address 0.0.0.0 --server.headless true
```

Optional env vars (app keeps running if unset — Vision falls back to samples / demos):

| Variable | Purpose |
| --- | --- |
| `GEMINI_API_KEY` or `GOOGLE_API_KEY` | Bottle + checkup Vision (Flash models) |
| `OPENAI_API_KEY` | Optional Vision fallback |
| `VITAMATCH_PUBLIC_URL` / `PUBLIC_APP_URL` | Share-card deep link |
| `AFFILIATE_TAG` | Affiliate query tag |

## Modes

- **Symptoms Guide** — pick concerns → nutrient plan → Best Price deals + AI purchase report
- **Scan Bottle** — photo / sample bottle → matched catalog deals
- **Scan Checkup** — inside the A$7.99 Pass section (free samples without Unlock)

UI languages: English, 简体中文, 한국어.

## Destination customs basket (KR / CN / AU)

Language sets the default destination (`ko→KR`, `zh→CN`, `en→AU`); the basket panel has a one-tap KR / CN / AU switch.

| Destination | Meter |
| --- | --- |
| **KR** | Soft **6-bottle** counter + short US$800 carry / US$150 parcel caption |
| **CN** | **¥5,000** personal-luggage gauge (AUD twin) + ¥2,000 parcel / commercial-bulk caption |
| **AU** | Basket **total AUD** + lowest-price **savings** only (no outbound bottle cap) |

Optional env: `AUD_TO_CNY` (default `4.70`) for the CN RMB twin display.

## Bottle photo compress (Vivino-style)

- **Client:** camera/gallery picks go through a label guide frame; the browser resizes bottle photos to a max long edge of **1600px** and JPEG quality **0.86** before Streamlit sees the bytes (checkup stays ≤**1280px**).
- **Server:** `prepare_vision_image` re-normalizes to ≤**1600px** JPEG q**86**, with an **8s** Vision timeout. Identical or similar photos hit a 24h SHA/pHash TTL cache. OCR fields (AUST L, brand, actives) match the AU catalog; a low score or brand/product mismatch shows the detected label and a catalog-unregistered badge instead of another SKU.

## Notes

- Deal data comes from the local SQLite catalog (`vitamatch.db`). Without it, the guide still runs but deals show empty-state copy.
- Optional Vision features read `GEMINI_API_KEY` when set; sample scans and checkup samples work without a key.
