"""Rule-based custom stack + action-guide builder for checkup / recommend results.

No LLM required. Picks 1–3 catalog SKUs from selected nutrients (or core
fallback B12 / Vitamin D / Magnesium) and generates concrete timing,
absorption, and GP/pharmacist checkpoint copy keyed to those products.
"""

from __future__ import annotations

import html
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
        "en": "One fish-oil / krill bottle is enough — don’t stack EPA/DHA with a multi that already lists omega-3. Flag blood-thinner or high-dose aspirin use with your pharmacist.",
        "zh": "鱼油/磷虾油一瓶即可；勿与已含 omega-3 的复合剂叠 EPA/DHA。服用抗凝药或高剂量阿司匹林时请告知药师。",
        "ko": "피쉬오일·크릴 한 병이면 충분 — 이미 오메가-3가 든 멀티와 중복 합산 금지. 항응고제·고용량 아스피린은 약사에게 알리세요.",
    },
    "zinc": {
        "en": "Don’t double zinc from a multi + separate zinc. Space from high-dose iron/calcium; long high doses need a pharmacist check.",
        "zh": "勿把复合维生素与单独锌叠加；与高剂量铁/钙错开；长期高剂量请药师确认。",
        "ko": "멀티+아연 단일제 중복 금지. 고용량 철·칼슘과 간격; 고용량 장기 복용은 약사 확인.",
    },
    "chromium": {
        "en": "Don’t stack chromium with multiple blood-sugar formulas — one product is enough. Tell your pharmacist if you use diabetes medicines.",
        "zh": "勿叠加多款含铬的血糖配方，一款即可；如用降糖药请告知药师。",
        "ko": "혈당 관련 크롬 제품을 여러 개 겹치지 마세요 — 한 제품이면 충분. 당뇨약 복용 시 약사에게 알리세요.",
    },
    "default": {
        "en": "Check labels so the same active isn’t repeated across multi + single SKUs, and ask about prescription interactions.",
        "zh": "核对标签，避免复合与单品重复同一活性成分，并确认处方药相互作用。",
        "ko": "복합제·단일제에 같은 성분이 겹치지 않는지 라벨 확인, 처방약 상호작용도 문의하세요.",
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
    "zinc": {
        "en": "Ask: “Any overlap with my multi, and is this elemental zinc dose OK long-term?”",
        "zh": "请问：「与复合维生素是否重叠？长期这个元素锌剂量可以吗？」",
        "ko": "질문 예: “멀티와 중복되나요? 이 원소 아연 용량을 오래 써도 될까요?”",
    },
    "default": {
        "en": "Ask your pharmacist to check interactions with any prescription you take daily.",
        "zh": "请药师核对你每日处方药与本组合是否有相互作用。",
        "ko": "매일 먹는 처방약과 이 조합의 상호작용을 약사에게 확인하세요.",
    },
}

# Paid-depth profiles: role + AU label compare, timing why, overlap watch-outs.
_ROLE: dict[str, dict[str, str]] = {
    "omega": {
        "en": "Supports everyday heart/brain nutrition conversations. On AU labels check AUST L, EPA+DHA mg per capsule, and pack count (e.g. 200s) — not just “fish oil” in the title.",
        "zh": "常作为心脑营养选购参考。澳洲标签核对 AUST L、每粒 EPA+DHA 毫克与瓶装粒数，不只看品名含 fish oil。",
        "ko": "심장·뇌 영양 쇼핑 참고. AU 라벨에서 AUST L, 캡슐당 EPA+DHA mg, 병 입수를 확인하세요.",
    },
    "vitamin d": {
        "en": "Used when panels sit low-side for D. Compare AUST L and IU (or µg) per serve — 1000 IU is a common AU bottle strength.",
        "zh": "D 偏低侧时常比较。核对 AUST L 与每份 IU（或 µg），澳洲常见 1000 IU。",
        "ko": "D가 낮아 보일 때 비교. AUST L과 1회 IU(또는 µg) 확인 — AU는 1000 IU가 흔합니다.",
    },
    "b12": {
        "en": "Energy/metabolism shopping cue. Prefer clear µg per tablet and form (cyano vs methyl); check AUST L on the pack.",
        "zh": "能量代谢选购线索。看清每片 µg 与剂型（氰钴/甲钴），并核对 AUST L。",
        "ko": "에너지·대사 쇼핑 단서. 정당 µg와 제형(시아노/메틸), AUST L을 확인하세요.",
    },
    "magnesium": {
        "en": "Sleep/muscle comfort comparisons. Check elemental magnesium mg and salt form (glycinate, citrate) plus AUST L.",
        "zh": "睡眠/肌肉舒适度比较。看元素镁毫克与盐型（甘氨酸/柠檬酸）及 AUST L。",
        "ko": "수면·근육 편안함 비교. 원소 마그네슘 mg과 염 형태(글리시네이트 등), AUST L 확인.",
    },
    "iron": {
        "en": "When iron/ferritin sits low-side. Compare elemental iron mg and form; AUST L packs list iron clearly — avoid stacking two iron SKUs.",
        "zh": "铁/铁蛋白偏低侧时比较。看元素铁毫克与剂型；AUST L 包装会标明铁含量，勿叠两瓶铁剂。",
        "ko": "철·페리틴이 낮아 보일 때. 원소 철 mg·제형 비교, AUST L 확인 — 철분제 중복 금지.",
    },
    "zinc": {
        "en": "Immune/skin nutrition compare. Check elemental zinc mg on the AU label and AUST L; space from high-dose calcium/iron.",
        "zh": "免疫/皮肤营养比较。看元素锌毫克与 AUST L；与高剂量钙/铁错开。",
        "ko": "면역·피부 영양 비교. 원소 아연 mg과 AUST L 확인, 고용량 칼슘·철과 간격.",
    },
    "chromium": {
        "en": "Metabolic/glucose shopping cue. Compare chromium µg (often picolinate) and AUST L — one product is usually enough.",
        "zh": "代谢/血糖选购线索。比较铬 µg（多为吡啶甲酸铬）与 AUST L，通常一款即可。",
        "ko": "대사·혈당 쇼핑 단서. 크롬 µg(피콜리네이트 등)와 AUST L 비교 — 보통 한 제품이면 충분.",
    },
    "default": {
        "en": "Use as general nutrition shopping context. On AU packs compare AUST L, active strength per serve, and capsule/tablet count.",
        "zh": "一般营养选购参考。澳洲包装比较 AUST L、单份有效含量与粒数。",
        "ko": "일반 영양 쇼핑 참고. AU 포장에서 AUST L, 1회 함량, 입수를 비교하세요.",
    },
}

_TIMING_WHY: dict[str, dict[str, str]] = {
    "omega": {
        "en": "Take with a meal (lunch/dinner): fat in food helps absorption and cuts fishy reflux.",
        "zh": "随正餐（午/晚）：食物脂肪助吸收，并减轻反流腥味。",
        "ko": "식사와 함께(점심·저녁): 지방이 흡수를 돕고 비린 역류를 줄입니다.",
    },
    "vitamin d": {
        "en": "With your largest fat-containing meal — D is fat-soluble, so absorption rises with food.",
        "zh": "随含脂肪的正餐——维生素 D 脂溶，随餐吸收更好。",
        "ko": "지방 있는 주식사와 함께 — D는 지용성이라 식후 흡수가 좋습니다.",
    },
    "b12": {
        "en": "Morning with breakfast is fine; food is optional but helps habit and stomach comfort.",
        "zh": "早餐服用即可；可随餐，便于习惯与肠胃舒适。",
        "ko": "아침 식사와 함께 — 공복도 가능하지만 습관·위장 편안함엔 식후가 낫습니다.",
    },
    "magnesium": {
        "en": "Evening after dinner or before bed — many people use it for wind-down; food softens stomach load.",
        "zh": "晚间餐后或睡前——便于放松；随餐减轻肠胃负担。",
        "ko": "저녁 식후·취침 전 — 이완 루틴에 많이 쓰이며 식후가 위에 덜 부담입니다.",
    },
    "iron": {
        "en": "Morning away from tea/coffee; vitamin C food can help uptake. Empty stomach absorbs more but may upset.",
        "zh": "早晨避开茶/咖啡；维C食物可助吸收。空腹吸收更好但易不适。",
        "ko": "아침, 차·커피와 간격; 비타민 C 식품이 흡수에 도움. 공복 흡수는 높지만 속이 불편할 수 있습니다.",
    },
    "zinc": {
        "en": "With food if zinc nauseates you on empty stomach; leave a gap from calcium/iron.",
        "zh": "空腹易恶心则随餐；与钙/铁间隔。",
        "ko": "공복 메스꺼움이면 식후; 칼슘·철분과 간격을 두세요.",
    },
    "chromium": {
        "en": "With a main meal (breakfast/lunch) and keep caffeine spaced for steadier comfort.",
        "zh": "随正餐（早/午），并与咖啡因错开更舒适。",
        "ko": "주식사(아침·점심)와 함께, 카페인과 간격을 두면 더 편합니다.",
    },
    "default": {
        "en": "Usually once daily with food unless the AU label says otherwise — food improves tolerance.",
        "zh": "除非标签另有说明，通常每日一次随餐，减轻肠胃不适。",
        "ko": "라벨에 다른 안내가 없으면 하루 1회 식후 — 위장 부담을 줄입니다.",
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
    if any(
        k in key
        for k in ("chromium", "bloodsugar", "glucose", "metabolic", "glycaemic", "glycemic")
    ) or key == "cr":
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


_JUNK_SKU = re.compile(
    r"\b(bites?|gummies?|gummy|serum|cream|lotion|shampoo|toothpaste|"
    r"ashwagandha|barrier|milky|candy|chocolate|soft\s*gel\s*bites)\b",
    re.I,
)

# Prefer pharmacy-style oral supplements when expanding stack queries.
_STACK_QUERY_EXPAND: dict[str, tuple[str, ...]] = {
    # Prefer specific AU bottles before generic "Fish Oil" (junk cheapest hits).
    "omega-3": (
        "Odourless Fish Oil",
        "Krill Oil",
        "Omega-3",
        "Fish Oil 1000",
    ),
    "omega3": ("Odourless Fish Oil", "Krill Oil", "Omega-3"),
    "omega": ("Odourless Fish Oil", "Krill Oil", "Omega-3"),
    "niacin": ("Vitamin B3", "Niacin", "Vitamin B Complex"),
    "vitamin b3": ("Vitamin B3", "Niacin"),
    "b3": ("Vitamin B3", "Niacin"),
    "chromium": ("Chromium", "Chromium Picolinate"),
    "bloodsugar": ("Chromium", "Chromium Picolinate"),
    "bloodsugarsupport": ("Chromium", "Chromium Picolinate"),
    "vitamin d": ("Vitamin D3", "Vitamin D", "Vitamin D 1000"),
    "magnesium": ("Magnesium", "Ultiboost Magnesium"),
    "iron": ("Iron", "Ultiboost Iron", "Ferrous"),
    "zinc": ("Zinc", "High Strength Zinc"),
    "vitamin b12": ("Vitamin B12", "B12"),
    "b12": ("Vitamin B12", "B12"),
}

_CURATED_AU_PICKS: dict[str, dict[str, str]] = {
    "omega-3": {
        "brand": "Blackmores",
        "product_name": "Odourless Fish Oil Omega-3 Capsules",
        "ingredient": "Omega-3",
        "strength": "1000 mg",
        "search": "Blackmores Odourless Fish Oil Omega-3",
    },
    "chromium": {
        "brand": "Nature's Own",
        "product_name": "Chromium 400µg",
        "ingredient": "Chromium",
        "strength": "400 µg",
        "search": "Chromium picolinate",
    },
    "niacin": {
        "brand": "Nature's Own",
        "product_name": "Vitamin B3",
        "ingredient": "Niacin",
        "strength": "",
        "search": "Nature's Own Vitamin B3",
    },
    "vitamin d": {
        "brand": "Blackmores",
        "product_name": "Vitamin D3",
        "ingredient": "Vitamin D",
        "strength": "1000 IU",
        "search": "Blackmores Vitamin D3",
    },
    "magnesium": {
        "brand": "Swisse",
        "product_name": "Ultiboost Magnesium",
        "ingredient": "Magnesium",
        "strength": "",
        "search": "Swisse Ultiboost Magnesium",
    },
    "vitamin b12": {
        "brand": "Nature's Own",
        "product_name": "Vitamin B12",
        "ingredient": "Vitamin B12",
        "strength": "",
        "search": "Nature's Own Vitamin B12",
    },
    "iron": {
        "brand": "Swisse",
        "product_name": "Ultiboost Iron",
        "ingredient": "Iron",
        "strength": "",
        "search": "Swisse Ultiboost Iron",
    },
    "zinc": {
        "brand": "Wagner",
        "product_name": "High Strength Zinc",
        "ingredient": "Zinc",
        "strength": "",
        "search": "Wagner High Strength Zinc",
    },
}


def _stack_family_key(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (label or "").casefold())


def _stack_curated_key(label: str) -> str:
    """Map UI labels (incl. Blood Sugar Support) onto curated AU pick keys."""
    key = _stack_family_key(label)
    # More specific families first — never let a vague substring collapse to omega-3.
    if "vitamind" in key or key in {"d3", "vitd"}:
        return "vitamin d"
    if "b12" in key or "cobalamin" in key:
        return "vitamin b12"
    if "magnesium" in key:
        return "magnesium"
    if "iron" in key or "ferritin" in key or "ferrous" in key:
        return "iron"
    if "zinc" in key:
        return "zinc"
    if key in {"b3", "vitaminb3", "niacin"}:
        return "niacin"
    if any(k in key for k in ("chromium", "bloodsugar", "glucose", "metabolic")):
        return "chromium"
    if "omega" in key or "fishoil" in key or "krill" in key:
        return "omega-3"
    return key


def _queries_for_stack_label(label: str) -> list[str]:
    key = _stack_curated_key(label)
    expanded = _STACK_QUERY_EXPAND.get(key) or _STACK_QUERY_EXPAND.get(label.casefold())
    out = list(expanded) if expanded else []
    # Prefer catalog queries for the nutrient family, not long UI labels.
    if key == "chromium" and "Chromium" not in out:
        out = ["Chromium", "Chromium Picolinate", *out]
    if label and label not in out and key not in {
        "chromium",
        "omega-3",
        "niacin",
        "vitamin d",
        "magnesium",
        "vitamin b12",
    }:
        out.insert(0, label)
    return out or [label or "Vitamin D"]


def _is_credible_stack_sku(rec: Recommendation, nutrient_label: str) -> bool:
    """Reject snacks/topicals and cross-nutrient mismatches (e.g. fish oil for Vitamin D)."""
    blob = f"{rec.brand or ''} {rec.product_name or ''} {rec.main_ingredient or ''}"
    blob_l = blob.casefold()
    if _JUNK_SKU.search(blob):
        return False
    # Avoid tiny novelty prices that are almost never real AU bottles.
    try:
        price = float(rec.sale_price or 0)
    except (TypeError, ValueError):
        price = 0.0
    if 0 < price < 8:
        # Allow only when name clearly matches a known supplement form.
        if not re.search(r"\b(oil|capsule|tablet|softgel|magnesium|iron|vitamin)\b", blob, re.I):
            return False
    fam = nutrient_family(nutrient_label)
    rec_fam = nutrient_family(
        f"{rec.main_ingredient or ''} {rec.product_name or ''} {rec.brand or ''}"
    )
    # Fish-oil bottles must not win Vitamin D / Iron / Magnesium / B12 slots.
    fishy = any(
        k in blob_l
        for k in ("fish oil", "odourless", "krill", "omega-3", "omega 3", "omega3")
    )
    if fam != "omega" and fishy:
        return False
    if (
        fam not in {"default", "omega"}
        and rec_fam not in {"default", fam}
    ):
        return False
    ing = (rec.main_ingredient or "").casefold()
    name = (rec.product_name or "").casefold()
    if fam == "omega":
        if not any(k in f"{ing} {name}" for k in ("omega", "fish oil", "krill", "epa")):
            # Lone "dha" candy hits are not credible Omega-3 bottles.
            if "dha" in f"{ing} {name}" and "fish" not in f"{ing} {name}":
                return False
            return False
    return True


def _full_product_title(brand: str, product_name: str) -> str:
    """Join brand + product without duplicating or mid-cutting the title."""
    b = re.sub(r"\s+", " ", (brand or "").strip())
    n = re.sub(r"\s+", " ", (product_name or "").strip())
    # Drop dangling hyphen/ellipsis from catalog or CSS mid-cuts.
    n = re.sub(r"[\s.…]+$", "", n)
    n = re.sub(r"[-–—]\s*$", "", n).strip()
    if not b:
        return n
    if not n:
        return b
    if n.casefold().startswith(b.casefold()):
        return n
    return f"{b} {n}".strip()


def _looks_truncated_title(text: str) -> bool:
    raw = (text or "").strip()
    if not raw:
        return True
    if raw.endswith(("-", "–", "—", "…", "...")):
        return True
    # Mid-cut like "… Fish Oil Omega-" (ends mid-token).
    if re.search(r"(?i)\bomega-$", raw):
        return True
    return False


def _display_brand_and_title(
    rec: Recommendation,
    nlabel: str,
) -> tuple[str, str]:
    """Prefer complete titles — repair truncated catalog fragments via curated AU picks."""
    brand = re.sub(r"\s+", " ", (rec.brand or "").strip())
    raw_title = re.sub(
        r"\s+", " ", (getattr(rec, "raw_title", None) or "").strip()
    )
    name = re.sub(r"\s+", " ", (rec.product_name or "").strip())
    # Prefer a fuller retailer raw_title when product_name is a fragment.
    if raw_title and (
        _looks_truncated_title(name)
        or len(raw_title) > len(name) + 3
    ):
        name = raw_title
    full = _full_product_title(brand, name or nlabel)
    if _looks_truncated_title(name) or _looks_truncated_title(full) or len(full) < 8:
        curated = _live_search_recommendation(nlabel)
        brand = curated.brand or brand or "AU pick"
        full = _full_product_title(brand, curated.product_name or nlabel)
    return brand or "AU pick", full


def _live_search_recommendation(label: str) -> Recommendation:
    """Curated AU compare card when catalog has no credible SKU for this nutrient."""
    key = _stack_curated_key(label)
    curated = _CURATED_AU_PICKS.get(key)
    brand = (curated or {}).get("brand") or "Chemist Warehouse"
    product = (curated or {}).get("product_name") or f"{label} support"
    ingredient = (curated or {}).get("ingredient") or label
    strength = (curated or {}).get("strength") or ""
    search = (curated or {}).get("search") or label or "vitamin"
    q = quote_plus(search)
    slug = re.sub(r"[^a-z0-9]+", "-", (label or "nutrient").casefold()).strip("-") or "nutrient"
    return Recommendation(
        product_id=f"au-pick:{slug}",
        brand=brand,
        product_name=product,
        main_ingredient=ingredient,
        health_tags=ingredient,
        best_retailer="Chemist Warehouse",
        sale_price=0.0,
        regular_price=None,
        discount_pct=None,
        unit_price=None,
        product_url=f"https://www.chemistwarehouse.com.au/search?searchtext={q}",
        image_url=None,
        score=40.0,
        reason=f"Recommended AU pick for {ingredient} — confirm live price",
        price_verified=False,
        strength=strength or None,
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

    def _best_for_label(label: str) -> Recommendation | None:
        """Pick a credible AU bottle for one nutrient (expanded queries + junk filter)."""
        ranked: list[Recommendation] = []
        for q in _queries_for_stack_label(label):
            try:
                hit = best_deal_for_nutrient(
                    q, max_price=max_price, catalog=products
                )
            except Exception:  # noqa: BLE001
                hit = None
            if hit is None:
                continue
            if not _is_credible_stack_sku(hit, label):
                continue
            ranked.append(hit)
        if not ranked:
            return None

        def _rank(rec: Recommendation) -> tuple:
            blob = f"{rec.brand} {rec.product_name}".casefold()
            brand_bonus = 0 if any(
                b in blob
                for b in (
                    "blackmores",
                    "swisse",
                    "nature's own",
                    "natures own",
                    "healthy care",
                    "cenovis",
                    "bioglan",
                )
            ) else 1
            try:
                price = float(rec.sale_price or 999)
            except (TypeError, ValueError):
                price = 999.0
            return (brand_bonus, price)

        ranked.sort(key=_rank)
        return ranked[0]

    def _resolve(cands: list[str]) -> list[tuple[str, Recommendation]]:
        if not cands:
            return []
        items: list[tuple[str, Recommendation]] = []
        seen: set[str] = set()
        # Prefer per-nutrient credible picks (avoids junk “DHA bites” cheapest hits).
        for label in cands:
            best = _best_for_label(label)
            if best is None or best.product_id in seen:
                continue
            seen.add(best.product_id)
            items.append((label, best))
            if len(items) >= max_items:
                break
        if items:
            return items
        # Legacy multi-nutrient recommender as secondary path.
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
        for label, rec in per:
            if rec.product_id in seen:
                continue
            if not _is_credible_stack_sku(rec, label):
                continue
            seen.add(rec.product_id)
            items.append((label, rec))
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


def _scrub_sku_names_from_tip(text: str) -> str:
    """Hard scrub catalog brand/SKU leaks from intake tips."""
    raw = re.sub(r"\s+", " ", (text or "").strip())
    if not raw:
        return ""
    # Drop known junk / accidental catalog titles if a caller concatenates them.
    raw = re.sub(
        r"(?i)\b(ozi\s*choice|a2\s*milky\s*bites(?:\s*dha)?|milky\s*bites|"
        r"\d+\s*ct|for your stack:\s*)\b[^.]*\.?",
        "",
        raw,
    )
    raw = re.sub(r"\s{2,}", " ", raw).strip(" -–—,.;")
    return raw


def nutrient_role_blurb(label: str, lang: str = LANG_EN) -> str:
    """Role + AU label compare points for one selected nutrient."""
    fam = nutrient_family(label)
    return _scrub_sku_names_from_tip(_pick(_ROLE, fam, lang))


def nutrient_timing_why(label: str, lang: str = LANG_EN) -> str:
    """Why take with (or away from) meals — absorption / GI comfort."""
    fam = nutrient_family(label)
    when = _pick(_TIMING, fam, lang)
    why = _pick(_TIMING_WHY, fam, lang)
    return _scrub_sku_names_from_tip(f"{when} {why}".strip())


def nutrient_overlap_watch(label: str, lang: str = LANG_EN) -> str:
    """Multi / combo overlap + drug interaction cue."""
    fam = nutrient_family(label)
    return _scrub_sku_names_from_tip(_pick(_ABSORB, fam, lang))


def nutrient_gp_prompt(label: str, lang: str = LANG_EN) -> str:
    fam = nutrient_family(label)
    return _scrub_sku_names_from_tip(_pick(_GP, fam, lang))


def build_action_guide(
    stack: StackPlan,
    *,
    lang: str = LANG_EN,
    nutrient_labels: Sequence[str] | None = None,
) -> list[ActionGuideBlock]:
    """Timing / overlap / GP tips from selected nutrients — never raw SKU names."""
    labels = normalize_nutrient_labels(nutrient_labels) or list(stack.nutrients) or [
        lab for lab, _ in stack.items
    ]
    if not labels:
        labels = list(CORE_FALLBACK_NUTRIENTS)[:3]
    # Prefer display labels for lead + per-nutrient depth (max 3).
    show = list(dict.fromkeys(labels))[:3]

    lk = _lang_key(lang)
    if lk == "zh":
        titles = ("服用时间与进餐", "重复与注意", "医生/药师确认")
        nutrient_lead = "针对 " + "、".join(show) + "。"
        sep = " "
    elif lk == "ko":
        titles = ("복용 시간대·식사", "중복·주의 포인트", "GP / 약사 체크")
        nutrient_lead = ", ".join(show) + " 기준. "
        sep = " "
    else:
        titles = (
            "Timing & meals",
            "Overlap & watch-outs",
            "GP / pharmacist check",
        )
        nutrient_lead = "For " + ", ".join(show) + ". "
        sep = " "

    # Per-nutrient depth: role/label → timing why; overlap watch; GP prompt.
    timing_bits = [
        f"{lab}: {nutrient_role_blurb(lab, lang)} {nutrient_timing_why(lab, lang)}"
        for lab in show
    ]
    absorb_bits = [f"{lab}: {nutrient_overlap_watch(lab, lang)}" for lab in show]
    gp_bits = [f"{lab}: {nutrient_gp_prompt(lab, lang)}" for lab in show]

    timing_body = _scrub_sku_names_from_tip(nutrient_lead + sep.join(timing_bits))
    absorb_body = _scrub_sku_names_from_tip(sep.join(absorb_bits))
    gp_body = _scrub_sku_names_from_tip(sep.join(gp_bits[:2]))

    return [
        ActionGuideBlock(titles[0], timing_body),
        ActionGuideBlock(titles[1], absorb_body),
        ActionGuideBlock(titles[2], gp_body),
    ]


def checkup_routine_cards_html(
    blocks: Sequence[ActionGuideBlock],
    *,
    lang: str = LANG_EN,
) -> str:
    """Sub-boxes for Timing / Overlap / GP — matches BUY COMPARE card chrome."""
    _ = lang
    parts: list[str] = []
    for block in list(blocks)[:3]:
        title = html.escape((block.title or "").strip() or "Tip")
        body = html.escape((block.body or "").strip())
        if not body:
            continue
        parts.append(
            (
                '<div class="checkup-subcard checkup-routine-card" style="'
                "margin:0 0 0.7rem;padding:0.85rem 0.95rem;"
                "border:1px solid #99F6E4;border-radius:14px;"
                "background:#F0FDFA;box-sizing:border-box;\">"
                f'<p class="checkup-subcard-label" style="margin:0 0 0.4rem;'
                f'font-size:0.68rem;font-weight:800;letter-spacing:0.05em;'
                f'text-transform:uppercase;color:#0F766E;">{title}</p>'
                f'<p class="checkup-subcard-body" style="margin:0;font-size:0.88rem;'
                f'line-height:1.55;color:#0B1220;">{body}</p>'
                "</div>"
            )
        )
    if not parts:
        return ""
    return f'<div class="checkup-routine-wrap">{"".join(parts)}</div>'


def checkup_marker_cards_html(
    rows: Sequence[tuple[str, str, str]],
    *,
    lang: str = LANG_EN,
) -> str:
    """
    Individual marker/caution subcards.
    Each row: (title, status_badge, explanation 2–3 lines).
    """
    _ = lang
    parts: list[str] = []
    for title, badge, expl in list(rows)[:8]:
        t = html.escape((title or "").strip() or "Marker")
        b = html.escape((badge or "").strip() or "Reference cue")
        e = html.escape((expl or "").strip())
        if not e:
            continue
        badge_bg = "#ECFDF5"
        badge_fg = "#0F766E"
        bl = b.casefold()
        if "above" in bl or "high" in bl or "偏高" in b or "이상" in b:
            badge_bg, badge_fg = "#FEF3C7", "#B45309"
        elif "below" in bl or "low" in bl or "偏低" in b or "이하" in b:
            badge_bg, badge_fg = "#FEE2E2", "#B91C1C"
        elif "border" in bl or "临界" in b or "경계" in b:
            badge_bg, badge_fg = "#FFEDD5", "#C2410C"
        parts.append(
            (
                '<div class="checkup-subcard checkup-marker-card" style="'
                "margin:0 0 0.7rem;padding:0.85rem 0.95rem;"
                "border:1px solid #E2E8F0;border-radius:14px;"
                "background:#F8FAFC;box-sizing:border-box;\">"
                '<div style="display:flex;flex-wrap:wrap;align-items:center;'
                'justify-content:space-between;gap:0.45rem;margin:0 0 0.45rem;">'
                f'<p style="margin:0;font-size:0.92rem;font-weight:700;color:#0B1220;">'
                f"{t}</p>"
                f'<span class="checkup-status-badge" style="display:inline-block;'
                f"padding:0.18rem 0.55rem;border-radius:999px;font-size:0.68rem;"
                f"font-weight:750;letter-spacing:0.02em;background:{badge_bg};"
                f'color:{badge_fg};">{b}</span>'
                "</div>"
                f'<p class="checkup-subcard-body" style="margin:0;font-size:0.86rem;'
                f'line-height:1.55;color:#334155;">{e}</p>'
                "</div>"
            )
        )
    if not parts:
        return ""
    return f'<div class="checkup-marker-wrap">{"".join(parts)}</div>'


def stack_compare_criteria_line(lang: str = LANG_EN) -> str:
    """One-liner under BUY COMPARE header — AU label / channel compare cues."""
    lk = _lang_key(lang)
    if lk == "zh":
        return (
            "比较要点：核对 AUST L、有效含量（mg/IU/EPA·DHA）、瓶装粒数，"
            "并在 Chemist Warehouse / 联盟店确认现价与库存。"
        )
    if lk == "ko":
        return (
            "비교 포인트: AUST L, 함량(mg·IU·EPA/DHA), 캡슐 수 확인 후 "
            "Chemist Warehouse·제휴몰에서 실시간 가격·재고를 확인하세요."
        )
    return (
        "Compare on AU labels: AUST L, actives (mg / IU / EPA·DHA), capsule count, "
        "then confirm live price & stock at Chemist Warehouse or partner shops."
    )


def guaranteed_stack_picks(
    nutrient_labels: Sequence[str] | None,
    *,
    catalog: list[dict[str, Any]] | None = None,
    max_items: int = 3,
) -> list[tuple[str, Recommendation]]:
    """Return AU picks for selected nutrients only — no silent CORE_FALLBACK swap-in."""
    limit = max(1, min(int(max_items or 3), 3))
    labels = normalize_nutrient_labels(nutrient_labels)
    plan = build_stack_plan(
        labels or None,
        catalog=catalog,
        max_items=limit,
        max_price=80.0,
    )
    items = list(plan.items)
    # Keep the user's labels; fill only missing selected nutrients (never inject B12/D/Mg).
    have = {lab.casefold() for lab, _ in items}
    for lab in labels:
        if len(items) >= limit:
            break
        if lab.casefold() in have:
            continue
        items.append((lab, _live_search_recommendation(lab)))
        have.add(lab.casefold())
    if not items:
        # Empty selection only — curated core cards so ④ is never blank.
        for lab in CORE_FALLBACK_NUTRIENTS[:limit]:
            items.append((lab, _live_search_recommendation(lab)))
    return items[:limit]


def _normalize_card_meta(
    ingredient: str | None,
    strength: str | None,
    *,
    nutrient_label: str | None = None,
) -> str:
    """One clean meta line — drop duplicate nutrient aliases like 'Vitamin B12 · B12'."""
    ing = re.sub(r"\s+", " ", (ingredient or "").strip())
    dose = re.sub(r"\s+", " ", (strength or "").strip())
    label = re.sub(r"\s+", " ", (nutrient_label or "").strip())

    def _key(text: str) -> str:
        return "".join(ch for ch in text.casefold() if ch.isalnum())

    alias_pairs = {
        frozenset({"vitaminb12", "b12"}),
        frozenset({"vitaminb3", "niacin"}),
        frozenset({"vitamind", "vitamind3"}),
        frozenset({"vitamind", "d3"}),
        frozenset({"vitamind3", "d3"}),
        frozenset({"omega3", "fishoil"}),
        frozenset({"omega3", "odourlessfishoil"}),
        frozenset({"magnesium", "mg"}),
    }

    def _same_nutrient(a: str, b: str) -> bool:
        ka, kb = _key(a), _key(b)
        if not ka or not kb:
            return False
        if ka == kb or ka in kb or kb in ka:
            return True
        return frozenset({ka, kb}) in alias_pairs

    if not ing:
        ing = label
    # Dose only when it looks like a real amount; drop nutrient aliases.
    if dose and not re.search(r"\d", dose):
        dose = ""
    elif dose and _same_nutrient(ing or label, dose):
        dose = ""
    elif dose and not re.search(
        r"\d\s*(mg|mcg|µg|ug|iu|%|g)\b", dose, flags=re.I
    ):
        dose = ""

    bits = [x for x in (ing, dose) if x]
    out: list[str] = []
    for bit in bits:
        if any(_same_nutrient(bit, prev) for prev in out):
            continue
        out.append(bit)
    return " · ".join(out)


def _card_view(
    rec: Recommendation,
    nlabel: str,
) -> dict[str, str]:
    """Single display sanitizer for Checkup ④ cards — no truncation / alias dupes."""
    brand, full_title = _display_brand_and_title(rec, nlabel or "Pick")
    # Product line must not repeat the brand already shown above.
    product = full_title
    if brand and full_title.casefold().startswith(brand.casefold()):
        product = full_title[len(brand) :].strip(" -–—·|/")
    if not product:
        product = full_title or nlabel or "Supplement"
    # Last-resort repair if catalog still left a dangling cut.
    if _looks_truncated_title(product) or _looks_truncated_title(full_title):
        curated = _live_search_recommendation(nlabel)
        brand = curated.brand or brand
        product = curated.product_name or product
        full_title = _full_product_title(brand, product)
        if brand and full_title.casefold().startswith(brand.casefold()):
            product = full_title[len(brand) :].strip(" -–—·|/") or product
    meta = _normalize_card_meta(
        rec.main_ingredient or getattr(rec, "health_tags", None),
        getattr(rec, "strength", None),
        nutrient_label=nlabel,
    )
    href = (rec.product_url or rec.offline_product_url or "").strip()
    if not href.startswith("http"):
        href = (
            "https://www.chemistwarehouse.com.au/search?searchtext="
            + quote_plus(full_title or f"{brand} {product}" or nlabel or "vitamin")
        )
    try:
        price = float(rec.sale_price or 0)
    except (TypeError, ValueError):
        price = 0.0
    return {
        "nutrient": (nlabel or "Pick").strip() or "Pick",
        "brand": brand or "AU pick",
        "product": product,
        "meta": meta,
        "href": href,
        "price": f"A${price:.2f}" if price > 0 else "Live check",
        "has_price": "1" if price > 0 else "",
    }


def checkup_stack_cards_html(
    picks: Sequence[tuple[str, Recommendation]],
    *,
    header: str,
    live_price_label: str,
    lang: str = LANG_EN,
) -> str:
    """SSOT HTML emitter for Checkup ④ — sanitizes title/meta/CTA in one place."""
    # Keep the live-price CTA short enough for mobile nowrap (≤ ~20 chars + arrow).
    cta_label = re.sub(r"\s+", " ", (live_price_label or "").strip()) or "Check live price"
    if len(cta_label) > 20:
        cta_label = "Check live price"
    cta_style = (
        "display:inline-flex;align-items:center;justify-content:center;"
        "flex:0 1 auto;max-width:100%;min-height:36px;padding:8px 12px;border-radius:12px;"
        "background:#0F766E;color:#FFFFFF;font-weight:700;text-decoration:none;"
        "white-space:nowrap;font-size:13px;line-height:1.2;box-sizing:border-box;"
    )
    name_style = (
        "display:block;margin:0.15rem 0 0;font-size:0.95rem;font-weight:650;"
        "line-height:1.4;color:#0B1220;overflow:visible;text-overflow:clip;"
        "white-space:normal;overflow-wrap:break-word;word-break:normal;"
    )
    cards: list[str] = []
    for idx, (nlabel, rec) in enumerate(list(picks)[:3], start=1):
        view = _card_view(rec, nlabel or "Pick")
        price_color = "#0F766E" if view["has_price"] else "#64748B"
        price_size = "0.95rem" if view["has_price"] else "0.78rem"
        meta_html = (
            f'<p class="au-meta" style="display:block;margin:0.3rem 0 0.55rem;'
            f'font-size:0.78rem;color:#64748B;white-space:normal;">'
            f'{html.escape(view["meta"])}</p>'
            if view["meta"]
            else '<p class="au-meta" style="margin:0.3rem 0 0.55rem;">&nbsp;</p>'
        )
        cards.append(
            (
                '<div class="checkup-au-card" style="margin:0 0 0.75rem;padding:0.95rem 1rem;'
                "border:1px solid #99F6E4;border-radius:14px;background:#FFFFFF;"
                'box-sizing:border-box;overflow:visible;">'
                f'<p style="margin:0 0 0.35rem;font-size:0.68rem;font-weight:800;'
                f'letter-spacing:0.04em;text-transform:uppercase;color:#0F766E;">'
                f'{idx}. {html.escape(view["nutrient"])}</p>'
                f'<p class="au-brand" style="display:block;margin:0;font-size:0.7rem;'
                f'font-weight:800;letter-spacing:0.04em;text-transform:uppercase;'
                f'color:#64748B;">{html.escape(view["brand"])}</p>'
                f'<p class="au-product-name" style="{name_style}">'
                f'{html.escape(view["product"])}</p>'
                f"{meta_html}"
                '<div class="au-cta-row" style="display:flex;flex-wrap:nowrap;'
                'align-items:center;justify-content:space-between;gap:8px;">'
                f'<a class="au-cta" href="{html.escape(view["href"], quote=True)}" '
                f'target="_blank" rel="noopener noreferrer" style="{cta_style}">'
                f"{html.escape(cta_label)} →</a>"
                f'<span class="au-price" style="flex:0 0 auto;font-size:{price_size};'
                f'font-weight:750;color:{price_color};white-space:nowrap;">'
                f'{html.escape(view["price"])}</span>'
                "</div></div>"
            )
        )
    compare_line = stack_compare_criteria_line(lang)
    return (
        f'<div class="checkup-au-stack" style="overflow:visible;">'
        f'<p class="scan-meta" style="font-weight:750;color:#0F766E;margin:0 0 0.35rem;">'
        f"{html.escape(header)}</p>"
        f'<p class="checkup-compare-blurb" style="margin:0 0 0.7rem;font-size:0.8rem;'
        f'line-height:1.45;color:#475569;">{html.escape(compare_line)}</p>'
        + "".join(cards)
        + "</div>"
    )
