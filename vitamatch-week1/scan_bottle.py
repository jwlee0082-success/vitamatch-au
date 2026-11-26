"""Bottle scan / Vision analysis with offline demo fallback + gift dosage guides.

Vision session limits are keyed by an anonymous UUID session_id only.
No name, email, or account identifiers are collected or stored.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any

from database import DB_PATH, get_connection, init_db
from i18n import LANG_EN, LANG_ZH
from recommend import Recommendation, load_catalog, recommend_supplements

MAX_UPLOAD_BYTES = 4 * 1024 * 1024
VISION_MAX_EDGE = 1024
VISION_JPEG_QUALITY = 80
DEFAULT_SESSION_SCAN_LIMIT = 5
DEFAULT_DAILY_SCAN_LIMIT = 100
GEMINI_MODEL = "gemini-2.5-flash"
OPENAI_MODEL = "gpt-4o-mini"


@dataclass
class BottleScan:
    brand: str
    product_name: str
    main_ingredient: str
    daily_dose: float  # capsules / tablets per day
    total_count: int
    form: str  # capsules / tablets / softgels
    dose_note_zh: str
    dose_note_en: str
    who_zh: str
    who_en: str
    source: str  # vision_gemini | vision_openai | demo | search


SAMPLE_BOTTLES: list[dict[str, Any]] = [
    {
        "id": "demo_swisse_mag",
        "label_zh": "样例 · Swisse 镁",
        "label_en": "Sample · Swisse Magnesium",
        "scan": BottleScan(
            brand="Swisse",
            product_name="Ultiboost Magnesium",
            main_ingredient="Magnesium",
            daily_dose=1,
            total_count=120,
            form="tablets",
            dose_note_zh="每日 1 粒，随餐服用；运动量大时可遵医嘱调整。",
            dose_note_en="Take 1 tablet daily with food; athletes may adjust with clinician advice.",
            who_zh="适合日常易抽筋、肌肉紧张或压力偏大的上班族与运动爱好者；有助于肌肉放松与能量代谢。",
            who_en="For people with muscle tightness, cramps, or everyday stress — supports muscle relaxation and energy metabolism.",
            source="demo",
        ),
    },
    {
        "id": "demo_blackmores_d",
        "label_zh": "样例 · 澳佳宝 维生素 D",
        "label_en": "Sample · Blackmores Vitamin D3",
        "scan": BottleScan(
            brand="Blackmores",
            product_name="Vitamin D3",
            main_ingredient="Vitamin D",
            daily_dose=1,
            total_count=60,
            form="capsules",
            dose_note_zh="每日 1 粒，建议随餐；日照不足季节可优先考虑。",
            dose_note_en="Take 1 capsule daily with food; especially useful in low-sun seasons.",
            who_zh="适合日照较少、关注骨骼与免疫力的成年人；也常见于送礼给父母的骨健康组合。",
            who_en="For adults with limited sun exposure who care about bone and immune support — a common gift for parents.",
            source="demo",
        ),
    },
    {
        "id": "demo_natures_omega",
        "label_zh": "样例 · Nature's Own 鱼油",
        "label_en": "Sample · Nature's Own Fish Oil",
        "scan": BottleScan(
            brand="Nature's Own",
            product_name="Odourless Fish Oil",
            main_ingredient="Omega-3",
            daily_dose=2,
            total_count=200,
            form="capsules",
            dose_note_zh="每日 1–2 粒，随餐服用；可减少鱼腥回味干扰。",
            dose_note_en="Take 1–2 capsules daily with meals; odourless formulas are easier to stick with.",
            who_zh="适合关注心血管、大脑与眼睛舒适度的人群；也是朋友/家人长期服用的高性价比选择。",
            who_en="For heart, brain and eye comfort support — a practical everyday gift with strong value.",
            source="demo",
        ),
    },
]


INGREDIENT_GUIDES: dict[str, dict[str, str]] = {
    "magnesium": {
        "who_zh": "适合肌肉紧张、易疲劳或睡眠浅的人；有助于放松与能量代谢。",
        "who_en": "Helpful for muscle tension, everyday fatigue or light sleep — supports relaxation and energy metabolism.",
        "dose_zh": "每日 1–2 粒，随餐服用；晚上服用更利于放松。",
        "dose_en": "Take 1–2 tablets daily with food; evening use often feels more relaxing.",
    },
    "vitamin d": {
        "who_zh": "适合日照不足、关注骨骼与免疫的人群。",
        "who_en": "Useful when sun exposure is low and bone / immune support matters.",
        "dose_zh": "每日 1 粒，建议随餐。",
        "dose_en": "Take 1 capsule daily with food.",
    },
    "omega": {
        "who_zh": "适合关注心脏、大脑与眼睛舒适度的成年人。",
        "who_en": "Popular for heart, brain and eye comfort in adults.",
        "dose_zh": "每日 1–2 粒，随餐服用。",
        "dose_en": "Take 1–2 capsules daily with meals.",
    },
    "iron": {
        "who_zh": "适合经医生评估后需要补铁、易乏力的人群（请勿自行大剂量）。",
        "who_en": "For people advised to supplement iron — do not megadose without clinician guidance.",
        "dose_zh": "每日 1 粒，常建议空腹或遵医嘱；可与维生素 C 同服。",
        "dose_en": "Usually 1 tablet daily as directed; vitamin C can aid absorption.",
    },
    "vitamin c": {
        "who_zh": "适合换季、免疫支持与日常抗氧化需求。",
        "who_en": "Common for seasonal immune support and everyday antioxidant routines.",
        "dose_zh": "每日 1–2 粒，随餐服用。",
        "dose_en": "Take 1–2 tablets daily with food.",
    },
    "b12": {
        "who_zh": "适合素食者或感脑雾、疲劳的人群。",
        "who_en": "Often relevant for vegetarians or people with brain fog and low energy.",
        "dose_zh": "每日 1 粒，可随餐。",
        "dose_en": "Take 1 tablet daily with or without food.",
    },
    "default": {
        "who_zh": "适合日常营养支持；具体是否适合请结合自身情况与医嘱。",
        "who_en": "A general wellness support option — confirm suitability with a clinician if unsure.",
        "dose_zh": "每日 1–2 粒，随餐服用（以瓶身说明为准）。",
        "dose_en": "Take 1–2 serves daily with food (follow the label).",
    },
}


def _guide_for(ingredient: str) -> dict[str, str]:
    blob = (ingredient or "").lower()
    for key, row in INGREDIENT_GUIDES.items():
        if key != "default" and key in blob:
            return row
    return INGREDIENT_GUIDES["default"]


def months_label(days: float, lang: str) -> str:
    months = days / 30.0
    if lang == LANG_ZH:
        if months < 1.2:
            return "不到 1 个月"
        if months < 1.8:
            return "约 1 个半月"
        return f"约 {months:.0f} 个月"
    if months < 1.2:
        return "under 1 month"
    if months < 1.8:
        return "~1.5 months"
    return f"~{months:.0f} months"


def build_guide_card(scan: BottleScan, lang: str) -> dict[str, str]:
    daily = max(float(scan.daily_dose or 1), 0.5)
    total = max(int(scan.total_count or 0), 0)
    days = (total / daily) if total else 0
    form_zh = {"tablets": "粒", "capsules": "粒", "softgels": "粒"}.get(scan.form, "份")
    form_en = scan.form or "serves"

    month_bit = months_label(days, lang) if days else ""
    if lang == LANG_ZH:
        duration = (
            f"共 {total} {form_zh} · 可吃 {days:.0f} 天（{month_bit}）"
            if total
            else "请以瓶身标注的总粒数为准"
        )
        gift = (
            f"每瓶可用 {month_bit}。"
            "送朋友建议带 2–3 瓶（约 4–6 个月装），性价比更高，也更显心意。"
            if days
            else "送礼可先买 2 瓶：一瓶自用试吃、一瓶备用或转送。"
        )
        dose = scan.dose_note_zh or f"每日 {daily:g} {form_zh}，随餐服用"
        who = scan.who_zh
    else:
        duration = (
            f"{total} {form_en} total · lasts {month_bit}"
            if total
            else "Check the pack for total count"
        )
        gift = (
            f"One bottle lasts {month_bit}. "
            "For friends/family, 2–3 bottles (~4–6 months) usually feels thoughtful and better value."
            if days
            else "A practical gift start is 2 bottles — one to try, one as backup."
        )
        dose = scan.dose_note_en or f"Take {daily:g} {form_en} daily with food"
        who = scan.who_en

    return {
        "who": who,
        "dose": dose,
        "duration": duration,
        "gift": gift,
        "days": f"{days:.0f}",
        "months": f"{(days / 30.0):.1f}" if days else "0",
    }


def _env_key(*names: str) -> str | None:
    for name in names:
        value = (os.getenv(name) or "").strip()
        if value:
            return value
    return None


def _parse_json_blob(text: str) -> dict[str, Any]:
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", text)
        if not match:
            return {}
        try:
            data = json.loads(match.group(0))
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            return {}


def _scan_from_dict(data: dict[str, Any], source: str) -> BottleScan:
    ingredient = str(data.get("main_ingredient") or data.get("ingredient") or "Supplement")
    guide = _guide_for(ingredient)
    daily = data.get("daily_dose") or data.get("servings_per_day") or 1
    try:
        daily_f = float(daily)
    except (TypeError, ValueError):
        daily_f = 1.0
    total = data.get("total_count") or data.get("capsule_count") or 60
    try:
        total_i = int(float(total))
    except (TypeError, ValueError):
        total_i = 60
    return BottleScan(
        brand=str(data.get("brand") or "Unknown").strip() or "Unknown",
        product_name=str(data.get("product_name") or data.get("name") or "Supplement").strip(),
        main_ingredient=ingredient.strip(),
        daily_dose=max(daily_f, 0.5),
        total_count=max(total_i, 1),
        form=str(data.get("form") or "capsules").lower(),
        dose_note_zh=str(data.get("dose_note_zh") or guide["dose_zh"]),
        dose_note_en=str(data.get("dose_note_en") or guide["dose_en"]),
        who_zh=str(data.get("who_zh") or guide["who_zh"]),
        who_en=str(data.get("who_en") or guide["who_en"]),
        source=source,
    )


VISION_PROMPT = (
    "You are reading an Australian supplement bottle label photo. "
    "Return ONLY compact JSON with keys: brand, product_name, main_ingredient, "
    "daily_dose (number of tablets/capsules per day), total_count (integer), "
    "form (tablets|capsules|softgels). If unsure, make a best estimate."
)


class VisionLimitError(Exception):
    """Raised when upload size or rate limits block a Vision call."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def session_scan_limit() -> int:
    try:
        return max(1, int(os.getenv("SESSION_SCAN_LIMIT", DEFAULT_SESSION_SCAN_LIMIT)))
    except ValueError:
        return DEFAULT_SESSION_SCAN_LIMIT


def daily_scan_limit() -> int:
    try:
        return max(1, int(os.getenv("DAILY_SCAN_LIMIT", DEFAULT_DAILY_SCAN_LIMIT)))
    except ValueError:
        return DEFAULT_DAILY_SCAN_LIMIT


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def prepare_vision_image(image_bytes: bytes) -> tuple[bytes, str]:
    """Reject >4MB uploads; resize/compress to ≤1024px JPEG q=80 for Vision."""
    if len(image_bytes) > MAX_UPLOAD_BYTES:
        raise VisionLimitError(
            "file_too_large",
            f"Image exceeds 4MB ({len(image_bytes) / (1024 * 1024):.1f}MB). Please upload a smaller photo.",
        )
    try:
        from PIL import Image
    except ImportError as exc:
        raise VisionLimitError("pillow_missing", "Pillow is required to compress scan photos.") from exc

    with Image.open(io.BytesIO(image_bytes)) as img:
        img = img.convert("RGB")
        w, h = img.size
        scale = min(1.0, VISION_MAX_EDGE / float(max(w, h, 1)))
        if scale < 1.0:
            img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=VISION_JPEG_QUALITY, optimize=True)
        return buf.getvalue(), "image/jpeg"


def cache_get(image_sha: str) -> BottleScan | None:
    init_db(DB_PATH)
    with get_connection(DB_PATH) as conn:
        row = conn.execute(
            "SELECT result_json FROM scan_cache WHERE image_sha256 = ?",
            (image_sha,),
        ).fetchone()
        if not row:
            return None
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            """
            UPDATE scan_cache
            SET hit_count = COALESCE(hit_count, 0) + 1, last_hit_at = ?
            WHERE image_sha256 = ?
            """,
            (now, image_sha),
        )
        conn.commit()
        data = json.loads(row["result_json"])
        scan = _scan_from_dict(data, str(data.get("source") or "cache"))
        scan.source = "cache"
        return scan


def cache_put(image_sha: str, scan: BottleScan) -> None:
    init_db(DB_PATH)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    payload = scan_to_dict(scan)
    with get_connection(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO scan_cache (image_sha256, result_json, created_at, hit_count, last_hit_at)
            VALUES (?, ?, ?, 0, ?)
            ON CONFLICT(image_sha256) DO UPDATE SET
                result_json = excluded.result_json,
                last_hit_at = excluded.last_hit_at
            """,
            (image_sha, json.dumps(payload, ensure_ascii=False), now, now),
        )
        conn.commit()


def _today_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def daily_vision_count() -> int:
    init_db(DB_PATH)
    with get_connection(DB_PATH) as conn:
        row = conn.execute(
            "SELECT call_count FROM scan_usage WHERE day_key = ?",
            (_today_key(),),
        ).fetchone()
        return int(row["call_count"] if row else 0)


def bump_daily_vision_count() -> int:
    init_db(DB_PATH)
    day = _today_key()
    with get_connection(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO scan_usage (day_key, call_count) VALUES (?, 1)
            ON CONFLICT(day_key) DO UPDATE SET call_count = call_count + 1
            """,
            (day,),
        )
        conn.commit()
        row = conn.execute(
            "SELECT call_count FROM scan_usage WHERE day_key = ?",
            (day,),
        ).fetchone()
        return int(row["call_count"] if row else 1)


def session_vision_count(session_id: str) -> int:
    """Anonymous session Vision call count — keyed only by UUID session_id."""
    anon = (session_id or "").strip()
    if not anon:
        return 0
    init_db(DB_PATH)
    with get_connection(DB_PATH) as conn:
        row = conn.execute(
            "SELECT call_count FROM session_scan_usage WHERE session_id = ?",
            (anon[:64],),
        ).fetchone()
        return int(row["call_count"] if row else 0)


def bump_session_vision_count(session_id: str) -> int:
    """Increment anonymous session Vision counter (no PII)."""
    anon = (session_id or "").strip()
    if not anon:
        return 0
    init_db(DB_PATH)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    key = anon[:64]
    with get_connection(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO session_scan_usage (session_id, call_count, updated_at)
            VALUES (?, 1, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                call_count = call_count + 1,
                updated_at = excluded.updated_at
            """,
            (key, now),
        )
        conn.commit()
        row = conn.execute(
            "SELECT call_count FROM session_scan_usage WHERE session_id = ?",
            (key,),
        ).fetchone()
        return int(row["call_count"] if row else 1)


def assert_vision_budget(session_id: str) -> None:
    """Enforce session + daily Vision caps for an anonymous session_id."""
    if session_vision_count(session_id) >= session_scan_limit():
        raise VisionLimitError(
            "session_limit",
            f"Session Vision limit reached ({session_scan_limit()}). Use a sample scan or text search.",
        )
    if daily_vision_count() >= daily_scan_limit():
        raise VisionLimitError(
            "daily_limit",
            f"Daily Vision limit reached ({daily_scan_limit()}). Use a sample scan or text search.",
        )


def analyze_with_openai(image_bytes: bytes, mime: str = "image/jpeg") -> BottleScan | None:
    api_key = _env_key("OPENAI_API_KEY")
    if not api_key:
        return None
    try:
        from openai import OpenAI
    except ImportError:
        return None
    try:
        client = OpenAI(api_key=api_key)
        b64 = base64.b64encode(image_bytes).decode("ascii")
        resp = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": VISION_PROMPT},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime};base64,{b64}"},
                        },
                    ],
                }
            ],
            max_tokens=400,
        )
        text = resp.choices[0].message.content or ""
        data = _parse_json_blob(text)
        if not data:
            return None
        return _scan_from_dict(data, "vision_openai")
    except Exception:
        return None


def analyze_with_gemini(image_bytes: bytes, mime: str = "image/jpeg") -> BottleScan | None:
    api_key = _env_key("GEMINI_API_KEY", "GOOGLE_API_KEY")
    if not api_key:
        return None
    model = GEMINI_MODEL
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        f"?key={api_key}"
    )
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": VISION_PROMPT},
                    {
                        "inline_data": {
                            "mime_type": mime,
                            "data": base64.b64encode(image_bytes).decode("ascii"),
                        }
                    },
                ]
            }
        ]
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            body = json.loads(resp.read().decode("utf-8", "ignore"))
        text = (
            body.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
        )
        data = _parse_json_blob(text)
        if not data:
            return None
        return _scan_from_dict(data, "vision_gemini")
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError, KeyError):
        return None
    except Exception:
        return None


def analyze_upload_or_fallback(
    image_bytes: bytes,
    mime: str = "image/jpeg",
    *,
    session_id: str = "",
    use_vision: bool = True,
) -> tuple[BottleScan, str]:
    """Run Vision when possible; always return a usable BottleScan for the UI.

    Returns (scan, status) where status is one of:
    vision | cache | fallback | too_large | session_limit | daily_limit | error
    """
    if len(image_bytes) > MAX_UPLOAD_BYTES:
        return SAMPLE_BOTTLES[0]["scan"], "too_large"

    if use_vision:
        try:
            scan = analyze_bottle_image(
                image_bytes,
                mime=mime,
                session_id=session_id,
            )
            if scan is not None:
                status = "cache" if scan.source == "cache" else "vision"
                return scan, status
        except VisionLimitError as err:
            code = err.code if err.code in {"too_large", "file_too_large", "session_limit", "daily_limit"} else "error"
            if code == "file_too_large":
                code = "too_large"
            return SAMPLE_BOTTLES[0]["scan"], code
        except Exception:
            return SAMPLE_BOTTLES[0]["scan"], "error"

    # No API key, Vision miss, or explicit offline path → free sample fallback.
    return SAMPLE_BOTTLES[0]["scan"], "fallback"


def analyze_bottle_image(
    image_bytes: bytes,
    mime: str = "image/jpeg",
    *,
    session_id: str = "",
    session_calls: int | None = None,
) -> BottleScan | None:
    """
    Cost-controlled Vision path:
    1) size gate + resize/compress
    2) SHA-256 cache hit → no API
    3) anonymous session_id + daily rate limits
    4) gemini-2.5-flash / gpt-4o-mini only

    session_calls is accepted only for backward compatibility; limits are
    enforced via anonymous session_id counters when provided.
    """
    prepared, prep_mime = prepare_vision_image(image_bytes)
    digest = sha256_bytes(prepared)
    cached = cache_get(digest)
    if cached is not None:
        return cached

    anon = (session_id or "").strip()
    if anon:
        assert_vision_budget(anon)
    elif session_calls is not None and session_calls >= session_scan_limit():
        raise VisionLimitError(
            "session_limit",
            f"Session Vision limit reached ({session_scan_limit()}). Use a sample scan or text search.",
        )
    elif daily_vision_count() >= daily_scan_limit():
        raise VisionLimitError(
            "daily_limit",
            f"Daily Vision limit reached ({daily_scan_limit()}). Use a sample scan or text search.",
        )

    scan = analyze_with_gemini(prepared, prep_mime) or analyze_with_openai(prepared, prep_mime)
    if scan is None:
        return None
    bump_daily_vision_count()
    if anon:
        bump_session_vision_count(anon)
    cache_put(digest, scan)
    return scan


def sample_by_id(sample_id: str) -> BottleScan | None:
    for item in SAMPLE_BOTTLES:
        if item["id"] == sample_id:
            return item["scan"]
    return None


def search_catalog_scan(query: str) -> BottleScan | None:
    q = re.sub(r"\s+", " ", (query or "").strip().lower())
    if len(q) < 2:
        return None
    init_db(DB_PATH)
    with get_connection(DB_PATH) as conn:
        rows = conn.execute(
            """
            SELECT m.brand, m.product_name, m.main_ingredient, m.total_count, m.dose_amount, m.dose_unit,
                   d.raw_title
            FROM products_master m
            JOIN weekly_deals d ON d.product_id = m.product_id
            WHERE lower(coalesce(m.brand,'')) LIKE ?
               OR lower(coalesce(m.product_name,'')) LIKE ?
               OR lower(coalesce(d.raw_title,'')) LIKE ?
               OR lower(coalesce(m.main_ingredient,'')) LIKE ?
            ORDER BY d.sale_price ASC
            LIMIT 1
            """,
            (f"%{q}%", f"%{q}%", f"%{q}%", f"%{q}%"),
        ).fetchall()
    if not rows:
        # Soft match against demo bottles
        for item in SAMPLE_BOTTLES:
            scan = item["scan"]
            blob = f"{scan.brand} {scan.product_name} {scan.main_ingredient}".lower()
            if all(tok in blob for tok in q.split()[:3]):
                return scan
        return None
    row = rows[0]
    ingredient = row["main_ingredient"] or "Supplement"
    guide = _guide_for(str(ingredient))
    total = int(row["total_count"] or 60)
    return BottleScan(
        brand=str(row["brand"] or "Unknown"),
        product_name=str(row["product_name"] or row["raw_title"] or "Supplement"),
        main_ingredient=str(ingredient),
        daily_dose=1.0,
        total_count=max(total, 1),
        form="capsules",
        dose_note_zh=guide["dose_zh"],
        dose_note_en=guide["dose_en"],
        who_zh=guide["who_zh"],
        who_en=guide["who_en"],
        source="search",
    )


def _ingredient_tokens(text: str) -> set[str]:
    blob = re.sub(r"[^a-z0-9+]+", " ", (text or "").lower())
    stop = {"the", "and", "with", "for", "oil", "high", "strength"}
    return {t for t in blob.split() if len(t) >= 2 and t not in stop}


def find_matching_deals(scan: BottleScan, limit: int = 3) -> list[Recommendation]:
    """Rank catalog deals by nutrient first, then name, then brand — never brand-only."""
    prefer = [scan.main_ingredient]
    if scan.product_name:
        prefer.append(scan.product_name)
    catalog = load_catalog(DB_PATH)
    rows = recommend_supplements(
        prefer_ingredients=prefer,
        limit=max(limit * 8, 24),
        catalog=catalog,
    )
    q_brand = (scan.brand or "").lower()
    q_name = (scan.product_name or "").lower()
    q_ing = (scan.main_ingredient or "").lower()
    ing_toks = _ingredient_tokens(q_ing) | _ingredient_tokens(q_name)
    # Keep vitamin d / d3 distinct from vitamin c, etc.
    primary = ""
    for tok in ("vitamin", "magnesium", "omega", "iron", "zinc", "calcium", "glucosamine", "coq10", "b12"):
        if tok in q_ing or tok in q_name:
            primary = tok
            break
    if "d3" in q_ing or "d3" in q_name or re.search(r"\bd\b", q_ing):
        primary = "vitamin d"
    if "vitamin c" in q_ing or "vitamin c" in q_name:
        primary = "vitamin c"

    def nutrient_hit(r: Recommendation) -> bool:
        blob = f"{r.main_ingredient or ''} {r.product_name or ''} {r.raw_title or ''}".lower()
        if primary == "vitamin d":
            return ("vitamin d" in blob or "d3" in blob) and "vitamin c" not in blob
        if primary == "vitamin c":
            return "vitamin c" in blob
        if primary:
            return primary in blob
        return any(t in blob for t in ing_toks if len(t) >= 3)

    nutrient_rows = [r for r in rows if nutrient_hit(r)]
    pool = nutrient_rows or rows

    def rank_key(r: Recommendation) -> tuple:
        brand = (r.brand or "").lower()
        name = f"{r.product_name or ''} {r.raw_title or ''}".lower()
        ing = (r.main_ingredient or "").lower()
        score = 0
        if nutrient_hit(r):
            score += 20
        if q_ing and any(t in ing or t in name for t in ing_toks if len(t) >= 3):
            score += 8
        if q_name and any(tok in name for tok in q_name.split()[:3] if len(tok) > 2):
            score += 4
        if q_brand and q_brand in brand and nutrient_hit(r):
            score += 3  # brand bonus only when nutrient already matches
        return (-score, r.sale_price)

    pool = sorted(pool, key=rank_key)
    return pool[:limit]


def scan_to_dict(scan: BottleScan) -> dict[str, Any]:
    return asdict(scan)


def scan_from_session(data: dict[str, Any] | None) -> BottleScan | None:
    if not data:
        return None
    try:
        return BottleScan(**data)
    except TypeError:
        return None
