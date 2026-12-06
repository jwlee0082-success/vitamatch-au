"""Rule-based custom stack + action-guide builder for checkup / recommend results.

No LLM required. Picks 1–3 catalog SKUs from selected nutrients (or core
fallback B12 / Vitamin D / Magnesium) and generates concrete timing,
absorption, and GP/pharmacist checkpoint copy keyed to those products.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Sequence
from urllib.parse import quote_plus

from i18n import LANG_EN, LANG_KO, LANG_ZH
from recommend import (
    Recommendation,
    best_deal_for_nutrient,
    load_catalog,
    recommend_for_selected_nutrients,
)

# Always-available core picks when matching returns nothing.
CORE_FALLBACK_NUTRIENTS: tuple[str, ...] = (
    "Vitamin B12",
    "Vitamin D",
    "Magnesium",
)

# Morning / with food / evening timing by nutrient family.
_TIMING: dict[str, dict[str, str]] = {
    "iron": {
        "en": "Morning or mid-morning, away from tea/coffee. Pair with vitamin C food if tolerated.",
        "zh": "早晨或午前服用，避开茶/咖啡；可与富含维C的食物同服。",
        "ko": "아침·오전 복용, 차·커피와 간격. 가능하면 비타민 C 식품과 함께.",
    },
    "vitamin d": {
        "en": "With your largest meal that contains some fat (lunch or dinner).",
        "zh": "随含一定脂肪的正餐（午餐或晚餐）服用。",
        "ko": "지방이 있는 주식사(점심·저녁)와 함께 복용.",
    },
    "b12": {
        "en": "Morning with breakfast — flexible with or without food.",
        "zh": "早餐时服用即可，随餐或空腹均可。",
        "ko": "아침 식사와 함께 — 공복·식후 모두 가능.",
    },
    "magnesium": {
        "en": "Evening, 30–60 minutes before bed (or after dinner if stomach is sensitive).",
        "zh": "晚间、睡前 30–60 分钟（肠胃敏感可随晚餐）。",
        "ko": "저녁·취침 30–60분 전 (위장이 예민하면 식후).",
    },
    "omega": {
        "en": "With a meal to reduce fishy reflux — lunch or dinner.",
        "zh": "随餐服用以减轻反流（午餐或晚餐）。",
        "ko": "비린내·역류 줄이려면 식사와 함께 (점심·저녁).",
    },
    "zinc": {
        "en": "With food if empty-stomach zinc nauseates you; space from calcium/iron.",
        "zh": "空腹易恶心则随餐；与钙/铁错开。",
        "ko": "공복 메스꺼움 시 식후; 칼슘·철분과 간격.",
    },
    "vitamin c": {
        "en": "Morning or with meals; split high doses across the day if needed.",
        "zh": "早晨或随餐；高剂量可分次。",
        "ko": "아침 또는 식후; 고용량은 하루 나눠 복용.",
    },
    "chromium": {
        "en": "With a main meal — often breakfast or lunch — and keep caffeine spaced.",
        "zh": "随正餐（常为早餐或午餐）服用，并与咖啡因错开。",
        "ko": "주식사(아침·점심)와 함께, 카페인과 간격을 두세요.",
    },
    "default": {
        "en": "Follow the label: usually once daily with food unless noted otherwise.",
        "zh": "按标签：通常每日一次，除非另有说明否则建议随餐。",
        "ko": "라벨 기준 — 별도 안내 없으면 보통 하루 1회 식후.",
    },
}

_ABSORB: dict[str, dict[str, str]] = {
    "iron": {
        "en": "Tea, coffee, and calcium can block iron — leave 1–2 hours. Don’t stack two iron bottles.",
        "zh": "茶、咖啡、钙会妨碍铁吸收，间隔 1–2 小时；勿叠加两瓶铁剂。",
        "ko": "차·커피·칼슘이 철 흡수를 방해 — 1–2시간 간격. 철분제 중복 금지.",
    },
    "vitamin d": {
        "en": "Don’t stack multiple high-IU D products; magnesium helps activate D.",
        "zh": "勿叠加多种高 IU 的 D；镁有助于活化维生素 D。",
        "ko": "고 IU D 제품 중복 금지; 마그네슘이 D 활성화에 도움.",
    },
    "b12": {
        "en": "Skip extra B-complex if this B12 already covers your daily µg target.",
        "zh": "若本品已覆盖目标 µg，不必再叠复合 B 族。",
        "ko": "이 B12로 목표 µg을 채우면 추가 복합 B는 생략.",
    },
    "magnesium": {
        "en": "Space 2h from caffeine. Avoid doubling magnesium from multi + single bottle.",
        "zh": "与咖啡因间隔约 2 小时；避免复合维生素与单品镁重复。",
        "ko": "카페인과 약 2시간 간격. 복합제+단일 마그네슘 중복 주의.",
    },
    "omega": {
        "en": "One fish-oil / krill bottle is enough — don’t stack EPA/DHA totals blindly.",
        "zh": "鱼油/磷虾油一瓶即可，勿盲目叠加 EPA/DHA。",
        "ko": "피쉬오일·크릴 한 병이면 충분 — EPA/DHA 중복 합산 주의.",
    },
    "chromium": {
        "en": "Don’t stack chromium with multiple blood-sugar formulas — one product is enough.",
        "zh": "勿叠加多款含铬的血糖配方，一款即可。",
        "ko": "혈당 관련 크롬 제품을 여러 개 겹치지 마세요 — 한 제품이면 충분.",
    },
    "default": {
        "en": "Check labels so the same active isn’t repeated across multi + single SKUs.",
        "zh": "核对标签，避免复合与单品重复同一活性成分。",
        "ko": "복합제·단일제에 같은 성분이 겹치지 않는지 라벨 확인.",
    },
}

_GP: dict[str, dict[str, str]] = {
    "iron": {
        "en": "Ask your GP/pharmacist: “Is iron right for me given my labs / periods / pregnancy plans?”",
        "zh": "请问医生/药师：「结合化验/经期/备孕，补铁是否适合我？」",
        "ko": "의사·약사에게: “제 수치·생리·임신 계획상 철분 보충이 맞을까요?”",
    },
    "vitamin d": {
        "en": "Ask: “What daily IU makes sense for me, and should I recheck levels?”",
        "zh": "请问：「我适合每日多少 IU？是否需要复查水平？」",
        "ko": "질문 예: “하루 몇 IU가 맞을까요? 수치 재검사가 필요할까요?”",
    },
    "b12": {
        "en": "Ask: “I’m on metformin / have absorption issues — is methylcobalamin better?”",
        "zh": "请问：「我在服用二甲双胍/吸收不佳，甲钴胺是否更合适？」",
        "ko": "질문 예: “메트포르민·흡수 이슈가 있는데 메틸코발라민이 나을까요?”",
    },
    "magnesium": {
        "en": "Ask: “Any interaction with my blood pressure / sleep / thyroid meds?”",
        "zh": "请问：「与我的血压/睡眠/甲状腺药物是否有相互作用？」",
        "ko": "질문 예: “혈압·수면·갑상선약과 상호작용이 있을까요?”",
    },
    "omega": {
        "en": "Ask: “I’m on blood thinners — is this EPA/DHA dose OK?”",
        "zh": "请问：「我在服用抗凝药，这个 EPA/DHA 剂量可以吗？」",
        "ko": "질문 예: “항응고제 복용 중인데 이 EPA/DHA 용량이 괜찮을까요?”",
    },
    "chromium": {
        "en": "Ask: “Given my glucose notes, is chromium appropriate — and any diabetes-med interactions?”",
        "zh": "请问：「结合血糖相关备注，补铬是否合适？与降糖药有无相互作用？」",
        "ko": "질문 예: “혈당 관련 메모를 보면 크롬이 맞을까요? 당뇨약과 상호작용은요?”",
    },
    "default": {
        "en": "Ask your pharmacist to check interactions with any prescription you take daily.",
        "zh": "请药师核对你每日处方药与本组合是否有相互作用。",
        "ko": "매일 먹는 처방약과 이 조합의 상호작용을 약사에게 확인하세요.",
    },
}


def _lang_key(lang: str) -> str:
    if lang == LANG_ZH:
        return "zh"
    if lang == LANG_KO:
        return "ko"
    return "en"


def routine_lines_for(ingredient: str | None, lang: str = LANG_EN) -> dict[str, str]:
    """Timing / absorption / GP one-liners for a single nutrient label."""
    family = nutrient_family(ingredient)
    return {
        "timing": _pick(_TIMING, family, lang),
        "absorb": _pick(_ABSORB, family, lang),
        "gp": _pick(_GP, family, lang),
        "family": family,
    }


def nutrient_family(label: str | None) -> str:
    key = "".join(ch for ch in (label or "").lower() if ch.isalnum())
    if any(k in key for k in ("iron", "ferritin", "ferrous")):
        return "iron"
    if any(k in key for k in ("vitamind", "vitd", "d3")):
        return "vitamin d"
    if any(k in key for k in ("b12", "cobalamin", "vitaminb12")):
        return "b12"
    if "magnesium" in key or key == "mg":
        return "magnesium"
    if "omega" in key or "fishoil" in key or "krill" in key:
        return "omega"
    if "zinc" in key:
        return "zinc"
    if "vitaminc" in key or key in {"c", "ascorbic"}:
        return "vitamin c"
    if "chromium" in key or key == "cr":
        return "chromium"
    if any(k in key for k in ("niacin", "b3", "nicotinic")):
        return "b12"  # B-family timing/absorb guidance
    return "default"


def _pick(table: dict[str, dict[str, str]], family: str, lang: str) -> str:
    lk = _lang_key(lang)
    row = table.get(family) or table["default"]
    return row.get(lk) or row.get("en") or ""


@dataclass(frozen=True)
class ActionGuideBlock:
    title: str
    body: str


@dataclass(frozen=True)
class StackPlan:
    nutrients: list[str]
    used_fallback: bool
    items: list[tuple[str, Recommendation]]  # (nutrient_label, sku)

    @property
    def products(self) -> list[Recommendation]:
        return [rec for _, rec in self.items]

    def estimated_total_aud(self) -> float | None:
        total = 0.0
        any_price = False
        for rec in self.products:
            if rec.sale_price and float(rec.sale_price) > 0:
                total += float(rec.sale_price)
                any_price = True
        return round(total, 2) if any_price else None


def normalize_nutrient_labels(labels: Sequence[str] | None) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for raw in labels or []:
        label = " ".join(str(raw or "").split()).strip()
        if not label:
            continue
        key = label.casefold()
        if key in seen:
            continue
        seen.add(key)
        out.append(label)
    return out


def _live_search_recommendation(label: str) -> Recommendation:
    """Always-visible compare card when catalog has no SKU for this nutrient."""
    q = quote_plus(label or "vitamin")
    slug = re.sub(r"[^a-z0-9]+", "-", (label or "nutrient").casefold()).strip("-") or "nutrient"
    return Recommendation(
        product_id=f"live-search:{slug}",
        brand="AU catalog",
        product_name=f"{label} — compare live deals",
        main_ingredient=label,
        health_tags=label,
        best_retailer="Chemist Warehouse",
        sale_price=0.0,
        regular_price=None,
        discount_pct=None,
        unit_price=None,
        product_url=f"https://www.chemistwarehouse.com.au/search?searchtext={q}",
        image_url=None,
        score=15.0,
        reason="No locked SKU — open live search to confirm current price",
        price_verified=False,
        offline_retailer="Chemist Warehouse",
        offline_product_url=f"https://www.chemistwarehouse.com.au/search?searchtext={q}",
    )


def build_stack_plan(
    nutrient_labels: Sequence[str] | None,
    *,
    catalog: list[dict[str, Any]] | None = None,
    max_items: int = 3,
    max_price: float | None = 80.0,
) -> StackPlan:
    """Pick up to ``max_items`` SKUs; always return cards (catalog or live-search)."""
    products = catalog if catalog is not None else load_catalog()
    labels = normalize_nutrient_labels(nutrient_labels)
    used_fallback = False

    def _resolve(cands: list[str]) -> list[tuple[str, Recommendation]]:
        if not cands:
            return []
        try:
            per, _rows = recommend_for_selected_nutrients(
                cands,
                nutrient_labels=cands,
                max_price=max_price,
                retailer=None,
                limit=max(max_items, len(cands)),
                catalog=products,
            )
        except Exception:  # noqa: BLE001
            per = []
        items: list[tuple[str, Recommendation]] = []
        seen: set[str] = set()
        for label, rec in per:
            if rec.product_id in seen:
                continue
            seen.add(rec.product_id)
            items.append((label, rec))
            if len(items) >= max_items:
                break
        # Per-nutrient miss → try best_deal individually.
        if len(items) < min(max_items, len(cands)):
            have = {lab.casefold() for lab, _ in items}
            for label in cands:
                if label.casefold() in have:
                    continue
                try:
                    best = best_deal_for_nutrient(
                        label, max_price=max_price, catalog=products
                    )
                except Exception:  # noqa: BLE001
                    best = None
                if best is None or best.product_id in seen:
                    continue
                seen.add(best.product_id)
                items.append((label, best))
                if len(items) >= max_items:
                    break
        return items

    primary = labels[:max_items] if labels else list(CORE_FALLBACK_NUTRIENTS)[:max_items]
    items = _resolve(primary if labels else primary)
    # Keep the user's selected nutrient labels; fill misses with live-search cards
    # so Omega-3 / Chromium / Niacin still show actionable compare CTAs.
    if not labels:
        used_fallback = True
        labels = list(CORE_FALLBACK_NUTRIENTS)[:max_items]
        if not items:
            items = _resolve(labels)

    target_labels = (labels or list(CORE_FALLBACK_NUTRIENTS))[:max_items]
    have = {lab.casefold() for lab, _ in items}
    seen_ids = {rec.product_id for _, rec in items}
    for label in target_labels:
        if len(items) >= max_items:
            break
        if label.casefold() in have:
            continue
        used_fallback = True
        stub = _live_search_recommendation(label)
        if stub.product_id in seen_ids:
            continue
        items.append((label, stub))
        have.add(label.casefold())
        seen_ids.add(stub.product_id)

    if not items:
        used_fallback = True
        labels = list(CORE_FALLBACK_NUTRIENTS)[:max_items]
        items = [(lab, _live_search_recommendation(lab)) for lab in labels]

    return StackPlan(
        nutrients=target_labels if target_labels else list(CORE_FALLBACK_NUTRIENTS)[:max_items],
        used_fallback=used_fallback,
        items=items[:max_items],
    )


def build_action_guide(
    stack: StackPlan,
    *,
    lang: str = LANG_EN,
) -> list[ActionGuideBlock]:
    """Concrete timing / absorption / GP blocks from the chosen SKUs."""
    families = [
        nutrient_family(lab or rec.main_ingredient)
        for lab, rec in stack.items
    ] or ["default"]
    # Prefer first product's family for primary timing; merge unique absorb notes.
    primary = families[0]
    product_bits: list[str] = []
    for lab, rec in stack.items[:3]:
        pack = ""
        count = getattr(rec, "unit_count", None) or getattr(rec, "total_count", None)
        if count:
            pack = f" · {int(count)} ct" if lang == LANG_EN else f" · {int(count)}"
        product_bits.append(f"{rec.brand} {rec.product_name}{pack}".strip())

    lk = _lang_key(lang)
    if lk == "zh":
        titles = ("服用时间与进餐", "重复与注意", "医生/药师确认")
        timing_lead = "根据你的组合："
        absorb_lead = "重点避免："
        empty_products = "核心推荐（B12 / 维生素 D / 镁）"
    elif lk == "ko":
        titles = ("복용 시간대·식사", "중복·주의 포인트", "GP / 약사 체크")
        timing_lead = "추천 조합 기준: "
        absorb_lead = "핵심 주의: "
        empty_products = "핵심 추천 (B12 / 비타민 D / 마그네슘)"
    else:
        titles = (
            "Timing & meals",
            "Overlap & watch-outs",
            "GP / pharmacist check",
        )
        timing_lead = "For your stack: "
        absorb_lead = "Watch: "
        empty_products = "Core picks (B12 / Vitamin D / Magnesium)"

    names = ", ".join(product_bits) if product_bits else empty_products
    timing_lines = [_pick(_TIMING, fam, lang) for fam in dict.fromkeys(families)]
    absorb_lines = [_pick(_ABSORB, fam, lang) for fam in dict.fromkeys(families)]
    gp_lines = [_pick(_GP, fam, lang) for fam in dict.fromkeys(families)][:2]

    timing_body = f"{timing_lead}{names}. " + " ".join(timing_lines[:2])
    absorb_body = absorb_lead + " ".join(absorb_lines[:2])
    gp_body = " ".join(gp_lines)

    # Touch primary so unused-var lints stay quiet in some checkers.
    _ = primary

    return [
        ActionGuideBlock(titles[0], timing_body),
        ActionGuideBlock(titles[1], absorb_body),
        ActionGuideBlock(titles[2], gp_body),
    ]
