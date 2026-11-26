"""Simplified Chinese / English UI strings for VitaMatch AU."""

from __future__ import annotations

from typing import Any

LANG_ZH = "zh"
LANG_EN = "en"
DEFAULT_LANG = LANG_ZH

UI: dict[str, dict[str, str]] = {
    "tagline": {
        "zh": "智能保健品指南 · 澳洲最低价匹配",
        "en": "Smart supplement guide & lowest AU prices",
    },
    "mode_guide": {"zh": "症状匹配", "en": "Symptoms Guide"},
    "mode_scan": {"zh": "拍照识保健品", "en": "Scan Bottle"},
    "lang_zh": {"zh": "简体中文", "en": "简体中文"},
    "lang_en": {"zh": "English", "en": "English"},
    "step_symptoms": {"zh": "1. 症状", "en": "1. Symptoms"},
    "step_solution": {"zh": "2. 方案", "en": "2. Solution"},
    "step_recommend": {"zh": "3. 推荐", "en": "3. Recommend"},
    "step1_question": {
        "zh": "我们吃保健品是为了维持健康。你现在有哪些不适或关注点？",
        "en": "We take supplements to maintain and stay healthy. What symptoms are you experiencing right now?",
    },
    "choice_hint": {
        "zh": "点击卡片即可多选 — 可同时选择多项",
        "en": "Tap any card to select — multi-select stays on.",
    },
    "other_placeholder": {
        "zh": "描述你的症状… 例如：眼睛干涩、腹胀、掉发",
        "en": "Describe your symptoms… e.g. dry eyes, bloating, hair thinning",
    },
    "continue_solution": {"zh": "继续查看方案 →", "en": "Continue to Solution →"},
    "need_selection": {
        "zh": "请至少选择一项。若选择「其他」，请补充简短说明。",
        "en": "Select at least one concern. If you choose Other, add a short note.",
    },
    "selected": {"zh": "已选", "en": "Selected"},
    "other_title": {"zh": "其他", "en": "Other"},
    "other_tag": {"zh": "自定义", "en": "Custom"},
    "step2_intro": {
        "zh": "根据你分享的情况，以下是常见营养缺口的表现，以及往往值得优先考虑的补充方向。",
        "en": "Based on what you shared, here is how common nutrient gaps can show up — and which options are often a smart next step.",
    },
    "nutrient_kicker": {"zh": "营养素", "en": "Nutrient"},
    "back": {"zh": "← 返回", "en": "← Back"},
    "show_deals": {"zh": "查看最低价门店 →", "en": "Show Cheapest Stores →"},
    "step3_intro": {
        "zh": "以下是匹配你推荐营养素的澳洲最低价优惠：先看每种营养素的最低价，再浏览全部比价列表。",
        "en": "Lowest-priced AU deals for your selected nutrients — best price per nutrient first, then the full cheapest-first list.",
    },
    "best_per_nutrient": {
        "zh": "各营养素最低价（Best Price per Selected Nutrient）",
        "en": "Best Price per Selected Nutrient",
    },
    "best_per_nutrient_blurb": {
        "zh": "你选中的每一种营养素至少对应一条当前最低价优惠，便于横向对比。",
        "en": "At least one current best-price deal for each nutrient you selected — easy side-by-side comparison.",
    },
    "all_deals_title": {
        "zh": "全部匹配优惠（按价格从低到高）",
        "en": "All matching deals (lowest price first)",
    },
    "nutrient_tag": {"zh": "营养素", "en": "Nutrient"},
    "no_deal_for_nutrient": {
        "zh": "目录中暂无该营养素的在售优惠",
        "en": "No in-stock deal for this nutrient in the catalog yet",
    },
    "nearest_title": {
        "zh": "附近门店 & Google 地图导航",
        "en": "Nearest Store & Google Maps Directions",
    },
    "nearest_blurb": {
        "zh": "输入你的 suburb 或邮编（可选浏览器定位）。我们用内置墨尔本门店数据匹配 Coles、Woolworths、Chemist Warehouse — 无需 API Key。",
        "en": "Enter your suburb or postcode (browser geolocation is optional). We match Coles, Woolworths, and Chemist Warehouse branches near Melbourne using built-in locations — no API key required.",
    },
    "location_label": {"zh": "你的 suburb / 邮编", "en": "Your suburb / postcode"},
    "location_placeholder": {
        "zh": "例如 Docklands VIC 3008 或 Melbourne VIC 3000",
        "en": "e.g. Docklands VIC 3008 or Melbourne VIC 3000",
    },
    "find_nearest": {"zh": "查找最近门店", "en": "Find Nearest Store"},
    "directions_origin": {"zh": "导航起点", "en": "Directions origin"},
    "retailer_filter": {"zh": "零售商筛选", "en": "Retailer filter"},
    "max_budget": {"zh": "最高预算 (AUD)", "en": "Max budget (AUD)"},
    "show_top": {"zh": "显示数量", "en": "Show top"},
    "lowest_price": {"zh": "最低价", "en": "Lowest price"},
    "by_price": {"zh": "按价格 #", "en": "# by price"},
    "view_deal": {"zh": "查看优惠 ↗", "en": "View Deal ↗"},
    "affiliate_note": {
        "zh": "联盟合作链接 · 价格已核对",
        "en": "Affiliate partner link · Price verified",
    },
    "gift_buy_2": {"zh": "按建议买 2 瓶（联盟价）↗", "en": "Buy 2 bottles (affiliate) ↗"},
    "gift_buy_3": {"zh": "按建议买 3 瓶（联盟价）↗", "en": "Buy 3 bottles (affiliate) ↗"},
    "open_tracked": {"zh": "打开联盟优惠", "en": "Open affiliate deal"},
    "vision_too_large": {
        "zh": "图片超过 4MB，请压缩后再上传。",
        "en": "Image exceeds 4MB. Please compress and try again.",
    },
    "vision_session_limit": {
        "zh": "本会话 Vision 识别次数已达上限，请改用样例扫描或产品名搜索。",
        "en": "Session Vision limit reached — use a sample scan or product-name search.",
    },
    "vision_daily_limit": {
        "zh": "今日 Vision 识别次数已达上限，请改用样例扫描或产品名搜索。",
        "en": "Daily Vision limit reached — use a sample scan or product-name search.",
    },
    "vision_cache_hit": {
        "zh": "已命中本地扫描缓存（未调用 Vision API）。",
        "en": "Served from local scan cache (no Vision API call).",
    },
    "maps_cta": {"zh": "打开 Google 地图 ↗", "en": "Open in Google Maps ↗"},
    "nearby": {"zh": "附近", "en": "Nearby"},
    "start_over": {"zh": "重新开始", "en": "Start Over"},
    "back_solution": {"zh": "← 返回方案", "en": "← Back to Solution"},
    "empty_deals": {
        "zh": "暂无匹配优惠。可尝试提高预算、清除零售商筛选，或调整症状。",
        "en": "No matching deals for this combination. Try raising your budget, clearing the retailer filter, or adjusting symptoms.",
    },
    "empty_db": {
        "zh": "尚未找到优惠数据。请先运行爬虫与 normalize_products.py，然后刷新页面。",
        "en": "No deal data found yet. Run the scrapers and normalize_products.py first, then refresh this page.",
    },
    "disclaimer": {
        "zh": "非医疗建议。开始补充前请咨询合格医师，尤其是怀孕、服药或患有慢性病时。",
        "en": "Not medical advice. Speak with a qualified clinician before starting supplements, especially if you are pregnant, taking medication, or managing a condition.",
    },
    "privacy_summary": {
        "zh": "无需登录 · 不收集个人身份信息。仅作信息参考与比价/门店导航，不构成医疗建议；服用前请核对标签并咨询专业人士。部分链接为联盟推广链接，不额外增加购买价格。",
        "en": "No account required · No personal data collected. For general information and price/store comparison only—not medical advice. Check labels and consult a healthcare professional. Affiliate links may earn a commission at no extra cost to you.",
    },
    "privacy_expander_title": {
        "zh": "隐私与免责声明",
        "en": "Privacy & Disclaimer",
    },
    "privacy_anon_title": {
        "zh": "匿名会话（Anonymous Session）",
        "en": "Anonymous Session",
    },
    "privacy_anon_body": {
        "zh": "本应用无需登录。我们仅生成随机 UUID 会话标识（session_id），用于限制扫描次数与记录联盟点击，不收集姓名、邮箱、账号或其他可识别个人身份的信息。",
        "en": "No login is required. We only create a random UUID session_id to enforce scan limits and log affiliate clicks—never your name, email, account, or other personally identifiable information.",
    },
    "privacy_health_title": {
        "zh": "健康信息免责（Health Disclaimer）",
        "en": "Health Disclaimer",
    },
    "privacy_health_body": {
        "zh": "内容仅供一般信息与比价/门店导航参考，不构成诊断、处方或医疗建议。服用任何保健品前请核对标签，并咨询合格医疗专业人士，尤其是在怀孕、服药或有慢性病时。",
        "en": "Content is for general information and price/store comparison only—not diagnosis, prescription, or medical advice. Check labels and consult a qualified healthcare professional before use, especially if pregnant, on medication, or managing a condition.",
    },
    "privacy_affiliate_title": {
        "zh": "联盟链接说明（Affiliate Disclosure）",
        "en": "Affiliate Disclosure",
    },
    "privacy_affiliate_body": {
        "zh": "部分“查看优惠 / 购买”链接为联盟推广链接。您点击后我们可能获得佣金，不会额外增加您的购买价格。价格以零售商页面最终显示为准。",
        "en": "Some View Deal / buy links are affiliate partner links. We may earn a commission if you click through, at no extra cost to you. Final prices are always those shown on the retailer’s page.",
    },
    # Scan mode
    "scan_title": {"zh": "拍照识保健品", "en": "Scan Bottle"},
    "scan_blurb": {
        "zh": "在 Chemist Warehouse、Coles 或 Woolworths 拍下瓶身，或从相册上传。我们会解读品牌、成分与服用量，并给出送礼瓶数建议与附近最低价。",
        "en": "Snap a bottle at Chemist Warehouse, Coles or Woolworths — or upload from your gallery. We read brand, ingredients and dose, then suggest gift pack size plus nearby lowest prices.",
    },
    "scan_camera": {"zh": "拍照识别", "en": "Take a photo"},
    "scan_upload": {"zh": "上传瓶身照片", "en": "Upload bottle photo"},
    "scan_analyze_btn": {"zh": "分析瓶身", "en": "Analyze Bottle"},
    "scan_analyze_hint": {
        "zh": "上传或拍照后点击下方按钮，立即查看产品名、成分、服用量、送礼瓶数与最低价联盟链接。",
        "en": "After uploading or taking a photo, tap below to show product name, ingredient, daily dose, gift bottles, and lowest affiliate deals.",
    },
    "scan_fallback_note": {
        "zh": "已切换到免费样例 / 文本搜索路径（未计费调用 Vision）。",
        "en": "Fell back to free sample / text search (no billable Vision call).",
    },
    "scan_vision_ok": {
        "zh": "Vision 识别成功",
        "en": "Vision analysis succeeded",
    },
    "scan_demo_why": {
        "zh": "demo 说明：当前显示演示结果 — {reason}。可用下方样例或产品名搜索立即替换。",
        "en": "demo note: showing a demo result — {reason}. Use a sample or product search below to replace it.",
    },
    "scan_pick_replace": {
        "zh": "不满意？选择样例或搜索产品名即可替换当前结果。",
        "en": "Not right? Pick a sample or search a product name to replace this result.",
    },
    "scan_search": {"zh": "或按产品名搜索", "en": "Or search by product name"},
    "scan_search_ph": {
        "zh": "例如：Swisse Magnesium / 澳佳宝 维生素D",
        "en": "e.g. Swisse Magnesium / Blackmores Vitamin D",
    },
    "scan_search_btn": {"zh": "搜索并分析", "en": "Search & analyse"},
    "scan_demo": {"zh": "试用样例扫描（演示瓶）", "en": "Try Sample Scan (demo bottle)"},
    "scan_demo_hint": {
        "zh": "没有 API Key 也能演示：选择一款样例瓶立即查看完整指南。",
        "en": "Works offline without an API key — pick a demo bottle for a full guide.",
    },
    "scan_analyzing": {"zh": "正在识别瓶身…", "en": "Reading the bottle…"},
    "scan_api_note": {
        "zh": "已配置 Vision API 时将自动识图；否则使用样例 / 搜索结果。",
        "en": "Uses Vision API when a key is set; otherwise falls back to sample / search.",
    },
    "scan_who": {"zh": "适合人群与功效", "en": "Who it’s for & benefits"},
    "scan_dose": {"zh": "每日服用方法", "en": "Daily serving"},
    "scan_duration": {"zh": "一瓶吃多久", "en": "How long one bottle lasts"},
    "scan_gift": {"zh": "送礼买几瓶合适", "en": "Gift pack suggestion"},
    "scan_deal": {"zh": "当前澳洲最低价", "en": "Lowest AU price now"},
    "scan_no_deal": {
        "zh": "数据库中暂无完全匹配的在售优惠，可改用症状匹配查看相近营养素。",
        "en": "No exact deal in the catalog yet — try the Symptoms Guide for related nutrients.",
    },
}

SYMPTOM_I18N: dict[str, dict[str, dict[str, str]]] = {
    "tiredness": {
        "tag": {"zh": "精力", "en": "Energy"},
        "title": {"zh": "疲劳 & 精力不足", "en": "Tired & Low Energy"},
    },
    "energy": {
        "tag": {"zh": "精力", "en": "Energy"},
        "title": {"zh": "疲劳 & 精力不足", "en": "Tired & Low Energy"},
    },
    "immunity": {
        "tag": {"zh": "免疫", "en": "Immunity"},
        "title": {"zh": "免疫力低 & 易感冒", "en": "Low Immunity & Frequent Colds"},
    },
    "bone_joint": {
        "tag": {"zh": "骨骼关节", "en": "Mobility"},
        "title": {"zh": "关节、骨骼 & 肌肉酸痛", "en": "Joint, Bone & Muscle Aches"},
    },
    "sleep_stress": {
        "tag": {"zh": "休息", "en": "Rest"},
        "title": {"zh": "睡眠差 & 压力大", "en": "Poor Sleep & Stress"},
    },
    "focus": {
        "tag": {"zh": "专注", "en": "Focus"},
        "title": {"zh": "脑雾 & 注意力差", "en": "Brain Fog & Low Focus"},
    },
}

NUTRIENT_I18N: dict[str, dict[str, dict[str, str]]] = {
    "Vitamin B12": {
        "impact": {
            "zh": "缺乏维生素 B12 时，容易感到疲劳、无力，并伴有脑雾感。",
            "en": "If you lack Vitamin B12, it can lead to fatigue, weakness, and lingering brain fog.",
        },
        "action": {
            "zh": "为改善相关不适，适当补充**维生素 B12** 往往是实用选择。",
            "en": "To help improve your symptoms, getting more **Vitamin B12** can be a great choice.",
        },
    },
    "Iron": {
        "impact": {
            "zh": "缺铁时，携氧能力下降，日常容易觉得没劲、头晕。",
            "en": "If you lack Iron, oxygen delivery can feel lower — leaving you drained or light-headed.",
        },
        "action": {
            "zh": "在合适情况下补充**铁**，有助于改善相关精力问题。",
            "en": "To help improve your symptoms, getting more **Iron** (when appropriate) can be a practical next step.",
        },
    },
    "CoQ10": {
        "impact": {
            "zh": "辅酶 Q10 不足时，细胞能量代谢可能感觉「跟不上」。",
            "en": "If CoQ10 is low, cellular energy pathways can feel under-supported.",
        },
        "action": {
            "zh": "补充**辅酶 Q10** 可作为提升日常能量感的方向之一。",
            "en": "To help improve your symptoms, getting more **CoQ10** can be a great choice.",
        },
    },
    "Vitamin C": {
        "impact": {
            "zh": "缺乏维生素 C 时，免疫细胞功能与恢复节奏可能变慢。",
            "en": "If you lack Vitamin C, immune cell function and recovery can feel slower.",
        },
        "action": {
            "zh": "适当增加**维生素 C** 摄入，有助于支持免疫相关需求。",
            "en": "To help improve your symptoms, getting more **Vitamin C** can be a great choice.",
        },
    },
    "Vitamin D": {
        "impact": {
            "zh": "缺乏维生素 D 时，骨骼密度、肌肉疲劳与季节性免疫力都可能受影响。",
            "en": "If you lack Vitamin D, it can lead to low bone density, muscle fatigue, and weaker seasonal immune resilience.",
        },
        "action": {
            "zh": "补充**维生素 D** 常被作为骨骼与免疫支持的优先选项。",
            "en": "To help improve your symptoms, getting more **Vitamin D** can be a great choice.",
        },
    },
    "Zinc": {
        "impact": {
            "zh": "缺锌时，免疫信号与组织修复支持可能不足。",
            "en": "If you lack Zinc, immune signalling and tissue repair may be less supported.",
        },
        "action": {
            "zh": "适量补充**锌**，有助于支持免疫相关机能。",
            "en": "To help improve your symptoms, getting more **Zinc** can be a great choice.",
        },
    },
    "Calcium": {
        "impact": {
            "zh": "缺钙时，骨骼矿化与长期骨强度支持可能不足。",
            "en": "If you lack Calcium, bone mineralisation and long-term bone strength can be under-supported.",
        },
        "action": {
            "zh": "补充**钙**有助于支持骨骼相关目标。",
            "en": "To help improve your symptoms, getting more **Calcium** can be a great choice.",
        },
    },
    "Magnesium": {
        "impact": {
            "zh": "缺镁时，肌肉紧绷、恢复慢与睡眠不安更常见。",
            "en": "If you lack Magnesium, muscle tightness, slower recovery, and restless sleep can feel more common.",
        },
        "action": {
            "zh": "补充**镁**常用于放松与睡眠支持。",
            "en": "To help improve your symptoms, getting more **Magnesium** can be a great choice.",
        },
    },
    "Glucosamine": {
        "impact": {
            "zh": "关节舒适度不佳时，人们常关注软骨支持类营养素。",
            "en": "If joint comfort is a concern, cartilage-supportive nutrients are often discussed.",
        },
        "action": {
            "zh": "可考虑补充**氨基葡萄糖（Glucosamine）**。",
            "en": "To help improve your symptoms, getting more **Glucosamine** can be a great choice.",
        },
    },
    "B-Complex / Multivitamin": {
        "impact": {
            "zh": "B 族维生素摄入不足时，抗压与日常能量平衡可能受影响。",
            "en": "If B-vitamin intake is low, stress resilience and daily energy balance may feel off.",
        },
        "action": {
            "zh": "**复合 B 族 / 多种维生素**可帮助覆盖日常缺口。",
            "en": "To help improve your symptoms, a **B-Complex / Multivitamin** can be a great choice.",
        },
    },
    "Omega-3 / Fish Oil": {
        "impact": {
            "zh": "缺乏 Omega-3（EPA/DHA）时，大脑与神经功能支持可能不足。",
            "en": "If you lack Omega-3 (EPA/DHA), normal brain and nerve function may be less supported.",
        },
        "action": {
            "zh": "补充**Omega-3 / 鱼油**是常见的认知与心血管支持选择。",
            "en": "To help improve your symptoms, getting more **Omega-3 / Fish Oil** can be a great choice.",
        },
    },
    "Vitamin A": {
        "impact": {
            "zh": "长时间用眼疲劳时，人们常把维生素 A / 护眼组合与休息习惯一起讨论。",
            "en": "If screen fatigue is high, Vitamin A / eye-support blends are often discussed alongside rest habits.",
        },
        "action": {
            "zh": "可考虑补充**维生素 A**（并结合用眼休息）。",
            "en": "To help improve your symptoms, getting more **Vitamin A** can be a great choice.",
        },
    },
    "Probiotics": {
        "impact": {
            "zh": "肠道菌群失衡时，日常舒适与规律感可能变差。",
            "en": "If gut balance is off, comfort and regularity can feel harder day to day.",
        },
        "action": {
            "zh": "补充**益生菌**可作为肠道支持方向。",
            "en": "To help improve your symptoms, getting more **Probiotics** can be a great choice.",
        },
    },
    "Collagen": {
        "impact": {
            "zh": "头发、皮肤或指甲状态变弱时，常会考虑胶原蛋白相关方案。",
            "en": "If hair, skin, or nails feel weaker, collagen-supportive routines are commonly explored.",
        },
        "action": {
            "zh": "可考虑补充**胶原蛋白**。",
            "en": "To help improve your symptoms, getting more **Collagen** can be a great choice.",
        },
    },
}


def t(key: str, lang: str | None = None) -> str:
    lang = lang or DEFAULT_LANG
    row = UI.get(key) or {}
    return row.get(lang) or row.get(LANG_EN) or key


def symptom_label(symptom_id: str, field: str, lang: str) -> str | None:
    row = SYMPTOM_I18N.get(symptom_id, {}).get(field)
    if not row:
        return None
    return row.get(lang) or row.get(LANG_EN)


def nutrient_copy(name: str, field: str, lang: str, fallback: str) -> str:
    row = NUTRIENT_I18N.get(name, {}).get(field)
    if not row:
        return fallback
    return row.get(lang) or row.get(LANG_EN) or fallback


def localize_symptom(item: dict[str, Any], lang: str) -> dict[str, Any]:
    out = dict(item)
    sid = str(item.get("id") or "")
    tag = symptom_label(sid, "tag", lang)
    title = symptom_label(sid, "title", lang)
    if tag:
        out["tag"] = tag
    if title:
        out["title"] = title
    return out


def localize_nutrient(nutrient: dict[str, Any], lang: str) -> dict[str, Any]:
    out = dict(nutrient)
    name = str(nutrient.get("name") or "")
    out["impact"] = nutrient_copy(name, "impact", lang, str(nutrient.get("impact") or ""))
    out["action"] = nutrient_copy(name, "action", lang, str(nutrient.get("action") or ""))
    return out
