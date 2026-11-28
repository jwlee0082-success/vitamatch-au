"""AI purchase-decision report helpers for scan + recommend flows (en / zh / ko)."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qsl, quote, urlencode, urlparse, urlunparse

from i18n import LANG_EN, LANG_KO, LANG_ZH
from recommend import (
    Recommendation,
    aliases_for_query,
    load_catalog,
    normalize_match_blob,
    normalize_token,
    product_match_blob,
    unit_price,
    _to_recommendation,
)

# Public API imported by app.py — keep in sync with `from purchase_report import …`.
__all__ = (
    "DEST_AU",
    "DEST_CN",
    "DEST_KR",
    "DESTINATIONS",
    "ScoreBadges",
    "SmartSaveRow",
    "SynergyPick",
    "aud_to_cny_rate",
    "basket_aud_total",
    "basket_bottle_count",
    "basket_savings_aud",
    "build_score_badges",
    "build_share_card_text",
    "build_verdict",
    "caution_text",
    "cn_luggage_limit_rmb",
    "cn_customs_gauge",
    "default_destination_for_lang",
    "duty_free_totals",
    "find_smart_saves",
    "peer_unit_prices",
    "resolve_share_app_url",
    "synergy_for",
    "whatsapp_share_url",
)

# Destination customs guides (soft consumer UX — not legal advice).
DEST_KR = "KR"
DEST_CN = "CN"
DEST_AU = "AU"
DESTINATIONS = (DEST_KR, DEST_CN, DEST_AU)
KR_BOTTLE_LIMIT = 6
CN_LUGGAGE_LIMIT_RMB = 5000.0
CN_PARCEL_LIMIT_RMB = 2000.0
DEFAULT_AUD_TO_CNY = 4.70

# ---------------------------------------------------------------------------
# Ingredient form → absorption grade
# ---------------------------------------------------------------------------
_FORM_PREMIUM = (
    "glycinate",
    "bisglycinate",
    "chelate",
    "chelated",
    "threonate",
    "methylcobalamin",
    "methylfolate",
    "liposomal",
    "triglyceride",
    "r-ala",
)
_FORM_GOOD = (
    "citrate",
    "malate",
    "picolinate",
    "gluconate",
    "ascorbate",
    "cholecalciferol",
    "d3",
    "omega-3",
    "epa",
    "dha",
)
_FORM_BUDGET = (
    "oxide",
    "carbonate",
    "sulfate",
    "sulphate",
    "chloride",
    "stearate",
)

# Synergy pairings: ingredient key → partner query + reason keys resolved in i18n via codes
SYNERGY_MAP: dict[str, dict[str, str]] = {
    "magnesium": {
        "partner": "vitamin d",
        "reason_en": "Vitamin D3 and magnesium work together for bone & muscle support — D needs Mg to activate.",
        "reason_zh": "维生素 D3 与镁协同支持骨骼与肌肉；镁有助于活化维生素 D。",
        "reason_ko": "비타민 D3와 마그네슘은 뼈·근육 케어에서 시너지 — D 활성화에 Mg가 필요합니다.",
    },
    "vitamin d": {
        "partner": "magnesium",
        "reason_en": "Pairing D3 with magnesium supports absorption pathways and everyday energy.",
        "reason_zh": "D3 搭配镁，有助于吸收路径与日常精力支持。",
        "reason_ko": "D3와 마그네슘을 함께 쓰면 흡수·일상 에너지 케어에 도움이 됩니다.",
    },
    "iron": {
        "partner": "vitamin c",
        "reason_en": "Vitamin C helps convert iron to a form the gut absorbs more readily.",
        "reason_zh": "维生素 C 有助于将铁转化为更易吸收的形式。",
        "reason_ko": "비타민 C는 철분을 장에서 더 잘 흡수되는 형태로 바꾸는 데 도움이 됩니다.",
    },
    "omega": {
        "partner": "vitamin d",
        "reason_en": "Omega-3 + D3 is a common heart & mood support pairing in AU routines.",
        "reason_zh": "Omega-3 与 D3 是澳洲常见的心脏与情绪支持组合。",
        "reason_ko": "오메가-3 + D3는 호주에서 흔한 심장·기분 케어 조합입니다.",
    },
    "vitamin c": {
        "partner": "zinc",
        "reason_en": "Vitamin C + zinc is a classic seasonal immune pairing.",
        "reason_zh": "维生素 C + 锌是经典的换季免疫组合。",
        "reason_ko": "비타민 C + 아연은 환절기 면역의 클래식 페어링입니다.",
    },
    "b12": {
        "partner": "folate",
        "reason_en": "B12 and folate support the same methylation / energy pathways.",
        "reason_zh": "B12 与叶酸共同支持甲基化与能量代谢路径。",
        "reason_ko": "B12와 엽산은 같은 메틸화·에너지 경로를 지원합니다.",
    },
    "zinc": {
        "partner": "vitamin c",
        "reason_en": "Zinc with vitamin C is a practical immune-support duo.",
        "reason_zh": "锌与维生素 C 组成实用的免疫支持搭档。",
        "reason_ko": "아연과 비타민 C는 실용적인 면역 케어 듀오입니다.",
    },
}

CAUTION_MAP: dict[str, dict[str, str]] = {
    "magnesium": {
        "en": "Leave 2 hours between magnesium and caffeine / green tea when possible. If you get stomach upset, take with food.",
        "zh": "尽量与咖啡因、绿茶间隔约 2 小时。若肠胃不适，请随餐立即服用。",
        "ko": "가능하면 카페인·녹차와 2시간 간격을 두세요. 위장 장애가 있으면 식후 바로 복용하세요.",
    },
    "iron": {
        "en": "Avoid tea/coffee within 1–2 hours of iron. Calcium can also reduce absorption — space them out. Seek clinician advice before high doses.",
        "zh": "补铁前后 1–2 小时避免茶/咖啡；钙也可能影响吸收，请错开。大剂量请遵医嘱。",
        "ko": "철분 복용 전후 1–2시간은 차·커피를 피하세요. 칼슘과도 간격을 두세요. 고용량은 전문의 상담 후.",
    },
    "vitamin d": {
        "en": "Best with a meal that contains some fat. Do not stack multiple high-dose D products without checking totals.",
        "zh": "建议随含脂肪餐服用。勿叠加多种高剂量 D 而不核对总量。",
        "ko": "지방이 있는 식사와 함께 복용하세요. 고용량 D 제품을 겹치지 말고 총량을 확인하세요.",
    },
    "omega": {
        "en": "Take with food to reduce fishy reflux. If on blood thinners, check with a clinician before high EPA/DHA doses.",
        "zh": "随餐服用可减少腥味反流。如正在服用抗凝药，高剂量前请咨询医生。",
        "ko": "식사와 함께 복용하면 비린 역류가 줄어듭니다. 항응고제 복용 중이면 고용량 전 상담하세요.",
    },
    "vitamin c": {
        "en": "High doses may loosen stools — split across the day if needed. Space from aluminium antacids.",
        "zh": "高剂量可能导致稀便，可分次服用。避免与铝制抗酸药同服。",
        "ko": "고용량은 묽은 변을 유발할 수 있어 나눠 드세요. 알루미늄 제산제와는 간격을 두세요.",
    },
    "b12": {
        "en": "Generally flexible with meals. If you take metformin or have absorption issues, ask a clinician about form (methylcobalamin).",
        "zh": "一般可随餐。服用二甲双胍或吸收不佳时，可咨询甲钴胺等形式。",
        "ko": "식사와 관계없이 복용 가능한 편입니다. 메트포르민·흡수 이슈가 있으면 메틸코발라민 등 형태를 상담하세요.",
    },
    "zinc": {
        "en": "Take away from calcium/iron when possible. Empty-stomach zinc can nauseate — use with food if sensitive.",
        "zh": "尽量与钙/铁错开。空腹锌易恶心，敏感者请随餐。",
        "ko": "가능하면 칼슘·철분과 간격을 두세요. 공복 아연은 메스가려울 수 있어 민감하면 식후 복용.",
    },
    "default": {
        "en": "Follow the label. If pregnant, on prescription meds, or managing a condition, confirm with a clinician first.",
        "zh": "请遵瓶身说明。孕期、处方药或慢性病管理中请先咨询医生。",
        "ko": "병 라벨을 따르세요. 임신·처방약·질환 관리 중이면 먼저 전문의와 확인하세요.",
    },
}

# Ingredients that often trigger extra China personal-import / quarantine scrutiny
_CN_CAUTION_INGREDIENTS = (
    "melatonin",
    "cbd",
    "hemp",
    "yohimbe",
    "ephedra",
    "dong quai",
)


@dataclass
class ScoreBadges:
    value_score: int
    absorption_code: str  # premium | good | budget | standard
    absorption_label: str
    customs_code: str  # safe | caution
    customs_label: str


def build_verdict(badges: ScoreBadges, lang: str) -> str:
    """One-line bold takeaway shown above the score badges."""
    score = badges.value_score
    form = badges.absorption_code
    customs = badges.customs_code
    if lang == LANG_ZH:
        if customs == "caution":
            return "单价有优势，但通关/入境需额外留意 — 先核对接法规再下单。"
        if score >= 85 and form == "premium":
            return "高性价比优选：单价出色，原料形态也属于高吸收档。"
        if score >= 80 and form in {"premium", "good"}:
            return "值得入手：性价比高，形态扎实，通关参考偏友好。"
        if score >= 75 and form == "budget":
            return "省钱入门首选：单价很香，形态偏基础但仍够日常用。"
        if score >= 70:
            return "综合表现不错：价格有竞争力，可按自身需求下单。"
        if form == "premium":
            return "原料形态更优，但单价不算最低 — 看重吸收率可选它。"
        return "先对比下方 Smart Save，再决定是否换更省的同成分款。"
    if lang == LANG_KO:
        if customs == "caution":
            return "단가는 매력적이지만 통관·반입 주의가 있어요 — 규정 확인 후 주문하세요."
        if score >= 85 and form == "premium":
            return "가성비 최우선 추천: 1회 단가가 뛰어나고 고흡수 원료 등급입니다."
        if score >= 80 and form in {"premium", "good"}:
            return "구매 추천: 가성비·원료 형태·통관 참고가 모두 무난합니다."
        if score >= 75 and form == "budget":
            return "절약형 입문 추천: 단가가 좋고, 형태는 기본형이지만 일상용으로 충분합니다."
        if score >= 70:
            return "종합 무난: 가격 경쟁력이 있으니 필요에 맞게 선택하세요."
        if form == "premium":
            return "원료 등급은 높지만 단가가 최저는 아님 — 흡수율을 중시하면 적합합니다."
        return "아래 Smart Save에서 더 저렴한 동일 성분 대안을 먼저 비교해 보세요."
    if customs == "caution":
        return "Solid unit price, but check KR/CN import rules before you buy."
    if score >= 85 and form == "premium":
        return "Top pick: excellent unit price with a high-absorption form."
    if score >= 80 and form in {"premium", "good"}:
        return "Worth buying — strong value, solid form, clearance-friendly."
    if score >= 75 and form == "budget":
        return "Best starter value — cheap per serve; form is basic but fine for daily use."
    if score >= 70:
        return "Competitive overall — a sensible buy if it matches your goals."
    if form == "premium":
        return "Better form grade, not the cheapest unit — choose it for absorption."
    return "Compare Smart Save alternatives below before you commit."


@dataclass
class SmartSaveRow:
    baseline: Recommendation
    alt: Recommendation
    baseline_unit: float
    alt_unit: float
    save_per_serve: float
    save_per_bottle: float


@dataclass
class SynergyPick:
    partner_query: str
    reason: str
    deal: Recommendation | None


def _ingredient_key(text: str | None) -> str:
    blob = normalize_token(text or "")
    for key in (
        "magnesium",
        "vitamin d",
        "omega",
        "iron",
        "vitamin c",
        "b12",
        "zinc",
        "folate",
    ):
        if key in blob:
            return key
    if "d3" in blob or "cholecalciferol" in blob:
        return "vitamin d"
    if "fish oil" in blob or "epa" in blob or "dha" in blob:
        return "omega"
    return "default"


def _lang_field(row: dict[str, str], lang: str, prefix: str = "") -> str:
    if lang == LANG_ZH:
        return row.get(f"{prefix}zh") or row.get("zh") or row.get("en") or ""
    if lang == LANG_KO:
        return row.get(f"{prefix}ko") or row.get("ko") or row.get("en") or ""
    return row.get(f"{prefix}en") or row.get("en") or ""


def detect_form_blob(*parts: str | None) -> str:
    return normalize_match_blob(" ".join(p for p in parts if p))


def absorption_grade(blob: str, lang: str) -> tuple[str, str]:
    """Return (code, localized label) from raw title / ingredient text."""
    b = blob or ""
    if any(k in b for k in _FORM_PREMIUM):
        code = "premium"
    elif any(k in b for k in _FORM_BUDGET):
        code = "budget"
    elif any(k in b for k in _FORM_GOOD):
        code = "good"
    else:
        code = "standard"
    labels = {
        "premium": {
            LANG_EN: "High-absorption premium",
            LANG_ZH: "高吸收·原料升级",
            LANG_KO: "고흡수 프리미엄",
        },
        "good": {
            LANG_EN: "Solid everyday form",
            LANG_ZH: "日常优质形态",
            LANG_KO: "일상 우수 형태",
        },
        "budget": {
            LANG_EN: "Value starter form",
            LANG_ZH: "性价比入门形态",
            LANG_KO: "가성비 입문용",
        },
        "standard": {
            LANG_EN: "Standard label form",
            LANG_ZH: "常规标注形态",
            LANG_KO: "표준 라벨 형태",
        },
    }
    return code, labels[code].get(lang, labels[code][LANG_EN])


def customs_status(ingredient: str | None, lang: str) -> tuple[str, str]:
    blob = normalize_token(ingredient or "")
    caution = any(x in blob for x in _CN_CAUTION_INGREDIENTS)
    if caution:
        labels = {
            LANG_EN: "Quarantine / import caution ⚠️",
            LANG_ZH: "检疫·入境注意 ⚠️",
            LANG_KO: "검역·반입 주의 ⚠️",
        }
        return "caution", labels.get(lang, labels[LANG_EN])
    labels = {
        LANG_EN: "Clearance-friendly ✓",
        LANG_ZH: "通关相对安全 ✓",
        LANG_KO: "통관 안전 ✓",
    }
    return "safe", labels.get(lang, labels[LANG_EN])


def compute_value_score(
    unit: float | None,
    peer_units: list[float],
) -> int:
    """Map unit price vs peers into 1–100 (lower unit price → higher score)."""
    if unit is None or unit <= 0:
        return 55
    peers = [p for p in peer_units if p and p > 0]
    if len(peers) < 2:
        # Soft heuristic vs common AU vitamin unit bands
        if unit <= 0.12:
            return 92
        if unit <= 0.2:
            return 80
        if unit <= 0.35:
            return 68
        if unit <= 0.55:
            return 55
        return 42
    cheaper = sum(1 for p in peers if p >= unit)
    pct = cheaper / len(peers)
    return int(max(25, min(98, round(35 + pct * 60))))


def build_score_badges(
    *,
    ingredient: str | None,
    raw_title: str | None,
    brand: str | None,
    product_name: str | None,
    unit: float | None,
    peer_units: list[float],
    lang: str,
) -> ScoreBadges:
    blob = detect_form_blob(raw_title, brand, product_name, ingredient)
    abs_code, abs_label = absorption_grade(blob, lang)
    # Premium forms get a small value-score uplift; oxide forms a small penalty.
    score = compute_value_score(unit, peer_units)
    if abs_code == "premium":
        score = min(98, score + 4)
    elif abs_code == "budget":
        score = max(28, score - 3)
    cust_code, cust_label = customs_status(ingredient, lang)
    return ScoreBadges(
        value_score=score,
        absorption_code=abs_code,
        absorption_label=abs_label,
        customs_code=cust_code,
        customs_label=cust_label,
    )


def caution_text(ingredient: str | None, lang: str) -> str:
    key = _ingredient_key(ingredient)
    row = CAUTION_MAP.get(key) or CAUTION_MAP["default"]
    if lang == LANG_ZH:
        return row["zh"]
    if lang == LANG_KO:
        return row["ko"]
    return row["en"]


def synergy_for(
    ingredient: str | None,
    lang: str,
    catalog: list[dict[str, Any]] | None = None,
    *,
    exclude_ids: set[str] | None = None,
) -> SynergyPick:
    key = _ingredient_key(ingredient)
    row = SYNERGY_MAP.get(key)
    if not row:
        # Generic fallback: vitamin C as a gentle pair
        reason = {
            LANG_EN: "A gentle vitamin C add-on pairs well with many everyday formulas.",
            LANG_ZH: "温和的维生素 C 常可与日常配方搭配。",
            LANG_KO: "순한 비타민 C는 많은 일상 포뮬러와 잘 맞습니다.",
        }.get(lang, "")
        partner = "vitamin c"
        reason_text = reason
    else:
        partner = row["partner"]
        if lang == LANG_ZH:
            reason_text = row["reason_zh"]
        elif lang == LANG_KO:
            reason_text = row["reason_ko"]
        else:
            reason_text = row["reason_en"]

    deal = None
    cat = catalog if catalog is not None else load_catalog()
    aliases = aliases_for_query(partner)
    exclude = exclude_ids or set()
    scored: list[tuple[float, dict[str, Any]]] = []
    for p in cat:
        if p["product_id"] in exclude:
            continue
        blob = product_match_blob(p)
        if not any(a and a in blob for a in aliases):
            # also try alias_in style via normalize
            if not any(normalize_token(a) in blob for a in aliases):
                continue
        up = p.get("unit_price") or 999
        scored.append((float(up), p))
    scored.sort(key=lambda x: x[0])
    if scored:
        deal = _to_recommendation(scored[0][1], 1.0, ["Synergy pairing deal"])
    return SynergyPick(partner_query=partner, reason=reason_text, deal=deal)


def _rec_unit(row: Recommendation) -> float | None:
    if row.unit_price and row.unit_price > 0:
        return float(row.unit_price)
    return None


def _soft_product_key(brand: str | None, name: str | None) -> str:
    """Collapse near-duplicate titles (e.g. 'Vitamin B12' vs 'Vitamin B12 each')."""
    blob = normalize_token(f"{brand or ''} {name or ''}")
    blob = re.sub(r"\beach\b", " ", blob)
    blob = re.sub(
        r"\b\d+\s*(?:tablets?|capsules?|softgels?|gummies?|pack|s)\b",
        " ",
        blob,
    )
    blob = re.sub(r"\s+", " ", blob).strip()
    return blob


_KIDS_AUDIENCE = re.compile(
    r"\b(baby|infant|kids?|children|child|toddler|paediatric|pediatric|"
    r"소아|유아|영아|어린이|儿童|婴儿|幼儿|宝宝)\b",
    re.I,
)
_LIQUID_FORM = re.compile(r"\b(liquid|drops?|syrup|oil|spray|액상|滴剂|液体)\b", re.I)


def _product_audience_blob(*parts: str | None) -> str:
    return " ".join(str(p or "") for p in parts)


def _is_kids_audience(*parts: str | None) -> bool:
    return bool(_KIDS_AUDIENCE.search(_product_audience_blob(*parts)))


def _is_liquid_form(*parts: str | None) -> bool:
    return bool(_LIQUID_FORM.search(_product_audience_blob(*parts)))


def _comparable_smart_save(
    baseline: Recommendation,
    product: dict[str, Any],
    *,
    base_unit: float,
    alt_unit: float,
) -> bool:
    """Reject audience/form mismatches and incomparable unit-price outliers."""
    base_parts = (
        baseline.brand,
        baseline.product_name,
        baseline.raw_title,
        baseline.main_ingredient,
    )
    alt_parts = (
        product.get("brand"),
        product.get("product_name"),
        product.get("raw_title"),
        product.get("main_ingredient"),
    )
    if _is_kids_audience(*base_parts) != _is_kids_audience(*alt_parts):
        return False
    if _is_liquid_form(*base_parts) != _is_liquid_form(*alt_parts):
        return False
    # Unit prices from drops vs tablets often differ by 50–100× — not a real save.
    ratio = alt_unit / base_unit if base_unit > 0 else 0.0
    if ratio < 0.20 or ratio >= 1.0:
        return False
    return True


def find_smart_saves(
    baseline: Recommendation,
    catalog: list[dict[str, Any]] | None = None,
    *,
    limit: int = 2,
) -> list[SmartSaveRow]:
    """Cheaper same-ingredient alternatives by unit price (deduped near-duplicates)."""
    cat = catalog if catalog is not None else load_catalog()
    base_unit = _rec_unit(baseline)
    if base_unit is None:
        return []
    ingredient = baseline.main_ingredient or baseline.product_name or ""
    aliases = aliases_for_query(ingredient) if ingredient else set()
    if not aliases and ingredient:
        aliases = {normalize_token(ingredient)}
    base_soft = _soft_product_key(baseline.brand, baseline.product_name)
    seen_ids: set[str] = {baseline.product_id}
    seen_soft: set[str] = {base_soft} if base_soft else set()
    candidates: list[tuple[float, dict[str, Any]]] = []
    for p in cat:
        pid = str(p.get("product_id") or "")
        if not pid or pid == baseline.product_id:
            continue
        blob = product_match_blob(p)
        if aliases and not any(normalize_token(a) in blob or a in blob for a in aliases):
            continue
        up = p.get("unit_price")
        if not up or up <= 0 or up >= base_unit:
            continue
        if not _comparable_smart_save(
            baseline, p, base_unit=base_unit, alt_unit=float(up)
        ):
            continue
        candidates.append((float(up), p))
    # Cheapest first, then soft-dedupe so near-clones (e.g. “… each”) collapse.
    candidates.sort(key=lambda x: (x[0], x[1].get("sale_price") or 0))

    out: list[SmartSaveRow] = []
    for up, p in candidates:
        pid = str(p.get("product_id") or "")
        if not pid:
            continue
        soft = _soft_product_key(p.get("brand"), p.get("product_name"))
        if pid in seen_ids or (soft and soft in seen_soft):
            continue
        seen_ids.add(pid)
        if soft:
            seen_soft.add(soft)
        try:
            alt = _to_recommendation(p, 1.0, ["Smart save alternative"])
        except (KeyError, TypeError, ValueError):
            continue
        alt_count = int(p.get("total_count") or 0) or 0
        # Prefer bottle saving on overlapping serve counts, capped vs retail delta.
        save_serve = base_unit - up
        serves = alt_count if alt_count > 0 else 60
        save_bottle = round(save_serve * min(serves, 90), 2)
        retail_delta = max(0.0, float(baseline.sale_price) - float(alt.sale_price))
        if save_bottle <= 0:
            save_bottle = round(retail_delta, 2)
        else:
            # Avoid absurd “save A$190” when unit definitions differ slightly.
            save_bottle = round(min(save_bottle, max(retail_delta * 2, retail_delta + 15.0)), 2)
        out.append(
            SmartSaveRow(
                baseline=baseline,
                alt=alt,
                baseline_unit=base_unit,
                alt_unit=up,
                save_per_serve=round(save_serve, 4),
                save_per_bottle=save_bottle,
            )
        )
        if len(out) >= limit:
            break
    return out


def peer_unit_prices(
    ingredient: str | None,
    catalog: list[dict[str, Any]] | None = None,
) -> list[float]:
    cat = catalog if catalog is not None else load_catalog()
    if not ingredient:
        return [float(p["unit_price"]) for p in cat if p.get("unit_price")]
    aliases = aliases_for_query(ingredient)
    units: list[float] = []
    for p in cat:
        blob = product_match_blob(p)
        if any(normalize_token(a) in blob or a in blob for a in aliases):
            up = p.get("unit_price")
            if up and up > 0:
                units.append(float(up))
    return units


def resolve_share_app_url(lang: str, *, public_url: str | None = None) -> tuple[str, bool]:
    """Return (url_or_note, has_public_url) with ?lang= for the current UI language."""
    raw = (public_url or "").strip() or (
        os.getenv("VITAMATCH_PUBLIC_URL")
        or os.getenv("PUBLIC_APP_URL")
        or os.getenv("STREAMLIT_APP_URL")
        or ""
    ).strip()
    code = (lang or "en").strip().lower()
    if code not in {"en", "zh", "ko"}:
        code = "en"
    if raw:
        if raw.startswith("//"):
            raw = "https:" + raw
        parts = urlparse(raw)
        q = dict(parse_qsl(parts.query, keep_blank_values=True))
        q["lang"] = code
        url = urlunparse(parts._replace(query=urlencode(q)))
        return url, True
    if code == "zh":
        return "在 VitaMatch AU 查看详情（语言：zh）· 打开应用后选 简体中文", False
    if code == "ko":
        return "VitaMatch AU에서 자세히 보기 (언어: ko) · 앱에서 한국어 선택", False
    return "Open VitaMatch AU for details (lang=en)", False


def build_share_card_text(
    *,
    brand: str,
    product_name: str,
    ingredient: str,
    dose: str,
    caution: str,
    duration: str,
    lang: str,
    benefit: str = "",
    app_url: str = "",
    has_public_url: bool = False,
) -> str:
    benefit_line = (benefit or "").strip()
    link_line = (app_url or "").strip()
    if lang == LANG_ZH:
        lines = [
            "【VitaMatch 复药提醒卡】",
            f"产品：{brand} · {product_name}",
            f"核心成分：{ingredient}",
        ]
        if benefit_line:
            lines.append(f"关键功效：{benefit_line}")
        lines.extend(
            [
                f"服用时间/方法：{dose}",
                f"一瓶可吃：{duration}" if duration else "一瓶可吃：见瓶身说明",
                f"注意：{caution}",
                "Scanned by VitaMatch AU",
            ]
        )
        if link_line:
            lines.append(
                f"应用链接：{link_line}"
                if has_public_url
                else f"应用：{link_line}"
            )
        lines.append("— 家人/朋友备忘（非医疗诊断）")
        return "\n".join(lines)
    if lang == LANG_KO:
        lines = [
            "[VitaMatch 복약 안내 카드]",
            f"제품: {brand} · {product_name}",
            f"핵심 성분: {ingredient}",
        ]
        if benefit_line:
            lines.append(f"핵심 효능: {benefit_line}")
        lines.extend(
            [
                f"복용 시간·방법: {dose}",
                f"한 병: {duration}" if duration else "한 병: 병 라벨 기준",
                f"주의: {caution}",
                "Scanned by VitaMatch AU",
            ]
        )
        if link_line:
            lines.append(
                f"앱 링크: {link_line}" if has_public_url else f"앱: {link_line}"
            )
        lines.append("— 가족·지인 전달용 메모 (의료 진단 아님)")
        return "\n".join(lines)
    lines = [
        "[VitaMatch Family Dosage Card]",
        f"Product: {brand} · {product_name}",
        f"Key ingredient: {ingredient}",
    ]
    if benefit_line:
        lines.append(f"Key benefit: {benefit_line}")
    lines.extend(
        [
            f"When / how to take: {dose}",
            f"Bottle lasts: {duration}" if duration else "Bottle lasts: see label",
            f"Watch out: {caution}",
            "Scanned by VitaMatch AU",
        ]
    )
    if link_line:
        lines.append(
            f"App: {link_line}" if has_public_url else f"App note: {link_line}"
        )
    lines.append("— A care note for family/friends (not a medical diagnosis)")
    return "\n".join(lines)


def whatsapp_share_url(text: str) -> str:
    """Build https://wa.me/?text=… for prefilled WhatsApp share."""
    return f"https://wa.me/?text={quote(text or '', safe='')}"


def default_destination_for_lang(lang: str) -> str:
    """Language → destination: ko→KR, zh→CN, en→AU."""
    if lang == LANG_KO:
        return DEST_KR
    if lang == LANG_ZH:
        return DEST_CN
    return DEST_AU


def aud_to_cny_rate() -> float:
    """AUD→CNY reference rate for CN luggage gauge (env override)."""
    raw = (os.getenv("AUD_TO_CNY") or "").strip()
    if raw:
        try:
            rate = float(raw)
            if rate > 0:
                return rate
        except ValueError:
            pass
    return DEFAULT_AUD_TO_CNY


def cn_luggage_limit_rmb() -> float:
    return CN_LUGGAGE_LIMIT_RMB


def basket_bottle_count(basket: list[dict[str, Any]] | None) -> int:
    used = 0
    for item in basket or []:
        try:
            used += max(0, int(item.get("qty") or 1))
        except (TypeError, ValueError):
            used += 1
    return used


def duty_free_totals(basket: list[dict[str, Any]]) -> tuple[int, int]:
    """KR guide: (used bottles, remaining vs 6-bottle soft cap)."""
    used = basket_bottle_count(basket)
    remaining = max(0, KR_BOTTLE_LIMIT - used)
    return used, remaining


def _item_sale_aud(item: dict[str, Any]) -> float:
    try:
        return max(0.0, float(item.get("sale_price") or 0.0))
    except (TypeError, ValueError):
        return 0.0


def _item_regular_aud(item: dict[str, Any]) -> float | None:
    raw = item.get("regular_price")
    if raw is None:
        return None
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return None
    return val if val > 0 else None


def basket_aud_total(basket: list[dict[str, Any]] | None) -> float:
    total = 0.0
    for item in basket or []:
        qty = 1
        try:
            qty = max(0, int(item.get("qty") or 1))
        except (TypeError, ValueError):
            qty = 1
        total += _item_sale_aud(item) * qty
    return round(total, 2)


def basket_savings_aud(basket: list[dict[str, Any]] | None) -> float:
    """Sum of (regular − sale) × qty when regular is higher (lowest-price save)."""
    saved = 0.0
    for item in basket or []:
        sale = _item_sale_aud(item)
        regular = _item_regular_aud(item)
        if regular is None or regular <= sale:
            continue
        try:
            qty = max(0, int(item.get("qty") or 1))
        except (TypeError, ValueError):
            qty = 1
        saved += (regular - sale) * qty
    return round(saved, 2)


def cn_customs_gauge(
    basket: list[dict[str, Any]] | None,
    *,
    rate: float | None = None,
) -> dict[str, Any]:
    """China personal-luggage ¥5,000 guide with AUD twin display."""
    fx = rate if rate and rate > 0 else aud_to_cny_rate()
    used_aud = basket_aud_total(basket)
    used_rmb = round(used_aud * fx, 0)
    limit_rmb = CN_LUGGAGE_LIMIT_RMB
    limit_aud = round(limit_rmb / fx, 2) if fx else 0.0
    pct = min(100, int(round(100 * used_rmb / limit_rmb))) if limit_rmb else 0
    return {
        "used_aud": used_aud,
        "used_rmb": used_rmb,
        "limit_rmb": limit_rmb,
        "limit_aud": limit_aud,
        "parcel_limit_rmb": CN_PARCEL_LIMIT_RMB,
        "rate": fx,
        "pct": pct,
        "over": used_rmb > limit_rmb,
        "left_rmb": max(0.0, limit_rmb - used_rmb),
    }


def infer_total_count_from_scan_or_rec(
    *,
    total_count: int | None = None,
    raw_title: str | None = None,
) -> int:
    if total_count and total_count > 0:
        return int(total_count)
    if raw_title:
        m = re.search(r"(\d+)\s*(?:tablets?|capsules?|softgels?|pack)", raw_title, re.I)
        if m:
            return int(m.group(1))
    return 0
