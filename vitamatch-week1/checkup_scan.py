"""Checkup / blood-panel scan helpers — non-diagnostic, zero-retention.

Safety rules (AU TGA + KR personal-data risk reduction):
- Never diagnose disease or promise treatment effects.
- Never persist uploaded image/PDF bytes to disk or session_state.
- Only keep structured, de-identified marker → nutrient *reference* suggestions.
- Surface red-flag GP consult banners for liver/kidney notes or Rx use.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import logging
import os
import re
from dataclasses import asdict, dataclass, field
from typing import Any

logger = logging.getLogger("checkup_scan")

from i18n import LANG_EN, LANG_KO, LANG_ZH
from scan_bottle import (
    GEMINI_MODEL,
    GEMINI_MODEL_FALLBACKS,
    OPENAI_MODEL,
    VISION_HTTP_TIMEOUT_SEC,
    _classify_http_error,
    _env_key,
    _parse_json_blob,
    gemini_key_present,
    load_vision_env,
    openai_key_present,
    vision_keys_present,
)

# Cost / latency controls for real uploads (samples never hit Vision).
# Readable panel scan: long edge 1400–1600px, JPEG q≈0.82 (keep numbers sharp).
CHECKUP_MAX_EDGE_PX = 1600
CHECKUP_MIN_EDGE_PX = 1400
CHECKUP_JPEG_QUALITY = 82
CHECKUP_TARGET_BYTES = 1600 * 1024
# Vision transport — keep below Railway/proxy idle limits; allow env override.
CHECKUP_VISION_TIMEOUT_SEC = int(
    os.getenv("CHECKUP_VISION_TIMEOUT_SEC") or VISION_HTTP_TIMEOUT_SEC or 45
)
# 450 truncated mid-JSON on gemini-3.5-flash (finishReason=MAX_TOKENS) → false http errors.
CHECKUP_MAX_OUTPUT_TOKENS = int(os.getenv("CHECKUP_MAX_OUTPUT_TOKENS") or 1024)
CHECKUP_GEMINI_MODELS = tuple(
    m
    for m in dict.fromkeys(
        (
            (os.getenv("CHECKUP_GEMINI_MODEL") or "").strip(),
            GEMINI_MODEL or "",
            *GEMINI_MODEL_FALLBACKS,
            "gemini-3.5-flash-lite",
            "gemini-3.5-flash",
            "gemini-3.8-flash",
            "gemini-flash-latest",
        )
    )
    if m
)

# Prefer actionable statuses when multiple models fail (do not let a late 404
# overwrite an earlier parse miss — that surfaced as "temporarily unavailable").
_CHECKUP_STATUS_RANK = {
    "ok": 100,
    "vision_parse_error": 50,
    "timeout": 40,
    "vision_http_error": 30,
    "vision_error": 20,
    "no_vision_key": 10,
}

# Session cache prefix — bumps invalidate broken v1 labels like "IronBelow range".
CHECKUP_CACHE_PREFIX = "checkup_v2:"

# Banned diagnostic phrasing (prompt + soft filter on model output).
_DIAGNOSTIC_BAN = re.compile(
    r"("
    r"diagnos(?:e|is|ed)|you have|patient has|disease|disorder|"
    r"anemi(?:a|c)|disease suspected|treat(?:ment|s)? effect|"
    r"질환|진단|빈혈입니다|의심|치료 효과|"
    r"诊断|确诊|贫血|疾病|治疗有效"
    r")",
    re.I,
)


@dataclass
class CheckupFinding:
    """One de-identified lab marker note (reference ranges only — not a diagnosis)."""

    marker: str
    status: str  # low | borderline | high | noted
    nutrient: str
    blurb_en: str
    blurb_zh: str
    blurb_ko: str

    def blurb(self, lang: str) -> str:
        if lang == LANG_ZH:
            return self.blurb_zh
        if lang == LANG_KO:
            return self.blurb_ko
        return self.blurb_en


@dataclass
class CheckupResult:
    """In-memory analysis result. Never embeds image bytes."""

    sample_id: str
    source: str  # sample | vision_gemini | vision_openai | heuristic
    title_en: str
    title_zh: str
    title_ko: str
    findings: list[CheckupFinding] = field(default_factory=list)
    suggested_nutrients: list[str] = field(default_factory=list)
    red_flags: list[str] = field(default_factory=list)  # liver | kidney | rx
    zero_retention: bool = True
    discarded_upload: bool = True

    def title(self, lang: str) -> str:
        if lang == LANG_ZH:
            return self.title_zh
        if lang == LANG_KO:
            return self.title_ko
        return self.title_en

    def to_session_dict(self) -> dict[str, Any]:
        """PII-safe payload for session_state (no bytes, no names/IDs)."""
        return {
            "sample_id": self.sample_id,
            "source": self.source,
            "title_en": self.title_en,
            "title_zh": self.title_zh,
            "title_ko": self.title_ko,
            "findings": [asdict(f) for f in self.findings],
            "suggested_nutrients": list(self.suggested_nutrients),
            "red_flags": list(self.red_flags),
            "zero_retention": True,
            "discarded_upload": True,
        }

    @classmethod
    def from_session_dict(cls, data: dict[str, Any] | None) -> CheckupResult | None:
        if not isinstance(data, dict):
            return None
        findings: list[CheckupFinding] = []
        for raw in data.get("findings") or []:
            if not isinstance(raw, dict):
                continue
            findings.append(
                CheckupFinding(
                    marker=str(raw.get("marker") or ""),
                    status=str(raw.get("status") or "noted"),
                    nutrient=str(raw.get("nutrient") or ""),
                    blurb_en=str(raw.get("blurb_en") or ""),
                    blurb_zh=str(raw.get("blurb_zh") or ""),
                    blurb_ko=str(raw.get("blurb_ko") or ""),
                )
            )
        nutrients = [
            str(n).strip()
            for n in (data.get("suggested_nutrients") or [])
            if str(n).strip()
        ]
        return cls(
            sample_id=str(data.get("sample_id") or "session"),
            source=str(data.get("source") or "session"),
            title_en=str(data.get("title_en") or "Checkup reference"),
            title_zh=str(data.get("title_zh") or "体检参考"),
            title_ko=str(data.get("title_ko") or "검진 참고"),
            findings=findings,
            suggested_nutrients=nutrients,
            red_flags=[str(x) for x in (data.get("red_flags") or [])],
            zero_retention=True,
            discarded_upload=True,
        )


def _finding(
    marker: str,
    status: str,
    nutrient: str,
    en: str,
    zh: str,
    ko: str,
) -> CheckupFinding:
    return CheckupFinding(
        marker=marker,
        status=status,
        nutrient=nutrient,
        blurb_en=en,
        blurb_zh=zh,
        blurb_ko=ko,
    )


SAMPLE_CHECKUPS: list[dict[str, Any]] = [
    {
        "id": "sample_fatigue_d_iron",
        "label_en": "Sample · Fatigue · Vit D / Iron noted low",
        "label_zh": "样例 · 疲劳 · 维生素D/铁偏低参考",
        "label_ko": "샘플 · 피로 · 비타민D/철 낮음 참고",
        "result": CheckupResult(
            sample_id="sample_fatigue_d_iron",
            source="sample",
            title_en="Fatigue panel — Vitamin D & Iron toward low end of reference",
            title_zh="疲劳面板 — 维生素 D / 铁 靠近参考区间偏低侧",
            title_ko="피로 패널 — 비타민 D·철이 참고치 하단에 가깝게 표기",
            findings=[
                _finding(
                    "25-OH Vitamin D",
                    "low",
                    "Vitamin D",
                    "Near the low end of the printed reference — ask a GP first.",
                    "靠近参考区间偏低侧 — 先与医生沟通。",
                    "참고치 하단에 가깝습니다 — GP와 먼저 상의하세요.",
                ),
                _finding(
                    "Serum ferritin / Iron studies",
                    "borderline",
                    "Iron",
                    "Near the lower reference band — nutrition cue, not diagnosis.",
                    "靠近参考区间偏低侧 — 一般营养参考，非诊断。",
                    "참고치 하단에 가깝습니다 — 진단이 아닌 영양 참고입니다.",
                ),
                _finding(
                    "Vitamin B12 (optional line)",
                    "noted",
                    "Vitamin B12",
                    "Often compared when fatigue shows on the panel.",
                    "疲劳相关时常见的日常能量代谢参考。",
                    "피로가 보일 때 자주 비교하는 에너지 대사 참고 성분입니다.",
                )
            ],
            suggested_nutrients=["Vitamin D", "Iron", "Vitamin B12"],
            red_flags=[],
        ),
    },
    {
        "id": "sample_lipid_liver",
        "label_en": "Sample · Dining / lipids · liver markers of interest",
        "label_zh": "样例 · 应酬/血脂 · 肝指标关注",
        "label_ko": "샘플 · 회식·지질 · 간 수치 관심",
        "result": CheckupResult(
            sample_id="sample_lipid_liver",
            source="sample",
            title_en="Lifestyle panel — lipids high-side; liver markers need GP review",
            title_zh="生活方式面板 — 血脂偏高侧；肝指标需优先咨询医生",
            title_ko="생활습관 패널 — 지질 상단 · 간 수치는 GP 상담 우선",
            findings=[
                _finding(
                    "Triglycerides / LDL (printed)",
                    "high",
                    "Omega-3",
                    "Lipid lines sit toward the high side of the printed range — Omega-3 is often discussed as a general dietary support topic alongside food changes (not a lipid-lowering prescription).",
                    "血脂相关行靠近参考区间偏高侧 — Omega-3 常作为饮食调整之外的一般营养参考，并非降脂处方。",
                    "지질 항목이 참고치 상단에 가깝습니다 — Omega-3는 식습관 조정과 함께 살펴보는 일반 영양 참고이며 지질 강하 처방이 아닙니다.",
                ),
                _finding(
                    "ALT / AST (liver enzymes)",
                    "borderline",
                    "Milk Thistle",
                    "Liver enzymes are marked for attention on the sheet — pause new supplements and speak with a GP before milk-thistle or other products.",
                    "肝酶在报告上被标关注 — 新增营养补充前请先咨询医生；奶蓟草等仅供后续参考讨论。",
                    "간 효소가 결과지에 관심 표시됨 — 새 영양제 전에 GP와 상담하세요. 밀크씨슬 등은 이후 참고 논의용입니다.",
                ),
                _finding(
                    "Gamma-GT / lifestyle note",
                    "noted",
                    "Vitamin B Complex",
                    "Social-dining / alcohol lifestyle notes sometimes lead people to compare B-complex for everyday metabolism support after medical clearance.",
                    "应酬/饮酒相关备注下，有人会在医生确认后比较复合维生素 B 作为日常代谢营养参考。",
                    "회식·음주 관련 메모가 있으면, 의료 확인 후 B 복합제를 일상 대사 지원으로 비교하는 경우가 있습니다.",
                ),
            ],
            suggested_nutrients=["Omega-3", "Milk Thistle", "Vitamin B Complex"],
            red_flags=["liver"],
        ),
    },
]


def sample_by_id(sample_id: str) -> CheckupResult | None:
    for row in SAMPLE_CHECKUPS:
        if row["id"] == sample_id:
            # Return a fresh copy so callers cannot mutate the catalog.
            return CheckupResult.from_session_dict(row["result"].to_session_dict())
    return None


def sample_label(row: dict[str, Any], lang: str) -> str:
    if lang == LANG_ZH:
        return str(row.get("label_zh") or row.get("label_en") or "")
    if lang == LANG_KO:
        return str(row.get("label_ko") or row.get("label_en") or "")
    return str(row.get("label_en") or "")


# Local fallbacks so camera UI never shows raw key names if i18n reload lags.
_CHECKUP_CAPTURE_COPY: dict[str, dict[str, str]] = {
    "checkup_camera": {
        LANG_EN: "Take a photo of your redacted report",
        LANG_ZH: "用摄像头拍摄已打码报告",
        LANG_KO: "가린 결과지를 카메라로 촬영",
    },
    "checkup_capture_hint": {
        LANG_EN: (
            "Allow camera access in the browser, then tap Take Photo. "
            "If you have no camera or deny permission, use Upload on the right "
            "(gallery / file). Redact names, DOB, Medicare / national ID first — "
            "photo and upload both follow Zero-Retention (discarded after analysis)."
        ),
        LANG_ZH: (
            "请先允许浏览器摄像头权限，然后点击 Take Photo。"
            "若没有摄像头或拒绝权限，请改用右侧上传（相册/文件）。"
            "上传前请遮挡姓名、出生日期、Medicare/身份证等；"
            "拍照与上传均 Zero-Retention（分析后丢弃）。"
        ),
        LANG_KO: (
            "브라우저에서 카메라 권한을 허용한 뒤 Take Photo를 누르세요. "
            "카메라가 없거나 권한을 거부했다면 오른쪽 업로드(갤러리/파일)를 이용하세요. "
            "이름·생년월일·메디케어/주민번호 등을 먼저 가리세요. "
            "촬영·업로드 모두 Zero-Retention(분석 후 폐기)입니다."
        ),
    },
    "checkup_camera_permission": {
        LANG_EN: "Allow camera permission so the Take Photo button can activate.",
        LANG_ZH: "需允许摄像头权限后，Take Photo 才会可用。",
        LANG_KO: "카메라 권한을 허용해야 Take Photo 버튼을 사용할 수 있습니다.",
    },
    "checkup_camera_fallback": {
        LANG_EN: (
            "No camera or permission denied? Use the file upload beside it "
            "(gallery / file picker)."
        ),
        LANG_ZH: "无摄像头或权限被拒绝时，请使用旁边的文件上传（相册/文件选择）。",
        LANG_KO: (
            "카메라가 없거나 권한을 거부했다면 옆의 파일 업로드"
            "(갤러리/파일 선택)를 이용하세요."
        ),
    },
    "checkup_upload": {
        LANG_EN: "Upload redacted report (image or PDF)",
        LANG_ZH: "上传已打码报告（图片或 PDF）",
        LANG_KO: "가린 결과지 업로드 (이미지 또는 PDF)",
    },
    "checkup_inapp_browser": {
        LANG_EN: (
            "In-app browsers (KakaoTalk, WeChat, etc.) often block the camera. "
            "Tap ⋯ → Open in browser (Chrome / Safari), or use Upload on the right "
            "to pick from your gallery."
        ),
        LANG_ZH: (
            "KakaoTalk / WeChat 等内置浏览器常会拦截摄像头。"
            "请点右上角 ⋯ 选择「在浏览器中打开」（Chrome / Safari），"
            "或直接使用右侧 Upload 从相册选图。"
        ),
        LANG_KO: (
            "카카오톡·위챗 등 인앱 브라우저는 카메라 권한을 막을 수 있습니다. "
            "오른쪽 상단 ⋯ → 브라우저에서 열기(Chrome/Safari)를 쓰거나, "
            "오른쪽 Upload로 갤러리 사진을 선택하세요."
        ),
    },
}


def checkup_copy(key: str, lang: str) -> str:
    """Resolve checkup capture UI copy (i18n first, local fallback second).

    Prevents raw keys like ``checkup_camera`` from leaking into the UI when
    Streamlit reloads ``app.py`` before ``i18n`` is refreshed.
    """
    try:
        from i18n import UI, t

        row = UI.get(key) or {}
        if row:
            text = t(key, lang)
            if text and text != key:
                return text
    except Exception:  # noqa: BLE001
        pass
    local = _CHECKUP_CAPTURE_COPY.get(key) or {}
    return (
        local.get(lang)
        or local.get(LANG_EN)
        or local.get(LANG_ZH)
        or local.get(LANG_KO)
        or key
    )


def scrub_diagnostic_language(text: str) -> str:
    """Replace hard diagnostic phrasing with softer reference wording."""
    if not text:
        return text
    cleaned = _DIAGNOSTIC_BAN.sub("reference note", text)
    return cleaned


def checkup_cache_key(image_sha: str) -> str:
    """Versioned session cache key so legacy broken labels are never reused."""
    sha = (image_sha or "").strip()
    if not sha:
        return ""
    if sha.startswith(CHECKUP_CACHE_PREFIX):
        return sha
    return f"{CHECKUP_CACHE_PREFIX}{sha}"


def normalize_label(text: str | None) -> str:
    """Human-readable checkup labels for titles, badges, and body copy.

    Examples:
      IronBelow → Iron Below
      Ironlow → Low Iron
      IronBelow range → Low Iron (Below Reference Range)
    """
    raw = (text or "").strip()
    if not raw:
        return ""
    raw = re.sub(r"[\uFFFD\u00D7\u2297\u25A1\u25FB\u25FC]+", " ", raw)
    raw = re.sub(r"\s+", " ", raw).strip()

    # Split camelCase / digits first so IronBelow → Iron Below before status peel.
    raw = re.sub(r"([a-z])([A-Z])", r"\1 \2", raw)
    raw = re.sub(r"([A-Za-z])(\d)", r"\1 \2", raw)
    raw = re.sub(r"(\d)([A-Za-z])", r"\1 \2", raw)
    raw = re.sub(r"[_/]+", " ", raw)
    raw = re.sub(r"\s+", " ", raw).strip()

    status_code = ""
    parenthetical = ""
    # "Iron Below range" / "Iron Above reference range" → status + nutrient.
    range_match = re.search(
        r"(?i)\s+(below\s*(?:the\s*)?(?:reference\s*)?range|"
        r"above\s*(?:the\s*)?(?:reference\s*)?range)\s*$",
        raw,
    )
    if range_match:
        phrase = re.sub(r"\s+", " ", range_match.group(1)).strip().lower()
        raw = raw[: range_match.start()].strip()
        # Drop a trailing camelCase "Below"/"Above" left on the nutrient.
        raw = re.sub(r"(?i)\s+(below|above)\s*$", "", raw).strip()
        if phrase.startswith("below"):
            status_code, parenthetical = "low", "Below Reference Range"
        else:
            status_code, parenthetical = "high", "Above Reference Range"
    else:
        # Glued lowercase suffix only: Ironlow / VitaminDhigh (no camelCase break).
        compact = re.sub(r"\s+", "", raw)
        glued = re.match(r"(?i)^(.+?)(low|high|borderline|noted)$", compact)
        # Only treat as glued when original had no space before the suffix token
        # and it wasn't introduced solely by camelCase ("Iron Below" stays plain).
        if glued and glued.group(1) and " " not in raw.strip():
            raw = glued.group(1)
            raw = re.sub(r"([a-z])([A-Z])", r"\1 \2", raw)
            token = glued.group(2).lower()
            if token == "low":
                status_code = "low"
            elif token == "high":
                status_code = "high"
            elif "border" in token:
                status_code = "borderline"
            else:
                status_code = "noted"
        else:
            # Explicit spaced status words from the model: "Iron low".
            trail = re.search(r"(?i)\s+(low|high|borderline|noted)\s*$", raw)
            if trail:
                word = trail.group(1).lower()
                raw = raw[: trail.start()].strip()
                status_code = (
                    "borderline"
                    if "border" in word
                    else ("noted" if word == "noted" else word)
                )

    raw = re.sub(r"\s+", " ", raw).strip(" .,;:·-–—")
    if re.search(r"(?i)omega\s*[- ]?\s*3", raw):
        nutrient = "Omega-3"
    else:
        aliases = {
            "vitamind": "Vitamin D",
            "vitd": "Vitamin D",
            "d3": "Vitamin D",
            "vitaminb12": "Vitamin B12",
            "b12": "Vitamin B12",
            "iron": "Iron",
            "ferritin": "Iron",
            "omega3": "Omega-3",
            "magnesium": "Magnesium",
            "zinc": "Zinc",
            "folate": "Folate",
            "folicacid": "Folate",
        }
        key = re.sub(r"[^a-z0-9]+", "", raw.lower())
        if key in aliases:
            nutrient = aliases[key]
        else:
            parts: list[str] = []
            for token in raw.split(" "):
                if not token:
                    continue
                if re.fullmatch(r"[A-Za-z][A-Za-z0-9\-]*", token):
                    up = token.upper()
                    if up in {"B12", "D3", "D2", "ALT", "AST", "GGT", "HDL", "LDL"}:
                        parts.append(up)
                    else:
                        parts.append(token[:1].upper() + token[1:])
                else:
                    parts.append(token)
            nutrient = " ".join(parts).strip() or raw

    if not nutrient:
        return ""
    if status_code == "low":
        label = f"Low {nutrient}"
        if parenthetical:
            label = f"{label} ({parenthetical})"
        return label
    if status_code == "high":
        label = f"High {nutrient}"
        if parenthetical:
            label = f"{label} ({parenthetical})"
        return label
    if status_code == "borderline":
        return f"{nutrient} (Borderline)"
    if status_code == "noted":
        return f"{nutrient} (Noted)" if parenthetical else nutrient
    return nutrient


# Back-compat alias used by older call sites.
def humanize_checkup_field(text: str) -> str:
    return normalize_label(text)


def _nutrient_family(label: str) -> str:
    key = re.sub(r"[^a-z0-9]+", "", (label or "").lower())
    if any(k in key for k in ("iron", "ferritin")):
        return "iron"
    if any(k in key for k in ("vitamind", "vitd", "d3")):
        return "vitamin_d"
    if any(k in key for k in ("b12", "cobalamin")):
        return "b12"
    if "omega" in key or "fishoil" in key:
        return "omega3"
    if "magnesium" in key or key == "mg":
        return "magnesium"
    if "zinc" in key:
        return "zinc"
    if "folate" in key or "folic" in key:
        return "folate"
    return "general"


def build_finding_detail_sections(
    finding: CheckupFinding,
    lang: str = LANG_EN,
) -> list[tuple[str, str]]:
    """Four non-diagnostic detail blocks for one checkup finding card."""
    status = (finding.status or "noted").lower().strip()
    if status not in {"low", "high", "borderline", "noted"}:
        status = "noted"
    nutrient = normalize_label(finding.nutrient) or normalize_label(finding.marker) or "Nutrient"
    family = _nutrient_family(finding.nutrient or finding.marker or nutrient)
    blurb = (finding.blurb(lang) or "").strip()

    # Headings
    if lang == LANG_ZH:
        h = (
            "指标意义与参考背景",
            "饮食与生活检查点",
            "匹配营养成分与选品标准",
            "服用注意与专业咨询",
        )
    elif lang == LANG_KO:
        h = (
            "지표 의미 및 참고 맥락",
            "식단·생활 체크포인트",
            "매칭 영양 성분 및 제품 선택 기준",
            "복용 주의 및 전문가 상담",
        )
    else:
        h = (
            "What this marker means (reference context)",
            "Diet & lifestyle checkpoints",
            "Matching nutrients & product criteria",
            "Use cautions & professional advice",
        )

    # Family-specific copy (EN base; ZH/KO variants below).
    catalog: dict[str, dict[str, tuple[str, str, str, str]]] = {
        "iron": {
            "en": (
                f"{nutrient} is often reviewed against a printed reference interval on panels. "
                f"A {status} cue here is a nutrition-shopping hint only — not a diagnosis.",
                "Pair iron-rich foods (lean red meat, legumes, fortified cereals) with vitamin C sources. "
                "Leave a gap between tea/coffee and iron-containing meals when comparing supplements.",
                "Shop for Iron; vitamin C can support absorption. Check element form, elemental amount on the label, "
                "and KR/CN/AU customs rules before packing for travel.",
                "Iron can interact with some medicines (e.g. thyroid or antibiotic timing). "
                "Ask a GP or pharmacist before starting or changing any supplement.",
            ),
            "zh": (
                f"{nutrient} 常对照报告上的参考区间阅读。此处「{status}」仅作营养选购参考，不是诊断。",
                "铁含量较高的食物（瘦红肉、豆类、强化谷物）可搭配维C来源；喝茶/咖啡与补铁餐尽量错开。",
                "可匹配：铁，维C有助于吸收。选购时看元素形态与含量，并核对 KR/CN/AU 通关要求。",
                "铁剂可能与部分药物（如甲状腺药、部分抗生素）在服用时间上冲突。开始或调整前请咨询医生/药师。",
            ),
            "ko": (
                f"{nutrient}는 결과지의 참고 구간과 함께 보는 경우가 많습니다. "
                f"여기 '{status}' 단서는 영양 쇼핑 참고용이며 진단이 아닙니다.",
                "철이 든 식품(살코기·콩류·강화 시리얼)은 비타민 C와 함께, 차·커피와는 간격을 두면 비교에 도움이 됩니다.",
                "매칭: 철분, 흡수 보조로 비타민 C. 제형·함량 표기를 확인하고 KR/CN/AU 통관 기준도 체크하세요.",
                "철분은 일부 약(갑상선약·항생제 등)과 복용 간격이 필요할 수 있습니다. 시작·변경 전 GP·약사와 상담하세요.",
            ),
        },
        "vitamin_d": {
            "en": (
                f"{nutrient} status on panels is usually compared to a lab reference range. "
                f"Treat a {status} cue as a shopping signal, not a medical conclusion.",
                "Short safe sunlight habits and vitamin D–containing foods (oily fish, eggs, fortified milk) "
                "are common lifestyle checks when browsing D3 products.",
                "Match Vitamin D (often D3). Compare IU or µg on the label and confirm destination customs limits.",
                "High-dose D and some medicines need clinician input. Confirm with a GP/pharmacist before use.",
            ),
            "zh": (
                f"{nutrient} 通常对照实验室参考范围阅读。「{status}」仅供选购参考，非医疗结论。",
                "可关注安全日照习惯与富含维D食物（深海鱼、蛋、强化乳）；浏览 D3 产品时作生活对照。",
                "匹配：维生素 D（多为 D3）。比较标签 IU/µg，并确认目的地通关限量。",
                "高剂量维D及部分药物需专业意见。使用前咨询医生/药师。",
            ),
            "ko": (
                f"{nutrient}는 보통 검사실 참고 범위와 함께 봅니다. '{status}'는 쇼핑 신호일 뿐 의학적 결론이 아닙니다.",
                "안전한 햇빛 습관과 비타민 D 식품(등푸른 생선·달걀·강화 우유)을 D3 제품 비교 시 참고하세요.",
                "매칭: 비타민 D(대개 D3). 라벨 IU/µg를 비교하고 목적지 통관 한도를 확인하세요.",
                "고용량 D와 일부 약물은 전문가 확인이 필요합니다. 사용 전 GP·약사와 상의하세요.",
            ),
        },
        "b12": {
            "en": (
                f"{nutrient} appears on many blood panels beside a reference interval. "
                f"A {status} note guides nutrient comparison only.",
                "If you eat little animal food, check fortified foods or discuss B12 forms when comparing products.",
                "Match Vitamin B12 (cyanocobalamin or methylcobalamin). Compare µg strength and customs rules.",
                "B12 can matter with some prescriptions and absorption conditions — ask a GP/pharmacist first.",
            ),
            "zh": (
                f"{nutrient} 常与参考区间一并出现。此处「{status}」只用于营养对比，不是诊断。",
                "动物性食物较少时，可关注强化食品，并比较 B12 不同剂型。",
                "匹配：维生素 B12（氰钴胺/甲钴胺）。比较 µg 含量与通关规则。",
                "B12 可能与处方药或吸收情况相关 — 使用前咨询医生/药师。",
            ),
            "ko": (
                f"{nutrient}는 참고 구간과 함께 표시되는 경우가 많습니다. '{status}'는 영양 비교용입니다.",
                "동물성 식품이 적다면 강화식품을 보고, B12 제형을 비교해 보세요.",
                "매칭: 비타민 B12(시아노/메틸코발라민). µg 함량과 통관 규칙을 확인하세요.",
                "B12는 처방약·흡수 상태에 따라 달라질 수 있습니다. 사용 전 GP·약사와 상담하세요.",
            ),
        },
        "omega3": {
            "en": (
                f"{nutrient} / lipid-related cues are read against printed reference notes. "
                f"A {status} signal is for product comparison, not treatment claims.",
                "Oily fish twice weekly is a common diet checkpoint when comparing fish-oil or algae Omega-3.",
                "Match Omega-3 (EPA/DHA). Compare mg EPA+DHA, freshness dating, and KR/CN/AU bottle limits.",
                "Omega-3 may affect bleeding risk with some medicines — confirm with a GP/pharmacist.",
            ),
            "zh": (
                f"{nutrient}/血脂相关线索需对照打印参考说明。「{status}」用于产品对比，不作疗效承诺。",
                "比较鱼油/藻油 Omega-3 时，可对照每周两次深海鱼等饮食习惯。",
                "匹配：Omega-3（EPA/DHA）。比较 EPA+DHA 毫克数、新鲜度日期与 KR/CN/AU 瓶数限制。",
                "Omega-3 可能与部分药物的出血风险相关 — 请先咨询医生/药师。",
            ),
            "ko": (
                f"{nutrient}/지질 관련 단서는 인쇄된 참고 설명과 함께 봅니다. '{status}'는 제품 비교용입니다.",
                "피시오일·조류 오메가3 비교 시 주 2회 등푸른 생선 같은 식습관을 체크하세요.",
                "매칭: 오메가3(EPA/DHA). EPA+DHA mg·신선도·KR/CN/AU 병수 한도를 확인하세요.",
                "오메가3는 일부 약과 출혈 위험에 영향할 수 있습니다. GP·약사와 먼저 확인하세요.",
            ),
        },
        "magnesium": {
            "en": (
                f"{nutrient} is a common shopping cue beside panel reference text. "
                f"Interpret {status} as non-diagnostic guidance.",
                "Nuts, seeds, and leafy greens are everyday diet checks when comparing magnesium forms.",
                "Match Magnesium (citrate, glycinate, oxide differ). Compare elemental mg and customs packing.",
                "Magnesium may loosen stools and interact with some drugs — ask a pharmacist/GP.",
            ),
            "zh": (
                f"{nutrient} 常作为报告旁的选购线索。「{status}」为非诊断参考。",
                "比较镁剂时，可对照坚果、种子、绿叶菜等日常饮食。",
                "匹配：镁（柠檬酸/甘氨酸/氧化物等形态不同）。比较元素镁毫克与通关打包。",
                "镁可能引起腹泻，并与部分药物相互影响 — 请咨询药师/医生。",
            ),
            "ko": (
                f"{nutrient}는 결과지 참고 문구 옆의 쇼핑 단서로 자주 쓰입니다. '{status}'는 비진단 안내입니다.",
                "마그네슘 제형 비교 시 견과·씨앗·녹엽 채소를 일상 체크로 보세요.",
                "매칭: 마그네슘(시트레이트/글리시네이트/옥사이드 등). 원소 mg과 통관 포장을 확인하세요.",
                "마그네슘은 설사를 유발하거나 일부 약과 상호작용할 수 있습니다. 약사·GP와 상담하세요.",
            ),
        },
        "zinc": {
            "en": (
                f"{nutrient} markers are compared with reference intervals on many reports. "
                f"Use a {status} cue only for nutrient matching.",
                "Meat, shellfish, and seeds are common diet anchors when browsing zinc products.",
                "Match Zinc. Compare elemental mg, avoid megadoses, and check destination customs.",
                "Long-term high zinc can affect copper balance — discuss with a GP/pharmacist.",
            ),
            "zh": (
                f"{nutrient} 多与参考区间对照。「{status}」仅用于营养匹配。",
                "浏览锌产品时，可对照肉类、贝类、种子等饮食来源。",
                "匹配：锌。比较元素锌毫克，避免超大剂量，并核对通关。",
                "长期高锌可能影响铜平衡 — 请与医生/药师讨论。",
            ),
            "ko": (
                f"{nutrient}는 참고 구간과 함께 보는 경우가 많습니다. '{status}'는 영양 매칭용입니다.",
                "아연 제품 비교 시 고기·조개류·씨앗을 식단 기준으로 참고하세요.",
                "매칭: 아연. 원소 mg을 비교하고 과대 용량을 피하며 통관을 확인하세요.",
                "장기 고아연은 구리 균형에 영향할 수 있습니다. GP·약사와 상의하세요.",
            ),
        },
        "folate": {
            "en": (
                f"{nutrient} is listed with reference ranges on many panels. "
                f"A {status} note supports shopping comparison only.",
                "Leafy greens and legumes are everyday diet checks alongside folate/folic acid products.",
                "Match Folate / folic acid; B12 is often compared together. Check µg and customs labels.",
                "Folate dosing needs care with some medicines — confirm with a GP/pharmacist.",
            ),
            "zh": (
                f"{nutrient} 常与参考范围一并列出。「{status}」只支持选购对比。",
                "叶酸产品可对照绿叶菜、豆类等日常饮食。",
                "匹配：叶酸；常与 B12 一并比较。核对 µg 与通关标签。",
                "叶酸剂量需结合部分药物情况 — 请咨询医生/药师。",
            ),
            "ko": (
                f"{nutrient}는 참고 범위와 함께 표시되는 경우가 많습니다. '{status}'는 쇼핑 비교용입니다.",
                "엽산 제품은 녹엽·콩류 같은 일상 식단과 함께 체크하세요.",
                "매칭: 엽산; B12와 함께 비교하는 경우가 많습니다. µg와 통관 표기를 확인하세요.",
                "엽산 용량은 일부 약과 함께 주의가 필요합니다. GP·약사와 확인하세요.",
            ),
        },
        "general": {
            "en": (
                f"{nutrient} is shown beside printed reference cues on this redacted panel. "
                f"A {status} signal is general nutrition information — not a diagnosis.",
                "Review everyday meals, sleep, and activity as lifestyle checkpoints while comparing related nutrients.",
                f"Match {nutrient} and related co-nutrients. Compare label strength, form, and KR/CN/AU customs packing.",
                "Supplements can interact with prescriptions. Speak with a GP or pharmacist before use.",
            ),
            "zh": (
                f"{nutrient} 出现在已打码报告的参考线索旁。「{status}」为一般营养信息，不是诊断。",
                "比较相关营养素时，可对照日常饮食、睡眠与活动等生活检查点。",
                f"匹配：{nutrient} 及相关协同营养素。比较含量、剂型与 KR/CN/AU 通关打包。",
                "营养补充可能与处方药相互影响。使用前请咨询医生或药师。",
            ),
            "ko": (
                f"{nutrient}는 가린 결과지의 참고 단서 옆에 표시됩니다. '{status}'는 일반 영양 정보이며 진단이 아닙니다.",
                "관련 영양소를 비교할 때 일상 식사·수면·활동을 생활 체크포인트로 보세요.",
                f"매칭: {nutrient} 및 관련 보조 영양소. 함량·제형·KR/CN/AU 통관 포장을 비교하세요.",
                "영양제는 처방약과 상호작용할 수 있습니다. 사용 전 GP·약사와 상담하세요.",
            ),
        },
    }
    lang_key = "zh" if lang == LANG_ZH else ("ko" if lang == LANG_KO else "en")
    bodies = catalog.get(family, catalog["general"]).get(lang_key) or catalog["general"]["en"]
    # Optionally prepend model blurb into section 1 when it adds non-empty context.
    meaning = bodies[0]
    if blurb and blurb.lower() not in meaning.lower():
        meaning = f"{blurb} {meaning}".strip()
    return [
        (h[0], meaning),
        (h[1], bodies[1]),
        (h[2], bodies[2]),
        (h[3], bodies[3]),
    ]


def checkup_vision_prompt(lang: str = LANG_EN) -> str:
    """Lean non-diagnostic JSON prompt — short blurbs, no prose essays."""
    ban = (
        "NOT a diagnosis. Ignore names/DOB/IDs. "
        "Use only printed reference cues → low|borderline|high|noted. "
        "Map to nutrients people compare (Vitamin D, Iron, Omega-3, Vitamin B12…). "
        "Liver(ALT/AST/GGT) or kidney(eGFR/creatinine) of concern → red_flags only."
    )
    schema = (
        "Return ONLY compact JSON (max 5 findings; each blurb ≤80 chars). "
        "Use spaced human labels (e.g. 'Iron', 'Vitamin D') — never glue status "
        "onto names (not 'Ironlow'). status must be exactly low|borderline|high|noted. "
        '{"title_en":str,"title_zh":str,"title_ko":str,'
        '"findings":[{"marker":str,"status":"low|borderline|high|noted",'
        '"nutrient":str,"blurb_en":str,"blurb_zh":str,"blurb_ko":str}],'
        '"suggested_nutrients":[str],'
        '"red_flags":["liver"|"kidney"]}'
    )
    if lang == LANG_ZH:
        task = "从已打码体检单提取参考区间营养线索，输出短 JSON，勿写长文。"
    elif lang == LANG_KO:
        task = "가려진 검진지에서 참고치 기반 영양 단서만 짧은 JSON으로 추출하세요. 장문 금지."
    else:
        task = (
            "Extract reference-range nutrition cues from this redacted panel. "
            "Short JSON only — no long prose."
        )
    return f"{ban}\n{task}\n{schema}"


def _result_from_vision_json(data: dict[str, Any], source: str) -> CheckupResult:
    findings: list[CheckupFinding] = []
    for raw in data.get("findings") or []:
        if not isinstance(raw, dict):
            continue
        nutrient_raw = scrub_diagnostic_language(str(raw.get("nutrient") or "").strip())
        # Keep bare nutrient for matching; strip glued status for the stored field.
        status = str(raw.get("status") or "noted").lower().strip()
        status = re.sub(r"[^a-z]", "", status)
        if status not in {"low", "borderline", "high", "noted"}:
            if status.endswith("low"):
                status = "low"
            elif status.endswith("high"):
                status = "high"
            elif "border" in status:
                status = "borderline"
            else:
                status = "noted"
        # If nutrient still embeds status (Ironlow), peel into clean nutrient + status.
        nutrient_norm = normalize_label(nutrient_raw)
        if nutrient_norm.lower().startswith(("low ", "high ")):
            # Extract nutrient after status word for storage; status already set.
            nutrient = re.sub(r"(?i)^(low|high)\s+", "", nutrient_norm)
            nutrient = re.sub(r"\s*\([^)]*\)\s*$", "", nutrient).strip() or nutrient_norm
        else:
            nutrient = re.sub(r"\s*\([^)]*\)\s*$", "", nutrient_norm).strip() or nutrient_norm
        if not nutrient:
            continue

        def _short(text: str, n: int = 80) -> str:
            blob = scrub_diagnostic_language(re.sub(r"\s+", " ", text).strip())
            blob = re.sub(r"[\uFFFD\u00D7\u2297\u25A1]+", "", blob).strip()
            blob = normalize_label(blob) if len(blob.split()) <= 4 else blob
            if len(blob) <= n:
                return blob
            cut = blob[: n - 1]
            if " " in cut[24:]:
                cut = cut.rsplit(" ", 1)[0]
            return cut.rstrip(".,;:·-–— ") + "…"

        findings.append(
            CheckupFinding(
                marker=normalize_label(
                    scrub_diagnostic_language(str(raw.get("marker") or "Marker"))
                )[:64]
                or "Marker",
                status=status,
                nutrient=nutrient[:48],
                blurb_en=_short(str(raw.get("blurb_en") or "")),
                blurb_zh=_short(str(raw.get("blurb_zh") or "")),
                blurb_ko=_short(str(raw.get("blurb_ko") or "")),
            )
        )
        if len(findings) >= 5:
            break
    nutrients: list[str] = []
    for n in data.get("suggested_nutrients") or []:
        cleaned = normalize_label(scrub_diagnostic_language(str(n).strip()))
        cleaned = re.sub(r"(?i)^(low|high)\s+", "", cleaned)
        cleaned = re.sub(r"\s*\([^)]*\)\s*$", "", cleaned).strip()
        if cleaned and cleaned not in nutrients:
            nutrients.append(cleaned)
    for f in findings:
        if f.nutrient and f.nutrient not in nutrients:
            nutrients.append(f.nutrient)
    flags = []
    for flag in data.get("red_flags") or []:
        key = str(flag).lower().strip()
        if key in {"liver", "kidney"} and key not in flags:
            flags.append(key)
    # Heuristic red-flag boost from marker names.
    blob = " ".join(f.marker.lower() for f in findings)
    if any(k in blob for k in ("alt", "ast", "ggt", "liver", "간", "肝")):
        if "liver" not in flags:
            flags.append("liver")
    if any(k in blob for k in ("egfr", "creatinine", "kidney", "신장", "肾")):
        if "kidney" not in flags:
            flags.append("kidney")
    return CheckupResult(
        sample_id="upload",
        source=source,
        title_en=scrub_diagnostic_language(
            str(data.get("title_en") or "Checkup reference summary")
        ),
        title_zh=scrub_diagnostic_language(
            str(data.get("title_zh") or "体检参考摘要")
        ),
        title_ko=scrub_diagnostic_language(
            str(data.get("title_ko") or "검진 참고 요약")
        ),
        findings=findings,
        suggested_nutrients=nutrients[:8],
        red_flags=flags,
        discarded_upload=True,
    )


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _crop_report_margins(img: Any, *, margin_ratio: float = 0.06, min_margin: int = 32) -> Any:
    """Gently trim only large empty margins — never clip printed values."""
    from PIL import ImageOps  # type: ignore

    gray = ImageOps.grayscale(img)
    # Content = ink/numbers darker than near-white paper.
    mask = gray.point(lambda p: 255 if p < 235 else 0)
    bbox = mask.getbbox()
    if not bbox:
        return img
    left, top, right, bottom = bbox
    w, h = img.size
    pad_x = max(min_margin, int(w * margin_ratio))
    pad_y = max(min_margin, int(h * margin_ratio))
    left = max(0, left - pad_x)
    top = max(0, top - pad_y)
    right = min(w, right + pad_x)
    bottom = min(h, bottom + pad_y)
    cropped = img.crop((left, top, right, bottom))
    cw, ch = cropped.size
    # Keep most of the page — only crop when margins are clearly excess.
    if cw < w * 0.55 or ch < h * 0.55:
        return img
    if (cw * ch) >= 0.78 * (w * h):
        return img
    return cropped


def _encode_checkup_jpeg(img: Any, *, quality: int) -> bytes:
    buf = io.BytesIO()
    img.save(
        buf,
        format="JPEG",
        quality=quality,
        optimize=True,
        progressive=True,
    )
    return buf.getvalue()


def compress_checkup_image(
    image_bytes: bytes,
    *,
    mime: str = "image/jpeg",
    max_edge: int = CHECKUP_MAX_EDGE_PX,
    quality: int = CHECKUP_JPEG_QUALITY,
    crop: bool = True,
) -> tuple[bytes, str]:
    """In-memory shrink for checkup panels: long edge ≤1600, JPEG q≈0.82.

    Avoids aggressive crop/contrast that can crush small printed numbers.
    Never writes disk. PDFs pass through unchanged.
    """
    if not image_bytes:
        return b"", "image/jpeg"
    low_mime = (mime or "").lower()
    if "pdf" in low_mime:
        return image_bytes, mime or "application/pdf"
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        return image_bytes, mime or "image/jpeg"
    try:
        with Image.open(io.BytesIO(image_bytes)) as opened:
            img = opened.convert("RGB")
            if crop:
                img = _crop_report_margins(img)
            # No autocontrast/contrast boost — keeps faint print readable after JPEG.
            w, h = img.size
            longest = max(w, h)
            # Upscale tiny phone crops slightly toward the readable floor.
            if longest < CHECKUP_MIN_EDGE_PX:
                scale_up = CHECKUP_MIN_EDGE_PX / float(max(longest, 1))
                if scale_up > 1.05:
                    img = img.resize(
                        (max(1, int(w * scale_up)), max(1, int(h * scale_up))),
                        Image.Resampling.LANCZOS,
                    )
                    w, h = img.size
                    longest = max(w, h)
            if longest > max_edge:
                scale = max_edge / float(longest)
                img = img.resize(
                    (max(1, int(w * scale)), max(1, int(h * scale))),
                    Image.Resampling.LANCZOS,
                )
            prepared = _encode_checkup_jpeg(img, quality=quality)
            # Soft second pass only for very large payloads — keep ≥1400 edge & q≥78.
            if len(prepared) > CHECKUP_TARGET_BYTES:
                w2, h2 = img.size
                scale2 = min(1.0, float(CHECKUP_MIN_EDGE_PX) / float(max(w2, h2, 1)))
                if scale2 < 1.0:
                    img = img.resize(
                        (max(1, int(w2 * scale2)), max(1, int(h2 * scale2))),
                        Image.Resampling.LANCZOS,
                    )
                prepared = _encode_checkup_jpeg(img, quality=max(78, min(quality, 80)))
            return prepared, "image/jpeg"
    except Exception as exc:  # noqa: BLE001
        logger.exception("compress_checkup_image failed: %s", exc)
        return image_bytes, mime or "image/jpeg"


def cache_get_result(
    cache: dict[str, Any] | None,
    image_sha: str,
) -> CheckupResult | None:
    """Session-only structured result cache — never stores image bytes."""
    if not cache or not image_sha:
        return None
    raw = cache.get(image_sha)
    if not isinstance(raw, dict):
        return None
    return CheckupResult.from_session_dict(raw)


def cache_put_result(
    cache: dict[str, Any] | None,
    image_sha: str,
    result: CheckupResult,
) -> dict[str, Any]:
    bucket: dict[str, Any] = cache if isinstance(cache, dict) else {}
    if not image_sha:
        return bucket
    bucket[image_sha] = result.to_session_dict()
    # Cap session memory — keep newest ~12 hashes.
    if len(bucket) > 12:
        for old in list(bucket.keys())[:-12]:
            bucket.pop(old, None)
    return bucket


def _merge_checkup_status(current: str, incoming: str) -> str:
    """Keep the most actionable failure when walking model fallbacks."""
    if not current:
        return incoming
    if not incoming:
        return current
    return (
        incoming
        if _CHECKUP_STATUS_RANK.get(incoming, 0) >= _CHECKUP_STATUS_RANK.get(current, 0)
        else current
    )


def _map_transport_status(raw_status: str) -> str:
    """Map scan_bottle classifier labels onto checkup UI status codes."""
    if raw_status in {"auth_error"}:
        # Key present but rejected — distinct from empty/missing key.
        return "vision_http_error"
    if raw_status in {"timeout", "network_error", "quota_error", "http_error"}:
        return "timeout" if raw_status == "timeout" else "vision_http_error"
    if raw_status in {"sdk_error", "sdk_missing"}:
        return "vision_error"
    return "vision_http_error"


def _log_checkup_exc(
    where: str,
    *,
    model: str = "",
    exc: BaseException | None = None,
    status_code: int | None = None,
    detail: str = "",
) -> None:
    """Railway-friendly error line — never logs API keys or image bytes."""
    etype = type(exc).__name__ if exc is not None else "-"
    msg = ""
    if exc is not None:
        msg = str(exc).replace("\n", " ")[:240]
    if detail:
        detail = detail.replace("\n", " ")[:240]
    logger.error(
        "checkup_vision %s model=%s exc_type=%s status_code=%s detail=%s msg=%s",
        where,
        model or "-",
        etype,
        status_code if status_code is not None else "-",
        detail or "-",
        msg or "-",
    )


def _gemini_candidate_text(body: dict[str, Any]) -> tuple[str, str]:
    """Extract model text + finishReason; never raises on sparse payloads."""
    cands = body.get("candidates") if isinstance(body, dict) else None
    if not isinstance(cands, list) or not cands:
        return "", "NO_CANDIDATES"
    first = cands[0] if isinstance(cands[0], dict) else {}
    finish = str(first.get("finishReason") or "") or "UNKNOWN"
    parts = ((first.get("content") or {}) if isinstance(first.get("content"), dict) else {}).get(
        "parts"
    ) or []
    chunks: list[str] = []
    for part in parts:
        if isinstance(part, dict) and part.get("text"):
            chunks.append(str(part["text"]))
    return "".join(chunks), finish


def _analyze_with_openai(
    image_bytes: bytes, mime: str, lang: str
) -> tuple[CheckupResult | None, str]:
    api_key = _env_key("OPENAI_API_KEY")
    if not api_key:
        logger.error(
            "checkup_vision openai skipped: OPENAI_API_KEY empty (distinct from call failure)"
        )
        return None, "no_vision_key"
    try:
        from openai import OpenAI
    except ImportError as exc:
        _log_checkup_exc("openai_sdk_missing", exc=exc)
        return None, "vision_error"
    model = OPENAI_MODEL or "gpt-4o-mini"
    timeout_s = float(CHECKUP_VISION_TIMEOUT_SEC)
    try:
        client = OpenAI(api_key=api_key, timeout=timeout_s)
        b64 = base64.b64encode(image_bytes).decode("ascii")
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": checkup_vision_prompt(lang)},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime};base64,{b64}"},
                        },
                    ],
                }
            ],
            max_tokens=CHECKUP_MAX_OUTPUT_TOKENS,
            temperature=0,
            timeout=timeout_s,
        )
        text = resp.choices[0].message.content or ""
        data = _parse_json_blob(text)
        if not data:
            _log_checkup_exc(
                "openai_parse",
                model=model,
                detail=f"text_len={len(text)} preview={text[:80]!r}",
            )
            return None, "vision_parse_error"
        logger.info("checkup_vision openai ok model=%s text_len=%s", model, len(text))
        return _result_from_vision_json(data, "vision_openai"), "ok"
    except Exception as exc:  # noqa: BLE001
        raw_status, _en, _zh = _classify_http_error(exc)
        low = str(exc).lower()
        if "auth" in low or "401" in low or "incorrect api key" in low:
            mapped = "vision_http_error"
            code = 401
        elif "429" in low or "quota" in low or "rate" in low:
            mapped = "vision_http_error"
            code = 429
        elif raw_status == "timeout" or "timed out" in low or "timeout" in low:
            mapped = "timeout"
            code = None
        else:
            mapped = _map_transport_status(raw_status)
            code = None
        _log_checkup_exc(
            "openai_call",
            model=model,
            exc=exc,
            status_code=code,
            detail=f"mapped={mapped} raw={raw_status}",
        )
        return None, mapped


def _analyze_with_gemini(
    image_bytes: bytes, mime: str, lang: str
) -> tuple[CheckupResult | None, str]:
    import urllib.error
    import urllib.request

    api_key = _env_key("GEMINI_API_KEY", "GOOGLE_API_KEY")
    if not api_key:
        logger.error(
            "checkup_vision gemini skipped: GEMINI/GOOGLE API key empty "
            "(distinct from call failure)"
        )
        return None, "no_vision_key"
    prompt = checkup_vision_prompt(lang)
    b64 = base64.b64encode(image_bytes).decode("ascii")
    last_status = "vision_error"
    timeout_s = float(CHECKUP_VISION_TIMEOUT_SEC)
    logger.info(
        "checkup_vision gemini start models=%s timeout_s=%s max_tokens=%s bytes=%s mime=%s",
        list(CHECKUP_GEMINI_MODELS),
        timeout_s,
        CHECKUP_MAX_OUTPUT_TOKENS,
        len(image_bytes),
        mime,
    )
    for model in CHECKUP_GEMINI_MODELS:
        # One transient retry on 503 / timeout for the same model.
        attempts = 2
        for attempt in range(1, attempts + 1):
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model}:generateContent?key={api_key}"
            )
            payload = {
                "contents": [
                    {
                        "parts": [
                            {"text": prompt},
                            {
                                "inline_data": {
                                    "mime_type": mime,
                                    "data": b64,
                                }
                            },
                        ]
                    }
                ],
                "generationConfig": {
                    "temperature": 0,
                    "maxOutputTokens": CHECKUP_MAX_OUTPUT_TOKENS,
                    "responseMimeType": "application/json",
                },
            }
            try:
                req = urllib.request.Request(
                    url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=timeout_s) as resp:  # noqa: S310
                    raw_body = resp.read().decode("utf-8", "ignore")
                    http_code = int(getattr(resp, "status", 200) or 200)
                try:
                    body = json.loads(raw_body)
                except json.JSONDecodeError as exc:
                    _log_checkup_exc(
                        "gemini_body_json",
                        model=model,
                        exc=exc,
                        status_code=http_code,
                        detail=f"attempt={attempt} body_len={len(raw_body)}",
                    )
                    last_status = _merge_checkup_status(last_status, "vision_parse_error")
                    break

                if isinstance(body, dict) and body.get("error"):
                    err = body["error"] if isinstance(body["error"], dict) else {}
                    err_code = int(err.get("code") or 0) or None
                    err_msg = str(err.get("message") or err)[:240]
                    err_status = str(err.get("status") or "")
                    _log_checkup_exc(
                        "gemini_api_error",
                        model=model,
                        status_code=err_code,
                        detail=f"attempt={attempt} status={err_status} msg={err_msg}",
                    )
                    low = err_msg.lower()
                    if err_code in {401, 403} or "api key" in low or "permission" in low:
                        return None, "vision_http_error"
                    if err_code == 404:
                        # Retired model id — skip retries, try next model.
                        last_status = _merge_checkup_status(
                            last_status, "vision_http_error"
                        )
                        break
                    if err_code in {429, 503} or "high demand" in low or "unavailable" in low:
                        last_status = _merge_checkup_status(
                            last_status, "vision_http_error"
                        )
                        if attempt < attempts:
                            continue
                        break
                    last_status = _merge_checkup_status(last_status, "vision_http_error")
                    break

                text, finish = _gemini_candidate_text(body if isinstance(body, dict) else {})
                data = _parse_json_blob(text or "")
                if data:
                    logger.info(
                        "checkup_vision gemini ok model=%s attempt=%s "
                        "finish=%s text_len=%s",
                        model,
                        attempt,
                        finish,
                        len(text or ""),
                    )
                    return _result_from_vision_json(data, "vision_gemini"), "ok"

                _log_checkup_exc(
                    "gemini_parse",
                    model=model,
                    status_code=http_code,
                    detail=(
                        f"attempt={attempt} finish={finish} text_len={len(text or '')} "
                        f"preview={(text or '')[:80]!r}"
                    ),
                )
                last_status = _merge_checkup_status(last_status, "vision_parse_error")
                # MAX_TOKENS / empty — next model may succeed; no same-model retry.
                break

            except urllib.error.HTTPError as exc:
                code = int(getattr(exc, "code", 0) or 0)
                body_preview = ""
                try:
                    body_preview = exc.read(400).decode("utf-8", "ignore")
                except Exception:  # noqa: BLE001
                    body_preview = ""
                _log_checkup_exc(
                    "gemini_http",
                    model=model,
                    exc=exc,
                    status_code=code,
                    detail=f"attempt={attempt} body={body_preview[:200]!r}",
                )
                if code in {401, 403}:
                    return None, "vision_http_error"
                if code == 404:
                    last_status = _merge_checkup_status(last_status, "vision_http_error")
                    break
                if code in {429, 500, 502, 503, 504}:
                    last_status = _merge_checkup_status(last_status, "vision_http_error")
                    if attempt < attempts:
                        continue
                    break
                last_status = _merge_checkup_status(last_status, "vision_http_error")
                break
            except (urllib.error.URLError, TimeoutError) as exc:
                raw_status, _en, _zh = _classify_http_error(exc)
                mapped = _map_transport_status(raw_status)
                _log_checkup_exc(
                    "gemini_transport",
                    model=model,
                    exc=exc,
                    detail=f"attempt={attempt} mapped={mapped} raw={raw_status}",
                )
                last_status = _merge_checkup_status(last_status, mapped)
                if mapped == "timeout" and attempt < attempts:
                    continue
                break
            except OSError as exc:
                raw_status, _en, _zh = _classify_http_error(exc)
                mapped = _map_transport_status(raw_status)
                _log_checkup_exc(
                    "gemini_os",
                    model=model,
                    exc=exc,
                    detail=f"attempt={attempt} mapped={mapped} raw={raw_status}",
                )
                last_status = _merge_checkup_status(last_status, mapped)
                if mapped == "timeout" and attempt < attempts:
                    continue
                break
            except Exception as exc:  # noqa: BLE001
                _log_checkup_exc(
                    "gemini_unexpected",
                    model=model,
                    exc=exc,
                    detail=f"attempt={attempt}",
                )
                last_status = _merge_checkup_status(last_status, "vision_error")
                break
    logger.error(
        "checkup_vision gemini exhausted models last_status=%s",
        last_status,
    )
    return None, last_status


def _run_vision_once(
    compressed: bytes, out_mime: str, lang: str
) -> tuple[CheckupResult | None, str]:
    """One Vision pass. Returns (result, status) where status is ok|*_error."""
    if not vision_keys_present():
        logger.error(
            "checkup_vision aborted: no GEMINI/OPENAI key configured "
            "(status=no_vision_key)"
        )
        return None, "no_vision_key"
    result: CheckupResult | None = None
    status = "vision_error"
    try:
        if gemini_key_present():
            result, status = _analyze_with_gemini(compressed, out_mime, lang)
            logger.info(
                "checkup_vision gemini pass done status=%s has_result=%s",
                status,
                result is not None,
            )
        if result is None and openai_key_present():
            # Fall through to OpenAI on transient Gemini failures (not missing-key).
            if status == "no_vision_key":
                status = "vision_error"
            result, status = _analyze_with_openai(compressed, out_mime, lang)
            logger.info(
                "checkup_vision openai pass done status=%s has_result=%s",
                status,
                result is not None,
            )
        elif result is None and not openai_key_present() and status != "no_vision_key":
            logger.warning(
                "checkup_vision no openai fallback key; keeping status=%s",
                status,
            )
    except Exception as exc:  # noqa: BLE001
        _log_checkup_exc("vision_pass_crash", exc=exc)
        return None, "vision_error"
    if result is not None:
        if not result.findings and not result.suggested_nutrients:
            _log_checkup_exc(
                "vision_empty_result",
                detail=f"source={result.source}",
            )
            return None, "vision_parse_error"
        return result, "ok"
    return None, status


def analyze_checkup_upload(
    image_bytes: bytes | None,
    *,
    mime: str = "image/jpeg",
    lang: str = LANG_EN,
    filename: str = "",
    session_cache: dict[str, Any] | None = None,
) -> tuple[CheckupResult | None, str, dict[str, Any]]:
    """Analyze in RAM only. Caller must drop `image_bytes` after return.

    Returns (result|None, status_code, updated_session_cache).
    Never writes the upload to disk or returns bytes in the result.
    Session cache stores structured JSON only (keyed by SHA-256 of compressed bytes).
    On first Vision miss, retries with a gentler no-crop / higher-quality resize.
    """
    cache: dict[str, Any] = session_cache if isinstance(session_cache, dict) else {}
    load_vision_env()
    if not image_bytes:
        return None, "empty", cache
    if len(image_bytes) > 12 * 1024 * 1024:
        return None, "too_large", cache

    raw_for_retry = image_bytes
    compressed, out_mime = compress_checkup_image(
        image_bytes, mime=mime, max_edge=CHECKUP_MAX_EDGE_PX, quality=CHECKUP_JPEG_QUALITY, crop=True
    )
    image_bytes = None  # noqa: F841 — Zero-Retention: drop original ASAP
    if not compressed:
        logger.warning("checkup compress produced empty buffer")
        return None, "compress_fail", cache

    image_sha = sha256_bytes(compressed)
    cache_key = checkup_cache_key(image_sha)
    cached = cache_get_result(cache, cache_key)
    if cached is not None:
        cached.discarded_upload = True
        compressed = b""
        raw_for_retry = None  # type: ignore[assignment]
        return cached, "cache_hit", cache

    result, status = _run_vision_once(compressed, out_mime, lang)
    compressed = b""

    # Retry with a sharper / uncropped resize when Vision could not read the panel.
    if result is None and status in {
        "vision_parse_error",
        "vision_http_error",
        "timeout",
        "vision_error",
        "unreadable",
    }:
        logger.info("checkup vision miss (%s) — retrying with gentle resize", status)
        retry_bytes, retry_mime = compress_checkup_image(
            raw_for_retry or b"",
            mime=mime,
            max_edge=CHECKUP_MAX_EDGE_PX,
            quality=85,
            crop=False,
        )
        raw_for_retry = None  # type: ignore[assignment]
        if retry_bytes:
            retry_sha = sha256_bytes(retry_bytes)
            retry_key = checkup_cache_key(retry_sha)
            cached_retry = cache_get_result(cache, retry_key)
            if cached_retry is not None:
                cached_retry.discarded_upload = True
                retry_bytes = b""
                return cached_retry, "cache_hit", cache
            result, status = _run_vision_once(retry_bytes, retry_mime, lang)
            if result is not None:
                image_sha = retry_sha
                cache_key = retry_key
            retry_bytes = b""
        else:
            status = "compress_fail"

    raw_for_retry = None  # type: ignore[assignment]

    if result is None:
        # Soft filename heuristic only — never invent a clinical reading.
        low = (filename or "").lower()
        if any(k in low for k in ("iron", "ferritin", "vitamin d", "fatigue", "피로", "铁", "维生素d")):
            result = sample_by_id("sample_fatigue_d_iron")
            if result:
                result.source = "heuristic"
                result.discarded_upload = True
                return result, "heuristic_sample", cache
        if any(k in low for k in ("liver", "lipid", "alt", "omega", "간", "지질", "肝", "血脂")):
            result = sample_by_id("sample_lipid_liver")
            if result:
                result.source = "heuristic"
                result.discarded_upload = True
                return result, "heuristic_sample", cache
        if status == "no_vision_key" or not vision_keys_present():
            logger.error("checkup_vision final status=no_vision_key (upload not saved)")
            return None, "no_vision_key", cache
        if status in {
            "vision_parse_error",
            "vision_http_error",
            "timeout",
            "vision_error",
            "compress_fail",
        }:
            logger.error(
                "checkup_vision final status=%s (upload not saved; safe to retry)",
                status,
            )
            return None, status, cache
        return None, "unreadable", cache

    result.discarded_upload = True
    cache = cache_put_result(cache, cache_key, result)
    return result, result.source, cache


def merge_red_flags(result: CheckupResult, *, rx_checked: bool) -> list[str]:
    flags = list(result.red_flags)
    if rx_checked and "rx" not in flags:
        flags.append("rx")
    return flags
