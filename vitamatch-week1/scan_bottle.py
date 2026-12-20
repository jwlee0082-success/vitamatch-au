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
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from database import BASE_DIR, DB_PATH, get_connection, init_db
from i18n import LANG_EN, LANG_KO, LANG_ZH
from recommend import Recommendation, load_catalog, recommend_supplements
from scan_fast_path import (
    FAST_MATCH_MIN_CONF,
    compress_image_for_scan,
    get_cached_scan,
    image_cache_key,
    label_agrees_with_sku,
    log_scan_perf,
    match_catalog_fast,
    set_cached_scan,
)
from scan_pipeline import (
    BOTTLE_VISION_TIMEOUT_SEC,
    SEARCH_TIMEOUT_SEC,
    cache_get_query,
    cache_get_scan,
    cache_put_query,
    cache_put_scan,
    extract_label_fields,
    fast_catalog_from_hint,
    match_au_catalog,
    run_with_timeout,
)

# Raw phone photos can be ~5–12MB; compress first, then enforce prepared size.
MAX_RAW_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_UPLOAD_BYTES = 4 * 1024 * 1024  # post-compress safety ceiling
# Keep ingredient-panel text readable — 1400 long edge + q≈0.82 beats 1024 crush.
VISION_MAX_EDGE = 1600
VISION_JPEG_QUALITY = 86
# Shared default; bottle Vision uses the shorter BOTTLE_VISION_TIMEOUT_SEC (8s).
VISION_HTTP_TIMEOUT_SEC = 15
DEFAULT_SESSION_SCAN_LIMIT = 5
DEFAULT_DAILY_SCAN_LIMIT = 100
# New Google AI keys often cannot call retired 2.x / early 2.5 ids (HTTP 404).
# Prefer current Flash ids; keep flash-latest as a soft fallback.
GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_MODEL_FALLBACKS = (
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.8-flash",
    "gemini-flash-latest",
)
OPENAI_MODEL = "gpt-4o-mini"
ENV_PATH = BASE_DIR / ".env"

# Filename / text hint → sample id (never force Magnesium when another hint is present).
HINT_TO_SAMPLE: list[tuple[tuple[str, ...], str]] = [
    (("probiotic", "probiotics", "lactobacillus", "bifido", "益生菌"), "demo_inner_health_probiotic"),
    (("coq10", "co-q10", "coenzyme", "ubiquinol", "코큐텐"), "demo_blackmores_coq10"),
    (("b12", "b-12", "cobalamin", "methylcobalamin", "维生素b12", "维生素 b12"), "demo_blackmores_b12"),
    (("iron", "ferrous", "ferrograd", "철분", "铁"), "demo_swisse_iron"),
    (("omega", "fish oil", "鱼油", "오메가"), "demo_natures_omega"),
    (("vitamin d", "vit d", "d3", "维生素d", "维生素 d"), "demo_blackmores_d"),
    (("magnesium", "镁", "마그네슘"), "demo_swisse_mag"),
    (("probiotics+ immune", "immune defence", "immune defense"), "demo_inner_health_probiotic"),
    (("blackmores", "澳佳宝"), "demo_blackmores_d"),
]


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
    source: str  # vision_gemini | vision_openai | demo | search | free_text | partial
    who_ko: str = ""
    dose_note_ko: str = ""
    strength: str = ""  # e.g. "500mg" / "1000IU" when read from label or query
    aust_l: str = ""  # TGA AUST L / AUST R digits when readable on the bottle
    match_confidence: float = 0.0
    match_tier: str = ""
    catalog_locked: bool = False


SAMPLE_BOTTLES: list[dict[str, Any]] = [
    {
        "id": "demo_swisse_mag",
        "label_zh": "样例 · Swisse 镁",
        "label_ko": "샘플 · Swisse 마그네슘",
        "label_en": "Sample · Swisse Magnesium",
        "keywords": ("magnesium", "swisse", "镁"),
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
        "label_ko": "샘플 · Blackmores 비타민 D3",
        "label_en": "Sample · Blackmores Vitamin D3",
        "keywords": ("vitamin d", "d3", "blackmores", "澳佳宝"),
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
        "label_ko": "샘플 · Nature's Own 피쉬오일",
        "label_en": "Sample · Nature's Own Fish Oil",
        "keywords": ("omega", "fish oil", "鱼油"),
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
    {
        "id": "demo_swisse_iron",
        "label_zh": "样例 · Swisse 铁",
        "label_ko": "샘플 · Swisse 철분",
        "label_en": "Sample · Swisse Iron",
        "keywords": ("iron", "ferrous", "铁", "철분"),
        "scan": BottleScan(
            brand="Swisse",
            product_name="Ultiboost Iron",
            main_ingredient="Iron",
            daily_dose=1,
            total_count=30,
            form="tablets",
            dose_note_zh="每日 1 粒，常建议遵医嘱；可与维生素 C 同服。",
            dose_note_en="Take 1 tablet daily as directed; vitamin C can aid absorption.",
            who_zh="适合经评估后需要补铁、易乏力的人群（请勿自行大剂量）。",
            who_en="For people advised to supplement iron — avoid megadosing without clinician guidance.",
            source="demo",
        ),
    },
    {
        "id": "demo_blackmores_b12",
        "label_zh": "样例 · 澳佳宝 维生素 B12",
        "label_ko": "샘플 · Blackmores 비타민 B12",
        "label_en": "Sample · Blackmores Vitamin B12",
        "keywords": ("b12", "b-12", "cobalamin", "blackmores"),
        "scan": BottleScan(
            brand="Blackmores",
            product_name="Vitamin B12",
            main_ingredient="Vitamin B12",
            daily_dose=1,
            total_count=75,
            form="tablets",
            dose_note_zh="每日 1 粒，可随餐。",
            dose_note_en="Take 1 tablet daily with or without food.",
            who_zh="适合素食者或感脑雾、疲劳的人群。",
            who_en="Often relevant for vegetarians or people with brain fog and low energy.",
            source="demo",
        ),
    },
    {
        "id": "demo_blackmores_coq10",
        "label_zh": "样例 · 澳佳宝 CoQ10",
        "label_ko": "샘플 · Blackmores CoQ10",
        "label_en": "Sample · Blackmores CoQ10",
        "keywords": ("coq10", "coenzyme", "ubiquinol"),
        "scan": BottleScan(
            brand="Blackmores",
            product_name="CoQ10 Heart Health",
            main_ingredient="CoQ10",
            daily_dose=1,
            total_count=30,
            form="capsules",
            dose_note_zh="每日 1 粒，建议随餐。",
            dose_note_en="Take 1 capsule daily with food.",
            who_zh="适合关注细胞能量与心脏健康支持的成年人。",
            who_en="For adults focused on cellular energy and heart-health support.",
            source="demo",
        ),
    },
    {
        "id": "demo_inner_health_probiotic",
        "label_zh": "样例 · Inner Health 益生菌",
        "label_ko": "샘플 · Inner Health 프로바이오틱스",
        "label_en": "Sample · Inner Health Probiotic",
        "keywords": ("probiotic", "lactobacillus", "bifido", "益生菌"),
        "scan": BottleScan(
            brand="Inner Health",
            product_name="Plus Daily Probiotic",
            main_ingredient="Probiotic",
            daily_dose=1,
            total_count=90,
            form="capsules",
            dose_note_zh="每日 1 粒，可随餐或空腹（以瓶身说明为准）。",
            dose_note_en="Take 1 capsule daily with or without food (follow the label).",
            who_zh="适合关注肠道舒适与日常菌群平衡的人群。",
            who_en="For everyday gut comfort and microbiome balance support.",
            source="demo",
        ),
    },
]


@dataclass
class AnalyzeResult:
    """Structured Scan Bottle outcome for UI status + demo reason lines."""

    scan: BottleScan
    status: str
    detail: str = ""
    detail_zh: str = ""
    detail_ko: str = ""
    matched_hint: str | None = None
    provider: str | None = None
    candidates: list[dict[str, Any]] | None = None
    needs_pick: bool = False
    confidence: float = 0.0
    match_tier: str = ""
    pipeline_stage: str = "routine"
    catalog_miss: bool = False

    def message(self, lang: str = LANG_EN) -> str:
        if lang == LANG_ZH and self.detail_zh:
            return self.detail_zh
        if lang == LANG_KO and self.detail_ko:
            return self.detail_ko
        return self.detail or self.detail_zh or self.detail_ko or self.status


INGREDIENT_GUIDES: dict[str, dict[str, str]] = {
    "magnesium": {
        "who_zh": "适合肌肉紧张、易疲劳或睡眠浅的人；有助于放松与能量代谢。",
        "who_en": "Helpful for muscle tension, everyday fatigue or light sleep — supports relaxation and energy metabolism.",
        "who_ko": "근육 긴장·피로·얕은 수면에 관심 있는 분에게 도움이 될 수 있으며, 이완과 에너지 대사를 지원합니다.",
        "dose_zh": "每日 1–2 粒，随餐服用；晚上服用更利于放松。",
        "dose_en": "Take 1–2 tablets daily with food; evening use often feels more relaxing.",
        "dose_ko": "하루 1–2정, 식사와 함께; 저녁 복용이 이완에 도움이 되는 경우가 많습니다.",
    },
    "vitamin d": {
        "who_zh": "适合日照不足、关注骨骼与免疫的人群。",
        "who_en": "Useful when sun exposure is low and bone / immune support matters.",
        "who_ko": "일조량이 적고 뼈·면역을 챙기는 분에게 자주 권장됩니다.",
        "dose_zh": "每日 1 粒，建议随餐。",
        "dose_en": "Take 1 capsule daily with food.",
        "dose_ko": "하루 1캡슐, 식사와 함께 복용하세요.",
    },
    "omega": {
        "who_zh": "适合关注心脏、大脑与眼睛舒适度的成年人。",
        "who_en": "Popular for heart, brain and eye comfort in adults.",
        "who_ko": "심장·뇌·눈 편안함을 챙기는 성인에게 인기 있습니다.",
        "dose_zh": "每日 1–2 粒，随餐服用。",
        "dose_en": "Take 1–2 capsules daily with meals.",
        "dose_ko": "하루 1–2캡슐, 식사와 함께 복용하세요.",
    },
    "iron": {
        "who_zh": "适合经医生评估后需要补铁、易乏力的人群（请勿自行大剂量）。",
        "who_en": "For people advised to supplement iron — do not megadose without clinician guidance.",
        "who_ko": "전문의 평가 후 철분 보충이 필요한 분에게 해당합니다. 임의 고용량은 피하세요.",
        "dose_zh": "每日 1 粒，常建议空腹或遵医嘱；可与维生素 C 同服。",
        "dose_en": "Usually 1 tablet daily as directed; vitamin C can aid absorption.",
        "dose_ko": "보통 하루 1정(지시대로). 비타민 C와 함께 흡수에 도움이 될 수 있습니다.",
    },
    "vitamin c": {
        "who_zh": "适合换季、免疫支持与日常抗氧化需求。",
        "who_en": "Common for seasonal immune support and everyday antioxidant routines.",
        "who_ko": "환절기 면역·일상 항산화 케어에 흔히 쓰입니다.",
        "dose_zh": "每日 1–2 粒，随餐服用。",
        "dose_en": "Take 1–2 tablets daily with food.",
        "dose_ko": "하루 1–2정, 식사와 함께 복용하세요.",
    },
    "b12": {
        "who_zh": "适合素食者或感脑雾、疲劳的人群。",
        "who_en": "Often relevant for vegetarians or people with brain fog and low energy.",
        "who_ko": "채식인이나 브레인 포그·피로를 느끼는 분에게 자주 관련됩니다.",
        "dose_zh": "每日 1 粒，可随餐。",
        "dose_en": "Take 1 tablet daily with or without food.",
        "dose_ko": "하루 1정, 식사와 관계없이 복용 가능합니다.",
    },
    "default": {
        "who_zh": "适合日常营养支持；具体是否适合请结合自身情况与医嘱。",
        "who_en": "A general wellness support option — confirm suitability with a clinician if unsure.",
        "who_ko": "일상 영양 지원용입니다. 본인 상태와 전문의 상담을 함께 고려하세요.",
        "dose_zh": "每日 1–2 粒，随餐服用（以瓶身说明为准）。",
        "dose_en": "Take 1–2 serves daily with food (follow the label).",
        "dose_ko": "하루 1–2회, 식사와 함께(병 라벨 기준).",
    },
}


def _guide_for(ingredient: str) -> dict[str, str]:
    blob = (ingredient or "").lower()
    for key, row in INGREDIENT_GUIDES.items():
        if key != "default" and key in blob:
            return row
    return INGREDIENT_GUIDES["default"]


# AU shelf brands — used to seed free-text / OCR fallbacks without a catalog hit.
_KNOWN_BRANDS: tuple[str, ...] = (
    "cenovis",
    "swisse",
    "blackmores",
    "nature's own",
    "natures own",
    "nature own",
    "ostelin",
    "bioglan",
    "ethical nutrients",
    "inner health",
    "thompson's",
    "thompsons",
    "healthy care",
    "musashi",
    "caruso's",
    "carusos",
    "herbs of gold",
    "brauer",
    "elevit",
    "ferrograd",
    "centrum",
    "now foods",
    "life space",
    "always vitamin",
)

_STRENGTH_RE = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*(mg|mcg|µg|ug|iu|g)\b",
    re.I,
)

_INGREDIENT_HINTS: tuple[tuple[str, str], ...] = (
    (r"vitamin\s*c|ascorbic|sugarless\s*c\b|\bc\s*\d", "Vitamin C"),
    (r"vitamin\s*d|vit\s*d|\bd3\b", "Vitamin D"),
    (r"vitamin\s*b12|b[\s\-]?12|cobalamin|methylcobalamin", "Vitamin B12"),
    (r"magnesium|mag\b", "Magnesium"),
    (r"omega|fish\s*oil|krill", "Omega-3"),
    (r"\biron\b|ferrous|ferrograd|ferritin", "Iron"),
    (r"zinc", "Zinc"),
    (r"coq10|co[\s\-]?q[\s\-]?10|ubiquinol", "CoQ10"),
    (r"probiotic|probiotics\+?|lactobacillus|bifido|immune\s*defen[cs]e", "Probiotic"),
    (r"calcium", "Calcium"),
    (r"glucosamine", "Glucosamine"),
    (r"multivitamin|multi[\s\-]?vit", "Multivitamin"),
)


def _title_case_product(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", (text or "").strip(" -–—_|."))
    if not cleaned:
        return "Supplement"
    # Keep common dosage tokens uppercase.
    parts: list[str] = []
    for tok in cleaned.split(" "):
        if _STRENGTH_RE.fullmatch(tok):
            parts.append(tok.upper().replace("MCG", "mcg").replace("MG", "mg"))
        elif tok.lower() in {"c", "d", "d3", "b12", "coq10"}:
            parts.append(tok.upper())
        else:
            parts.append(tok[:1].upper() + tok[1:] if tok else tok)
    return " ".join(parts)


def detect_ingredient_label(text: str) -> str:
    blob = (text or "").lower()
    for pattern, label in _INGREDIENT_HINTS:
        if re.search(pattern, blob, re.I):
            return label
    return "Supplement"


def extract_strength_label(text: str) -> str:
    match = _STRENGTH_RE.search(text or "")
    if not match:
        return ""
    num = match.group(1).replace(",", ".")
    unit = match.group(2).lower().replace("µg", "mcg").replace("ug", "mcg")
    if unit == "iu":
        unit = "IU"
    return f"{num}{unit}"


def scan_from_free_text(
    query: str,
    *,
    source: str = "free_text",
) -> BottleScan:
    """Build an analysis BottleScan from brand/ingredient/dose text (no catalog required).

    Example: \"Cenovis Sugarless C 500mg\" → brand Cenovis, Vitamin C, 500mg.
    """
    raw = re.sub(r"[_\-]+", " ", (query or "").strip())
    raw = re.sub(r"\s+", " ", raw)
    if len(raw) < 2:
        guide = _guide_for("Supplement")
        return BottleScan(
            brand="Unknown",
            product_name="Supplement",
            main_ingredient="Supplement",
            daily_dose=1.0,
            total_count=60,
            form="tablets",
            dose_note_zh=guide["dose_zh"],
            dose_note_en=guide["dose_en"],
            who_zh=guide["who_zh"],
            who_en=guide["who_en"],
            source=source,
            who_ko=guide.get("who_ko") or "",
            dose_note_ko=guide.get("dose_ko") or "",
            strength="",
            aust_l="",
        )

    low = raw.lower()
    brand = "Unknown"
    rest = raw
    for known in sorted(_KNOWN_BRANDS, key=len, reverse=True):
        if low.startswith(known) or f" {known} " in f" {low} ":
            brand = _title_case_product(known.replace("natures own", "Nature's Own"))
            # Strip first occurrence of brand tokens from the remainder.
            pattern = re.compile(re.escape(known), re.I)
            rest = pattern.sub(" ", raw, count=1).strip()
            break
    if brand == "Unknown":
        tokens = raw.split()
        if tokens:
            brand = _title_case_product(tokens[0])
            rest = " ".join(tokens[1:]).strip() or raw

    strength = extract_strength_label(raw)
    ingredient = detect_ingredient_label(f"{brand} {rest} {raw}")
    product_name = _title_case_product(rest) if rest else _title_case_product(raw)
    if strength and strength.lower() not in product_name.lower():
        product_name = f"{product_name} {strength}".strip()

    guide = _guide_for(ingredient)
    # Fold strength into the dose tip when Vision/search did not supply one.
    dose_en = guide["dose_en"]
    dose_zh = guide["dose_zh"]
    dose_ko = guide.get("dose_ko") or ""
    if strength:
        dose_en = f"Label strength {strength}. " + dose_en
        dose_zh = f"标签含量 {strength}。" + dose_zh
        dose_ko = f"라벨 함량 {strength}. " + dose_ko

    return BottleScan(
        brand=brand,
        product_name=product_name,
        main_ingredient=ingredient,
        daily_dose=1.0,
        total_count=60,
        form="tablets",
        dose_note_zh=dose_zh,
        dose_note_en=dose_en,
        who_zh=guide["who_zh"],
        who_en=guide["who_en"],
        source=source,
        who_ko=guide.get("who_ko") or "",
        dose_note_ko=dose_ko,
        strength=strength,
        aust_l=extract_label_fields(ocr_text=raw).aust_l,
    )


def months_label(days: float, lang: str) -> str:
    months = days / 30.0
    if lang == LANG_ZH:
        if months < 1.2:
            return "不到 1 个月"
        if months < 1.8:
            return "约 1 个半月"
        return f"约 {months:.0f} 个月"
    if lang == LANG_KO:
        if months < 1.2:
            return "1개월 미만"
        if months < 1.8:
            return "약 1.5개월"
        return f"약 {months:.0f}개월"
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
    form_ko = {"tablets": "정", "capsules": "캡슐", "softgels": "소프트젤"}.get(scan.form, "회분")
    guide = _guide_for(scan.main_ingredient)

    month_bit = months_label(days, lang) if days else ""
    if lang == LANG_ZH:
        duration = (
            f"共 {total} {form_zh} · 可吃 {days:.0f} 天（{month_bit}）"
            if total
            else "请以瓶身标注的总粒数为准"
        )
        gift = (
            f"每瓶约 {month_bit}。送礼建议 2–3 瓶。"
            if days
            else "送礼可先买 2 瓶（试吃 + 备用）。"
        )
        dose = scan.dose_note_zh or guide.get("dose_zh") or f"每日 {daily:g} {form_zh}，随餐服用"
        who = scan.who_zh or guide.get("who_zh") or ""
    elif lang == LANG_KO:
        duration = (
            f"총 {total}{form_ko} · 약 {days:.0f}일분（{month_bit}）"
            if total
            else "병 라벨의 총 수량을 확인하세요"
        )
        gift = (
            f"한 병 약 {month_bit}. 선물·가족용은 2–3병이 실용적."
            if days
            else "선물용은 2병부터 (체험 + 여분)."
        )
        dose = (
            getattr(scan, "dose_note_ko", None)
            or guide.get("dose_ko")
            or scan.dose_note_en
            or f"하루 {daily:g}{form_ko}, 식사와 함께"
        )
        who = (
            getattr(scan, "who_ko", None)
            or guide.get("who_ko")
            or scan.who_en
            or ""
        )
    else:
        duration = (
            f"{total} {form_en} total · lasts {month_bit}"
            if total
            else "Check the pack for total count"
        )
        gift = (
            f"One bottle ≈ {month_bit}. Gifts: 2–3 bottles work well."
            if days
            else "Gift tip: start with 2 bottles (try + spare)."
        )
        dose = scan.dose_note_en or guide.get("dose_en") or f"Take {daily:g} {form_en} daily with food"
        who = scan.who_en or guide.get("who_en") or ""

    return {
        "who": who,
        "dose": dose,
        "duration": duration,
        "gift": gift,
        "days": f"{days:.0f}",
        "months": f"{(days / 30.0):.1f}" if days else "0",
    }


def _parse_env_file(path: Path) -> dict[str, str]:
    """Minimal .env parser backup when python-dotenv is missing or skipped a key."""
    out: dict[str, str] = {}
    if not path.is_file():
        return out
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return out
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        if key:
            out[key] = value
    return out


def load_vision_env(*, env_path: Path | None = None) -> dict[str, str]:
    """Load GEMINI/OPENAI keys with load_dotenv(override=True) + direct .env parse backup."""
    path = env_path or ENV_PATH
    loaded: dict[str, str] = {}
    try:
        from dotenv import load_dotenv

        load_dotenv(path, override=True)
        loaded["dotenv"] = "ok"
    except Exception as exc:  # noqa: BLE001
        loaded["dotenv"] = f"skip:{exc.__class__.__name__}"

    parsed = _parse_env_file(path)
    for key in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY"):
        file_val = (parsed.get(key) or "").strip()
        env_val = (os.getenv(key) or "").strip()
        # Prefer non-empty values; file backup fills gaps or restores emptied shells.
        if file_val and (not env_val or env_val != file_val):
            if not env_val:
                os.environ[key] = file_val
            elif key == "GEMINI_API_KEY" and len(file_val) >= 20:
                # Force-refresh Gemini from project .env when present.
                os.environ[key] = file_val
        loaded[key] = "set" if (os.getenv(key) or "").strip() else "missing"
    loaded["env_path"] = str(path)
    return loaded


def _env_key(*names: str) -> str | None:
    load_vision_env()
    for name in names:
        value = (os.getenv(name) or "").strip()
        if value:
            return value
    return None


def gemini_key_present() -> bool:
    return bool(_env_key("GEMINI_API_KEY", "GOOGLE_API_KEY"))


def openai_key_present() -> bool:
    return bool(_env_key("OPENAI_API_KEY"))


def vision_keys_present() -> bool:
    return gemini_key_present() or openai_key_present()


def clone_scan(scan: BottleScan, *, source: str | None = None) -> BottleScan:
    data = asdict(scan)
    if source:
        data["source"] = source
    return BottleScan(**data)


def match_sample_from_hint(hint: str | None) -> tuple[BottleScan | None, str | None]:
    """Pick a demo bottle from filename / text hints — never default Magnesium blindly."""
    blob = re.sub(r"[^a-z0-9\u4e00-\u9fff\uac00-\ud7a3]+", " ", (hint or "").lower()).strip()
    if not blob:
        return None, None
    for keywords, sample_id in HINT_TO_SAMPLE:
        if any(k.lower() in blob for k in keywords):
            sample = sample_by_id(sample_id)
            if sample:
                return clone_scan(sample, source="demo"), keywords[0]
    # Soft pass over sample keyword lists
    for item in SAMPLE_BOTTLES:
        keys = item.get("keywords") or ()
        if any(str(k).lower() in blob for k in keys):
            return clone_scan(item["scan"], source="demo"), str(keys[0])
    return None, None


def fallback_scan_from_hint(hint: str | None = None) -> tuple[BottleScan, str | None]:
    """Always return an analysable BottleScan — never a hard miss.

    Prefer filename/OCR hint → demo keyword → catalog → free-text parse of the
    readable brand/ingredient/dose (e.g. Cenovis Sugarless C 500mg).
    """
    matched, key = match_sample_from_hint(hint)
    if matched is not None:
        return matched, key
    q = re.sub(r"[_\-.]+", " ", hint or "").strip()
    if len(q) >= 3:
        found = search_catalog_scan(q, allow_free_text=False)
        if found is not None:
            found.source = "demo"
            return found, q.split()[0]
        # No catalog SKU — still build a result from the readable text.
        free = scan_from_free_text(q, source="partial")
        token = free.brand if free.brand != "Unknown" else (q.split()[0] if q else None)
        return free, token
    # Empty hint — detected-label placeholder, never a default Swisse Magnesium SKU.
    return scan_from_free_text("Supplement", source="partial"), None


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
    brand = str(data.get("brand") or "Unknown").strip() or "Unknown"
    product_name = str(
        data.get("product_name") or data.get("name") or "Supplement"
    ).strip() or "Supplement"
    strength = str(data.get("strength") or "").strip()
    if not strength:
        strength = extract_strength_label(f"{product_name} {ingredient}")
    aust_l = str(data.get("aust_l") or data.get("austl") or "").strip()
    if not aust_l:
        aust_l = extract_label_fields(
            vision=data,
            ocr_text=f"{brand} {product_name} {ingredient} {strength}",
        ).aust_l
    # If Vision left ingredient vague, infer from product title (e.g. Sugarless C 500mg).
    if ingredient.strip().lower() in {"", "supplement", "unknown", "n/a"}:
        inferred = detect_ingredient_label(f"{brand} {product_name}")
        if inferred != "Supplement":
            ingredient = inferred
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
    if strength and strength.lower() not in product_name.lower():
        product_name = f"{product_name} {strength}".strip()
    return BottleScan(
        brand=brand,
        product_name=product_name,
        main_ingredient=ingredient.strip(),
        daily_dose=max(daily_f, 0.5),
        total_count=max(total_i, 1),
        form=str(data.get("form") or "capsules").lower(),
        dose_note_zh=str(data.get("dose_note_zh") or guide["dose_zh"]),
        dose_note_en=str(data.get("dose_note_en") or guide["dose_en"]),
        who_zh=str(data.get("who_zh") or guide["who_zh"]),
        who_en=str(data.get("who_en") or guide["who_en"]),
        source=source,
        who_ko=str(data.get("who_ko") or guide.get("who_ko") or ""),
        dose_note_ko=str(data.get("dose_note_ko") or guide.get("dose_ko") or ""),
        strength=strength,
        aust_l=aust_l,
        match_confidence=float(data.get("match_confidence") or 0.0) or 0.0,
        match_tier=str(data.get("match_tier") or ""),
        catalog_locked=bool(data.get("catalog_locked")),
    )


def vision_prompt(lang: str = LANG_EN) -> str:
    """Vision JSON schema; when lang=ko also request Korean who/dose notes."""
    base = (
        "You are reading an Australian supplement bottle label photo. "
        "Always return a best-effort reading even if the SKU is unfamiliar. "
        "Return ONLY compact JSON with keys: brand, product_name, main_ingredient, "
        "strength (e.g. 500mg / 1000IU / empty string), "
        "aust_l (AUST L or AUST R digits only, empty string if unread), "
        "daily_dose (number of tablets/capsules per day), total_count (integer), "
        "form (tablets|capsules|softgels)"
    )
    if lang == LANG_KO:
        return (
            base
            + ", who_ko (1 short Korean sentence: who it suits / benefits), "
            "dose_note_ko (1 short Korean sentence: daily serving tip), "
            "gift_bottles (integer 2 or 3 recommended gift pack size). "
            "Write who_ko and dose_note_ko in natural Korean. "
            "Never refuse — estimate brand/ingredient/strength from readable text."
        )
    if lang == LANG_ZH:
        return (
            base
            + ", who_zh (1 short Chinese sentence), dose_note_zh (1 short Chinese serving tip). "
            "Never refuse — estimate brand/ingredient/strength from readable text."
        )
    return (
        base
        + ". Never refuse — estimate brand/ingredient/strength from any readable label text."
    )


# Back-compat alias for older call sites.
VISION_PROMPT = vision_prompt(LANG_EN)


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
    """Compress-first: allow large phone raws, then ≤1600px JPEG q≈0.86 for Vision.

    Rejects only absurd raw payloads (>20MB) or images that remain >4MB after
    aggressive re-encode. Always returns JPEG RGB bytes.
    """
    if not image_bytes:
        raise VisionLimitError("file_too_large", "Empty image upload.")
    if len(image_bytes) > MAX_RAW_UPLOAD_BYTES:
        raise VisionLimitError(
            "file_too_large",
            (
                f"Image exceeds {MAX_RAW_UPLOAD_BYTES // (1024 * 1024)}MB raw "
                f"({len(image_bytes) / (1024 * 1024):.1f}MB). Please retake a smaller photo."
            ),
        )
    try:
        prepared = compress_image_for_scan(
            image_bytes, max_side=VISION_MAX_EDGE, quality=VISION_JPEG_QUALITY
        )
    except Exception as exc:  # noqa: BLE001
        raise VisionLimitError("pillow_missing", "Pillow is required to compress scan photos.") from exc
    if not prepared:
        raise VisionLimitError("file_too_large", "Empty image upload.")
    if len(prepared) > MAX_UPLOAD_BYTES:
        prepared = compress_image_for_scan(prepared, max_side=1480, quality=84)
    if len(prepared) > MAX_UPLOAD_BYTES:
        raise VisionLimitError(
            "file_too_large",
            (
                f"Image still exceeds 4MB after compress "
                f"({len(prepared) / (1024 * 1024):.1f}MB). Please retake the label closer."
            ),
        )
    return prepared, "image/jpeg"


def cache_get(image_sha: str) -> BottleScan | None:
    from scan_pipeline import SCAN_TTL

    mem = SCAN_TTL.get(f"sha:{image_sha}")
    if isinstance(mem, BottleScan):
        mem.source = "cache"
        return mem
    if isinstance(mem, dict):
        scan = _scan_from_dict(mem, str(mem.get("source") or "cache"))
        scan.source = "cache"
        return scan

    init_db(DB_PATH)
    with get_connection(DB_PATH) as conn:
        row = conn.execute(
            "SELECT result_json, created_at FROM scan_cache WHERE image_sha256 = ?",
            (image_sha,),
        ).fetchone()
        if not row:
            return None
        created = str(row["created_at"] or "")
        if created:
            try:
                created_dt = datetime.strptime(created, "%Y-%m-%d %H:%M:%S").replace(
                    tzinfo=timezone.utc
                )
                age = (datetime.now(timezone.utc) - created_dt).total_seconds()
                if age > 24 * 60 * 60:
                    return None
            except ValueError:
                pass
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
        SCAN_TTL.put(f"sha:{image_sha}", scan_to_dict(scan))
        return scan


def cache_put(image_sha: str, scan: BottleScan) -> None:
    from scan_pipeline import SCAN_TTL

    payload = scan_to_dict(scan)
    SCAN_TTL.put(f"sha:{image_sha}", payload)
    init_db(DB_PATH)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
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


def _classify_http_error(exc: BaseException) -> tuple[str, str, str]:
    """Return (status, detail_en, detail_zh) — short consumer copy, no API body dumps."""
    busy_en = (
        "Scan server is temporarily busy. Please try again, or use search / a sample below."
    )
    busy_zh = "扫描服务暂时繁忙。请重试，或改用下方搜索/样例。"
    if isinstance(exc, urllib.error.HTTPError):
        code = int(getattr(exc, "code", 0) or 0)
        # Drain body so the socket can close, but never surface it to the UI.
        try:
            exc.read(512)
        except Exception:  # noqa: BLE001
            pass
        if code in {401, 403}:
            return (
                "auth_error",
                "Vision authentication failed. Please try again later or use search / a sample.",
                "Vision 认证失败。请稍后重试，或改用搜索/样例。",
            )
        if code == 429:
            return "quota_error", busy_en, busy_zh
        return "http_error", busy_en, busy_zh
    if isinstance(exc, TimeoutError):
        return "timeout", busy_en, busy_zh
    if isinstance(exc, urllib.error.URLError):
        reason = str(getattr(exc, "reason", "") or "")
        low = reason.lower()
        if "timed out" in low or "timeout" in low:
            return "timeout", busy_en, busy_zh
        return "network_error", busy_en, busy_zh
    # Catch socket timeouts wrapped as OSError / URLError subclasses.
    msg = str(exc).lower()
    if "timed out" in msg or "timeout" in msg:
        return "timeout", busy_en, busy_zh
    return "sdk_error", busy_en, busy_zh


def analyze_with_openai(
    image_bytes: bytes,
    mime: str = "image/jpeg",
    *,
    lang: str = LANG_EN,
) -> tuple[BottleScan | None, str, str, str]:
    """Returns (scan, status, detail_en, detail_zh)."""
    api_key = _env_key("OPENAI_API_KEY")
    if not api_key:
        return None, "no_openai_key", "OPENAI_API_KEY not set.", "未配置 OPENAI_API_KEY。"
    try:
        from openai import OpenAI
    except ImportError:
        return (
            None,
            "sdk_missing",
            "OpenAI SDK not installed.",
            "未安装 OpenAI SDK。",
        )
    try:
        client = OpenAI(api_key=api_key, timeout=float(BOTTLE_VISION_TIMEOUT_SEC))
        b64 = base64.b64encode(image_bytes).decode("ascii")
        resp = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": vision_prompt(lang)},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime};base64,{b64}"},
                        },
                    ],
                }
            ],
            max_tokens=400,
            timeout=float(BOTTLE_VISION_TIMEOUT_SEC),
        )
        text = resp.choices[0].message.content or ""
        data = _parse_json_blob(text)
        if not data:
            return (
                None,
                "parse_error",
                "OpenAI returned text that was not valid JSON.",
                "OpenAI 返回内容无法解析为 JSON。",
            )
        return _scan_from_dict(data, "vision_openai"), "vision", "OpenAI Vision OK (gpt-4o-mini).", "OpenAI Vision 识别成功（gpt-4o-mini）。"
    except Exception as exc:  # noqa: BLE001
        status, en, zh = _classify_http_error(exc)
        # OpenAI uses its own exception types — keep message.
        msg = str(exc)
        low = msg.lower()
        busy_en = (
            "Scan server is temporarily busy. Please try again, or use search / a sample below."
        )
        busy_zh = "扫描服务暂时繁忙。请重试，或改用下方搜索/样例。"
        if "auth" in low or "401" in low or "incorrect api key" in low:
            return (
                None,
                "auth_error",
                "Vision authentication failed. Please try again later or use search / a sample.",
                "Vision 认证失败。请稍后重试，或改用搜索/样例。",
            )
        if "429" in low or "quota" in low or "rate" in low:
            return None, "quota_error", busy_en, busy_zh
        return None, status if status != "sdk_error" else "sdk_error", busy_en, busy_zh


def analyze_with_gemini(
    image_bytes: bytes,
    mime: str = "image/jpeg",
    *,
    lang: str = LANG_EN,
) -> tuple[BottleScan | None, str, str, str]:
    """Returns (scan, status, detail_en, detail_zh). Tries GEMINI_MODEL then fallbacks."""
    api_key = _env_key("GEMINI_API_KEY", "GOOGLE_API_KEY")
    if not api_key:
        return (
            None,
            "no_gemini_key",
            "GEMINI_API_KEY not recognized (missing after .env load).",
            "未识别到 GEMINI_API_KEY（.env 加载后仍为空）。",
        )

    models: list[str] = []
    for name in (GEMINI_MODEL, *GEMINI_MODEL_FALLBACKS):
        if name and name not in models:
            models.append(name)

    last_status, last_en, last_zh = "http_error", "Gemini call failed.", "Gemini 调用失败。"
    prompt = vision_prompt(lang)
    deadline = time.monotonic() + float(BOTTLE_VISION_TIMEOUT_SEC)
    for model in models:
        remaining = deadline - time.monotonic()
        if remaining < 1.2:
            last_status, last_en, last_zh = (
                "timeout",
                "Scan server is temporarily busy. Please try again, or use search / a sample below.",
                "扫描服务暂时繁忙。请重试，或改用下方搜索/样例。",
            )
            break
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            f"?key={api_key}"
        )
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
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
            with urllib.request.urlopen(req, timeout=max(1.2, remaining)) as resp:
                body = json.loads(resp.read().decode("utf-8", "ignore"))
            busy_en = (
                "Scan server is temporarily busy. Please try again, or use search / a sample below."
            )
            busy_zh = "扫描服务暂时繁忙。请重试，或改用下方搜索/样例。"
            if body.get("error"):
                err = body["error"]
                msg = err.get("message") if isinstance(err, dict) else str(err)
                low = (msg or "").lower()
                if "api key" in low or "permission" in low or "unauth" in low:
                    return (
                        None,
                        "auth_error",
                        "Vision authentication failed. Please try again later or use search / a sample.",
                        "Vision 认证失败。请稍后重试，或改用搜索/样例。",
                    )
                if "quota" in low or "rate" in low:
                    return None, "quota_error", busy_en, busy_zh
                last_status, last_en, last_zh = "http_error", busy_en, busy_zh
                continue
            text = (
                body.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
            )
            data = _parse_json_blob(text)
            if not data:
                last_status, last_en, last_zh = "parse_error", busy_en, busy_zh
                continue
            return (
                _scan_from_dict(data, "vision_gemini"),
                "vision",
                f"Gemini Vision OK ({model}).",
                f"Gemini Vision 识别成功（{model}）。",
            )
        except Exception as exc:  # noqa: BLE001
            status, en, zh = _classify_http_error(exc)
            last_status, last_en, last_zh = status, en, zh
            # Auth errors won't recover on another model.
            if status == "auth_error":
                return None, status, last_en, last_zh
            continue
    return None, last_status, last_en, last_zh


def scan_from_candidate(cand: dict[str, Any] | Any, *, source: str = "catalog") -> BottleScan:
    """Build a BottleScan from a catalog candidate dict / CatalogCandidate."""
    if hasattr(cand, "as_dict"):
        cand = cand.as_dict()
    data = cand if isinstance(cand, dict) else {}
    ingredient = str(data.get("ingredient") or data.get("main_ingredient") or "Supplement")
    guide = _guide_for(ingredient)
    strength = str(data.get("strength") or "")
    total = data.get("total_count") or 60
    try:
        total_i = int(total)
    except (TypeError, ValueError):
        total_i = 60
    return BottleScan(
        brand=str(data.get("brand") or "Unknown"),
        product_name=str(data.get("product_name") or "Supplement"),
        main_ingredient=ingredient,
        daily_dose=1.0,
        total_count=max(total_i, 1),
        form="capsules",
        dose_note_zh=guide["dose_zh"],
        dose_note_en=guide["dose_en"],
        who_zh=guide["who_zh"],
        who_en=guide["who_en"],
        who_ko=guide.get("who_ko") or "",
        dose_note_ko=guide.get("dose_ko") or "",
        source=source,
        strength=strength,
        aust_l=str(data.get("aust_l") or ""),
        match_confidence=float(data.get("score") or data.get("match_confidence") or 0.0),
        match_tier=str(data.get("tier") or data.get("match_tier") or ""),
    )


def _ocr_blob_for_scan(scan: BottleScan) -> str:
    return (
        f"{scan.brand} {scan.product_name} {scan.main_ingredient} "
        f"{scan.strength} {getattr(scan, 'aust_l', '')}"
    )


def _candidate_agrees(ocr_text: str, cand: dict[str, Any]) -> bool:
    row = {
        "brand": cand.get("brand"),
        "title": cand.get("product_name") or cand.get("title") or cand.get("name"),
        "product_name": cand.get("product_name"),
        "raw_title": cand.get("raw_title"),
        "main_ingredient": cand.get("ingredient") or cand.get("main_ingredient"),
        "nutrient": cand.get("ingredient") or cand.get("nutrient"),
        "nutrients": cand.get("nutrients") or [cand.get("ingredient") or ""],
        "health_tags": cand.get("health_tags") or "",
    }
    return label_agrees_with_sku(ocr_text, row)


def apply_catalog_match(
    scan: BottleScan,
    *,
    catalog: list[dict[str, Any]] | None = None,
) -> tuple[BottleScan, list[dict[str, Any]], bool, float, str]:
    """3-tier AU catalog match. Low confidence or token mismatch never locks another SKU."""

    def _load() -> list[dict[str, Any]]:
        if catalog is not None:
            return catalog
        try:
            return load_catalog(DB_PATH)
        except Exception:  # noqa: BLE001
            return []

    rows = run_with_timeout(_load, SEARCH_TIMEOUT_SEC, default=[]) or []
    ocr_text = (
        f"{scan.brand} {scan.product_name} {scan.main_ingredient} "
        f"{scan.strength} {getattr(scan, 'aust_l', '')}"
    )
    extract = extract_label_fields(
        scan_brand=scan.brand,
        scan_name=scan.product_name,
        scan_ingredient=scan.main_ingredient,
        scan_strength=scan.strength,
        scan_aust_l=getattr(scan, "aust_l", "") or "",
        ocr_text=ocr_text,
    )
    fast_hits, fast_conf = match_catalog_fast(ocr_text, rows, top_k=3)
    outcome = match_au_catalog(extract, rows, limit=3)
    # Prefer the fast-path ranking when it produced hits.
    if fast_hits:
        cands = []
        for hit in fast_hits[:3]:
            cands.append(
                {
                    "sku_id": str(hit.get("sku_id") or hit.get("product_id") or ""),
                    "brand": str(hit.get("brand") or "Unknown"),
                    "product_name": str(
                        hit.get("product_name") or hit.get("title") or hit.get("name") or "Supplement"
                    ),
                    "ingredient": str(
                        hit.get("main_ingredient")
                        or hit.get("nutrient")
                        or ((hit.get("nutrients") or ["Supplement"])[0])
                    ),
                    "strength": str(hit.get("strength") or ""),
                    "score": float(fast_conf),
                    "tier": "aust_l" if fast_conf >= 0.98 else "keyword",
                    "raw_title": str(hit.get("raw_title") or hit.get("title") or ""),
                    "total_count": int(hit.get("total_count") or hit.get("unit_count") or 60),
                    "sale_price": float(hit.get("sale_price") or 0.0),
                    "aust_l": str(hit.get("aust_l") or extract.aust_l or ""),
                }
            )
        cands = [c for c in cands if _candidate_agrees(ocr_text, c)]
        if not cands:
            scan.match_confidence = 0.0
            scan.match_tier = "miss"
            scan.catalog_locked = False
            if extract.aust_l and not scan.aust_l:
                scan.aust_l = extract.aust_l
            return scan, [], False, 0.0, "miss"
        best = cands[0]
        if fast_conf >= FAST_MATCH_MIN_CONF and _candidate_agrees(ocr_text, best):
            locked = scan_from_candidate(best, source=scan.source or "catalog")
            locked.source = scan.source
            locked.aust_l = scan.aust_l or extract.aust_l or str(best.get("aust_l") or "")
            locked.match_confidence = fast_conf
            locked.match_tier = str(best.get("tier") or "keyword")
            locked.catalog_locked = True
            locked.daily_dose = scan.daily_dose or locked.daily_dose
            if scan.total_count:
                locked.total_count = scan.total_count
            if scan.form:
                locked.form = scan.form
            locked.who_en = scan.who_en or locked.who_en
            locked.who_zh = scan.who_zh or locked.who_zh
            locked.who_ko = scan.who_ko or locked.who_ko
            locked.dose_note_en = scan.dose_note_en or locked.dose_note_en
            locked.dose_note_zh = scan.dose_note_zh or locked.dose_note_zh
            locked.dose_note_ko = scan.dose_note_ko or locked.dose_note_ko
            return locked, cands, False, fast_conf, locked.match_tier
        scan.match_confidence = fast_conf
        scan.match_tier = "keyword"
        scan.catalog_locked = False
        if extract.aust_l and not scan.aust_l:
            scan.aust_l = extract.aust_l
        # Below threshold: keep the OCR reading; chips only if ≥2 agreeing SKUs.
        return scan, cands, len(cands) >= 2, fast_conf, "keyword"

    cands = [c.as_dict() for c in outcome.candidates]
    cands = [c for c in cands if _candidate_agrees(ocr_text, c)]
    if not cands:
        scan.catalog_locked = False
        scan.match_confidence = 0.0
        scan.match_tier = "miss"
        return scan, [], False, 0.0, "miss"
    best = cands[0]
    best_score = float(best.get("score") or outcome.confidence or 0.0)
    if outcome.needs_pick or best_score < FAST_MATCH_MIN_CONF or not _candidate_agrees(ocr_text, best):
        # Keep OCR reading as the working scan until the user picks a candidate.
        scan.match_confidence = best_score
        scan.match_tier = str(best.get("tier") or outcome.tier or "keyword")
        scan.catalog_locked = False
        if extract.aust_l and not scan.aust_l:
            scan.aust_l = extract.aust_l
        return scan, cands, len(cands) >= 2, best_score, scan.match_tier
    locked = scan_from_candidate(best, source=scan.source or "catalog")
    locked.source = scan.source
    locked.aust_l = scan.aust_l or extract.aust_l
    locked.match_confidence = best_score
    locked.match_tier = str(best.get("tier") or outcome.tier or "")
    locked.catalog_locked = True
    # Preserve Vision serving notes when the catalog row is generic.
    locked.daily_dose = scan.daily_dose or locked.daily_dose
    if scan.total_count:
        locked.total_count = scan.total_count
    if scan.form:
        locked.form = scan.form
    locked.who_en = scan.who_en or locked.who_en
    locked.who_zh = scan.who_zh or locked.who_zh
    locked.who_ko = scan.who_ko or locked.who_ko
    locked.dose_note_en = scan.dose_note_en or locked.dose_note_en
    locked.dose_note_zh = scan.dose_note_zh or locked.dose_note_zh
    locked.dose_note_ko = scan.dose_note_ko or locked.dose_note_ko
    return locked, cands, False, best_score, locked.match_tier


def analyze_bottle_image(
    image_bytes: bytes,
    mime: str = "image/jpeg",
    *,
    session_id: str = "",
    session_calls: int | None = None,
    lang: str = LANG_EN,
    filename_hint: str | None = None,
) -> tuple[BottleScan | None, str, str, str, str | None]:
    """
    Cost-controlled Vision path.
    Returns (scan, status, detail_en, detail_zh, provider).

    SHA-256 cache keys: raw upload digest (skip recompress on hit) and
    prepared JPEG digest (canonical Vision input). Duplicate photos reuse
    the cached BottleScan and never call Vision again.
    """
    try:
        prepared_early, _prep_mime_early = prepare_vision_image(image_bytes)
    except VisionLimitError:
        prepared_early = image_bytes
    fast_key = image_cache_key(prepared_early or image_bytes, mode="bottle")
    fast_hit = get_cached_scan(fast_key)
    if isinstance(fast_hit, dict) and fast_hit.get("scan"):
        scan_hit = _scan_from_dict(fast_hit["scan"], "cache")
        scan_hit.source = "cache"
        return (
            scan_hit,
            "cache",
            "Served from 24h in-memory scan cache (no Vision API call).",
            "已命中 24 小时内存扫描缓存（未调用 Vision API）。",
            "cache",
        )

    raw_digest = sha256_bytes(image_bytes)
    similar = cache_get_scan(image_bytes)
    if isinstance(similar, dict):
        similar = _scan_from_dict(similar, str(similar.get("source") or "cache"))
    if isinstance(similar, BottleScan):
        similar.source = "cache"
        return (
            similar,
            "cache",
            "Served from 24h SHA/pHash scan cache (no Vision API call).",
            "已命中 24 小时扫描缓存（未调用 Vision API）。",
            "cache",
        )
    cached = cache_get(raw_digest)
    if cached is not None:
        return (
            cached,
            "cache",
            "Served from local SHA-256 scan cache (no Vision API call).",
            "已命中本地扫描缓存（未调用 Vision API）。",
            "cache",
        )

    prepared, prep_mime = prepared_early, "image/jpeg"
    if not prepared:
        prepared, prep_mime = prepare_vision_image(image_bytes)
    digest = sha256_bytes(prepared)
    similar_prep = cache_get_scan(prepared)
    if isinstance(similar_prep, dict):
        similar_prep = _scan_from_dict(similar_prep, str(similar_prep.get("source") or "cache"))
    if isinstance(similar_prep, BottleScan):
        similar_prep.source = "cache"
        cache_put(raw_digest, similar_prep)
        return (
            similar_prep,
            "cache",
            "Served from 24h SHA/pHash scan cache (no Vision API call).",
            "已命中 24 小时扫描缓存（未调用 Vision API）。",
            "cache",
        )
    if digest != raw_digest:
        cached = cache_get(digest)
        if cached is not None:
            # Link raw hash → same result so identical re-uploads skip prepare next time.
            cache_put(raw_digest, cached)
            return (
                cached,
                "cache",
                "Served from local SHA-256 scan cache (no Vision API call).",
                "已命中本地扫描缓存（未调用 Vision API）。",
                "cache",
            )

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

    def _remember(scan: BottleScan) -> None:
        cache_put(digest, scan)
        cache_put_scan(prepared, scan_to_dict(scan))
        cache_put_scan(image_bytes, scan_to_dict(scan))
        set_cached_scan(
            image_cache_key(prepared, mode="bottle"),
            {"scan": scan_to_dict(scan), "status": "cache"},
        )
        if digest != raw_digest:
            cache_put(raw_digest, scan)

    notes_en: list[str] = []
    notes_zh: list[str] = []
    gemini_scan, g_status, g_en, g_zh = analyze_with_gemini(prepared, prep_mime, lang=lang)
    if gemini_scan is not None:
        bump_daily_vision_count()
        if anon:
            bump_session_vision_count(anon)
        _remember(gemini_scan)
        return gemini_scan, "vision", g_en, g_zh, "gemini"
    notes_en.append(g_en)
    notes_zh.append(g_zh)

    # Gemini missed — try catalog on the filename/OCR hint before a second LLM call.
    hint_text = re.sub(r"[_\-.]+", " ", filename_hint or "").strip()
    if len(hint_text) >= 3:
        try:
            catalog_rows = load_catalog(DB_PATH)
        except Exception:  # noqa: BLE001
            catalog_rows = []
        hits, conf = match_catalog_fast(hint_text, catalog_rows, top_k=3)
        if hits and conf >= FAST_MATCH_MIN_CONF:
            locked = scan_from_candidate(
                {
                    "brand": hits[0].get("brand"),
                    "product_name": hits[0].get("product_name") or hits[0].get("title"),
                    "ingredient": hits[0].get("main_ingredient")
                    or ((hits[0].get("nutrients") or ["Supplement"])[0]),
                    "strength": hits[0].get("strength") or "",
                    "total_count": hits[0].get("total_count") or 60,
                    "score": conf,
                    "tier": "keyword",
                },
                source="catalog",
            )
            _remember(locked)
            return (
                locked,
                "search",
                "Catalog match skipped a second Vision/LLM call.",
                "目录匹配已跳过第二次 Vision/LLM 调用。",
                "catalog",
            )

    openai_scan, o_status, o_en, o_zh = analyze_with_openai(prepared, prep_mime, lang=lang)
    if openai_scan is not None:
        bump_daily_vision_count()
        if anon:
            bump_session_vision_count(anon)
        _remember(openai_scan)
        return openai_scan, "vision", o_en, o_zh, "openai"
    notes_en.append(o_en)
    notes_zh.append(o_zh)

    detail_en = " · ".join(n for n in notes_en if n)
    detail_zh = " · ".join(n for n in notes_zh if n)
    # Prefer the more specific gemini failure status when both fail.
    status = g_status if g_status not in {"no_gemini_key"} or o_status == "no_openai_key" else o_status
    if g_status == "no_gemini_key" and o_status == "no_openai_key":
        status = "no_key"
    elif g_status != "vision" and o_status != "vision":
        status = g_status if g_status not in {"no_gemini_key", "no_openai_key"} else o_status
    return None, status, detail_en, detail_zh, None


def _ko_status_line(status: str, hint: str | None = None, extra: str = "") -> str:
    """Korean one-liner for Vision / demo fallback status."""
    hint_bit = f" 파일명 힌트 “{hint}” 매칭." if hint else " 아래 샘플·검색으로 바꿀 수 있습니다."
    mapping = {
        "too_large": "이미지가 너무 커서 압축 후에도 분석할 수 없습니다. 다시 촬영하거나 검색/샘플을 이용해 주세요." + hint_bit,
        "no_key": "스캔 서버를 잠시 사용할 수 없습니다. 다시 시도하거나 아래 검색/샘플을 이용해 주세요." + hint_bit,
        "fallback": "스캔 서버가 일시적으로 바쁩니다. 다시 시도하거나 아래 검색/샘플을 이용해 주세요." + hint_bit,
        "auth_error": "스캔 서버가 일시적으로 바쁩니다. 다시 시도하거나 아래 검색/샘플을 이용해 주세요." + hint_bit,
        "quota_error": "스캔 서버가 일시적으로 바쁩니다. 다시 시도하거나 아래 검색/샘플을 이용해 주세요." + hint_bit,
        "http_error": "스캔 서버가 일시적으로 바쁩니다. 다시 시도하거나 아래 검색/샘플을 이용해 주세요." + hint_bit,
        "network_error": "스캔 서버가 일시적으로 바쁩니다. 다시 시도하거나 아래 검색/샘플을 이용해 주세요." + hint_bit,
        "timeout": "스캔 서버가 일시적으로 바쁩니다. 다시 시도하거나 아래 검색/샘플을 이용해 주세요." + hint_bit,
        "parse_error": "스캔 서버가 일시적으로 바쁩니다. 다시 시도하거나 아래 검색/샘플을 이용해 주세요." + hint_bit,
        "sdk_error": "스캔 서버가 일시적으로 바쁩니다. 다시 시도하거나 아래 검색/샘플을 이용해 주세요." + hint_bit,
        "session_limit": "이 세션의 Vision 한도에 도달했습니다. 샘플 스캔이나 제품명 검색을 이용해 주세요." + hint_bit,
        "daily_limit": "오늘 Vision 한도에 도달했습니다. 샘플 스캔이나 제품명 검색을 이용해 주세요." + hint_bit,
        "error": "스캔 서버가 일시적으로 바쁩니다. 다시 시도하거나 아래 검색/샘플을 이용해 주세요." + hint_bit,
        "cache": "로컬 스캔 캐시에서 불러왔습니다 (Vision 미호출).",
        "vision": "Vision 인식에 성공했습니다.",
        "partial": "읽힌 브랜드·성분·함량으로 분석을 구성했습니다. 다른 사진으로 다시 찍거나 제품/성분을 직접 선택할 수 있습니다."
        + hint_bit,
    }
    base = mapping.get(status, "데모 결과를 표시합니다." + hint_bit)
    return f"{extra} {base}".strip() if extra else base


_GENERIC_PHOTO_HINTS = {
    "bottle",
    "image",
    "photo",
    "img",
    "scan",
    "upload",
    "jpeg",
    "jpg",
    "png",
    "camera",
    "picture",
    "download",
}


def _hint_is_generic_filename(hint: str | None) -> bool:
    tokens = [t for t in re.findall(r"[a-z0-9]+", (hint or "").lower()) if t]
    if not tokens:
        return True
    return all(t in _GENERIC_PHOTO_HINTS or t.isdigit() or t.startswith("img") for t in tokens)


def _catalog_safe_fallback(hint: str | None) -> tuple[BottleScan, str | None]:
    """Vision-miss path — never swap in Swisse Magnesium or another unrelated SKU."""
    q = re.sub(r"[_\-.]+", " ", hint or "").strip()
    if _hint_is_generic_filename(q) or len(q) < 3:
        return scan_from_free_text("Supplement", source="partial"), None
    try:
        rows = load_catalog(DB_PATH)
    except Exception:  # noqa: BLE001
        rows = []
    hits, conf = match_catalog_fast(q, rows, top_k=3)
    if hits and conf >= FAST_MATCH_MIN_CONF and label_agrees_with_sku(q, hits[0]):
        top = hits[0]
        scan = scan_from_candidate(
            {
                "brand": top.get("brand"),
                "product_name": top.get("product_name") or top.get("title"),
                "ingredient": top.get("main_ingredient")
                or ((top.get("nutrients") or ["Supplement"])[0]),
                "strength": top.get("strength") or "",
                "total_count": top.get("total_count") or 60,
            },
            source="catalog",
        )
        scan.catalog_locked = True
        return scan, str(top.get("brand") or q.split()[0])
    free = scan_from_free_text(q, source="partial")
    token = free.brand if free.brand != "Unknown" else q.split()[0]
    return free, token


def analyze_upload_or_fallback(
    image_bytes: bytes,
    mime: str = "image/jpeg",
    *,
    session_id: str = "",
    use_vision: bool | None = None,
    filename_hint: str | None = None,
    lang: str = LANG_EN,
    on_stage: Any = None,
) -> AnalyzeResult:
    """Run Vision when possible; hint-aware demo fallback (not always Magnesium).

    lang controls Vision prompt narrative language (ko → Korean who/dose fields)
    and AnalyzeResult.message() detail language.
    """
    load_vision_env()
    if use_vision is None:
        use_vision = vision_keys_present()

    def _stage(name: str) -> None:
        if callable(on_stage):
            try:
                on_stage(name)
            except Exception:  # noqa: BLE001
                pass

    def _pack(
        scan: BottleScan,
        status: str,
        *,
        detail: str,
        detail_zh: str,
        detail_ko: str = "",
        hint: str | None = None,
        provider: str | None = None,
    ) -> AnalyzeResult:
        _stage("ocr")
        matched, cands, needs_pick, conf, tier = apply_catalog_match(scan)
        _stage("catalog")
        _stage("routine")
        locked = bool(getattr(matched, "catalog_locked", False)) and conf >= FAST_MATCH_MIN_CONF
        packed = AnalyzeResult(
            scan=matched,
            status=status,
            detail=detail,
            detail_zh=detail_zh,
            detail_ko=detail_ko or _ko_status_line(status, hint),
            matched_hint=hint,
            provider=provider,
            candidates=cands,
            needs_pick=bool(needs_pick) and len(cands) >= 2 and not locked,
            confidence=conf,
            match_tier=tier,
            pipeline_stage="routine",
            catalog_miss=not locked,
        )
        return packed

    t_all = time.perf_counter()
    upload_ms = 0.0
    ocr_ms = 0.0
    catalog_ms = 0.0
    cache_hit = False
    conf_out = 0.0
    prepared_bytes = image_bytes

    def _finish(result: AnalyzeResult) -> AnalyzeResult:
        if result.scan is not None and not cache_hit:
            try:
                prepared_for_key = prepared_bytes  # type: ignore[name-defined]
            except Exception:  # noqa: BLE001
                prepared_for_key = image_bytes
            set_cached_scan(
                image_cache_key(prepared_for_key or image_bytes, mode="bottle"),
                {
                    "scan": scan_to_dict(result.scan),
                    "status": result.status,
                    "candidates": result.candidates or [],
                    "needs_pick": bool(result.needs_pick),
                    "confidence": float(result.confidence or 0.0),
                },
            )
        log_scan_perf(
            upload_ms=upload_ms,
            ocr_ms=ocr_ms,
            catalog_ms=catalog_ms,
            total_ms=(time.perf_counter() - t_all) * 1000.0,
            cache_hit=cache_hit,
            conf=float(getattr(result, "confidence", 0.0) or conf_out),
        )
        return result

    # Compress-first on the Vision path — do not hard-reject ~5MB phone photos here.
    # Only absurd raw sizes (>20MB) fall back before prepare_vision_image runs.
    if len(image_bytes) > MAX_RAW_UPLOAD_BYTES:
        scan, hint = fallback_scan_from_hint(filename_hint)
        return _finish(
            _pack(
            scan,
            "too_large",
            detail=(
                f"Image exceeds {MAX_RAW_UPLOAD_BYTES // (1024 * 1024)}MB raw — demo fallback"
                + (f" matched “{hint}”." if hint else " (no filename keyword; pick a sample or search).")
            ),
            detail_zh=(
                f"图片原始体积超过 {MAX_RAW_UPLOAD_BYTES // (1024 * 1024)}MB，已使用演示回退"
                + (f"（按文件名匹配到 “{hint}”）。" if hint else "（未识别文件名关键词，请改选样例或搜索）。")
            ),
            hint=hint,
            )
        )

    t_up = time.perf_counter()
    try:
        prepared_bytes, _mime = prepare_vision_image(image_bytes)
    except VisionLimitError:
        prepared_bytes = image_bytes
    except Exception:  # noqa: BLE001
        prepared_bytes = image_bytes
    upload_ms = (time.perf_counter() - t_up) * 1000.0
    cache_key = image_cache_key(prepared_bytes or image_bytes, mode="bottle")
    cached_payload = get_cached_scan(cache_key)
    if isinstance(cached_payload, dict) and cached_payload.get("scan"):
        cache_hit = True
        cached_scan = _scan_from_dict(cached_payload["scan"], "cache")
        cached_scan.source = "cache"
        return _finish(
            _pack(
                cached_scan,
                "cache",
                detail="Served from 24h in-memory scan cache (no Vision API call).",
                detail_zh="已命中 24 小时内存扫描缓存（未调用 Vision API）。",
            )
        )

    # Filename / prior OCR text: high-confidence catalog match skips Vision.
    hint_text = re.sub(r"[_\-.]+", " ", filename_hint or "").strip()
    if len(hint_text) >= 3 and not _hint_is_generic_filename(hint_text):
        t_cat = time.perf_counter()
        try:
            catalog_rows = load_catalog(DB_PATH)
        except Exception:  # noqa: BLE001
            catalog_rows = []
        hits, hint_conf = match_catalog_fast(hint_text, catalog_rows, top_k=3)
        catalog_ms += (time.perf_counter() - t_cat) * 1000.0
        conf_out = hint_conf
        if (
            hits
            and hint_conf >= FAST_MATCH_MIN_CONF
            and label_agrees_with_sku(hint_text, hits[0])
        ):
            locked = scan_from_candidate(
                {
                    "brand": hits[0].get("brand"),
                    "product_name": hits[0].get("product_name") or hits[0].get("title"),
                    "ingredient": hits[0].get("main_ingredient")
                    or ((hits[0].get("nutrients") or ["Supplement"])[0]),
                    "strength": hits[0].get("strength") or "",
                    "total_count": hits[0].get("total_count") or 60,
                    "score": hint_conf,
                    "tier": "aust_l" if hint_conf >= 0.98 else "keyword",
                },
                source="catalog",
            )
            set_cached_scan(cache_key, {"scan": scan_to_dict(locked), "status": "search"})
            return _finish(
                _pack(
                    locked,
                    "search",
                    detail="Catalog match confidence ≥ 0.75 — skipped Vision re-call.",
                    detail_zh="目录匹配置信度 ≥ 0.75，已跳过 Vision 重调用。",
                )
            )

    if use_vision:
        try:
            _stage("ocr")
            t_ocr = time.perf_counter()
            scan, status, en, zh, provider = analyze_bottle_image(
                image_bytes,
                mime=mime,
                session_id=session_id,
                lang=lang,
                filename_hint=filename_hint,
            )
            ocr_ms = (time.perf_counter() - t_ocr) * 1000.0
            if status == "cache":
                cache_hit = True
            if scan is not None:
                brand_l = (scan.brand or "").strip().lower()
                name_l = (scan.product_name or "").strip().lower()
                weak = brand_l in {"", "unknown"} and name_l in {"", "unknown", "supplement"}
                if weak:
                    # Prefer free-text / filename enrichment over a dead-end miss.
                    fb, hint = _catalog_safe_fallback(
                        filename_hint
                        or f"{scan.brand} {scan.product_name} {scan.main_ingredient}"
                    )
                    return _finish(_pack(
                        fb,
                        "partial" if fb.source in {"partial", "free_text"} else "fallback",
                        detail=(
                            f"{en} Partial label read — showing best-effort analysis"
                            + (f" using “{hint}”." if hint else ".")
                        ),
                        detail_zh=(
                            f"{zh} 标签信息不完整，已根据可读内容生成分析"
                            + (f"（参考 “{hint}”）。" if hint else "。")
                        ),
                        detail_ko=_ko_status_line(
                            "fallback",
                            hint,
                            extra="라벨이 불완전해 읽힌 범위로 분석을 생성했습니다.",
                        ),
                        hint=hint,
                        provider=provider,
                    ))
                return _finish(_pack(
                    scan,
                    status,
                    detail=en,
                    detail_zh=zh,
                    detail_ko=(
                        "Vision 인식에 성공했습니다."
                        if status == "vision"
                        else "로컬 스캔 캐시에서 불러왔습니다 (Vision 미호출)."
                        if status == "cache"
                        else _ko_status_line(status)
                    ),
                    provider=provider,
                ))
            # Vision miss — catalog / free-text only; never a default Omega-3 sample.
            fb, hint = _catalog_safe_fallback(filename_hint)
            busy_en = en or (
                "Scan server is temporarily busy. Please try again, or use search / a sample below."
            )
            busy_zh = zh or "扫描服务暂时繁忙。请重试，或改用下方搜索/样例。"
            fail_status = status if status in {
                "timeout",
                "quota_error",
                "http_error",
                "network_error",
                "auth_error",
                "sdk_error",
                "parse_error",
                "no_key",
            } else "fallback"
            return _finish(_pack(
                fb,
                fail_status,
                detail=busy_en,
                detail_zh=busy_zh,
                detail_ko=_ko_status_line(fail_status, hint),
                hint=hint,
                provider=provider,
            ))
        except VisionLimitError as err:
            code = "too_large" if err.code == "file_too_large" else err.code
            fb, hint = _catalog_safe_fallback(filename_hint)
            out_code = code if code in {"too_large", "session_limit", "daily_limit"} else "fallback"
            busy_en = (
                err.message
                if out_code in {"too_large", "session_limit", "daily_limit"}
                else "Scan server is temporarily busy. Please try again, or use search / a sample below."
            )
            busy_zh = (
                err.message
                if out_code in {"too_large", "session_limit", "daily_limit"}
                else "扫描服务暂时繁忙。请重试，或改用下方搜索/样例。"
            )
            return _finish(_pack(
                fb,
                out_code,
                detail=busy_en,
                detail_zh=busy_zh,
                detail_ko=_ko_status_line(out_code, hint),
                hint=hint,
            ))
        except Exception:  # noqa: BLE001
            fb, hint = _catalog_safe_fallback(filename_hint)
            return _finish(_pack(
                fb,
                "error",
                detail=(
                    "Scan server is temporarily busy. Please try again, or use search / a sample below."
                ),
                detail_zh="扫描服务暂时繁忙。请重试，或改用下方搜索/样例。",
                detail_ko=_ko_status_line("error", hint),
                hint=hint,
            ))

    # Vision skipped or no key — catalog / free-text, never a default sample SKU.
    fb, hint = _catalog_safe_fallback(filename_hint)
    if vision_keys_present():
        return _finish(_pack(
            fb,
            "fallback",
            detail=(
                "Vision call skipped. Demo"
                + (f" matched “{hint}” from filename/text." if hint else " placeholder — choose a sample or search below.")
            ),
            detail_zh=(
                "已跳过 Vision 调用。演示回退"
                + (f"按文件名/文本匹配 “{hint}”。" if hint else "占位结果，请在下方选择样例或搜索替换。")
            ),
            detail_ko=_ko_status_line("fallback", hint, extra="Vision 호출을 건너뛰었습니다."),
            hint=hint,
        ))
    return _finish(_pack(
        fb,
        "no_key",
        detail=(
            "No Vision API key recognized after loading .env. Demo"
            + (f" matched “{hint}” from filename/text." if hint else " placeholder — choose a sample or search below.")
        ),
        detail_zh=(
            "加载 .env 后仍未识别到 Vision API Key。已使用演示回退"
            + (f"（按文件名/文本匹配 “{hint}”）。" if hint else "，请在下方选择样例或搜索替换。")
        ),
        detail_ko=_ko_status_line("no_key", hint),
        hint=hint,
    ))


def sample_by_id(sample_id: str) -> BottleScan | None:
    for item in SAMPLE_BOTTLES:
        if item["id"] == sample_id:
            return item["scan"]
    return None


def search_catalog_scan(
    query: str,
    *,
    allow_free_text: bool = True,
) -> BottleScan | None:
    """Resolve a BottleScan from catalog / demo / free-text.

    When ``allow_free_text`` is True (default), a catalog miss still returns a
    synthetic scan built from the typed brand·ingredient·dose — never None for
    queries with ≥2 characters.
    """
    original = re.sub(r"\s+", " ", (query or "").strip())
    q = original.lower()
    if len(q) < 2:
        return None
    cached_q = cache_get_query(original)
    if isinstance(cached_q, dict):
        scan = _scan_from_dict(cached_q, str(cached_q.get("source") or "search"))
        scan.source = str(cached_q.get("source") or "search")
        return scan
    if isinstance(cached_q, BottleScan):
        return cached_q

    init_db(DB_PATH)
    tokens = [tok for tok in q.split() if len(tok) >= 2][:4] or [q]
    token_sql = " AND ".join(
        [
            "("
            "lower(coalesce(m.brand,'')) LIKE ? OR "
            "lower(coalesce(m.product_name,'')) LIKE ? OR "
            "lower(coalesce(d.raw_title,'')) LIKE ? OR "
            "lower(coalesce(m.main_ingredient,'')) LIKE ?"
            ")"
            for _ in tokens
        ]
    )
    params: list[str] = []
    for tok in tokens:
        like = f"%{tok}%"
        params.extend([like, like, like, like])
    # Keep Vitamin D / C / B12 distinct — the letter "d" alone is too short for LIKE.
    nutrient_clause = ""
    if re.search(r"vitamin\s*d|\bd3\b", q):
        nutrient_clause = (
            " AND (lower(coalesce(m.main_ingredient,'')) LIKE '%vitamin d%' "
            "OR lower(coalesce(m.product_name,'')) LIKE '%vitamin d%' "
            "OR lower(coalesce(d.raw_title,'')) LIKE '%vitamin d%' "
            "OR lower(coalesce(m.product_name,'')) LIKE '%d3%' "
            "OR lower(coalesce(d.raw_title,'')) LIKE '%d3%')"
        )
    elif re.search(r"vitamin\s*c\b|ascorbic", q):
        nutrient_clause = (
            " AND (lower(coalesce(m.main_ingredient,'')) LIKE '%vitamin c%' "
            "OR lower(coalesce(m.product_name,'')) LIKE '%vitamin c%' "
            "OR lower(coalesce(d.raw_title,'')) LIKE '%vitamin c%')"
        )
    elif re.search(r"b[\s\-]?12|cobalamin", q):
        nutrient_clause = (
            " AND (lower(coalesce(m.main_ingredient,'')) LIKE '%b12%' "
            "OR lower(coalesce(m.product_name,'')) LIKE '%b12%' "
            "OR lower(coalesce(d.raw_title,'')) LIKE '%b12%' "
            "OR lower(coalesce(m.main_ingredient,'')) LIKE '%b-12%')"
        )
    elif re.search(r"probiotic|lactobacillus|bifido|immune\s*defen[cs]e", q):
        nutrient_clause = (
            " AND (lower(coalesce(m.main_ingredient,'')) LIKE '%probiotic%' "
            "OR lower(coalesce(m.product_name,'')) LIKE '%probiotic%' "
            "OR lower(coalesce(d.raw_title,'')) LIKE '%probiotic%' "
            "OR lower(coalesce(m.product_name,'')) LIKE '%lactobacillus%' "
            "OR lower(coalesce(d.raw_title,'')) LIKE '%bifido%')"
        )
    with get_connection(DB_PATH) as conn:
        rows = conn.execute(
            f"""
            SELECT m.brand, m.product_name, m.main_ingredient, m.total_count, m.dose_amount, m.dose_unit,
                   d.raw_title
            FROM products_master m
            JOIN weekly_deals d ON d.product_id = m.product_id
            WHERE {token_sql}{nutrient_clause}
            ORDER BY d.sale_price ASC
            LIMIT 24
            """,
            params,
        ).fetchall()
    if rows:
        from scan_pipeline import extract_label_fields, match_au_catalog

        catalog_rows = [
            {
                "sku_id": f"search-{i}",
                "brand": r["brand"],
                "product_name": r["product_name"],
                "main_ingredient": r["main_ingredient"],
                "raw_title": r["raw_title"],
                "dose_amount": r["dose_amount"],
                "dose_unit": r["dose_unit"],
                "total_count": r["total_count"],
                "sale_price": 0,
            }
            for i, r in enumerate(rows)
        ]
        ranked = match_au_catalog(
            extract_label_fields(ocr_text=original, scan_name=original),
            catalog_rows,
            limit=3,
        )
        if ranked.best is not None:
            pick_i = int(str(ranked.best.sku_id).split("-")[-1])
            if 0 <= pick_i < len(rows):
                rows = [rows[pick_i]]
            else:
                rows = rows[:1]
        else:
            rows = rows[:1]
    if not rows:
        def _fuzzy() -> BottleScan | None:
            try:
                catalog = load_catalog(DB_PATH)
            except Exception:  # noqa: BLE001
                catalog = []
            outcome = fast_catalog_from_hint(original, catalog)
            if outcome.best is not None and outcome.best.score >= 0.62:
                return scan_from_candidate(outcome.best, source="search")
            return None

        fuzzy = run_with_timeout(_fuzzy, SEARCH_TIMEOUT_SEC, default=None)
        if isinstance(fuzzy, BottleScan):
            cache_put_query(original, scan_to_dict(fuzzy))
            return fuzzy
        # Soft match against demo bottles
        for item in SAMPLE_BOTTLES:
            scan = item["scan"]
            blob = f"{scan.brand} {scan.product_name} {scan.main_ingredient}".lower()
            if all(tok in blob for tok in q.split()[:3]):
                return scan
        if allow_free_text:
            return scan_from_free_text(original, source="free_text")
        return None
    row = rows[0]
    ingredient = row["main_ingredient"] or "Supplement"
    guide = _guide_for(str(ingredient))
    total = int(row["total_count"] or 60)
    strength = ""
    dose_amt = row["dose_amount"] if "dose_amount" in row.keys() else None
    dose_unit = row["dose_unit"] if "dose_unit" in row.keys() else None
    if dose_amt not in (None, "") and dose_unit:
        try:
            strength = f"{float(dose_amt):g}{str(dose_unit).strip()}"
        except (TypeError, ValueError):
            strength = f"{dose_amt}{dose_unit}".strip()
    found = BottleScan(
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
        who_ko=guide.get("who_ko") or "",
        dose_note_ko=guide.get("dose_ko") or "",
        source="search",
        strength=strength,
    )
    cache_put_query(original, scan_to_dict(found))
    return found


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
    allowed = {f.name for f in BottleScan.__dataclass_fields__.values()}
    cleaned = {k: v for k, v in data.items() if k in allowed}
    try:
        return BottleScan(**cleaned)
    except TypeError:
        return None
