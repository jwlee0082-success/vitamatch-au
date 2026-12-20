#!/usr/bin/env python3
"""VitaMatch AU — bilingual Symptoms guide + Scan Bottle gift helper.

Runs without login. An anonymous UUID session_id (st.session_state["anon_session_id"])
is used only for Vision rate limits and affiliate click_logs — never name/email/account PII.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import os
import re
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import quote

import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv

from affiliate import (
    append_session_event,
    deal_link_meta,
    log_click,
    resolve_deal_url,
)
from database import DB_PATH, get_connection, init_db
from i18n import (
    DEFAULT_LANG,
    LANG_EN,
    LANG_KO,
    LANG_ZH,
    SUPPORTED_LANGS,
    localize_nutrient,
    localize_reason,
    localize_symptom,
    t,
)
from purchase_report import (
    DEST_AU,
    DEST_CN,
    DEST_KR,
    DESTINATIONS,
    basket_aud_total,
    basket_savings_aud,
    build_dosage_card_png,
    build_score_badges,
    build_share_card_text,
    caution_text,
    cn_customs_gauge,
    default_destination_for_lang,
    duty_free_totals,
    find_smart_saves,
    peer_unit_prices,
    resolve_share_app_url,
    synergy_for,
    whatsapp_share_url,
)
from recommend import (
    Recommendation,
    attach_nearest_store,
    build_image_brand_index,
    build_image_sku_index,
    load_catalog,
    nearest_from_recommendation,
    recommend_for_selected_nutrients,
    resolve_verified_image_url,
    retailer_packshot_from_product_url,
    scrub_recommendation_image,
)
from scan_bottle import (
    SAMPLE_BOTTLES,
    analyze_upload_or_fallback,
    build_guide_card,
    find_matching_deals,
    load_vision_env,
    sample_by_id,
    scan_from_session,
    scan_to_dict,
    search_catalog_scan,
    vision_keys_present,
)
from stores import (
    LOCATION_CHOOSE_KEY,
    QUICK_SUBURBS,
    NearestStore,
    UserLocation,
    empty_user_location,
    find_nearest_store,
    label_for_gps_coords,
    make_user_location_from_coords,
    make_user_location_from_text,
    resolve_user_location,
)
from perf import timed

_ENV_FILE = Path(__file__).resolve().parent / ".env"
_GPS_COMPONENT_DIR = Path(__file__).resolve().parent / "frontend_gps"
_gps_detect_component = components.declare_component(
    "vm_gps_detect",
    path=str(_GPS_COMPONENT_DIR),
)
_COMPRESS_COMPONENT_DIR = Path(__file__).resolve().parent / "frontend_compress"
_compress_photo_component = components.declare_component(
    "vm_compress_photo",
    path=str(_COMPRESS_COMPONENT_DIR),
)
# Local .env is optional — Railway/production injects env vars directly.
if _ENV_FILE.is_file():
    load_dotenv(_ENV_FILE, override=True)
load_vision_env(env_path=_ENV_FILE if _ENV_FILE.is_file() else None)


@st.cache_resource(show_spinner=False)
def _ensure_db_ready(db_path_str: str) -> str:
    """One-shot schema init per process (not per Streamlit rerun)."""
    init_db(Path(db_path_str))
    return db_path_str


def _db_mtime_token(db_path: Path = DB_PATH) -> float:
    try:
        return float(db_path.stat().st_mtime)
    except OSError:
        return 0.0


@st.cache_data(show_spinner=False, ttl=300)
def _cached_catalog(db_path_str: str, mtime: float) -> list[dict[str, Any]]:
    """Locked SKU catalog — reused across symptom/plan/scan rerenders for 5 minutes."""
    return load_catalog(Path(db_path_str))


@st.cache_resource(show_spinner=False)
def _cached_affiliate_partners() -> tuple[dict[str, str], ...]:
    """Live (active+approved) affiliate partner snapshots."""
    from affiliates_config import enabled_partners

    return tuple(
        {
            "partner_id": p.partner_id,
            "retailer_name": p.retailer_name,
            "domains": ",".join(p.domains),
            "is_approved": "1" if p.is_approved else "0",
            "is_active": "1" if p.is_active else "0",
        }
        for p in enabled_partners()
    )


@st.cache_data(show_spinner=False, ttl=300)
def _cached_image_indexes(
    db_path_str: str, mtime: float
) -> tuple[dict[str, str], dict[str, str]]:
    catalog = _cached_catalog(db_path_str, mtime)
    return build_image_brand_index(catalog), build_image_sku_index(catalog)


def get_cached_catalog() -> list[dict[str, Any]]:
    """Catalog only — affiliate warm happens when deal cards need partners."""
    _ensure_db_ready(str(DB_PATH))
    return _cached_catalog(str(DB_PATH), _db_mtime_token())


def warm_image_indexes() -> tuple[dict[str, str], dict[str, str]]:
    """Lazy: only call from deal-card / recommend / scan result paths."""
    _ensure_db_ready(str(DB_PATH))
    brands, skus = _cached_image_indexes(str(DB_PATH), _db_mtime_token())
    st.session_state["_image_brand_index"] = brands
    st.session_state["_image_sku_index"] = skus
    # Partners needed alongside deal CTAs — cache once when indexes warm.
    _cached_affiliate_partners()
    return brands, skus


# Schema only — never reload the full catalog at import time.
_ensure_db_ready(str(DB_PATH))

# Ingredient → Ritual/Aesop-inspired bottle palette (body, accent, label, ink).
BOTTLE_PALETTES: dict[str, tuple[str, str, str, str]] = {
    "vitamin d": ("#C4A35A", "#8B6914", "#F7F0DE", "#3F2E0C"),
    "vitamin d3": ("#C4A35A", "#8B6914", "#F7F0DE", "#3F2E0C"),
    "vitamin c": ("#E07A5F", "#C45C3E", "#FFF1EB", "#4A1F14"),
    "magnesium": ("#2F5D50", "#1B3A32", "#E7F2EE", "#0F241F"),
    "omega": ("#1E3A5F", "#0F2744", "#E8EEF6", "#0B1728"),
    "omega-3": ("#1E3A5F", "#0F2744", "#E8EEF6", "#0B1728"),
    "fish oil": ("#1E3A5F", "#0F2744", "#E8EEF6", "#0B1728"),
    "krill": ("#1E3A5F", "#0F2744", "#E8EEF6", "#0B1728"),
    "iron": ("#7A3E3E", "#5A2828", "#F6EDED", "#2C1212"),
    "zinc": ("#5B6B7A", "#3D4A57", "#EEF2F5", "#1C242C"),
    "calcium": ("#A8B5C4", "#7E8C9B", "#F4F7FA", "#24303A"),
    "b12": ("#6B4E9B", "#4A3272", "#F3EDFA", "#241536"),
    "vitamin b": ("#6B4E9B", "#4A3272", "#F3EDFA", "#241536"),
    "coq10": ("#B86B3C", "#8C4A24", "#FBF0E8", "#3A1E0E"),
    "glucosamine": ("#4F7C74", "#335851", "#EAF4F2", "#16302C"),
    "collagen": ("#C9A09A", "#A0746D", "#FAF2F0", "#3A2220"),
    "probiotic": ("#3F7D6A", "#295648", "#E9F5F0", "#142E26"),
    "multivitamin": ("#3D5A80", "#2B4060", "#EEF3F8", "#152033"),
    "default": ("#3F5E4A", "#2A4033", "#EDF4EF", "#15241C"),
}


def _palette_for(ingredient: str | None) -> tuple[str, str, str, str]:
    blob = (ingredient or "").lower()
    for key, colors in BOTTLE_PALETTES.items():
        if key != "default" and key in blob:
            return colors
    return BOTTLE_PALETTES["default"]


def _svg_text(value: str, limit: int = 22) -> str:
    text = re.sub(r"\s+", " ", (value or "").strip())
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return html.escape(text, quote=True)


def bottle_placeholder_data_uri(
    brand: str | None,
    ingredient: str | None,
    *,
    form_label: str | None = None,
) -> str:
    """Branded PNG packshot — bottle silhouette + brand/product (never a letter glyph)."""
    _ = form_label  # kept for call-site compatibility
    from packshots import packshot_png_data_uri

    try:
        return packshot_png_data_uri(
            brand or "VitaMatch",
            ingredient or "Daily Support",
            nutrient=ingredient or "",
        )
    except Exception:  # noqa: BLE001
        # SVG fallback without letter — brand + product only.
        brand_t = _svg_text(brand or "VitaMatch", 18)
        ing_t = _svg_text(ingredient or "Daily Support", 26)
        body, accent, _label_bg, ink = _palette_for(ingredient)
        gid = abs(hash(f"{brand_t}|{ing_t}")) % 10_000_000
        markup = (
            f"<svg xmlns='http://www.w3.org/2000/svg' width='640' height='640' viewBox='0 0 640 640'>"
            f"<rect width='640' height='640' fill='#F3FAF6'/>"
            f"<rect x='56' y='56' width='528' height='528' rx='40' fill='#FFFFFF' "
            f"stroke='#CCFBF1' stroke-width='3'/>"
            f"<rect x='282' y='110' width='76' height='56' rx='10' fill='{accent}'/>"
            f"<rect x='230' y='166' width='180' height='250' rx='36' fill='{body}'/>"
            f"<rect x='248' y='236' width='144' height='100' rx='12' fill='#FFFFFF'/>"
            f"<text x='320' y='470' text-anchor='middle' font-family='Arial' "
            f"font-size='30' font-weight='700' fill='#0F766E'>{brand_t}</text>"
            f"<text x='320' y='514' text-anchor='middle' font-family='Arial' "
            f"font-size='22' font-weight='600' fill='{ink}'>{ing_t}</text>"
            f"</svg>"
        )
        return "data:image/svg+xml;charset=utf-8," + quote(markup, safe="")


def has_real_product_image(url: str | None) -> bool:
    if not url:
        return False
    cleaned = str(url).strip()
    if not cleaned or "static.example" in cleaned:
        return False
    if cleaned.startswith("data:"):
        return False
    return cleaned.startswith(("http://", "https://"))

# Minimal line icons (rendered in HTML card faces — Streamlit button labels escape SVG).
def _line_icon(inner: str) -> str:
    return (
        '<svg class="sym-ico-svg" viewBox="0 0 24 24" width="22" height="22" '
        'fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" '
        f'stroke-linejoin="round" aria-hidden="true">{inner}</svg>'
    )


ICON_ENERGY = _line_icon(
    '<polyline points="3.5 14 8 14 10.5 7.5 13.5 16.5 16 11 20.5 11"/>'
)
ICON_SHIELD = _line_icon(
    '<path d="M12 3.2l7.5 3.2v5.1c0 4.4-3.1 8.3-7.5 9.3-4.4-1-7.5-4.9-7.5-9.3V6.4L12 3.2z"/>'
)
ICON_JOINT = _line_icon(
    '<circle cx="8.2" cy="12" r="3.1"/><circle cx="15.8" cy="12" r="3.1"/>'
    '<path d="M11.2 12h1.6"/>'
)
ICON_MOON = _line_icon(
    '<path d="M18.6 14.2A7.2 7.2 0 1 1 9.8 5.4a5.7 5.7 0 0 0 8.8 8.8z"/>'
)
ICON_FOCUS = _line_icon(
    '<circle cx="12" cy="12" r="7.4"/><circle cx="12" cy="12" r="3.6"/>'
    '<circle cx="12" cy="12" r="1.15" fill="currentColor" stroke="none"/>'
)
ICON_OTHER = _line_icon('<path d="M12 6.5v11M6.5 12h11"/>')


def nutrient_badge_html(name: str) -> str:
    """Pictorial SVG badge (no letter glyphs) that evokes the nutrient."""
    key = re.sub(r"[^a-z0-9]+", " ", (name or "").lower()).strip()
    # viewBox 40×40 — clearer citrus / sun / joint pictograms on mobile.
    if "b12" in key:
        tone, mark = "b12", (
            '<path d="M8 22h24"/>'
            '<path d="M12 22V14l4-6 4 10 4-7 4 3"/>'
            '<circle cx="20" cy="8" r="2.2"/>'
        )
    elif "vitamin c" in key:
        tone, mark = "c", (
            '<circle cx="20" cy="22" r="11"/>'
            '<path d="M20 11v22"/>'
            '<path d="M11 16.5c3 1.6 5 2.4 9 2.4s6-.8 9-2.4"/>'
            '<path d="M11 27.5c3-1.6 5-2.4 9-2.4s6 .8 9 2.4"/>'
            '<path d="M20 7.5c-1.2-2.4.2-4.8 2.8-5.2 1.4 2.2.6 4.4-1.2 5.6"/>'
        )
    elif "vitamin d" in key:
        tone, mark = "d", (
            '<circle cx="20" cy="20" r="7"/>'
            '<path d="M20 5v3.2M20 31.8V35M5 20h3.2M31.8 20H35'
            'M9.4 9.4l2.3 2.3M28.3 28.3l2.3 2.3M9.4 30.6l2.3-2.3M28.3 11.7l2.3-2.3"/>'
        )
    elif "vitamin a" in key:
        tone, mark = "a", (
            '<path d="M6 20s5.5-9 14-9 14 9 14 9-5.5 9-14 9S6 20 6 20z"/>'
            '<circle cx="20" cy="20" r="4.2"/>'
        )
    elif "zinc" in key:
        tone, mark = "zn", (
            '<path d="M20 6l10 6v12l-10 6-10-6V12z"/>'
            '<path d="M20 14l5 3v6l-5 3-5-3v-6z"/>'
        )
    elif "calcium" in key:
        tone, mark = "ca", (
            '<path d="M13 32V16.5a7 7 0 0 1 14 0V32"/>'
            '<path d="M10.5 32h19"/>'
            '<path d="M16 20.5h8M16 25h8"/>'
        )
    elif "magnesium" in key:
        tone, mark = "mg", (
            '<path d="M8 24c3.5-7 7-10.5 12-10.5S28.5 17 32 24"/>'
            '<path d="M10 28c2.8-4.5 5.5-6.5 10-6.5s7.2 2 10 6.5"/>'
            '<circle cx="20" cy="12" r="2"/>'
        )
    elif "glucosamine" in key:
        tone, mark = "glu", (
            '<circle cx="13" cy="20" r="6"/>'
            '<circle cx="27" cy="20" r="6"/>'
            '<path d="M19 20h2"/>'
            '<path d="M13 14v-3M27 14v-3M13 26v3M27 26v3"/>'
        )
    elif "iron" in key:
        tone, mark = "fe", (
            '<path d="M20 7c4.5 5.2 8 9.4 8 14a8 8 0 1 1-16 0c0-4.6 3.5-8.8 8-14z"/>'
            '<path d="M20 18v6M17.5 21.5H22.5"/>'
        )
    elif "coq10" in key or "co q10" in key:
        tone, mark = "q10", (
            '<path d="M20 6l11 6.5v13L20 32 9 25.5v-13z"/>'
            '<circle cx="20" cy="19.5" r="4.5"/>'
            '<circle cx="20" cy="19.5" r="1.6"/>'
        )
    elif "omega" in key or "fish" in key:
        tone, mark = "o3", (
            '<path d="M7 20c5-8 11-8 17 0 3.5 4.5 7 5.5 9 4-2.2-1-4.2-4-5.2-7'
            ' 1 3 3 6 5.2 7-2 1.2-5.5.2-9-4-6-8-12-8-17 0z"/>'
            '<circle cx="14.5" cy="17.5" r="1.3"/>'
        )
    elif "probiotic" in key:
        tone, mark = "pb", (
            '<circle cx="14" cy="15" r="4"/>'
            '<circle cx="26" cy="15" r="4"/>'
            '<circle cx="20" cy="26" r="4"/>'
            '<path d="M17.2 17.2l2.8 4.2 2.8-4.2"/>'
        )
    elif "collagen" in key:
        tone, mark = "col", (
            '<path d="M12 30c3.5-10 6-16 8-16s4.5 6 8 16"/>'
            '<path d="M14 22h12"/>'
            '<path d="M15.5 26h9"/>'
        )
    elif "lutein" in key:
        tone, mark = "lu", (
            '<path d="M6 20s5.5-9 14-9 14 9 14 9-5.5 9-14 9S6 20 6 20z"/>'
            '<circle cx="20" cy="20" r="4"/>'
            '<path d="M20 12.5v-3M20 30.5v-3"/>'
        )
    elif "milk thistle" in key:
        tone, mark = "mt", (
            '<path d="M20 33V16"/>'
            '<path d="M20 16c-5-2.5-8.5-7-8.5-11 5 .8 8.5 4.2 8.5 11'
            ' 0-6.8 3.5-10.2 8.5-11 0 4-3.5 8.5-8.5 11z"/>'
            '<path d="M14 22c2-.8 4-.8 6 0M20 22c2-.8 4-.8 6 0"/>'
        )
    elif "mussel" in key or "green lipped" in key:
        tone, mark = "glm", (
            '<path d="M9 22c0-7 4.8-13 11-13s11 6 11 13c0 4-11 9.5-11 9.5S9 26 9 22z"/>'
            '<path d="M14 21.5c2.5 1.2 5 1.8 6 1.8s3.5-.6 6-1.8"/>'
        )
    elif "b-complex" in key or "multivitamin" in key or "b complex" in key:
        tone, mark = "bc", (
            '<rect x="9" y="10" width="22" height="20" rx="5"/>'
            '<path d="M14 17h12M14 23h8"/>'
            '<circle cx="20" cy="7" r="2"/>'
        )
    else:
        tone, mark = "gen", (
            '<circle cx="20" cy="20" r="11"/>'
            '<path d="M20 13v14M13 20h14"/>'
        )
    palette = {
        "c": ("#FFF7ED", "#C2410C", "#FED7AA"),
        "d": ("#FFFBEB", "#B45309", "#FDE68A"),
        "zn": ("#EFF6FF", "#1D4ED8", "#BFDBFE"),
        "fe": ("#EFF6FF", "#1D4ED8", "#BFDBFE"),
        "ca": ("#EFF6FF", "#1D4ED8", "#BFDBFE"),
        "mg": ("#EFF6FF", "#1D4ED8", "#BFDBFE"),
        "glu": ("#F5F3FF", "#6D28D9", "#DDD6FE"),
        "glm": ("#F5F3FF", "#6D28D9", "#DDD6FE"),
        "b12": ("#ECFDF5", "#047857", "#A7F3D0"),
        "bc": ("#ECFDF5", "#047857", "#A7F3D0"),
        "q10": ("#ECFDF5", "#047857", "#A7F3D0"),
        "o3": ("#F0F9FF", "#0369A1", "#BAE6FD"),
        "a": ("#F0F9FF", "#0369A1", "#BAE6FD"),
        "lu": ("#F0F9FF", "#0369A1", "#BAE6FD"),
        "pb": ("#ECFDF5", "#0F766E", "#99F6E4"),
        "mt": ("#ECFDF5", "#0F766E", "#99F6E4"),
        "col": ("#ECFDF5", "#0F766E", "#99F6E4"),
        "gen": ("#F0FDFA", "#0F766E", "#99F6E4"),
    }
    bg, fg, bd = palette.get(tone, palette["gen"])
    svg = (
        '<svg viewBox="0 0 40 40" width="28" height="28" '
        'fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" '
        f'stroke-linejoin="round" aria-hidden="true">{mark}</svg>'
    )
    return (
        f"<span title='{esc(name)}' style='flex:0 0 auto;display:inline-flex;"
        f"align-items:center;justify-content:center;width:3.1rem;height:3.1rem;"
        f"border-radius:14px;background:{bg};color:{fg};border:1px solid {bd};"
        f"box-sizing:border-box;'>{svg}</span>"
    )


# Step 1: five representative symptoms only (+ Other handled separately).
SYMPTOMS: list[dict[str, Any]] = [
    {
        "id": "tiredness",
        "icon": ICON_ENERGY,
        "tag": "Energy",
        "title": "Low energy",  # localized via SYMPTOM_I18N
        "goals": ["fatigue", "energy"],
        "nutrients": [
            {
                "name": "Vitamin B12",
                "query": "vitamin b12",
                "impact": "Low B12 → fatigue, weakness, brain fog.",
                "action": "Prioritise **Vitamin B12**.",
            },
            {
                "name": "Iron",
                "query": "iron",
                "impact": "Low iron → weaker oxygen delivery and energy.",
                "action": "Consider **Iron** when appropriate.",
            },
            {
                "name": "CoQ10",
                "query": "coq10",
                "impact": "Low CoQ10 → cellular energy can feel flat.",
                "action": "Try **CoQ10**.",
            },
        ],
    },
    {
        "id": "immunity",
        "icon": ICON_SHIELD,
        "tag": "Immunity",
        "title": "Immune support",
        "goals": ["immune", "immunity"],
        "nutrients": [
            {
                "name": "Vitamin C",
                "query": "vitamin c",
                "impact": "Low Vitamin C → slower immune recovery.",
                "action": "Add **Vitamin C**.",
            },
            {
                "name": "Vitamin D",
                "query": "vitamin d",
                "impact": "Low Vitamin D → weaker seasonal immunity.",
                "action": "Add **Vitamin D**.",
            },
            {
                "name": "Zinc",
                "query": "zinc",
                "impact": "Low zinc → weaker immune / repair support.",
                "action": "Add **Zinc**.",
            },
        ],
    },
    {
        "id": "bone_joint",
        "icon": ICON_JOINT,
        "tag": "Mobility",
        "title": "Joint & muscle comfort",
        "goals": ["bone", "joint"],
        "nutrients": [
            {
                "name": "Vitamin D",
                "query": "vitamin d",
                "impact": "Low Vitamin D → bones, muscle, immunity.",
                "action": "Add **Vitamin D**.",
            },
            {
                "name": "Calcium",
                "query": "calcium",
                "impact": "Low calcium → weaker bone support.",
                "action": "Add **Calcium**.",
            },
            {
                "name": "Magnesium",
                "query": "magnesium",
                "impact": "Low magnesium → tightness and slower recovery.",
                "action": "Add **Magnesium**.",
            },
            {
                "name": "Glucosamine",
                "query": "glucosamine",
                "impact": "Joint discomfort → cartilage-support nutrients.",
                "action": "Consider **Glucosamine**.",
            },
            {
                "name": "Green Lipped Mussel",
                "query": "green lipped mussel",
                "impact": "Joint comfort routines often include green lipped mussel.",
                "action": "Try **Green Lipped Mussel**.",
            },
        ],
    },
    {
        "id": "sleep_stress",
        "icon": ICON_MOON,
        "tag": "Rest",
        "title": "Sleep & stress",
        "goals": ["sleep", "stress", "calm"],
        "nutrients": [
            {
                "name": "Magnesium",
                "query": "magnesium",
                "impact": "Low magnesium → tension and restless sleep.",
                "action": "Add **Magnesium**.",
            },
            {
                "name": "B-Complex / Multivitamin",
                "query": "b-complex / multivitamin",
                "impact": "Low B-vitamins → stress resilience and energy feel off.",
                "action": "Try a **B-Complex / Multivitamin**.",
            },
        ],
    },
    {
        "id": "focus",
        "icon": ICON_FOCUS,
        "tag": "Focus",
        "title": "Focus & clarity",
        "goals": ["brain", "focus", "memory"],
        "nutrients": [
            {
                "name": "Omega-3 / Fish Oil",
                "query": "omega-3",
                "impact": "Low Omega-3 → brain and nerve support can dip.",
                "action": "Add **Omega-3 / Fish Oil**.",
            },
            {
                "name": "Vitamin B12",
                "query": "vitamin b12",
                "impact": "Low B12 → mental clarity can feel foggy.",
                "action": "Prioritise **Vitamin B12**.",
            },
        ],
    },
]

OTHER_ID = "other"

# Free-text keyword → nutrient suggestions for the Other path.
OTHER_KEYWORD_NUTRIENTS: list[tuple[tuple[str, ...], list[dict[str, Any]]]] = [
    (
        ("dry eye", "eye strain", "eyes", "vision", "눈", "시력", "루테인", "lutein", "안구"),
        [
            {
                "name": "Omega-3 / Fish Oil",
                "query": "omega-3",
                "impact": "Eye comfort → Omega-3s often support tear film.",
                "action": "Add **Omega-3 / Fish Oil**.",
            },
            {
                "name": "Lutein",
                "query": "lutein",
                "impact": "Screen fatigue → lutein for eye comfort.",
                "action": "Try **Lutein**.",
            },
            {
                "name": "Vitamin A",
                "query": "vitamin a",
                "impact": "Screen fatigue → Vitamin A / eye-care + rest.",
                "action": "Consider **Vitamin A**.",
            },
        ],
    ),
    (
        ("bloat", "gut", "digest", "stomach", "ibs", "장", "프로바이오틱", "유산균", "소화"),
        [
            {
                "name": "Probiotics",
                "query": "probiotic",
                "impact": "Gut imbalance → comfort and regularity feel harder.",
                "action": "Add **Probiotics**.",
            },
        ],
    ),
    (
        ("hair", "thinning", "nail", "skin", "탈모", "피부", "손톱"),
        [
            {
                "name": "Collagen",
                "query": "collagen",
                "impact": "Weaker hair/skin/nails → collagen often explored.",
                "action": "Consider **Collagen**.",
            },
            {
                "name": "B-Complex / Multivitamin",
                "query": "b-complex / multivitamin",
                "impact": "If micronutrient intake is uneven, a broad multivitamin can help cover everyday gaps.",
                "action": "Try a **B-Complex / Multivitamin**.",
            },
        ],
    ),
    (
        ("heart", "circulation", "cholesterol", "혈행", "혈관", "콜레스테롤", "coq10", "코큐텐"),
        [
            {
                "name": "Omega-3 / Fish Oil",
                "query": "omega-3",
                "impact": "If heart-conscious habits are a focus, Omega-3 fatty acids are widely used.",
                "action": "Add **Omega-3 / Fish Oil**.",
            },
            {
                "name": "CoQ10",
                "query": "coq10",
                "impact": "If cellular energy in high-demand tissues is a concern, CoQ10 is often discussed.",
                "action": "Try **CoQ10**.",
            },
        ],
    ),
    (
        ("liver", "milk thistle", "간", "밀크씨슬", "실리마린", "간건강"),
        [
            {
                "name": "Milk Thistle",
                "query": "milk thistle",
                "impact": "Liver-care routines often include milk thistle.",
                "action": "To help support your goals, **Milk Thistle** is a popular AU pharmacy pick.",
            },
        ],
    ),
    (
        ("joint", "green lipped", "mussell", "mussel", "관절", "초록입홍합", "초록입"),
        [
            {
                "name": "Green Lipped Mussel",
                "query": "green lipped mussel",
                "impact": "Joint comfort routines often include green lipped mussel.",
                "action": "Try **Green Lipped Mussel**.",
            },
            {
                "name": "Glucosamine",
                "query": "glucosamine",
                "impact": "Joint discomfort → cartilage-support nutrients.",
                "action": "Consider **Glucosamine**.",
            },
        ],
    ),
    (
        ("fatigue", "tired", "피로", "피로회복", "비타민b", "비타b", "활력"),
        [
            {
                "name": "B-Complex / Multivitamin",
                "query": "b-complex / multivitamin",
                "impact": "If B-vitamin intake is low, everyday energy balance may feel off.",
                "action": "A **B-Complex / Multivitamin** is a common pick for fatigue recovery support.",
            },
            {
                "name": "Vitamin B12",
                "query": "vitamin b12",
                "impact": "Low B12 → fatigue and brain fog.",
                "action": "Getting more **Vitamin B12** can be a practical next step.",
            },
        ],
    ),
    (
        ("sleep", "muscle", "수면", "근육", "마그네슘", "경련"),
        [
            {
                "name": "Magnesium",
                "query": "magnesium",
                "impact": "If sleep or muscle tension feels off, magnesium is often discussed.",
                "action": "Getting more **Magnesium** can be a great choice for sleep and muscle comfort.",
            },
        ],
    ),
]

DEFAULT_OTHER_NUTRIENTS: list[dict[str, Any]] = [
    {
        "name": "Vitamin D",
        "query": "vitamin d",
        "impact": "Low Vitamin D → bones, muscle, immunity.",
        "action": "Add **Vitamin D**.",
    },
    {
        "name": "Magnesium",
        "query": "magnesium",
        "impact": "Low magnesium → tension, sleep, recovery.",
        "action": "Add **Magnesium**.",
    },
    {
        "name": "B-Complex / Multivitamin",
        "query": "b-complex / multivitamin",
        "impact": "If daily micronutrient intake is uneven, a broad multivitamin can help cover common gaps.",
        "action": "Try a **B-Complex / Multivitamin**.",
    },
]

STEP1_QUESTION = (
    "We take supplements to maintain and stay healthy. "
    "What symptoms are you experiencing right now?"
)
STEP2_INTRO = (
    "Based on what you shared, here is how common nutrient gaps can show up — "
    "and which options are often a smart next step."
)
STEP3_INTRO = (
    "Here are the lowest-priced AU deals matching your recommended nutrients, "
    "sorted from cheapest sale price up."
)

st.set_page_config(
    page_title="VitaMatch AU",
    page_icon="💊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Affiliate / partner site verification — tokens must appear in Streamlit's static <head>.
try:
    from ensure_impact_meta import (
        CF_META_TAG as COMMISSION_FACTORY_META_TAG,
        CF_META_VALUE as COMMISSION_FACTORY_META_VALUE,
        IMPACT_META_TAG as IMPACT_SITE_VERIFICATION_TAG,
        IMPACT_META_VALUE as IMPACT_SITE_VERIFICATION,
        ensure_impact_meta as _ensure_impact_meta_file,
        find_streamlit_index_html_paths as _find_streamlit_index_paths,
    )
except Exception:  # noqa: BLE001
    IMPACT_SITE_VERIFICATION = "3997665e-44c6-4071-9961-e0a684f74a3c"
    IMPACT_SITE_VERIFICATION_TAG = (
        "<meta name='impact-site-verification' "
        "value='" + IMPACT_SITE_VERIFICATION + "'>"
    )
    COMMISSION_FACTORY_META_VALUE = "3642d887bf7a4c48941fb3a28c41ae85"
    COMMISSION_FACTORY_META_TAG = (
        '<meta name="commission-factory-verification" '
        'content="3642d887bf7a4c48941fb3a28c41ae85" />'
    )

    def _ensure_impact_meta_file(*, strict: bool = False) -> bool:  # type: ignore[misc]
        print("[impact-meta] WARN: ensure_impact_meta import failed", flush=True)
        return False

    def _find_streamlit_index_paths() -> list:  # type: ignore[misc]
        return []


def _inject_impact_site_verification() -> None:
    """Patch Streamlit index.html once per browser session (avoid iframe tax each rerun).

    Writes Impact + Commission Factory metas into the real document <head>
    (streamlit/static/index.html), not into a body markdown block.
    """
    if st.session_state.get("_impact_meta_injected"):
        return
    ok = _ensure_impact_meta_file(strict=False)
    print(
        "[impact-meta] app startup patch="
        + ("OK" if ok else "FAIL")
        + " (impact="
        + IMPACT_SITE_VERIFICATION
        + " cf="
        + COMMISSION_FACTORY_META_VALUE
        + ")",
        flush=True,
    )
    # Re-read every discovered index.html and log whether the exact tag strings exist.
    for path in _find_streamlit_index_paths():
        try:
            text = path.read_text(encoding="utf-8")
        except Exception as exc:  # noqa: BLE001
            print(f"[impact-meta] app VERIFY FAIL read {path}: {exc}", flush=True)
            continue
        impact_ok = IMPACT_SITE_VERIFICATION_TAG in text or (
            "impact-site-verification" in text and IMPACT_SITE_VERIFICATION in text
        )
        cf_ok = COMMISSION_FACTORY_META_TAG in text or (
            "commission-factory-verification" in text
            and COMMISSION_FACTORY_META_VALUE in text
        )
        print(
            f"[impact-meta] app VERIFY impact={'PASS' if impact_ok else 'FAIL'} "
            f"cf={'PASS' if cf_ok else 'FAIL'}: {path}",
            flush=True,
        )
        if impact_ok:
            line = next(
                (
                    ln.strip()
                    for ln in text.splitlines()
                    if "impact-site-verification" in ln
                ),
                IMPACT_SITE_VERIFICATION_TAG,
            )
            print(f"[impact-meta] app VERIFY IMPACT LINE: {line}", flush=True)
        if cf_ok:
            line = next(
                (
                    ln.strip()
                    for ln in text.splitlines()
                    if "commission-factory-verification" in ln
                ),
                COMMISSION_FACTORY_META_TAG,
            )
            print(f"[impact-meta] app VERIFY CF LINE: {line}", flush=True)
    st.session_state["_impact_meta_injected"] = True
    components.html(
        """
<script>
(function () {
  var TAGS = [
    {name: "impact-site-verification", attr: "value", value: """
        + json.dumps(IMPACT_SITE_VERIFICATION)
        + """},
    {name: "commission-factory-verification", attr: "content", value: """
        + json.dumps(COMMISSION_FACTORY_META_VALUE)
        + """}
  ];
  var docs = [];
  try { docs.push(document); } catch (e) {}
  try {
    if (window.parent && window.parent.document) docs.push(window.parent.document);
  } catch (e) {}
  try {
    if (window.top && window.top.document) docs.push(window.top.document);
  } catch (e) {}
  docs.forEach(function (doc) {
    try {
      if (!doc || !doc.head) return;
      TAGS.forEach(function (spec) {
        if (doc.querySelector('meta[name="' + spec.name + '"]')) return;
        var m = doc.createElement("meta");
        m.setAttribute("name", spec.name);
        m.setAttribute(spec.attr, spec.value);
        doc.head.appendChild(m);
      });
    } catch (e) {}
  });
})();
</script>
""",
        height=0,
    )


# Patch once at process start so the next HTML shell fetch includes the metas.
_ensure_impact_meta_file(strict=False)

CAPSULE_LOGO_SVG = (
    '<svg class="vm-logo" width="44" height="44" viewBox="4 4 56 56" fill="none" '
    'xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
    '<defs>'
    '<linearGradient id="capLeft" x1="8" y1="12" x2="34" y2="52" gradientUnits="userSpaceOnUse">'
    '<stop stop-color="#5EEAD4"/><stop offset="1" stop-color="#14B8A6"/>'
    '</linearGradient>'
    '<linearGradient id="capRight" x1="28" y1="8" x2="56" y2="48" gradientUnits="userSpaceOnUse">'
    '<stop stop-color="#F0FDFA"/><stop offset="0.45" stop-color="#99F6E4"/>'
    '<stop offset="1" stop-color="#5EEAD4"/>'
    '</linearGradient>'
    '<linearGradient id="capShine" x1="18" y1="14" x2="28" y2="36" gradientUnits="userSpaceOnUse">'
    '<stop stop-color="#FFFFFF" stop-opacity="0.65"/>'
    '<stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>'
    '</linearGradient>'
    '</defs>'
    '<g transform="rotate(-32 32 32)">'
    '<rect x="12" y="16" width="40" height="32" rx="16" fill="#5EEAD4" opacity="0.18"/>'
    '<path d="M12 32c0-8.837 7.163-16 16-16h0c8.837 0 16 7.163 16 16v0c0 8.837-7.163 16-16 16h0C19.163 48 12 40.837 12 32z" '
    'fill="url(#capLeft)" stroke="#99F6E4" stroke-opacity="0.45" stroke-width="1.2"/>'
    '<path d="M28 16h8c8.837 0 16 7.163 16 16v0c0 8.837-7.163 16-16 16h-8V16z" '
    'fill="url(#capRight)" stroke="#CCFBF1" stroke-opacity="0.9" stroke-width="1.2"/>'
    '<path d="M18 20c2.4-3.8 6.2-5.8 9.8-5.8 1.5 0 2.7.2 3.8.7-4.6 1.1-8.2 4.6-9.8 9.2-.9 2.6-1.1 4.8-.9 6.8-2.4-2.8-3.3-6.4-2.9-11z" '
    'fill="url(#capShine)"/>'
    '<circle cx="42" cy="25.5" r="2.4" fill="#FFFFFF" fill-opacity="0.6"/>'
    '</g></svg>'
)

# Lightweight SVG mesh for the dark teal hero (inline data URI — no network).
_HERO_PATTERN_SVG = (
    "data:image/svg+xml,"
    "%3Csvg xmlns='http://www.w3.org/2000/svg' width='120' height='120' viewBox='0 0 120 120'%3E"
    "%3Cg fill='none' stroke='%235EEAD4' stroke-opacity='0.14' stroke-width='1'%3E"
    "%3Ccircle cx='0' cy='0' r='48'/%3E%3Ccircle cx='120' cy='0' r='48'/%3E"
    "%3Ccircle cx='0' cy='120' r='48'/%3E%3Ccircle cx='120' cy='120' r='48'/%3E"
    "%3Ccircle cx='60' cy='60' r='28'/%3E%3C/g%3E%3C/svg%3E"
)

st.markdown(
    """
<style>
  @import url('https://fonts.googleapis.com/css2?family=Figtree:wght@500;600;700;800&family=Manrope:wght@400;500;600;700;800&family=Noto+Sans+KR:wght@400;500;600;700;800&family=Noto+Sans+SC:wght@400;500;600;700;800&display=swap');

  :root {
    --bg: #F4F7F6;
    --card: #FFFFFF;
    --card-bg: #ffffff;
    --card-border: 1px solid #e2e8f0;
    --card-radius: 16px;
    --card-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
    --card-pad: 16px;
    --ink: #0B1220;
    --muted: #64748B;
    --line: #E2E8F0;
    --teal: #0f766e;
    --emerald: #10b981;
    --mint-accent: #99f6e4;
    --mint: #0D9488;
    --mint-deep: #0F766E;
    --mint-soft: #F0FDFA;
    --sage: #99F6E4;
    --coral: #E11D48;
    --coral-soft: #FFF1F2;
    --navy: #0B1220;
    --hero-ink: #F0FDFA;
    --radius: 16px;
    --btn-height: 46px;
    --btn-radius: 14px;
    --btn-weight: 700;
    --pill-radius: 999px;
    --emphasis-grad: linear-gradient(135deg, #f0fdfa 0%, #ffffff 100%);
    --font-display: 'Figtree', 'Noto Sans KR', 'Noto Sans SC', system-ui, sans-serif;
    --font-body: 'Manrope', 'Noto Sans KR', 'Noto Sans SC', system-ui, -apple-system, sans-serif;
    --font-ui: 'Figtree', 'Manrope', 'Noto Sans KR', 'Noto Sans SC', system-ui, sans-serif;
  }

  /* Shared card surface — tidy white cards, no paint-on highlights. */
  .vm-panel,
  .guide-card,
  .scan-info-card,
  .ai-report,
  .ai-section,
  .deal-card,
  .solution-card,
  .sol-msg-box,
  .checkup-hero,
  .checkup-finding,
  .smart-save-card,
  .sample-panel,
  .pass-card,
  .location-panel,
  .vm-capture-block,
  .round-msg,
  .empty,
  .nutrient-section,
  .share-card-box,
  .unlock-card {
    background: #ffffff !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 16px !important;
    box-shadow: none !important;
    box-sizing: border-box;
  }
  .vm-panel,
  .guide-card,
  .ai-report,
  .ai-section,
  .sol-msg-box,
  .checkup-hero,
  .sample-panel,
  .pass-card,
  .location-panel,
  .vm-capture-block,
  .round-msg,
  .nutrient-section,
  .unlock-card {
    padding: 16px !important;
  }
  /* Soft gradient only on top headers / banners — not every sentence. */
  .vm-banner,
  .hero-type.in-hero,
  .scan-hero-banner {
    background: var(--emphasis-grad) !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 16px !important;
  }
  .vm-mark,
  .tip-highlight .vm-mark,
  mark.vm-mark,
  .tip-highlight strong,
  .ai-verdict strong,
  .pass-card p strong,
  .checkup-hero p strong {
    background: none !important;
    font-weight: 700 !important;
    color: inherit;
    padding: 0;
  }
  .tip-highlight {
    background: transparent !important;
    border: none !important;
    border-left: none !important;
    padding: 0 !important;
    border-radius: 0 !important;
    color: #64748B !important;
    font-weight: 500 !important;
  }

  html, body, [class*="css"], .stApp, .stMarkdown, .stText,
  [data-testid="stMarkdownContainer"], [data-testid="stWidgetLabel"],
  [data-testid="stCheckbox"], [data-testid="stExpander"],
  input, textarea, select, button, label, p, h1, h2, h3, h4, h5, h6, span, div {
    font-family: var(--font-body) !important;
  }
  /* Do NOT override Streamlit Material icon glyph fonts — otherwise
     labels like keyboard_arrow_right / _arrow_right leak as plain text. */
  [data-testid="stIconMaterial"],
  span[data-testid="stIconMaterial"],
  .material-icons,
  .material-symbols-rounded,
  .material-symbols-outlined {
    font-family: "Material Symbols Rounded", "Material Symbols Outlined",
      "Material Icons", sans-serif !important;
    font-style: normal !important;
    font-weight: 400 !important;
    letter-spacing: normal !important;
    line-height: 1 !important;
    white-space: nowrap !important;
    speak: never;
    -webkit-font-feature-settings: "liga";
    font-feature-settings: "liga";
    -webkit-font-smoothing: antialiased;
  }
  html, body, [class*="css"] {
    color: var(--ink);
    /* Keep tracking neutral — negative letter-spacing overlaps CJK glyphs. */
    letter-spacing: 0;
    line-height: 1.55;
    font-feature-settings: "kern" 1, "liga" 1;
    font-variant-numeric: tabular-nums;
    -webkit-font-smoothing: antialiased;
    text-rendering: optimizeLegibility;
  }
  h1, h2, h3, h4, .ai-report h3, .ai-section h4, .checkup-hero h2,
  .pass-card h4, .nutrient-section h3, .location-panel h3,
  .vm-panel-title, .ai-section h4, .smart-save-name, .finding-body,
  .checkup-finding .mk, .ai-info-text, .vip-step-title, .vip-step-sub {
    font-family: var(--font-display) !important;
    letter-spacing: 0;
    line-height: 1.45;
    min-width: 0;
    overflow-wrap: anywhere;
    word-break: break-word;
    white-space: normal;
    overflow: visible;
  }
  /* Responsive type scale for 360–430px phones and font zoom */
  .nutrient-section h3,
  .nutrient-section.best-per h3,
  .ai-report h3,
  .ai-section h4,
  .location-panel h3,
  .pass-card h4,
  .vm-panel-title:not(.checkup-hero .vm-panel-title) {
    font-size: clamp(18px, 5vw, 22px) !important;
    font-weight: 800 !important;
    line-height: 1.45 !important;
  }
  .checkup-hero h2,
  .checkup-hero .vm-panel-title,
  .ai-info-row .ai-info-text,
  .checkup-finding .mk {
    font-size: clamp(14px, 3.8vw, 16px) !important;
    font-weight: 700 !important;
    line-height: 1.45 !important;
  }
  .nutrient-section p,
  .vm-panel-sub,
  .checkup-hero .vm-panel-sub,
  .checkup-finding .finding-body,
  .location-panel p,
  .pass-card p,
  .tip-highlight,
  .vip-compare-row,
  .medical-disclaimer {
    font-size: clamp(13px, 3.5vw, 14px) !important;
    line-height: 1.45 !important;
  }
  .vm-panel,
  .ai-report,
  .ai-section,
  .checkup-hero,
  .checkup-finding,
  .smart-save-card,
  .sample-panel,
  .pass-card,
  .unlock-card,
  .location-panel,
  .nutrient-section,
  .deal-card,
  .solution-card,
  .vip-stack,
  .medical-disclaimer {
    min-width: 0 !important;
    max-width: 100% !important;
    box-sizing: border-box !important;
  }
  /* Brand wordmark must never wrap or break into a vertical column. */
  .vm-name {
    font-family: var(--font-display) !important;
    letter-spacing: -0.02em !important;
    line-height: 1.1 !important;
    overflow-wrap: normal !important;
    word-break: keep-all !important;
    white-space: nowrap !important;
  }
  .stApp {
    background:
      radial-gradient(800px 360px at 12% -8%, rgba(20, 184, 166, 0.08) 0%, transparent 55%),
      linear-gradient(180deg, #F4F8F6 0%, #EEF3F1 100%);
    overflow-x: hidden !important;
  }
  html, body {
    overflow-x: hidden !important;
    max-width: 100% !important;
  }
  header[data-testid="stHeader"] { background: transparent; }
  #MainMenu, footer, [data-testid="stDeployButton"], [data-testid="stAppDeployButton"],
  [data-testid="stStatusWidget"], section[data-testid="stSidebar"] { display: none !important; }
  .block-container {
    max-width: 960px !important;
    margin: 0 auto !important;
    padding-top: 0.35rem !important;
    /* Clear fixed bottom dock (Symptoms / Scan / Language) so CTAs never overlap */
    padding-bottom: 120px !important;
    padding-left: 0.85rem !important;
    padding-right: 0.85rem !important;
  }

  /* Kill Streamlit default pink/red focus rings on segmented controls & buttons. */
  [data-testid="stButtonGroup"] button:focus,
  [data-testid="stButtonGroup"] button:focus-visible,
  .stButton > button:focus,
  .stButton > button:focus-visible {
    outline: none !important;
    box-shadow: none !important;
  }

  .vm-header {
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 0.25rem;
    margin: 0 0 0.4rem;
    padding: 0.7rem 0.95rem 0.65rem;
    border-radius: 0 0 16px 16px;
    overflow: hidden;
    color: var(--hero-ink);
    /* Fixed shell — same teal stack on every screen transition. */
    background:
      radial-gradient(520px 220px at 88% -20%, rgba(45, 212, 191, 0.28) 0%, transparent 60%),
      radial-gradient(420px 180px at 0% 110%, rgba(13, 148, 136, 0.35) 0%, transparent 55%),
      linear-gradient(155deg, #042F2E 0%, #0F766E 48%, #115E59 100%) !important;
    box-shadow: 0 10px 24px rgba(4, 47, 46, 0.18);
  }
  .vm-header::before {
    content: "";
    position: absolute;
    inset: 0;
    background-image: var(--hero-pattern);
    background-size: 96px 96px;
    opacity: 1;
    pointer-events: none;
  }
  .vm-header > * { position: relative; z-index: 1; }
  .vm-header.compact,
  .vm-header.home {
    margin-bottom: 0.35rem;
    border-radius: 0 0 16px 16px;
    background:
      radial-gradient(520px 220px at 88% -20%, rgba(45, 212, 191, 0.28) 0%, transparent 60%),
      radial-gradient(420px 180px at 0% 110%, rgba(13, 148, 136, 0.35) 0%, transparent 55%),
      linear-gradient(155deg, #042F2E 0%, #0F766E 48%, #115E59 100%) !important;
  }
  .vm-header.compact {
    padding: 0.55rem 0.85rem 0.55rem;
  }
  .vm-header.home {
    padding: 0.7rem 0.95rem 0.65rem;
  }
  .vm-brand-row {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: nowrap;
    white-space: nowrap;
    flex-shrink: 0;
    width: 100%;
    max-width: 100%;
    box-sizing: border-box;
  }
  .vm-logo {
    flex-shrink: 0 !important;
    display: block;
    width: 40px !important;
    height: 40px !important;
    filter: drop-shadow(0 6px 14px rgba(0,0,0,0.22));
  }
  .vm-name,
  h1.vm-name,
  span.vm-name {
    display: inline-block !important;
    margin: 0 !important;
    padding: 0 !important;
    font-family: var(--font-display) !important;
    font-size: clamp(1.7rem, 7.2vw, 2rem) !important;
    font-weight: 800 !important;
    letter-spacing: -0.035em !important;
    color: #F0FDFA !important;
    line-height: 1 !important;
    white-space: nowrap !important;
    word-break: keep-all !important;
    overflow-wrap: normal !important;
    flex-shrink: 0 !important;
    max-width: none !important;
    width: auto !important;
    text-shadow: 0 1px 0 rgba(0,0,0,0.12);
  }
  .vm-au {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    background: rgba(240, 253, 250, 0.14);
    color: #ECFDF5;
    border: 1px solid rgba(153, 246, 228, 0.45);
    border-radius: 8px;
    padding: 0.26rem 0.55rem;
    font-family: var(--font-ui) !important;
    font-size: 0.72rem;
    font-weight: 800;
    letter-spacing: 0.12em;
    white-space: nowrap;
    line-height: 1;
    backdrop-filter: blur(6px);
  }
  .vm-tagline {
    display: block;
    margin: 0;
    padding: 0;
    font-family: var(--font-ui) !important;
    font-size: 0.8rem !important;
    font-weight: 550 !important;
    letter-spacing: -0.01em !important;
    line-height: 1.35 !important;
    color: rgba(204, 251, 241, 0.88) !important;
    word-break: keep-all;
    max-width: 36ch;
  }

  /* Hidden markers for :has() targeting */
  .vm-bottom-dock,
  .vm-bottom-sheet,
  .vm-bottom-nav,
  .vm-capture-stack,
  .vm-scan-pick-mark {
    height: 0;
    margin: 0;
    padding: 0;
    overflow: hidden;
    visibility: hidden;
  }
  div[data-testid="stElementContainer"]:has(.vm-bottom-dock),
  div[data-testid="stElementContainer"]:has(.vm-bottom-sheet),
  div[data-testid="stElementContainer"]:has(.vm-bottom-nav),
  div[data-testid="stElementContainer"]:has(.vm-capture-stack),
  div[data-testid="stElementContainer"]:has(.vm-scan-pick-mark) {
    display: none !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    min-height: 0 !important;
  }

  /* ---- Fixed bottom dock: optional sheet + 3-tab nav (never covered) ---- */
  div[data-testid="stVerticalBlock"]:has(> div[data-testid="stElementContainer"] .vm-bottom-dock) {
    position: fixed !important;
    bottom: 0 !important;
    left: 0 !important;
    right: 0 !important;
    z-index: 99999 !important;
    height: auto !important;
    width: 100% !important;
    max-width: 100% !important;
    margin: 0 !important;
    padding: 0 !important;
    background: #ffffff !important;
    border: none !important;
    border-top: 1px solid #e5e7eb !important;
    box-shadow: none !important;
    box-sizing: border-box !important;
    overflow-x: hidden !important;
    pointer-events: auto !important;
  }
  /* Bottle / Checkup / language sheet + nav tabs must always accept taps */
  div[data-testid="stVerticalBlock"]:has(.vm-bottom-dock) .stButton,
  div[data-testid="stVerticalBlock"]:has(.vm-bottom-dock) .stButton > button,
  div[data-testid="stVerticalBlock"]:has(.vm-bottom-dock) button {
    pointer-events: auto !important;
    touch-action: manipulation !important;
    position: relative !important;
    z-index: 10001 !important;
  }
  div[data-testid="stHorizontalBlock"]:has(.vm-bottom-sheet) {
    position: relative !important;
    z-index: 10000 !important;
    margin: 0 !important;
    padding: 0.55rem 0.75rem 0.35rem !important;
    background: #ffffff !important;
    border-top: 1px solid #e5e7eb !important;
    border-radius: 18px 18px 0 0 !important;
    box-shadow: 0 -10px 28px rgba(15, 23, 42, 0.08) !important;
    box-sizing: border-box !important;
    max-width: 100% !important;
    pointer-events: auto !important;
  }
  div[data-testid="stHorizontalBlock"]:has(.vm-bottom-sheet) > div[data-testid="stColumn"] {
    flex: 1 1 0 !important;
    min-width: 0 !important;
    pointer-events: auto !important;
  }
  div[data-testid="stHorizontalBlock"]:has(.vm-bottom-sheet) .stButton > button {
    min-height: 42px !important;
    border-radius: 12px !important;
    font-size: 0.82rem !important;
    white-space: nowrap !important;
    pointer-events: auto !important;
    touch-action: manipulation !important;
    z-index: 10001 !important;
  }
  div[data-testid="stHorizontalBlock"]:has(.vm-bottom-nav) {
    position: relative !important;
    z-index: 10000 !important;
    display: flex !important;
    flex-direction: row !important;
    align-items: stretch !important;
    gap: 0.1rem !important;
    margin: 0 !important;
    height: 52px !important;
    min-height: 52px !important;
    max-height: 52px !important;
    padding: 0 0.3rem env(safe-area-inset-bottom, 0px) !important;
    background: #ffffff !important;
    border-top: 1px solid #e5e7eb !important;
    box-shadow: none !important;
    box-sizing: border-box !important;
    max-width: 100% !important;
    overflow: hidden !important;
    color: #0F766E !important;
    pointer-events: auto !important;
  }
  div[data-testid="stHorizontalBlock"]:has(.vm-bottom-nav) > div[data-testid="stColumn"] {
    flex: 1 1 0 !important;
    min-width: 0 !important;
    max-width: 100% !important;
    position: relative !important;
  }
  /* Icon-above-label face; Streamlit button is a transparent hit target. */
  .vm-nav-face {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 0.08rem;
    min-height: 52px;
    height: 52px;
    padding: 0.2rem 0.1rem;
    border-radius: 10px;
    pointer-events: none;
    user-select: none;
    box-sizing: border-box;
    max-width: 100%;
  }
  .vm-nav-face.on {
    background: rgba(13, 148, 136, 0.12);
    box-shadow: inset 0 0 0 1px #14B8A6;
  }
  .vm-nav-ico {
    display: block;
    font-size: 1rem;
    line-height: 1;
    color: #0F766E;
  }
  .vm-nav-face.on .vm-nav-ico { color: #0D9488; }
  .vm-nav-lbl {
    display: block;
    font-family: var(--font-ui) !important;
    font-size: 0.58rem;
    font-weight: 750;
    letter-spacing: 0.01em;
    line-height: 1.1;
    color: #64748B;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    max-width: 100%;
  }
  .vm-nav-face.on .vm-nav-lbl { color: #0F766E; }
  .vm-nav-caret {
    display: inline-block;
    margin-left: 0.12rem;
    font-size: 0.55rem;
    opacity: 0.85;
    vertical-align: 0.05em;
  }
  div[data-testid="stColumn"]:has(.vm-nav-face)
    > div[data-testid="stVerticalBlock"]
    > div[data-testid="stElementContainer"]:has(.vm-nav-face)
    + div[data-testid="stElementContainer"] {
    position: absolute !important;
    inset: 0 !important;
    z-index: 2 !important;
    margin: 0 !important;
  }
  div[data-testid="stHorizontalBlock"]:has(.vm-bottom-nav) .stButton > button,
  div[data-testid="stColumn"]:has(.vm-nav-face) .stButton > button {
    width: 100% !important;
    min-height: 52px !important;
    height: 52px !important;
    border-radius: 10px !important;
    border: none !important;
    box-shadow: none !important;
    background: transparent !important;
    color: transparent !important;
    opacity: 0.01 !important;
    padding: 0 !important;
    pointer-events: auto !important;
    touch-action: manipulation !important;
  }
  div[data-testid="stHorizontalBlock"]:has(.vm-bottom-sheet) .stButton > button {
    min-height: 46px !important;
    height: 46px !important;
    border-radius: 14px !important;
    font-size: 0.85rem !important;
    opacity: 1 !important;
    color: inherit !important;
    background: inherit !important;
  }
  div[data-testid="stHorizontalBlock"]:has(.vm-bottom-sheet) .stButton > button[kind="primary"] {
    background: linear-gradient(180deg, #0F766E, #0D9488) !important;
    color: #F0FDFA !important;
    border: none !important;
  }
  div[data-testid="stHorizontalBlock"]:has(.vm-bottom-sheet) .stButton > button[kind="secondary"] {
    background: #FFFFFF !important;
    color: #0F766E !important;
    border: 1px solid #99F6E4 !important;
  }
  .vm-inapp-banner {
    margin: 0 0 0.85rem;
    padding: 0.85rem 0.95rem;
    border-radius: 16px;
    border: 1px solid #FCD34D;
    background: linear-gradient(180deg, #FFFBEB 0%, #FFFFFF 100%);
    color: #92400E;
    font-size: 0.82rem;
    line-height: 1.45;
    word-break: keep-all;
  }
  .vm-inapp-banner strong {
    display: block;
    margin-bottom: 0.25rem;
    font-size: 0.88rem;
    color: #78350F;
  }
  .vm-live-fb {
    margin: 0 0 0.45rem;
    padding: 0.55rem 0.75rem;
    border-radius: 12px;
    border: 1px solid #E2E8F0;
    background: #F8FAFC;
    color: #475569;
    font-family: var(--font-ui) !important;
    font-size: 0.88rem; /* feedback body under question */
    font-weight: 600;
    letter-spacing: -0.015em;
    line-height: 1.45;
    word-break: keep-all;
    animation: chatIn 0.28s ease both;
  }
  .vm-live-fb.on {
    border-color: #99F6E4;
    background: linear-gradient(180deg, #ECFDF5 0%, #FFFFFF 100%);
    color: #0F766E;
  }
  .vm-copy-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.6rem;
    margin: 0.35rem 0 0.85rem;
    padding: 0.55rem 0.7rem;
    border-radius: 12px;
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    color: #64748B;
    font-size: 0.78rem;
    line-height: 1.3;
    word-break: keep-all;
  }

  /* Capture stack — camera / upload / search never collide */
  .vm-capture-block {
    margin: 0 0 0.75rem;
  }
  .vm-capture-block h4 {
    margin: 0 0 0.45rem;
    font-family: var(--font-ui);
    font-size: 0.84rem; /* ~13.5px section label */
    font-weight: 750;
    color: #0F172A;
    letter-spacing: 0;
  }
  .vm-capture-block p {
    margin: 0 0 0.55rem;
    color: #64748B;
    font-size: 0.78rem; /* helper */
    line-height: 1.45;
  }
  div[data-testid="stVerticalBlock"]:has(.vm-capture-stack) [data-testid="stCameraInput"],
  div[data-testid="stVerticalBlock"]:has(.vm-capture-stack) [data-testid="stFileUploader"] {
    width: 100% !important;
  }

  /* Primary Streamlit CTAs — 46px / 14px / 700 across every screen. */
  .stButton > button,
  div.stButton > button {
    width: 100% !important;
    min-height: var(--btn-height) !important;
    height: var(--btn-height) !important;
    font-family: var(--font-ui) !important;
    font-weight: var(--btn-weight) !important;
    font-size: 0.9rem !important;
    letter-spacing: 0 !important;
    line-height: 1.25 !important;
    border-radius: var(--btn-radius) !important;
    font-variant-numeric: tabular-nums;
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
    padding: 0.45rem 0.85rem !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
  }
  /* Keep primary CTAs (Continue to plan / Analyse report) clear of the dock */
  .stButton > button,
  div.stButton > button {
    margin-bottom: 4px;
    position: relative;
    z-index: 1;
    touch-action: manipulation !important;
    -webkit-tap-highlight-color: rgba(15, 118, 110, 0.18);
    transition: transform 0.08s ease, box-shadow 0.12s ease, background 0.12s ease,
      border-color 0.12s ease, opacity 0.12s ease !important;
  }
  .stButton > button:active,
  div.stButton > button:active {
    transform: scale(0.985) !important;
  }
  .stButton > button[kind="primary"],
  div.stButton > button[kind="primary"] {
    background: #0f766e !important;
    border: none !important;
    color: #fff !important;
    box-shadow: 0 4px 12px rgba(15, 118, 110, 0.18) !important;
  }
  .stButton > button[kind="primary"]:active,
  div.stButton > button[kind="primary"]:active {
    background: #0d9488 !important;
  }
  .stButton > button[kind="secondary"],
  div.stButton > button[kind="secondary"] {
    background: #ffffff !important;
    border: 1.5px solid #0f766e !important;
    color: #0f766e !important;
  }
  .stButton > button[kind="secondary"]:active,
  div.stButton > button[kind="secondary"]:active {
    background: #f0fdfa !important;
  }
  /* Main content stays under the fixed dock; dock alone captures bottom taps */
  .block-container {
    position: relative;
    z-index: 1;
  }
  div[data-testid="stVerticalBlock"]:has(> div[data-testid="stElementContainer"] .vm-bottom-dock) {
    z-index: 99999 !important;
  }
  .cta-row {
    margin: 0.35rem 0 1.1rem !important;
  }
  /* Keep last-page primary CTAs above the fixed dock (touch-safe) */
  .cta-row + div[data-testid="stElementContainer"],
  div[data-testid="stElementContainer"]:has(.deals-flow-mark) {
    position: relative;
    z-index: 2;
    pointer-events: auto !important;
  }
  .block-container {
    padding-bottom: 120px !important;
  }
  /* Symptom hit targets: always above faces, never under the dock */
  div[data-testid="stColumn"]:has(.sym-face)
    > div[data-testid="stVerticalBlock"]
    > div[data-testid="stElementContainer"]:has(.sym-face)
    + div[data-testid="stElementContainer"] {
    z-index: 3 !important;
    pointer-events: auto !important;
  }
  div[data-testid="stColumn"]:has(.sym-face) button {
    touch-action: manipulation !important;
    cursor: pointer !important;
  }
  .sym-face {
    transition: border-color 0.12s ease, box-shadow 0.12s ease, background 0.12s ease,
      transform 0.08s ease !important;
  }
  .sym-face.on {
    transform: translateY(-1px);
  }
  /* Shared summary panel — same tone as deal / solution cards. */
  .vm-panel {
    margin: 0.55rem 0 0.75rem;
    width: 100%;
  }
  .vm-kicker {
    margin: 0 0 0.28rem;
    font-family: var(--font-ui) !important;
    font-size: 0.66rem;
    font-weight: 750;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: #0F766E;
    display: block;
  }
  .vm-panel-title {
    margin: 0 0 0.35rem;
    font-family: var(--font-display) !important;
    font-size: 1.12rem;
    font-weight: 750;
    letter-spacing: -0.025em;
    line-height: 1.25;
    color: #0B1220;
    overflow-wrap: break-word;
    word-break: keep-all;
  }
  .vm-panel-sub {
    margin: 0;
    color: #64748B;
    font-size: 0.84rem;
    font-weight: 500;
    line-height: 1.4;
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    overflow: hidden;
  }
  /* Paid checkup report — never clamp or ellipsize value copy */
  .checkup-pick-wrap .vm-panel-sub,
  .checkup-guide .detail-body,
  .checkup-finding .detail-body {
    display: block !important;
    -webkit-line-clamp: unset !important;
    line-clamp: unset !important;
    overflow: visible !important;
    text-overflow: unset !important;
    white-space: normal !important;
    font-size: clamp(14px, 3.6vw, 15px) !important;
    line-height: 1.6 !important;
    font-weight: 400 !important;
  }
  /* Checkup nutrient pickers — compact chips; beat global width:100% buttons */
  div[data-testid="stVerticalBlock"]:has(.checkup-nutrient-pick-mark)
    div[data-testid="stHorizontalBlock"] {
    display: flex !important;
    flex-wrap: wrap !important;
    align-items: center !important;
    gap: 0.35rem 0.4rem !important;
    row-gap: 0.35rem !important;
    margin: 0.1rem 0 0.55rem !important;
  }
  div[data-testid="stVerticalBlock"]:has(.checkup-nutrient-pick-mark)
    div[data-testid="stColumn"] {
    width: auto !important;
    flex: 0 0 auto !important;
    min-width: 0 !important;
    max-width: 100% !important;
  }
  div[data-testid="stVerticalBlock"]:has(.checkup-nutrient-pick-mark)
    div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"] {
    width: auto !important;
    gap: 0 !important;
  }
  div[data-testid="stVerticalBlock"]:has(.checkup-nutrient-pick-mark) .stButton,
  div[data-testid="stVerticalBlock"]:has(.checkup-nutrient-pick-mark) div.stButton {
    width: auto !important;
    flex: 0 0 auto !important;
    display: inline-flex !important;
  }
  div[data-testid="stVerticalBlock"]:has(.checkup-nutrient-pick-mark)
    .stButton > button,
  div[data-testid="stVerticalBlock"]:has(.checkup-nutrient-pick-mark)
    div.stButton > button,
  div[data-testid="stVerticalBlock"]:has(.checkup-nutrient-pick-mark)
    button[data-testid="stBaseButton-primary"],
  div[data-testid="stVerticalBlock"]:has(.checkup-nutrient-pick-mark)
    button[data-testid="stBaseButton-secondary"],
  div[data-testid="stVerticalBlock"]:has(.checkup-nutrient-pick-mark)
    [data-testid="stPills"] button {
    display: inline-flex !important;
    width: auto !important;
    min-width: 0 !important;
    max-width: 100% !important;
    min-height: 32px !important;
    height: auto !important;
    padding: 0.28rem 0.75rem !important;
    margin: 0 !important;
    border-radius: 999px !important;
    font-size: 0.74rem !important;
    font-weight: 700 !important;
    line-height: 1.2 !important;
    white-space: nowrap !important;
    overflow: visible !important;
    text-overflow: clip !important;
  }
  @media (max-width: 480px) {
    div[data-testid="stVerticalBlock"]:has(.checkup-nutrient-pick-mark)
      .stButton > button,
    div[data-testid="stVerticalBlock"]:has(.checkup-nutrient-pick-mark)
      div.stButton > button {
      width: auto !important;
      min-height: 30px !important;
      padding: 0.24rem 0.65rem !important;
      font-size: 0.72rem !important;
    }
  }
  /* Checkup ④ AU stack cards — full product titles wrap; never mid-cut.
     Keep CTA links out of the white-space:normal blanket so button text stays 1 line. */
  div[data-testid="stMarkdownContainer"]:has(.checkup-au-stack),
  div[data-testid="stMarkdownContainer"]:has(.checkup-au-card),
  .checkup-au-stack,
  .checkup-au-card,
  .scan-block .checkup-au-card,
  .checkup-au-card p:not(.au-cta-row),
  .scan-block .checkup-au-card p {
    overflow: visible !important;
    text-overflow: clip !important;
    white-space: normal !important;
    -webkit-line-clamp: unset !important;
    line-clamp: unset !important;
    max-height: none !important;
  }
  .checkup-au-card {
    padding: 0.95rem 1rem !important;
    margin: 0 0 0.75rem !important;
    box-sizing: border-box !important;
  }
  .checkup-au-card .au-product-name {
    display: block !important;
    font-size: clamp(0.88rem, 3.6vw, 0.98rem) !important;
    font-weight: 650 !important;
    line-height: 1.4 !important;
    color: #0B1220 !important;
    margin: 0.15rem 0 0 !important;
    overflow: visible !important;
    text-overflow: clip !important;
    white-space: normal !important;
    overflow-wrap: break-word !important;
    word-break: normal !important;
    hyphens: manual !important;
  }
  .checkup-au-card .au-brand {
    display: block !important;
    font-size: 0.7rem !important;
    font-weight: 800 !important;
    letter-spacing: 0.04em !important;
    text-transform: uppercase !important;
    color: #64748B !important;
    margin: 0 !important;
    white-space: normal !important;
  }
  .checkup-au-card .au-meta {
    display: block !important;
    font-size: 0.78rem !important;
    color: #64748B !important;
    margin: 0.3rem 0 0.6rem !important;
    line-height: 1.4 !important;
    white-space: normal !important;
  }
  .checkup-au-card .au-cta-row {
    display: flex !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    justify-content: space-between !important;
    gap: 0.5rem !important;
  }
  .checkup-au-card .au-cta-row a,
  .checkup-au-card .au-cta-row a.au-cta {
    flex: 0 1 auto !important;
    min-width: 0 !important;
    max-width: 100% !important;
    min-height: 36px !important;
    height: auto !important;
    padding: 8px 12px !important;
    box-sizing: border-box !important;
    text-align: center !important;
    white-space: nowrap !important;
    font-size: 13px !important;
    line-height: 1.2 !important;
    overflow: visible !important;
    text-overflow: clip !important;
  }
  .checkup-au-card .au-price {
    flex: 0 0 auto !important;
    margin-left: 0.25rem !important;
    font-size: 0.95rem !important;
    font-weight: 750 !important;
    color: #0F766E !important;
    white-space: nowrap !important;
  }
  @media (max-width: 420px) {
    .checkup-au-card .au-cta-row a,
    .checkup-au-card .au-cta-row a.au-cta {
      font-size: 13px !important;
      padding: 8px 12px !important;
      white-space: nowrap !important;
    }
  }
  .checkup-pick-wrap .vm-panel-title {
    font-size: clamp(18px, 4.4vw, 20px) !important;
    font-weight: 700 !important;
    line-height: 1.3 !important;
  }
  .vm-chip-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem 0.45rem;
    margin: 0.55rem 0 0;
  }
  .vm-chip {
    display: inline-flex;
    align-items: center;
    margin: 0;
    padding: 0.28rem 0.7rem;
    border-radius: 999px;
    background: #ECFDF5;
    color: #065F46;
    border: 1px solid #A7F3D0;
    font-size: 0.74rem;
    font-weight: 650;
    white-space: nowrap;
    line-height: 1.25;
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .guide-grid {
    display: grid;
    grid-template-columns: 1fr;
    gap: 0.65rem;
    margin: 0.65rem 0 0.85rem;
  }
  .guide-card {
    margin: 0;
  }
  .guide-card h4 {
    margin: 0 0 0.3rem;
    font-family: var(--font-ui) !important;
    font-size: 0.66rem;
    font-weight: 750;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: #0F766E;
  }
  .guide-card p {
    margin: 0;
    color: #334155;
    font-size: 0.86rem;
    line-height: 1.4;
    font-weight: 500;
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    overflow: hidden;
  }
  .scan-info-card {
    display: grid;
    grid-template-columns: 112px minmax(0, 1fr);
    gap: 0.85rem;
    align-items: stretch;
    padding: var(--card-pad) !important;
    margin: 0.55rem 0 0.75rem;
    overflow: hidden;
  }
  .scan-info-media {
    background: #F3FAF6;
    border-radius: 14px;
    display: grid;
    place-items: center;
    padding: 0.55rem;
    min-height: 112px;
  }
  .scan-info-media img {
    width: 100%;
    height: 100px;
    object-fit: contain;
    object-position: center;
  }
  .scan-info-body h3 {
    margin: 0 0 0.4rem;
    font-family: var(--font-display) !important;
    font-size: 1.05rem;
    font-weight: 750;
    letter-spacing: -0.025em;
    color: #0B1220;
    line-height: 1.25;
  }
  .scan-info-pills {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem 0.4rem;
    margin: 0 0 0.45rem;
  }
  .scan-pill {
    display: inline-flex;
    align-items: center;
    border-radius: var(--pill-radius);
    padding: 0.18rem 0.55rem;
    font-size: 0.7rem;
    font-weight: 750;
    background: #ECFDF5;
    color: #0F766E;
    border: 1px solid #99F6E4;
    white-space: nowrap;
  }
  .scan-info-dose {
    margin: 0.15rem 0 0;
    font-size: 0.82rem;
    line-height: 1.4;
    color: #64748B;
    font-weight: 500;
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 3;
    line-clamp: 3;
    overflow: hidden;
  }
  .scan-result-blocks {
    display: flex;
    flex-direction: column;
    gap: 0.7rem;
    margin: 0.35rem 0 0.85rem;
  }
  .scan-block {
    background: #ffffff;
    border: 1px solid #D1FAE5;
    border-radius: 16px;
    padding: 0.85rem 0.95rem;
    box-shadow: 0 1px 0 rgba(15, 118, 110, 0.04);
  }
  .scan-pipeline-stages {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.35rem;
    margin: 0.15rem 0 0.65rem;
    font-size: 0.72rem;
    font-weight: 750;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    color: #64748B;
  }
  .scan-pipeline-stages .stg {
    padding: 0.18rem 0.5rem;
    border-radius: 999px;
    border: 1px solid #E2E8F0;
    background: #F8FAFC;
  }
  .scan-pipeline-stages .stg.on {
    border-color: #99F6E4;
    background: #F0FDFA;
    color: #0F766E;
  }
  .scan-candidate-card {
    margin: 0 0 0.55rem;
    padding: 0.75rem 0.85rem;
    border: 1px solid #99F6E4;
    border-radius: 14px;
    background: #FFFFFF;
  }
  .scan-block-label {
    margin: 0 0 0.45rem;
    font-size: 0.68rem;
    font-weight: 750;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    color: #0F766E;
  }
  .scan-block h3 {
    margin: 0 0 0.35rem;
    font-family: var(--font-display) !important;
    font-size: clamp(1rem, 4.2vw, 1.15rem);
    font-weight: 750;
    letter-spacing: -0.02em;
    color: #0B1220;
    line-height: 1.3;
  }
  .scan-block .scan-verdict {
    margin: 0.2rem 0 0.35rem;
    font-size: 0.88rem;
    font-weight: 650;
    color: #134E4A;
    line-height: 1.4;
  }
  .scan-block .scan-meta {
    margin: 0;
    font-size: 0.8rem;
    color: #64748B;
    line-height: 1.4;
    font-weight: 500;
  }
  .scan-block .detail-row {
    margin: 0 0 0.55rem;
  }
  .scan-block .detail-row:last-child { margin-bottom: 0; }
  .scan-block .detail-row .mk {
    display: block;
    margin: 0 0 0.18rem;
    font-size: 0.72rem;
    font-weight: 750;
    color: #0F766E;
    letter-spacing: 0.03em;
  }
  .scan-block .detail-row p {
    margin: 0;
    font-size: 0.86rem;
    line-height: 1.45;
    color: #334155;
    font-weight: 500;
  }
  .checkup-subcard {
    margin: 0 0 0.7rem;
    padding: 0.85rem 0.95rem;
    border: 1px solid #E2E8F0;
    border-radius: 14px;
    background: #F8FAFC;
    box-sizing: border-box;
  }
  .checkup-routine-card {
    border-color: #99F6E4;
    background: #F0FDFA;
  }
  .checkup-subcard-label {
    margin: 0 0 0.4rem;
    font-size: 0.68rem;
    font-weight: 800;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    color: #0F766E;
  }
  .checkup-subcard-body {
    margin: 0;
    font-size: 0.86rem;
    line-height: 1.55;
    color: #334155;
  }
  .checkup-status-badge {
    display: inline-block;
    padding: 0.18rem 0.55rem;
    border-radius: 999px;
    font-size: 0.68rem;
    font-weight: 750;
  }
  .checkup-compare-blurb {
    margin: 0 0 0.7rem;
    font-size: 0.8rem;
    line-height: 1.45;
    color: #475569;
  }
  .scan-soft-actions {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 0.5rem;
    margin: 0.35rem 0 0.65rem;
  }
  .scan-hero-media {
    margin: 0 0 0.65rem;
  }
  .scan-packshot {
    display: block;
    width: 100%;
    max-height: 220px;
    object-fit: contain;
    object-position: center;
    background: #F3FAF6;
    border-radius: 14px;
    border: 1px solid #D1FAE5;
    padding: 0.65rem;
    box-sizing: border-box;
  }
  .scan-packshot-caption {
    margin: 0.55rem 0 0;
  }
  .scan-packshot-caption h3 {
    margin: 0 0 0.35rem;
    font-family: var(--font-display) !important;
    font-size: clamp(1.02rem, 4.4vw, 1.15rem);
    font-weight: 750;
    color: #0B1220;
    line-height: 1.3;
  }
  .emerald-header-card {
    display: grid;
    grid-template-columns: 8px minmax(0, 1fr);
    gap: 0;
    border-radius: 16px;
    overflow: hidden;
    border: 1px solid #99F6E4;
    background: linear-gradient(165deg, #FFFFFF 0%, #ECFDF5 72%, #F0FDFA 100%);
    min-height: 112px;
  }
  .emerald-header-accent {
    background: linear-gradient(180deg, #14B8A6 0%, #0F766E 100%);
  }
  .emerald-header-body {
    padding: 0.85rem 0.95rem;
  }
  .emerald-brand {
    margin: 0 0 0.2rem;
    font-size: 0.72rem;
    font-weight: 800;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: #0F766E;
  }
  .emerald-header-body h3 {
    margin: 0 0 0.4rem;
    font-family: var(--font-display) !important;
    font-size: clamp(1.02rem, 4.4vw, 1.2rem);
    font-weight: 750;
    color: #0B1220;
    line-height: 1.3;
    letter-spacing: -0.02em;
  }
  .scan-bullets {
    margin: 0.25rem 0 0;
    padding: 0 0 0 1.05rem;
    color: #334155;
  }
  .scan-bullets li {
    margin: 0 0 0.28rem;
    font-size: 0.84rem;
    line-height: 1.4;
    font-weight: 500;
  }
  .nutrient-chip-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
    margin: 0.35rem 0 0.75rem;
  }
  .nutrient-chip {
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
    border-radius: 999px;
    padding: 0.35rem 0.7rem;
    font-size: 0.78rem;
    font-weight: 700;
    border: 1px solid #99F6E4;
    background: #ECFDF5;
    color: #0F766E;
  }
  .nutrient-chip.on {
    background: #0F766E;
    border-color: #0F766E;
    color: #FFFFFF;
  }
  .checkup-results-wrap .scan-block,
  .checkup-results-wrap .scan-block-label {
    /* reuse Bottle scan visual language */
  }
  /* Hide empty Streamlit multiselect chrome leftovers / broken image ghosts */
  .checkup-results-wrap img[src=""],
  .checkup-results-wrap img:not([src]),
  .checkup-results-wrap [data-baseweb="tag"] img,
  .checkup-results-wrap [data-baseweb="select"] img {
    display: none !important;
  }
  @media (max-width: 420px) {
    .scan-info-card {
      grid-template-columns: 1fr;
    }
    .scan-block {
      padding: 0.75rem 0.8rem;
    }
    .scan-soft-actions {
      grid-template-columns: 1fr;
    }
    .scan-packshot {
      max-height: 180px;
    }
  }
  .ai-report {
    margin: 0.65rem 0 16px !important;
  }
  .ai-report h3 {
    margin: 0 0 0.55rem;
    font-family: var(--font-display) !important;
    font-size: clamp(18px, 5vw, 22px) !important;
    font-weight: 750;
    letter-spacing: -0.02em;
    color: #0B1220;
    line-height: 1.45 !important;
    min-width: 0;
    overflow-wrap: anywhere;
    word-break: break-word;
  }
  .ai-verdict { display: none !important; }
  .ai-info-stack {
    display: flex;
    flex-direction: column;
    gap: 0;
    margin: 0;
  }
  .ai-info-row {
    display: grid;
    grid-template-columns: 24px 104px minmax(0, 1fr);
    align-items: center;
    gap: 10px;
    margin: 0 0 10px;
    padding: 12px;
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 14px;
    min-width: 0;
    box-sizing: border-box;
  }
  .ai-info-row:last-child { margin-bottom: 0; }
  .ai-info-row .ai-check {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 24px;
    height: 24px;
    border-radius: 999px;
    background: #ecfdf5;
    color: #0f766e;
    font-size: 0.72rem;
    font-weight: 800;
    line-height: 1;
  }
  .ai-info-row .ai-label {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    margin: 0;
    width: 104px;
    max-width: 104px;
    box-sizing: border-box;
    border-radius: 999px;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    line-height: 1.2;
    white-space: nowrap;
    text-align: center;
  }
  .ai-info-row .ai-label.price {
    background: #d1fae5;
    color: #065f46;
  }
  .ai-info-row .ai-label.form {
    background: #dbeafe;
    color: #1e40af;
  }
  .ai-info-row .ai-label.verdict {
    background: #fef3c7;
    color: #92400e;
  }
  .ai-info-row .ai-info-text {
    min-width: 0;
    margin: 0;
    color: #334155;
    font-size: clamp(13px, 3.5vw, 14px) !important;
    font-weight: 600;
    line-height: 1.45 !important;
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: clip !important;
    word-break: break-word !important;
    overflow-wrap: anywhere;
  }
  .ai-info-row .ai-info-text strong { display: none; }
  .ai-badge-row {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin: 0;
  }
  .ai-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    padding: 0.28rem 0.7rem;
    border-radius: var(--pill-radius);
    font-size: 0.74rem;
    font-weight: 750;
    letter-spacing: 0;
    border: none;
    line-height: 1.2;
    white-space: nowrap;
    max-width: 100%;
  }
  .ai-badge.value {
    background: #0f766e;
    color: #ECFDF5;
  }
  .ai-badge.form,
  .ai-badge.absorb-premium,
  .ai-badge.absorb-good,
  .ai-badge.absorb-budget,
  .ai-badge.absorb-standard {
    background: #ecfdf5;
    color: #0f766e;
    border: 1px solid #99f6e4;
  }
  .ai-badge.conclude {
    background: #0f172a;
    color: #f8fafc;
  }
  .ai-badge.customs-safe {
    background: #ECFDF5;
    color: #0F766E;
  }
  .ai-badge.customs-caution {
    background: #FFF7ED;
    color: #9A3412;
  }
  .ai-section {
    margin: 0.75rem 0 0;
  }
  .ai-section h4 {
    margin: 0 0 0.28rem;
    font-family: var(--font-display) !important;
    font-size: 1rem;
    font-weight: 750;
    letter-spacing: -0.02em;
    color: #0B1220;
  }
  .ai-section p, .ai-section .ai-muted {
    margin: 0 0 0.45rem;
    color: #64748B;
    font-size: 0.82rem;
    line-height: 1.4;
    font-weight: 500;
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    overflow: hidden;
  }
  .smart-save-grid {
    display: grid;
    grid-template-columns: 1fr;
    gap: 0.7rem;
    margin: 0.35rem 0 0.15rem;
  }
  .smart-save-card {
    border: 1px solid #e2e8f0 !important;
    padding: 16px !important;
    display: flex;
    flex-direction: column;
    gap: 0.55rem;
    min-height: 100%;
    margin-bottom: 14px !important;
    min-width: 0;
  }
  .smart-save-card .smart-save-name {
    font-family: var(--font-display) !important;
    font-size: clamp(14px, 3.8vw, 16px) !important;
    font-weight: 750;
    color: #0B1220;
    line-height: 1.45 !important;
    min-width: 0;
    overflow-wrap: anywhere;
    word-break: break-word;
    white-space: normal;
  }
  .smart-save-card .save-pill {
    display: inline-flex;
    align-self: flex-start;
    padding: 0.32rem 0.7rem;
    border-radius: 999px;
    background: #0f766e;
    color: #ecfdf5;
    font-size: 0.78rem;
    font-weight: 800;
    letter-spacing: 0.02em;
    white-space: nowrap;
    line-height: 1.2;
  }
  .smart-save-prices {
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
    margin-top: 0.1rem;
  }
  .smart-save-prices .price-row {
    display: flex;
    flex-direction: column;
    gap: 0.1rem;
  }
  .smart-save-prices .price-was {
    color: #94A3B8;
    font-size: 0.82rem;
    text-decoration: line-through;
    white-space: nowrap;
    font-weight: 500;
  }
  .smart-save-prices .price-now {
    color: #0f766e;
    font-size: 1.35rem;
    font-weight: 800;
    letter-spacing: -0.03em;
    white-space: nowrap;
    line-height: 1.15;
  }
  .smart-save-prices .price-tag {
    font-size: 0.66rem;
    font-weight: 750;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #64748B;
  }
  .tip-highlight {
    display: block;
    margin: 0.35rem 0 0;
    background: transparent !important;
    border: none !important;
    padding: 0 !important;
    color: #64748B !important;
    font-size: 0.84rem;
    font-weight: 500 !important;
    line-height: 1.4;
    overflow-wrap: anywhere;
    word-break: keep-all;
  }
  /* Sample report UI removed — keep selectors inert if old markup appears. */
  .sample-panel { display: none !important; }
  .dose-scan {
    display: flex;
    flex-direction: column;
    gap: 12px;
    margin-top: 0.55rem;
    min-width: 0;
  }
  .dose-row {
    display: flex;
    flex-direction: column;
    gap: 6px;
    align-items: flex-start;
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 12px 14px;
    margin: 0 0 12px;
    box-sizing: border-box;
    min-width: 0;
    max-width: 100%;
    position: relative;
    z-index: 1;
  }
  .dose-row:last-child { margin-bottom: 0; }
  .dose-row .dose-label {
    font-family: var(--font-ui) !important;
    font-size: 0.64rem;
    font-weight: 750;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: #0F766E;
    display: block;
  }
  .dose-row.watch .dose-label { color: #B45309; }
  .dose-row.watch {
    background: #FFFBEB;
    border-color: #FDE68A;
    border-radius: 12px;
  }
  .dose-row .dose-body {
    margin: 0 !important;
    color: #0B1220 !important;
    font-size: 0.84rem !important;
    line-height: 1.45 !important;
    font-weight: 550 !important;
    display: block !important;
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: clip !important;
    word-break: break-word !important;
    overflow-wrap: anywhere !important;
    min-width: 0 !important;
    -webkit-line-clamp: unset !important;
    line-clamp: unset !important;
  }
  @media (max-width: 420px) {
    .dose-row { border-radius: 12px; padding: 12px 14px; }
  }
  /* Smart Save CTAs — same 46px / 14px action tokens */
  div[data-testid="stHorizontalBlock"]:has(.smart-save-card) button,
  div[data-testid="stColumn"]:has(.smart-save-card) button {
    border-radius: var(--btn-radius) !important;
    font-weight: var(--btn-weight) !important;
    min-height: var(--btn-height) !important;
    height: var(--btn-height) !important;
    margin-top: 0.25rem !important;
  }
  .duty-bar-wrap {
    background: #E2E8F0;
    border-radius: 999px;
    height: 6px;
    overflow: hidden;
    margin: 0.35rem 0 0.2rem;
  }
  .duty-bar {
    height: 100%;
    background: linear-gradient(90deg, #0F766E, #2DD4BF);
    border-radius: 999px;
    transition: width 0.35s ease;
  }
  .duty-bar.over { background: linear-gradient(90deg, #DC2626, #F97316); }
  .strava-gauge {
    margin: 0.15rem 0 0.35rem;
  }
  .strava-gauge-top {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 0.5rem;
  }
  .strava-gauge-value {
    font-family: var(--font-display) !important;
    font-size: 1.65rem;
    font-weight: 800;
    letter-spacing: -0.04em;
    color: #0B1220;
    line-height: 1;
  }
  .strava-gauge-denom {
    font-size: 0.95rem;
    font-weight: 700;
    color: #94A3B8;
    letter-spacing: -0.02em;
  }
  .strava-gauge-meta {
    font-size: 0.78rem;
    font-weight: 650;
    color: #64748B;
    text-align: right;
  }
  .duty-dest-row {
    display: flex;
    gap: 0.35rem;
    margin: 0 0 0.55rem;
  }
  .duty-caption {
    margin: 0.1rem 0 0.2rem;
    font-size: 0.68rem;
    line-height: 1.3;
    color: #94A3B8;
    word-break: keep-all;
  }
  .duty-meter-line {
    margin: 0;
    color: #0F172A;
    font-size: 0.88rem;
    font-weight: 750;
    letter-spacing: -0.01em;
  }
  /* Compact destination chips under the basket title */
  div[data-testid="stHorizontalBlock"]:has(.duty-dest-marker) button {
    border-radius: 10px !important;
    min-height: 2.1rem !important;
    font-size: 0.78rem !important;
    font-weight: 750 !important;
    padding-top: 0.35rem !important;
    padding-bottom: 0.35rem !important;
  }
  .share-card-box {
    padding: 0.35rem 0.15rem;
    font-size: 0.86rem;
    line-height: 1.4;
    font-weight: 500;
    color: #0B1220;
    box-shadow: none;
    margin-top: 0.45rem;
  }
  .share-card-row {
    display: grid;
    grid-template-columns: 1fr;
    gap: 0.15rem;
    padding: 0.55rem 0.75rem;
    border-bottom: 1px solid #E2E8F0;
  }
  .share-card-row:last-child { border-bottom: 0; }
  .share-card-row .sk {
    font-size: 0.66rem;
    font-weight: 750;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: #0F766E;
  }
  .share-card-row .sv {
    color: #0B1220;
    font-size: 0.86rem;
    font-weight: 500;
    line-height: 1.4;
    overflow-wrap: anywhere;
    word-break: keep-all;
  }
  .funnel-strip {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.4rem 0.75rem;
    margin: 0.2rem 0 0.55rem;
    padding: 0.45rem 0.7rem;
    background: #ECFDF5;
    border: 1px solid #6EE7B7;
    border-radius: 12px;
  }
  .funnel-strip .funnel-meter {
    font-family: 'Plus Jakarta Sans', sans-serif;
    font-weight: 800;
    font-size: 0.9rem;
    color: #065F46;
  }
  .funnel-strip .funnel-hint {
    font-size: 0.8rem;
    color: #047857;
  }
  .duty-panel {
    background: #FFFFFF;
    border: 1.5px solid #99F6E4;
    border-radius: 16px;
    padding: 0.9rem 1rem 1rem;
    margin: 0.55rem 0 18px !important;
    position: relative;
    z-index: 1;
    box-sizing: border-box;
  }
  .duty-dest-block {
    display: flex !important;
    flex-direction: column !important;
    gap: 10px !important;
    margin: 0 !important;
    padding: 0 !important;
    background: transparent;
    border: none;
    box-sizing: border-box;
  }
  .duty-dest-block .duty-caption,
  .duty-caption.duty-dest-label {
    display: block !important;
    margin: 0 0 10px !important;
    padding: 0 !important;
    color: #64748b !important;
    font-size: 12px !important;
    font-weight: 700 !important;
    letter-spacing: 0.04em !important;
    text-transform: uppercase !important;
    position: relative !important;
    z-index: 1 !important;
    line-height: 1.3 !important;
  }
  /* Destination label + KR/CN/AU chips as one spaced column under the basket */
  div[data-testid="stVerticalBlock"]:has(> div[data-testid="stElementContainer"] .duty-dest-marker) {
    display: flex !important;
    flex-direction: column !important;
    gap: 10px !important;
    margin: 0 0 16px !important;
    padding: 14px 16px !important;
    background: #ffffff !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 16px !important;
    box-sizing: border-box !important;
    position: relative;
    z-index: 1;
    clear: both;
  }
  div[data-testid="stElementContainer"]:has(.duty-dest-marker) {
    margin: 0 !important;
    position: relative !important;
    z-index: 1 !important;
  }
  div[data-testid="stVerticalBlock"]:has(> div[data-testid="stElementContainer"] .duty-dest-marker)
  > div[data-testid="stElementContainer"] {
    margin: 0 !important;
  }
  div[data-testid="stVerticalBlock"]:has(> div[data-testid="stElementContainer"] .duty-dest-marker)
  div[data-testid="stHorizontalBlock"] {
    display: flex !important;
    gap: 10px !important;
    margin: 0 !important;
    padding: 0 !important;
    position: relative !important;
    z-index: 0 !important;
    clear: both !important;
  }
  div[data-testid="stVerticalBlock"]:has(> div[data-testid="stElementContainer"] .duty-dest-marker)
  div[data-testid="stHorizontalBlock"] button {
    border-radius: 10px !important;
    min-height: 2.1rem !important;
    font-size: 0.78rem !important;
    font-weight: 750 !important;
    margin: 0 !important;
  }
  .duty-item {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    padding: 0.45rem 0;
    border-bottom: 1px solid #E5E7EB;
    font-size: 0.9rem;
    color: #1F2937;
  }
  .duty-item:last-child { border-bottom: 0; }
  .pass-card,
  .unlock-card {
    margin: 0 0 16px;
    color: #0B1220;
    position: relative;
    overflow: hidden;
  }
  .pass-card {
    display: flex !important;
    flex-direction: column !important;
    gap: 12px !important;
    margin-bottom: 16px !important;
    padding: 16px !important;
    background: #ffffff !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 16px !important;
    box-sizing: border-box !important;
    clear: both;
    z-index: 1;
  }
  .pass-card .pass-axis {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin: 0;
    padding: 12px;
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 14px;
    min-width: 0;
  }
  .pass-card .pass-axis-badge {
    display: inline-flex;
    align-self: flex-start;
    margin: 0;
    padding: 5px 12px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.03em;
    line-height: 1.2;
    white-space: nowrap;
  }
  .pass-card .pass-axis-badge.shopping {
    background: #d1fae5;
    color: #065f46;
  }
  .pass-card .pass-axis-badge.checkup {
    background: #dbeafe;
    color: #1e40af;
  }
  .pass-card .pass-axis-note {
    margin: 0 !important;
    color: #475569 !important;
    font-size: clamp(13px, 3.5vw, 14px) !important;
    line-height: 1.45 !important;
  }
  div[data-testid="stVerticalBlock"]:has(> div[data-testid="stElementContainer"] .pass-actions-mark) {
    display: flex !important;
    flex-direction: column !important;
    gap: 12px !important;
    margin: 0 0 16px !important;
  }
  div[data-testid="stElementContainer"]:has(.pass-actions-mark) {
    margin: 0 !important;
    height: 0 !important;
    overflow: hidden !important;
  }
  div[data-testid="stVerticalBlock"]:has(> div[data-testid="stElementContainer"] .pass-actions-mark)
  .stButton > button {
    margin: 0 !important;
  }
  div[data-testid="stVerticalBlock"]:has(.vip-cta-mark) {
    display: flex !important;
    flex-direction: column !important;
    gap: 12px !important;
    margin: 0 0 16px !important;
  }
  /* VIP SERVICE stack — one column, no overlapping Streamlit siblings */
  .vip-stack {
    display: flex !important;
    flex-direction: column !important;
    gap: 12px !important;
    margin: 0 0 16px !important;
    width: 100%;
    min-width: 0;
    box-sizing: border-box;
  }
  div[data-testid="stVerticalBlock"]:has(> div[data-testid="stElementContainer"] .vip-stack),
  div[data-testid="stVerticalBlock"]:has(.vip-stack) {
    gap: 12px !important;
  }
  /* VIP SERVICE premium unlock card — distinct from free sample area */
  .unlock-card.vip-card {
    padding: 0 !important;
    margin: 0 !important;
    border: 1.5px solid #0f766e !important;
    border-radius: 18px !important;
    background: #ffffff !important;
    box-shadow: 0 8px 24px rgba(15, 118, 110, 0.12) !important;
    overflow: hidden !important;
    position: relative !important;
    z-index: 1 !important;
  }
  .unlock-card .vip-header {
    padding: 16px 16px 14px;
    background: linear-gradient(135deg, #0f766e 0%, #0f172a 100%);
    color: #f0fdfa;
  }
  .unlock-card .vip-badge {
    display: inline-flex;
    align-items: center;
    margin: 0 0 0.55rem;
    padding: 0.28rem 0.75rem;
    border-radius: 999px;
    background: linear-gradient(90deg, #d97706 0%, #f59e0b 100%);
    color: #ffffff;
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    line-height: 1.2;
  }
  .unlock-card .vip-header .vm-kicker {
    color: #99f6e4 !important;
  }
  .unlock-card .vip-header h3,
  .unlock-card .vip-header .vm-panel-title {
    margin: 0 0 0.2rem;
    color: #f0fdfa !important;
    font-size: clamp(18px, 5vw, 22px) !important;
    font-weight: 750 !important;
    line-height: 1.45 !important;
    min-width: 0;
    overflow-wrap: anywhere;
    word-break: break-word;
  }
  .unlock-card .vip-price {
    margin: 0.35rem 0 0;
    color: #fef3c7;
    font-family: var(--font-display) !important;
    font-size: 1.65rem;
    font-weight: 800;
    letter-spacing: -0.03em;
    line-height: 1.1;
  }
  .unlock-card .vip-price span {
    font-size: 0.78rem;
    font-weight: 650;
    letter-spacing: 0;
    color: #99f6e4;
    margin-left: 0.35rem;
  }
  .unlock-card .vip-body {
    padding: 14px 16px 16px;
  }
  .vip-steps {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
    margin: 0 0 12px;
    min-width: 0;
    width: 100%;
  }
  .vip-step {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 0.25rem;
    min-width: 0;
    max-width: 100%;
    padding: 10px 10px 11px;
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    box-sizing: border-box;
    overflow: hidden;
  }
  .vip-step .vip-ico {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 1.55rem;
    height: 1.55rem;
    border-radius: 999px;
    background: #ecfdf5;
    color: #0f766e;
    font-size: 0.72rem;
    font-weight: 800;
    line-height: 1;
  }
  .vip-step .vip-step-title {
    margin: 0;
    color: #0f172a;
    font-size: 12px;
    font-weight: 750;
    line-height: 1.25;
    letter-spacing: -0.01em;
    min-width: 0;
    max-width: 100%;
    overflow-wrap: anywhere;
    word-break: break-word;
    white-space: normal;
  }
  .vip-step .vip-step-sub {
    margin: 0;
    color: #64748B;
    font-size: 11px;
    font-weight: 500;
    line-height: 1.3;
    min-width: 0;
    max-width: 100%;
    overflow-wrap: anywhere;
    word-break: break-word;
    white-space: normal;
  }
  .vip-compare {
    display: grid;
    gap: 6px;
    margin: 0 0 4px;
  }
  .vip-compare-row {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    margin: 0;
    padding: 8px 10px;
    border-radius: 10px;
    font-size: 0.78rem;
    font-weight: 600;
    line-height: 1.35;
  }
  .vip-compare-row.free {
    background: #f8fafc;
    color: #475569;
    border: 1px solid #e2e8f0;
  }
  .vip-compare-row.vip {
    background: #ecfdf5;
    color: #0f766e;
    border: 1px solid #99f6e4;
  }
  .vip-compare-row .tag {
    flex: 0 0 auto;
    display: inline-flex;
    padding: 0.12rem 0.45rem;
    border-radius: 999px;
    font-size: 0.62rem;
    font-weight: 800;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    line-height: 1.2;
  }
  .vip-compare-row.free .tag {
    background: #e2e8f0;
    color: #475569;
  }
  .vip-compare-row.vip .tag {
    background: #0f766e;
    color: #ecfdf5;
  }
  .unlock-card h3,
  .unlock-card .vm-panel-title,
  .pass-card h4 {
    margin: 0 0 0.35rem;
    font-family: var(--font-display) !important;
    font-size: 1.12rem;
    font-weight: 750;
    letter-spacing: -0.025em;
    color: #0B1220;
    line-height: 1.25;
  }
  .unlock-card .unlock-blurb {
    margin: 0 0 0.15rem;
    color: #64748B;
    font-size: 0.84rem;
    font-weight: 500;
    line-height: 1.4;
  }
  /* VIP unlock CTA only — do NOT style every primary button under vip-stack
     (that was intercepting / overlapping the checkup Analyse report button). */
  div[data-testid="stVerticalBlock"]:has(.vip-cta-mark) .stButton > button,
  div[data-testid="stVerticalBlock"]:has(.vip-cta-mark) .stButton > button[kind="primary"] {
    min-height: 48px !important;
    height: 48px !important;
    border-radius: 14px !important;
    font-weight: 800 !important;
    font-size: 0.95rem !important;
    background: #0f766e !important;
    border: none !important;
    color: #ffffff !important;
    box-shadow: 0 6px 16px rgba(15, 118, 110, 0.22) !important;
    position: relative !important;
    z-index: 2 !important;
  }
  /* Checkup compress iframe — keep below Analyse; clip oversized hit boxes */
  .checkup-compress-mark {
    display: block !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    overflow: hidden !important;
  }
  div[data-testid="stVerticalBlock"]:has(.checkup-compress-mark) {
    position: relative !important;
    z-index: 1 !important;
  }
  div[data-testid="stVerticalBlock"]:has(.checkup-compress-mark)
    div[data-testid="stElementContainer"]:has(iframe) {
    position: relative !important;
    z-index: 1 !important;
    overflow: hidden !important;
    pointer-events: auto !important;
  }
  div[data-testid="stVerticalBlock"]:has(.checkup-compress-mark) iframe {
    position: relative !important;
    z-index: 1 !important;
    max-height: 460px !important;
  }
  /* Checkup Analyse — above compress iframe, below fixed dock (z-index 99999) */
  .checkup-analyze-mark,
  .checkup-analyze-wrap {
    display: block !important;
  }
  .checkup-analyze-mark {
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    overflow: hidden !important;
  }
  .checkup-analyze-wrap {
    position: relative !important;
    z-index: 20 !important;
    pointer-events: auto !important;
    touch-action: manipulation !important;
    margin-top: 14px !important;
    margin-bottom: 28px !important;
    padding-bottom: 8px !important;
  }
  div[data-testid="stVerticalBlock"]:has(> div[data-testid="stElementContainer"] .checkup-analyze-mark),
  div[data-testid="stVerticalBlock"]:has(.checkup-analyze-wrap),
  div[data-testid="stElementContainer"]:has(.checkup-analyze-mark),
  div[data-testid="stElementContainer"]:has(.checkup-analyze-wrap),
  div[data-testid="stForm"]:has(.checkup-analyze-wrap) {
    position: relative !important;
    z-index: 20 !important;
    pointer-events: auto !important;
    touch-action: manipulation !important;
    margin-top: 14px !important;
    margin-bottom: 28px !important;
  }
  div[data-testid="stVerticalBlock"]:has(.checkup-analyze-mark) .stButton,
  div[data-testid="stVerticalBlock"]:has(.checkup-analyze-wrap) .stButton,
  div[data-testid="stForm"]:has(.checkup-analyze-wrap) .stButton,
  div[data-testid="stVerticalBlock"]:has(.checkup-analyze-mark) .stButton > button,
  div[data-testid="stVerticalBlock"]:has(.checkup-analyze-wrap) .stButton > button,
  div[data-testid="stForm"]:has(.checkup-analyze-wrap) .stButton > button,
  div[data-testid="stVerticalBlock"]:has(.checkup-analyze-mark) .stButton > button[kind="primary"],
  div[data-testid="stVerticalBlock"]:has(.checkup-analyze-wrap) .stButton > button[kind="primary"],
  div[data-testid="stForm"]:has(.checkup-analyze-wrap) .stButton > button[kind="primary"],
  div[data-testid="stVerticalBlock"]:has(.checkup-analyze-mark) button[data-testid="stBaseButton-primary"],
  div[data-testid="stVerticalBlock"]:has(.checkup-analyze-wrap) button[data-testid="stBaseButton-primary"],
  div[data-testid="stForm"]:has(.checkup-analyze-wrap) button[data-testid="stBaseButton-primary"],
  div[data-testid="stVerticalBlock"]:has(.checkup-analyze-wrap) button,
  div[data-testid="stForm"]:has(.checkup-analyze-wrap) button {
    position: relative !important;
    z-index: 20 !important;
    pointer-events: auto !important;
    touch-action: manipulation !important;
    margin-top: 14px !important;
    margin-bottom: 24px !important;
    width: 100% !important;
    -webkit-tap-highlight-color: rgba(15, 118, 110, 0.25) !important;
  }
  /* Compress iframe must never steal taps meant for Analyse */
  div[data-testid="stVerticalBlock"]:has(.checkup-compress-mark) iframe {
    pointer-events: auto !important;
    max-height: 420px !important;
  }
  div[data-testid="stVerticalBlock"]:has(.checkup-analyze-wrap) {
    isolation: isolate;
  }
  /* Generic compress iframes stay under Analyse (dock remains higher for nav) */
  div[data-testid="stElementContainer"]:has(iframe) {
    position: relative !important;
    z-index: 1 !important;
  }
  .vip-ticks {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin: 0 0 4px;
    padding: 0;
  }
  div[data-testid="stVerticalBlock"]:has(.vip-ticks-mark) [data-testid="stCheckbox"] {
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 8px 10px;
    margin: 0 0 6px !important;
  }
  .nutrient-deal-tag.in-card {
    display: inline-flex !important;
    align-items: center !important;
    margin: 0 0 12px !important;
    max-width: 100%;
    position: relative !important;
    z-index: 1 !important;
  }
  @media (max-width: 420px) {
    .vip-steps { gap: 6px; }
    .vip-step { padding: 8px 7px 9px; }
    .vip-step .vip-step-title { font-size: 12px; line-height: 1.25; }
    .vip-step .vip-step-sub { font-size: 11px; line-height: 1.3; }
  }
  @media (max-width: 380px) {
    .vip-steps { gap: 6px; }
    .vip-step { padding: 7px 6px 8px; }
    .vip-step .vip-ico { width: 1.3rem; height: 1.3rem; font-size: 0.65rem; }
    .vip-step .vip-step-title { font-size: 11px !important; }
    .vip-step .vip-step-sub { font-size: 11px !important; }
    .ai-info-row {
      grid-template-columns: 24px 96px minmax(0, 1fr);
      gap: 8px;
      padding: 10px;
    }
    .ai-info-row .ai-label {
      width: 96px;
      max-width: 96px;
      font-size: 11px;
      padding: 5px 10px;
    }
    .unlock-card .vip-body { padding: 12px; }
  }
  .pass-card > h4 {
    margin: 0 !important;
  }
  .pass-card > p,
  .pass-card .vm-kicker {
    margin: 0 !important;
  }
  .pass-card p {
    font-size: 0.84rem;
    line-height: 1.45;
    color: #64748B;
    font-weight: 500;
  }
  .pass-card ul {
    margin: 0;
    padding: 0;
    list-style: none;
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem 0.45rem;
  }
  .pass-card li {
    margin: 0;
    padding: 0.28rem 0.65rem;
    border-radius: 999px;
    background: #ECFDF5;
    color: #065F46;
    border: 1px solid #A7F3D0;
    font-size: 0.72rem;
    font-weight: 650;
    line-height: 1.25;
  }
  .pass-card .pass-axis.checkup ul,
  .pass-card .pass-axis.checkup li {
    background: #eff6ff;
    color: #1e40af;
    border-color: #bfdbfe;
  }
  .share-actions-hint {
    margin: 0.55rem 0 0.35rem;
    font-size: 0.78rem; /* ~12.5px label */
    font-weight: 750;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    color: #0F766E;
  }
  .scan-hero {
    background: transparent;
    border: none;
    border-radius: 0;
    padding: 0.15rem 0 0.55rem;
    margin: 0 0 0.65rem;
    box-shadow: none;
  }
  .scan-hero h2 {
    margin: 0 0 0.2rem;
    font-family: var(--font-display) !important;
    font-size: clamp(1.35rem, 5vw, 1.65rem);
    font-weight: 800;
    letter-spacing: -0.03em;
    color: #0B1220;
  }
  .scan-hero p {
    margin: 0;
    color: #64748B;
    font-size: 0.88rem;
    line-height: 1.4;
  }
  .vm-scan-card-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 2rem;
    height: 2rem;
    border-radius: 10px;
    background: #F0FDFA;
    margin-right: 0.45rem;
    font-size: 1rem;
    vertical-align: middle;
  }
  .scan-result-head { display: none; }

  .progress {
    display: flex;
    align-items: center;
    gap: 0.2rem;
    margin: 0.45rem 0 0.55rem;
    padding: 0.2rem;
    background: #EEF2F6;
    border: 1px solid #E2E8F0;
    border-radius: 999px;
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.7);
  }
  .step-pill {
    flex: 1 1 0;
    background: transparent;
    border: none;
    border-radius: 999px;
    padding: 0.42rem 0.35rem;
    min-height: 2.15rem;
    height: 2.15rem;
    box-sizing: border-box;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 0.28rem;
    text-align: center;
    font-family: var(--font-ui) !important;
    font-size: 0.68rem;
    font-weight: 650;
    letter-spacing: -0.01em;
    line-height: 1;
    color: #94A3B8;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    box-shadow: none;
  }
  .step-pill .step-n {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 1.05rem;
    height: 1.05rem;
    border-radius: 999px;
    background: #E2E8F0;
    color: #64748B;
    font-size: 0.58rem;
    font-weight: 800;
    flex-shrink: 0;
  }
  .step-pill.active {
    background: #0B1220;
    color: #F8FAFC;
    font-weight: 750;
    box-shadow: 0 6px 16px rgba(15, 23, 42, 0.18);
  }
  .step-pill.active .step-n {
    background: #14B8A6;
    color: #042F2E;
  }
  .step-pill.done {
    background: #CCFBF1;
    color: #0F766E;
    font-weight: 700;
  }
  .step-pill.done .step-n {
    background: #99F6E4;
    color: #0F766E;
  }

  .hero-type {
    min-height: 0;
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    justify-content: flex-start;
    gap: 0.28rem;
    margin: 0.15rem 0 0.35rem;
    animation: chatIn 0.35s ease both;
  }
  /* Typewriter continues the dark teal hero band on Step 1 */
  .hero-type.in-hero {
    position: relative;
    z-index: 1;
    margin: 0 0 0.45rem;
    padding: 0.05rem 0.95rem 0.75rem;
    border-radius: 0 0 20px 20px;
    overflow: hidden;
    gap: 0.3rem;
    background:
      radial-gradient(480px 180px at 92% -30%, rgba(45, 212, 191, 0.2) 0%, transparent 58%),
      linear-gradient(180deg, #115E59 0%, #0F766E 42%, #0D9488 100%);
    box-shadow: 0 10px 24px rgba(4, 47, 46, 0.16);
  }
  .hero-type.in-hero::before {
    content: "";
    position: absolute;
    inset: 0;
    background-image: var(--hero-pattern, none);
    background-size: 96px 96px;
    pointer-events: none;
  }
  .hero-type.in-hero > * { position: relative; z-index: 1; }
  .hero-type.in-hero h1 {
    color: #F8FAFC !important;
    max-width: 18ch;
    font-size: clamp(1.45rem, 6.6vw, 1.85rem) !important;
    line-height: 1.14 !important;
    text-shadow: 0 1px 12px rgba(0,0,0,0.18);
  }
  .hero-type.in-hero .hero-accent {
    color: #5EEAD4 !important;
    background: linear-gradient(180deg, transparent 64%, rgba(94, 234, 212, 0.35) 64%);
  }
  .hero-type.in-hero .hero-sub {
    color: rgba(204, 251, 241, 0.9) !important;
    font-size: 0.82rem;
    font-weight: 550;
    max-width: 34ch;
  }
  .hero-type.in-hero .cursor {
    background: #5EEAD4;
  }
  /* Slim KR / CN / AU customs status — sits in the hero foot */
  .vm-customs-rail {
    display: flex;
    flex-direction: column;
    gap: 0.28rem;
    width: 100%;
    margin-top: 0.35rem;
    padding-top: 0.45rem;
    border-top: 1px solid rgba(153, 246, 228, 0.28);
  }
  .vm-customs-hint {
    margin: 0;
    font-family: var(--font-ui) !important;
    font-size: 0.62rem;
    font-weight: 650;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: rgba(204, 251, 241, 0.72);
  }
  .vm-customs-chips {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 0.32rem;
    width: 100%;
  }
  .vm-customs-chip {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    justify-content: center;
    gap: 0.12rem;
    min-height: 2.35rem;
    padding: 0.32rem 0.4rem;
    border-radius: 10px;
    background: rgba(240, 253, 250, 0.1);
    border: 1px solid rgba(153, 246, 228, 0.28);
    box-sizing: border-box;
  }
  .vm-customs-chip.on {
    background: rgba(240, 253, 250, 0.2);
    border-color: rgba(94, 234, 212, 0.7);
    box-shadow: 0 0 0 1px rgba(94, 234, 212, 0.25);
  }
  .vm-customs-chip .chip-k {
    font-family: var(--font-ui) !important;
    font-size: 0.58rem;
    font-weight: 750;
    letter-spacing: 0.04em;
    color: rgba(167, 243, 208, 0.9);
    line-height: 1;
  }
  .vm-customs-chip .chip-v {
    font-family: var(--font-display) !important;
    font-size: 0.72rem;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: #F0FDFA;
    line-height: 1.15;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    max-width: 100%;
  }
  .vm-customs-chip .chip-meter {
    display: block;
    width: 100%;
    height: 3px;
    border-radius: 999px;
    background: rgba(15, 23, 42, 0.22);
    overflow: hidden;
  }
  .vm-customs-chip .chip-meter > span {
    display: block;
    height: 100%;
    border-radius: inherit;
    background: linear-gradient(90deg, #5EEAD4, #99F6E4);
  }
  .hero-type h1 {
    margin: 0 !important;
    padding: 0 !important;
    font-family: var(--font-display) !important;
    font-size: clamp(1.45rem, 6.4vw, 1.85rem) !important;
    font-weight: 750 !important;
    letter-spacing: -0.03em !important;
    line-height: 1.2 !important;
    color: #0B1220 !important;
    max-width: 22ch;
    overflow-wrap: anywhere;
    word-break: keep-all;
  }
  .hero-type .hero-accent {
    color: #0F766E;
    background: linear-gradient(180deg, transparent 62%, rgba(45, 212, 191, 0.35) 62%);
    border-radius: 2px;
    padding: 0 0.04em;
  }
  .hero-type .hero-sub {
    margin: 0;
    font-family: var(--font-ui) !important;
    font-size: 0.9rem;
    font-weight: 600;
    letter-spacing: -0.015em;
    line-height: 1.35;
    color: #64748B;
  }
  .hero-type .cursor {
    display: inline-block;
    width: 3px;
    height: 0.92em;
    background: #14B8A6;
    margin-left: 3px;
    vertical-align: -3px;
    border-radius: 2px;
    animation: blink 0.85s step-end infinite;
  }
  @keyframes chatIn {
    from { opacity: 0; transform: translateY(8px); }
    to { opacity: 1; transform: none; }
  }
  @keyframes blink {
    50% { opacity: 0; }
  }

  .chat-row {
    display: flex;
    gap: 0.75rem;
    align-items: flex-start;
    margin: 0 0 1.15rem;
    animation: chatIn 0.4s ease both;
  }
  .chat-avatar {
    width: 32px;
    height: 32px;
    border-radius: 10px;
    background: #064E3B;
    color: #ECFDF5;
    display: grid;
    place-items: center;
    font-family: 'Plus Jakarta Sans', sans-serif;
    font-size: 0.72rem;
    font-weight: 800;
    letter-spacing: 0;
    flex-shrink: 0;
  }
  .chat-bubble {
    background: #FFFFFF;
    border: 1px solid #E5E7EB;
    border-radius: 4px 18px 18px 18px;
    padding: 1rem 1.15rem;
    max-width: 100%;
    flex: 1;
  }
  .chat-bubble p {
    margin: 0;
    font-family: var(--font-body) !important;
    font-size: 0.98rem; /* answer body ~15.7px */
    line-height: 1.5;
    font-weight: 500;
    color: #1E293B;
    letter-spacing: 0;
  }
  .chat-bubble .cursor {
    display: inline-block;
    width: 2px;
    height: 1em;
    background: #059669;
    margin-left: 2px;
    vertical-align: -2px;
    animation: blink 0.9s step-end infinite;
  }

  .choice-hint {
    color: var(--muted);
    font-size: 0.72rem;
    margin: 0.15rem 0 0.4rem;
    font-weight: 500;
    letter-spacing: 0;
    line-height: 1.35;
  }
  /* Symptom cards: HTML face (line icons) + transparent Streamlit hit target. */
  .sym-face {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    justify-content: flex-start;
    gap: 0.48rem;
    box-sizing: border-box;
    width: 100%;
    min-height: 96px;
    height: 100%;
    padding: 0.85rem 0.8rem 0.8rem;
    border-radius: 14px;
    background: #FFFFFF;
    border: 1px solid rgba(15, 23, 42, 0.09);
    box-shadow: 0 4px 14px rgba(15, 23, 42, 0.035);
    transition: border-color 0.18s ease, box-shadow 0.18s ease, background 0.18s ease;
    pointer-events: none;
    user-select: none;
  }
  .sym-face.on {
    background: linear-gradient(165deg, #F0FDFA 0%, #FFFFFF 62%);
    border-color: #14B8A6;
    box-shadow:
      0 0 0 1px rgba(20, 184, 166, 0.35),
      0 8px 18px rgba(15, 118, 110, 0.1);
  }
  .sym-ico {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 2rem;
    height: 2rem;
    border-radius: 9px;
    background: #F0FDFA;
    color: #0F766E;
    flex-shrink: 0;
  }
  .sym-face.on .sym-ico {
    background: #CCFBF1;
    color: #0D9488;
  }
  .sym-ico-svg {
    display: block;
    width: 1.15rem;
    height: 1.15rem;
  }
  .sym-title {
    display: block;
    font-family: var(--font-display) !important;
    font-size: clamp(0.84rem, 2.4vw, 0.95rem);
    font-weight: 700;
    letter-spacing: -0.02em;
    line-height: 1.3;
    color: #0B1220;
    overflow-wrap: break-word;
    word-break: keep-all;
  }
  .sym-face.on .sym-title { color: #065F46; }
  .sym-check {
    display: inline-flex;
    align-items: center;
    margin-top: auto;
    font-family: var(--font-ui) !important;
    font-size: 0.62rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    color: #0F766E;
  }
  div[data-testid="stHorizontalBlock"]:has(.sym-face) {
    display: grid !important;
    grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
    gap: 0.5rem !important;
    flex-wrap: nowrap !important;
    align-items: stretch !important;
    margin-bottom: 0.2rem !important;
  }
  div[data-testid="stHorizontalBlock"]:has(.sym-face) > div[data-testid="stColumn"] {
    width: auto !important;
    min-width: 0 !important;
    max-width: none !important;
    flex: none !important;
    align-self: stretch !important;
    display: flex !important;
    flex-direction: column !important;
    margin-bottom: 0 !important;
  }
  div[data-testid="stColumn"]:has(.sym-face) > div[data-testid="stVerticalBlock"] {
    position: relative !important;
    flex: 1 1 auto !important;
    height: 100% !important;
    min-height: 96px !important;
  }
  div[data-testid="stColumn"]:has(.sym-face)
    > div[data-testid="stVerticalBlock"]
    > div[data-testid="stElementContainer"]:has(.sym-face)
    + div[data-testid="stElementContainer"] {
    position: absolute !important;
    inset: 0 !important;
    z-index: 2 !important;
    margin: 0 !important;
  }
  div[data-testid="stColumn"]:has(.sym-face) [data-testid="stButton"],
  div[data-testid="stColumn"]:has(.sym-face) [data-testid="stButton"] > div {
    height: 100% !important;
    width: 100% !important;
  }
  div[data-testid="stColumn"]:has(.sym-face) button,
  div[data-testid="stColumn"]:has(.sym-face) button[data-testid="stBaseButton-secondary"],
  div[data-testid="stColumn"]:has(.sym-face) button[data-testid="stBaseButton-primary"] {
    width: 100% !important;
    min-height: 96px !important;
    height: 100% !important;
    border: none !important;
    border-radius: 14px !important;
    background: transparent !important;
    box-shadow: none !important;
    color: transparent !important;
    opacity: 0.01 !important;
    padding: 0 !important;
  }
  /* Deal / solution cards: single full-width column (mobile-first). */
  div[data-testid="stHorizontalBlock"]:has(.solution-card),
  div[data-testid="stHorizontalBlock"]:has(.deal-card) {
    display: flex !important;
    flex-direction: column !important;
    gap: 0.75rem !important;
    align-items: stretch !important;
  }
  div[data-testid="stHorizontalBlock"]:has(.solution-card) > div[data-testid="stColumn"],
  div[data-testid="stHorizontalBlock"]:has(.deal-card) > div[data-testid="stColumn"] {
    width: 100% !important;
    min-width: 0 !important;
    max-width: 100% !important;
    flex: 1 1 100% !important;
    height: auto !important;
    display: flex !important;
    flex-direction: column !important;
  }
  div[data-testid="stColumn"]:has(.deal-card) > div[data-testid="stVerticalBlock],
  div[data-testid="stColumn"]:has(.deal-card) > div[data-testid="stVerticalBlock"] > div[data-testid="stElementContainer"]:has(.deal-card) {
    height: 100% !important;
    flex: 1 1 auto !important;
  }
  div[data-testid="stColumn"]:has(.deal-card) [data-testid="stMarkdownContainer"] {
    height: 100%;
  }
  div[data-testid="stColumn"]:has(.deal-card) [data-testid="stMarkdownContainer"] > div {
    height: 100%;
  }
  .selected-bar-wrap {
    margin: 0.85rem 0 0.35rem;
  }
  .selected-bar-label {
    margin: 0 0 0.4rem;
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    color: #94A3B8;
  }
  .selected-bar {
    display: flex !important;
    flex-wrap: wrap !important;
    align-items: center;
    gap: 0.4rem 0.45rem !important;
    margin: 0.15rem 0 0.55rem;
    min-height: 0;
    overflow: visible;
    padding: 0;
  }
  .sel-chip {
    display: inline-flex !important;
    align-items: center;
    flex: 0 1 auto;
    max-width: 100%;
    gap: 0.3rem;
    margin: 0 !important;
    background: #ECFDF5;
    color: #065F46;
    border: 1px solid #A7F3D0;
    border-radius: 999px;
    padding: 0.34rem 0.72rem;
    font-size: 0.74rem;
    font-weight: 650;
    letter-spacing: 0;
    white-space: nowrap;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
  }
  .sol-intro {
    margin: 0.15rem 0 0.55rem;
    color: #64748B;
    font-size: 0.88rem;
    font-weight: 500;
    line-height: 1.4;
  }
  .sol-msg-box {
    margin: 0.1rem 0 0.75rem;
  }
  .sol-msg-kicker {
    margin: 0 0 0.28rem;
    font-size: 0.66rem;
    font-weight: 750;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: #0F766E;
  }
  .sol-msg-title {
    margin: 0 0 0.35rem !important;
    font-family: var(--font-display) !important;
    font-size: clamp(1.05rem, 3.4vw, 1.22rem) !important;
    font-weight: 750 !important;
    letter-spacing: -0.025em !important;
    line-height: 1.25 !important;
    color: #0B1220 !important;
  }
  .sol-msg-body {
    margin: 0 0 0.55rem;
    color: #64748B;
    font-size: 0.84rem;
    font-weight: 500;
    line-height: 1.4;
  }
  .sol-msg-box .selected-bar {
    margin: 0;
  }
  .sol-selected-label {
    margin: 0 0 0.35rem;
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    color: #94A3B8;
  }

  .solution-card {
    margin: 0;
    height: 100%;
    min-height: 148px;
    display: flex;
    flex-direction: column;
    gap: 0.55rem;
  }
  .sol-head {
    display: flex;
    align-items: flex-start;
    gap: 0.7rem;
  }
  .sol-badge {
    flex: 0 0 auto;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 3.15rem;
    height: 3.15rem;
    border-radius: 14px;
    background: #F0FDFA;
    color: #0F766E;
    border: 1px solid #99F6E4;
  }
  .sol-badge-svg { display: block; width: 1.55rem; height: 1.55rem; }
  .sol-badge-c { background: #FFF7ED; color: #C2410C; border-color: #FED7AA; }
  .sol-badge-d { background: #FFFBEB; color: #B45309; border-color: #FDE68A; }
  .sol-badge-zn, .sol-badge-fe, .sol-badge-ca, .sol-badge-mg {
    background: #EFF6FF; color: #1D4ED8; border-color: #BFDBFE;
  }
  .sol-badge-glu, .sol-badge-glm { background: #F5F3FF; color: #6D28D9; border-color: #DDD6FE; }
  .sol-badge-b12, .sol-badge-bc, .sol-badge-q10 { background: #ECFDF5; color: #047857; border-color: #A7F3D0; }
  .sol-badge-o3, .sol-badge-a, .sol-badge-lu { background: #F0F9FF; color: #0369A1; border-color: #BAE6FD; }
  .sol-badge-pb, .sol-badge-mt, .sol-badge-col { background: #ECFDF5; color: #0F766E; border-color: #99F6E4; }
  .sol-head-text { min-width: 0; flex: 1 1 auto; }
  .solution-card .sol-kicker {
    font-size: 0.64rem;
    font-weight: 750;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: #0F766E;
    margin: 0 0 0.2rem;
    white-space: nowrap;
  }
  .solution-card h3 {
    margin: 0 !important;
    font-family: var(--font-display) !important;
    font-size: clamp(0.95rem, 2.6vw, 1.08rem) !important;
    font-weight: 750 !important;
    letter-spacing: -0.02em !important;
    line-height: 1.25 !important;
    color: #0B1220 !important;
    overflow-wrap: break-word;
    word-break: normal;
    hyphens: none;
  }
  .solution-card .sol-impact {
    color: #475569;
    margin: 0;
    line-height: 1.4;
    font-size: 0.86rem;
    font-weight: 500;
    overflow-wrap: break-word;
    word-break: keep-all;
  }
  .solution-card .sol-action {
    margin: auto 0 0;
    padding-top: 0.35rem;
    border-top: 1px solid #F1F5F9;
    color: #0F766E;
    font-size: 0.78rem;
    font-weight: 700;
    letter-spacing: -0.01em;
    line-height: 1.35;
  }
  div[data-testid="stColumn"]:has(.solution-card) > div[data-testid="stVerticalBlock],
  div[data-testid="stColumn"]:has(.solution-card) > div[data-testid="stVerticalBlock"] > div[data-testid="stElementContainer"]:has(.solution-card),
  div[data-testid="stColumn"]:has(.solution-card) [data-testid="stMarkdownContainer"],
  div[data-testid="stColumn"]:has(.solution-card) [data-testid="stMarkdownContainer"] > div {
    height: 100% !important;
    flex: 1 1 auto !important;
  }
  .nutrient-pills {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
    margin: 0.65rem 0 1rem;
  }
  .nutrient-pill {
    background: #064E3B;
    color: #fff;
    border-radius: 999px;
    padding: 0.35rem 0.75rem;
    font-size: 0.76rem;
    font-weight: 650;
    letter-spacing: 0;
  }
  .nutrient-section,
  .nutrient-section.best-per,
  .location-panel,
  .ai-report,
  .ai-section,
  .smart-save-card,
  .sample-panel,
  .vip-stack,
  .unlock-card.vip-card,
  .pass-card,
  .checkup-hero,
  .sol-msg-box,
  .deal-card,
  .dose-scan {
    margin-bottom: 16px !important;
  }
  .nutrient-section,
  .nutrient-section.best-per {
    display: flex !important;
    flex-direction: column !important;
    gap: 12px !important;
    margin-top: 0.75rem;
    margin-bottom: 14px !important;
    padding: 0 0 2px;
    position: relative;
    z-index: 1;
    clear: both;
  }
  /* Best-per → nutrient pills → deal cards → CTAs → All deals: no overlap */
  .deals-flow-mark { display: none !important; }
  div[data-testid="stVerticalBlock"]:has(> div[data-testid="stElementContainer"] .deals-flow-mark) {
    display: flex !important;
    flex-direction: column !important;
    gap: 12px !important;
    margin-bottom: 14px !important;
  }
  div[data-testid="stElementContainer"]:has(.deals-flow-mark) {
    margin: 0 !important;
    height: 0 !important;
    overflow: hidden !important;
  }
  div[data-testid="stElementContainer"]:has(.deal-card) {
    margin-bottom: 0 !important;
  }
  div[data-testid="stVerticalBlock"]:has(.deal-card) > div[data-testid="stElementContainer"] {
    margin-bottom: 0 !important;
  }
  .nutrient-chip {
    display: inline-flex;
    align-items: center;
    margin: 0 0 0.45rem;
    padding: 0.28rem 0.65rem;
    border-radius: 999px;
    background: #ECFDF5;
    color: #065F46;
    border: 1px solid #A7F3D0;
    font-family: var(--font-ui) !important;
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.02em;
  }
  .nutrient-section .best-pill {
    display: inline-flex;
    align-items: center;
    margin: 0 0 0.45rem;
    padding: 0.28rem 0.75rem;
    border-radius: 999px;
    background: #0f766e;
    color: #ecfdf5;
    font-size: 0.68rem;
    font-weight: 800;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    line-height: 1.2;
  }
  .nutrient-section h3,
  .nutrient-section.best-per h3 {
    margin: 0 0 0.28rem;
    font-family: var(--font-display) !important;
    font-size: clamp(18px, 5vw, 22px) !important;
    font-weight: 800 !important;
    letter-spacing: -0.02em !important;
    color: #0f172a !important;
    line-height: 1.45 !important;
    min-width: 0;
    overflow-wrap: anywhere;
    word-break: break-word;
  }
  .nutrient-section p {
    margin: 0;
    color: #64748B;
    font-size: clamp(13px, 3.5vw, 14px) !important;
    line-height: 1.45 !important;
    font-weight: 500;
    white-space: normal !important;
    overflow: visible !important;
    min-width: 0;
    overflow-wrap: anywhere;
    word-break: break-word;
  }
  .nutrient-deal-tag {
    display: inline-flex !important;
    align-items: center !important;
    margin: 0 0 12px !important;
    padding: 4px 10px !important;
    border-radius: 999px !important;
    background: #111827 !important;
    color: #ffffff !important;
    font-family: var(--font-ui) !important;
    font-size: 12px !important;
    font-weight: 700 !important;
    letter-spacing: 0.02em !important;
    line-height: 1.25 !important;
    max-width: 100%;
    box-sizing: border-box;
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
    position: relative;
    z-index: 1;
  }
  /* Deep-teal action CTAs — 46px / 14px / 700, kill Streamlit underline. */
  .deal-cta-open,
  a.deal-cta,
  a.deal-cta-open,
  div[data-testid="stMarkdownContainer"] a.deal-cta,
  div[data-testid="stMarkdownContainer"] a.deal-cta-open {
    display: flex !important;
    justify-content: center !important;
    align-items: center !important;
    width: 100% !important;
    min-height: var(--btn-height) !important;
    height: var(--btn-height) !important;
    margin: 0.35rem 0 0 !important;
    padding: 0.45rem 0.85rem !important;
    background: #0f766e !important;
    color: #ffffff !important;
    text-decoration: none !important;
    border: none !important;
    border-radius: var(--btn-radius) !important;
    font-weight: var(--btn-weight) !important;
    font-size: 0.9rem !important;
    letter-spacing: 0 !important;
    line-height: 1.25 !important;
    text-align: center !important;
    box-shadow: 0 4px 12px rgba(15, 118, 110, 0.22) !important;
    box-sizing: border-box !important;
    position: relative !important;
    z-index: 1 !important;
  }
  /* Keep View Lowest Price / deal CTAs under the fixed bottom dock */
  .deal-card,
  .deal-card .stButton,
  .deal-card .stButton > button,
  div[data-testid="stVerticalBlock"]:has(.deals-flow-mark) .stButton > button,
  div[data-testid="stVerticalBlock"]:has(.deal-card) .stButton > button {
    position: relative !important;
    z-index: 1 !important;
  }
  .deal-cta-open:hover,
  a.deal-cta:hover,
  a.deal-cta-open:hover,
  div[data-testid="stMarkdownContainer"] a.deal-cta:hover,
  div[data-testid="stMarkdownContainer"] a.deal-cta-open:hover,
  .deal-cta-open:visited,
  a.deal-cta:visited {
    filter: brightness(1.05);
    text-decoration: none !important;
    color: #ffffff !important;
    background: #0f766e !important;
  }
  /* Primary Streamlit actions share the same deep-teal CTA language. */
  button[kind="primary"],
  button[data-testid="stBaseButton-primary"] {
    background: linear-gradient(180deg, #0F766E 0%, #0D9488 100%) !important;
    border: none !important;
    color: #F0FDFA !important;
    border-radius: 12px !important;
    font-weight: 750 !important;
    box-shadow: 0 4px 12px rgba(13, 148, 136, 0.18) !important;
  }
  .checkup-consent-box {
    background: #FFFFFF;
    border: 1px solid rgba(15, 23, 42, 0.08);
    border-radius: 14px;
    padding: 0.75rem 0.85rem 0.55rem;
    margin: 0.55rem 0 0.65rem;
    box-shadow: 0 4px 12px rgba(15, 23, 42, 0.035);
  }
  .share-png-wrap {
    margin: 0.55rem 0 0.35rem;
    padding: 0.65rem 0.7rem;
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
  }
  .share-png-wrap img {
    display: block;
    width: 100%;
    max-width: 320px;
    margin: 0 auto 0.45rem;
    border-radius: 12px;
    box-shadow: 0 8px 20px rgba(15, 23, 42, 0.08);
  }

  .deal-card {
    overflow: hidden;
    height: 100%;
    min-height: 100%;
    display: flex;
    flex-direction: column;
    padding: 0 !important;
    margin: 0 0 14px !important;
    min-width: 0;
    position: relative;
    z-index: 1;
    clear: both;
  }
  .deal-img-wrap {
    flex: 0 0 168px;
    height: 168px;
    min-height: 168px;
    max-height: 168px;
    width: 100%;
    background-color: #F3FAF6;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
    position: relative;
    padding: 0.75rem;
    box-sizing: border-box;
    border-radius: 0;
  }
  .deal-img-wrap img.deal-photo {
    display: block;
    width: 100%;
    height: 100%;
    max-width: 100%;
    max-height: 100%;
    object-fit: contain;
    object-position: center;
    position: relative;
    z-index: 1;
    background: #F3FAF6;
  }
  .deal-img-fallback {
    position: absolute;
    inset: 0;
    z-index: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    background: linear-gradient(160deg, #ECFDF5 0%, #F1F5F9 100%);
  }
  /* Legacy letter-glyph badge removed — packshot HTML / PNG only. */
  .deal-img-fallback span {
    display: none !important;
  }
  .deal-img-wrap.packshot-html {
    background: #F3FAF6;
  }
  .deal-img-wrap.no-photo img.deal-photo { display: none !important; }
  .deal-body {
    padding: 0.75rem 0.85rem 0.9rem;
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
    flex: 1 1 auto;
    min-height: 0;
    position: relative;
    z-index: 1;
  }
  .deal-body > * {
    display: block;
    width: 100%;
    box-sizing: border-box;
  }
  .deal-body > .deal-price-row,
  .deal-body > .deal-badges {
    display: flex !important;
    width: 100%;
  }
  .deal-price-row {
    display: flex !important;
    flex-direction: row !important;
    align-items: baseline;
    flex-wrap: wrap;
    gap: 0.45rem 0.75rem !important;
    margin: 0 0 0.2rem !important;
  }
  .deal-price-row .deal-price,
  .deal-price-row .deal-was {
    display: inline-block !important;
    margin: 0 0.15rem 0 0 !important;
    float: none !important;
    white-space: nowrap !important;
  }
  .deal-badges {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: wrap;
    gap: 0.4rem 0.45rem !important;
    align-items: center;
    margin: 0 0 0.25rem !important;
  }
  .deal-badges .rank,
  .deal-badges .store,
  .deal-badges .off {
    display: inline-flex !important;
    margin: 0 0.15rem 0.15rem 0 !important;
    float: none !important;
    white-space: nowrap !important;
  }
  .rank {
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
    background: var(--navy);
    color: #fff;
    border-radius: var(--pill-radius);
    padding: 0.18rem 0.55rem;
    font-size: 0.68rem;
    font-weight: 750;
  }
  .rank.best { background: #064E3B; }
  .store {
    display: inline-flex;
    border-radius: var(--pill-radius);
    padding: 0.18rem 0.55rem;
    font-size: 0.68rem;
    font-weight: 700;
    background: #ECFDF5;
    color: #0F766E;
    border: 1px solid #99F6E4;
  }
  .off {
    display: inline-flex;
    flex-shrink: 0;
    border-radius: var(--pill-radius);
    padding: 0.18rem 0.55rem;
    font-size: 0.72rem;
    font-weight: 800;
    background: var(--coral-soft);
    color: var(--coral);
    letter-spacing: 0.02em;
  }
  .deal-brand {
    display: block;
    color: var(--muted);
    font-size: 0.7rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    overflow-wrap: anywhere;
    word-break: keep-all;
    margin: 0.15rem 0 0.1rem !important;
    line-height: 1.35;
  }
  .deal-title {
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 3;
    line-clamp: 3;
    overflow: hidden;
    font-family: var(--font-display) !important;
    font-weight: 750;
    font-size: 0.95rem;
    line-height: 1.35;
    margin: 0.1rem 0 0.15rem !important;
    min-height: 2.7em;
    letter-spacing: -0.015em;
    overflow-wrap: anywhere;
    word-break: keep-all;
    hyphens: none;
    color: #0B1220 !important;
  }
  .deal-why,
  .deal-unit {
    margin: 0.1rem 0 !important;
  }
  .deal-price {
    display: inline-block;
    font-family: var(--font-display) !important;
    font-size: 1.55rem;
    font-weight: 800;
    letter-spacing: -0.035em;
    color: #0B1220;
    line-height: 1.15;
    margin: 0;
    flex: 0 0 auto;
  }
  .deal-was {
    display: inline-block;
    color: var(--muted);
    text-decoration: line-through;
    font-size: 0.78rem;
    margin: 0;
    line-height: 1.2;
    flex: 0 1 auto;
  }
  .deal-unit { color: var(--muted); font-size: 0.72rem; font-weight: 600; }
  .deal-why {
    color: #64748B;
    font-size: 13px;
    line-height: 1.4;
    min-height: 2.6em;
    font-weight: 500;
  }
  .deal-cta {
    margin-top: auto;
    position: relative;
    z-index: 2;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    width: 100% !important;
    box-sizing: border-box;
    min-height: var(--btn-height);
    height: var(--btn-height);
    flex: 0 0 auto;
    background: #0f766e !important;
    color: #ffffff !important;
    text-decoration: none !important;
    border: none !important;
    border-radius: var(--btn-radius) !important;
    padding: 0.45rem 0.85rem !important;
    font-family: var(--font-ui) !important;
    font-weight: var(--btn-weight) !important;
    font-size: 0.9rem !important;
    letter-spacing: 0;
    line-height: 1.25;
    white-space: normal;
    text-align: center;
    box-shadow: 0 4px 12px rgba(15, 118, 110, 0.18);
  }
  .deal-cta.maps {
    background: #0f766e !important;
    color: #ffffff !important;
    border: none !important;
    border-radius: var(--btn-radius) !important;
    box-shadow: 0 4px 12px rgba(15, 118, 110, 0.18);
    margin-top: 0.45rem;
    padding: 0.45rem 0.85rem !important;
    font-size: 0.9rem !important;
    font-weight: var(--btn-weight) !important;
    min-height: var(--btn-height);
    height: var(--btn-height);
    white-space: nowrap;
    text-decoration: none !important;
  }
  /* View lowest deal + Open affiliate deal on one row */
  .vm-deal-cta-row {
    height: 0;
    margin: 0;
    padding: 0;
    overflow: hidden;
    visibility: hidden;
  }
  div[data-testid="stElementContainer"]:has(.vm-deal-cta-row) {
    display: none !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    min-height: 0 !important;
  }
  div[data-testid="stHorizontalBlock"]:has(.vm-deal-cta-row) {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: stretch !important;
    gap: 0.45rem !important;
    margin: 0.2rem 0 0.15rem !important;
  }
  div[data-testid="stHorizontalBlock"]:has(.vm-deal-cta-row) > div[data-testid="stColumn"] {
    width: auto !important;
    flex: 1 1 0 !important;
    min-width: 0 !important;
  }
  div[data-testid="stHorizontalBlock"]:has(.vm-deal-cta-row) button {
    min-height: var(--btn-height) !important;
    height: var(--btn-height) !important;
    margin: 0 !important;
    border-radius: var(--btn-radius) !important;
    font-weight: var(--btn-weight) !important;
    letter-spacing: 0 !important;
    line-height: 1.25 !important;
    white-space: normal !important;
    padding: 0.45rem 0.85rem !important;
  }
  div[data-testid="stHorizontalBlock"]:has(.vm-deal-cta-row)
    button[kind="secondary"],
  div[data-testid="stHorizontalBlock"]:has(.vm-deal-cta-row)
    button[data-testid="stBaseButton-secondary"] {
    background: #FFFFFF !important;
    border: 1px solid #E2E8F0 !important;
    color: #475569 !important;
    box-shadow: none !important;
  }
  div[data-testid="stHorizontalBlock"]:has(.vm-deal-cta-row) .deal-cta {
    margin-top: 0;
    height: 100%;
  }
  @media (max-width: 420px) {
    div[data-testid="stHorizontalBlock"]:has(.vm-deal-cta-row) {
      flex-wrap: wrap !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.vm-deal-cta-row) > div[data-testid="stColumn"] {
      flex: 1 1 100% !important;
    }
  }
  .aff-note {
    margin: 0.35rem 0 0;
    font-size: 0.7rem;
    font-weight: 600;
    letter-spacing: 0.02em;
    color: #6B7280;
    text-align: center;
  }
  .gift-buy-row {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.55rem;
    margin: 0.35rem 0 0.85rem;
  }
  .nearest-box {
    margin-top: 0.55rem;
    padding: 0.6rem 0.65rem;
    background: #F9FAF8;
    border: 1px solid #E5E7EB;
    border-radius: 12px;
    min-height: 3.4em;
  }
  .nearest-label {
    font-size: 0.7rem;
    font-weight: 800;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    color: #059669;
    margin: 0 0 0.2rem;
    white-space: nowrap;
  }
  .nearest-name {
    font-size: 0.82rem;
    font-weight: 700;
    color: #0F172A;
    margin: 0 0 0.12rem;
    line-height: 1.3;
  }
  .nearest-meta {
    font-size: 0.72rem;
    color: #64748B;
    margin: 0;
    line-height: 1.35;
  }
  .location-panel {
    margin: 0.35rem 0 16px !important;
    min-width: 0;
  }
  .location-panel h3 {
    margin: 0 0 0.2rem;
    font-family: var(--font-display) !important;
    font-size: clamp(18px, 5vw, 22px) !important;
    font-weight: 750;
    letter-spacing: -0.02em;
    color: #0B1220;
    line-height: 1.45 !important;
    min-width: 0;
    overflow-wrap: anywhere;
    word-break: break-word;
  }
  .location-panel p {
    margin: 0 0 0.55rem;
    color: #64748B;
    font-size: clamp(13px, 3.5vw, 14px) !important;
    line-height: 1.45 !important;
    font-weight: 500;
    min-width: 0;
    overflow-wrap: anywhere;
    word-break: break-word;
    white-space: normal;
  }
  .loc-status {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.4rem;
    margin: 0.55rem 0 0.35rem;
  }
  .loc-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    max-width: 100%;
    padding: 0.4rem 0.85rem;
    border-radius: 999px;
    background: #ECFDF5;
    color: #065F46;
    border: 1px solid #A7F3D0;
    font-size: 0.8rem;
    font-weight: 700;
    line-height: 1.25;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .loc-pill.muted {
    background: #F8FAFC;
    color: #64748B;
    border-color: #E2E8F0;
    font-weight: 600;
  }
  .round-msg {
    display: block;
    margin: 0.4rem 0 0;
    color: #334155;
    font-size: 0.84rem;
    font-weight: 500;
    line-height: 1.4;
    overflow-wrap: anywhere;
    word-break: keep-all;
  }
  .round-msg.block {
    color: #334155;
    font-weight: 500;
  }
  .round-msg.warn {
    background: #fffbeb !important;
    border-color: #fde68a !important;
    color: #92400e;
  }
  .empty {
    border-style: dashed !important;
    padding: 1.4rem !important;
    text-align: center;
    color: var(--muted);
  }
  .disclaimer {
    color: var(--muted);
    font-size: 0.76rem;
    margin-top: 1.4rem;
    font-weight: 400;
    line-height: 1.55;
  }
  .checkup-hero {
    margin: 0.55rem 0 14px !important;
    padding: 14px 16px !important;
    border-radius: 14px !important;
  }
  .checkup-hero h2,
  .checkup-hero .vm-panel-title {
    margin: 0 0 0.35rem !important;
    font-family: var(--font-display) !important;
    font-size: clamp(14px, 3.8vw, 16px) !important;
    font-weight: 700 !important;
    color: #0B1220 !important;
    letter-spacing: -0.01em !important;
    line-height: 1.45 !important;
    overflow-wrap: anywhere !important;
    word-break: break-word !important;
    white-space: normal !important;
    overflow: visible !important;
    min-width: 0 !important;
  }
  .checkup-hero p,
  .checkup-hero .vm-panel-sub {
    margin: 0 !important;
    color: #64748B !important;
    font-size: clamp(13px, 3.5vw, 14px) !important;
    line-height: 1.45 !important;
    font-weight: 500 !important;
    white-space: normal !important;
    overflow: visible !important;
    min-width: 0 !important;
    overflow-wrap: anywhere !important;
    word-break: break-word !important;
    display: block !important;
    -webkit-line-clamp: unset !important;
    line-clamp: unset !important;
  }
  .zero-badge-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.4rem 0.45rem;
    margin: 0.55rem 0 0;
  }
  .zero-badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    margin: 0;
    padding: 0.28rem 0.65rem;
    border-radius: 999px;
    background: #0F766E;
    color: #ECFDF5;
    font-family: var(--font-ui) !important;
    font-size: 0.72rem;
    font-weight: 750;
    letter-spacing: 0.02em;
    line-height: 1.2;
    white-space: nowrap;
  }
  .zero-badge-note {
    margin: 0;
    color: #64748B;
    font-family: var(--font-body) !important;
    font-size: 0.78rem;
    font-weight: 500;
    line-height: 1.35;
    word-break: keep-all;
  }
  .checkup-redflag {
    background: #FEF2F2;
    border: 1px solid rgba(15, 23, 42, 0.08);
    border-radius: 16px;
    padding: 18px 20px;
    margin: 0 0 14px;
    color: #7F1D1D;
    font-size: 14px;
    font-weight: 650;
    line-height: 1.6;
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: unset !important;
  }
  /* Checkup results — single vertical column, dock clearance, no overflow */
  .checkup-results-wrap {
    width: 100% !important;
    max-width: 100% !important;
    box-sizing: border-box !important;
    padding-bottom: 120px !important;
    display: flex;
    flex-direction: column;
    gap: 0;
    min-width: 0;
  }
  /* Hide marker-only containers — empty white cards / broken ⊗ icons */
  .checkup-pick-mark,
  div[data-testid="stElementContainer"]:has(> div .checkup-pick-mark),
  div[data-testid="stElementContainer"]:has(.checkup-pick-mark) {
    display: none !important;
    height: 0 !important;
    min-height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    border: none !important;
    background: transparent !important;
    box-shadow: none !important;
    overflow: hidden !important;
    visibility: hidden !important;
  }
  .checkup-results-wrap img[src=""],
  .checkup-results-wrap img:not([src]),
  .checkup-results-wrap img[src="#"],
  .checkup-results-wrap img[alt=""]:not([src^="data:"]),
  div[data-testid="stElementContainer"]:has(.checkup-pick-wrap) img[src=""],
  div[data-testid="stMultiSelect"] img[src=""],
  div[data-testid="stMultiSelect"] img:not([src]) {
    display: none !important;
    width: 0 !important;
    height: 0 !important;
    visibility: hidden !important;
  }
  .checkup-results-wrap .checkup-hero,
  .checkup-results-wrap .checkup-finding,
  .checkup-results-wrap .checkup-pick-wrap,
  .checkup-results-wrap .checkup-guide,
  .checkup-results-wrap .checkup-redflag,
  .checkup-hero,
  .checkup-finding,
  .checkup-pick-wrap,
  .checkup-guide,
  .checkup-redflag {
    width: 100% !important;
    max-width: 100% !important;
    box-sizing: border-box !important;
    padding: 18px 20px !important;
    margin: 0 0 14px !important;
    border-radius: 16px !important;
    background: #ffffff !important;
    border: 1px solid rgba(15, 23, 42, 0.08) !important;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04) !important;
    min-width: 0 !important;
    overflow: visible !important;
    text-overflow: unset !important;
    overflow-wrap: anywhere !important;
    word-break: break-word !important;
    white-space: normal !important;
  }
  .finding-overview {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin: 12px 0 0;
    width: 100%;
    max-width: 100%;
    min-width: 0;
    box-sizing: border-box;
  }
  .finding-overview .fo-item {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 6px;
    width: 100%;
    max-width: 100%;
    min-width: 0;
    padding: 12px 14px;
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    box-sizing: border-box;
    overflow-wrap: anywhere;
    word-break: break-word;
  }
  .finding-overview .fo-name,
  .finding-overview .fo-status,
  .checkup-finding .mk,
  .checkup-finding .finding-status,
  .checkup-finding .finding-body,
  .checkup-finding .detail-title,
  .checkup-finding .detail-body,
  .checkup-finding .detail-block,
  .checkup-finding li,
  .checkup-hero,
  .checkup-hero h2,
  .checkup-hero p,
  .checkup-hero .vm-panel-title,
  .checkup-hero .vm-panel-sub,
  .checkup-pick-wrap,
  .checkup-pick-wrap h2,
  .checkup-pick-wrap p,
  .checkup-section-label,
  .checkup-redflag {
    box-sizing: border-box !important;
    max-width: 100% !important;
    width: 100% !important;
    overflow-wrap: anywhere !important;
    word-break: break-word !important;
    white-space: normal !important;
  }
  .checkup-finding .finding-status {
    width: auto !important;
  }
  .finding-overview .fo-name {
    margin: 0;
    color: #0f172a;
    font-size: 14px;
    font-weight: 750;
    line-height: 1.35;
  }
  .finding-overview .fo-focus,
  .checkup-finding .finding-focus {
    display: block !important;
    margin: 0 0 2px !important;
    color: #0F766E !important;
    font-size: 0.78rem !important;
    font-weight: 650 !important;
    line-height: 1.4 !important;
    max-width: 100% !important;
    overflow-wrap: anywhere !important;
    word-break: break-word !important;
    white-space: normal !important;
  }
  .checkup-finding .finding-focus {
    margin: 0 0 8px !important;
  }
  .checkup-value-list {
    list-style: none;
    margin: 12px 0 0 !important;
    padding: 0 !important;
    display: flex;
    flex-direction: column;
    gap: 8px;
    width: 100%;
    max-width: 100%;
    box-sizing: border-box;
  }
  .checkup-value-list li {
    margin: 0 !important;
    padding: 10px 12px !important;
    border-radius: 12px;
    background: #F0FDFA;
    border: 1px solid #CCFBF1;
    color: #0F766E;
    font-size: 0.8rem;
    font-weight: 600;
    line-height: 1.4;
    box-sizing: border-box;
    max-width: 100%;
    overflow-wrap: anywhere;
    word-break: break-word;
    white-space: normal;
  }
  .finding-overview .fo-bar {
    display: block;
    width: 100%;
    height: 6px;
    border-radius: 999px;
    background: #e2e8f0;
    overflow: hidden;
  }
  .finding-overview .fo-bar.low {
    background: linear-gradient(90deg, #f97316 0 28%, #e2e8f0 28% 100%);
  }
  .finding-overview .fo-bar.high {
    background: linear-gradient(90deg, #f97316 0 86%, #e2e8f0 86% 100%);
  }
  .finding-overview .fo-bar.borderline {
    background: linear-gradient(90deg, #f59e0b 0 48%, #e2e8f0 48% 100%);
  }
  .finding-overview .fo-bar.noted {
    background: linear-gradient(90deg, #94a3b8 0 62%, #e2e8f0 62% 100%);
  }
  .finding-overview .fo-status {
    margin: 0;
    padding: 0.2rem 0.55rem;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 750;
    letter-spacing: 0.01em;
    line-height: 1.25;
  }
  .finding-overview .fo-status.low,
  .finding-overview .fo-status.high { background: #FFF7ED; color: #9A3412; }
  .finding-overview .fo-status.borderline { background: #FFFBEB; color: #B45309; }
  .finding-overview .fo-status.noted { background: #F1F5F9; color: #475569; }
  .checkup-finding {
    display: flex !important;
    flex-direction: column !important;
    gap: 10px !important;
    position: relative;
    z-index: 1;
    clear: both;
  }
  .checkup-finding .finding-head {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-start;
    gap: 8px 10px;
    margin: 0;
    min-width: 0;
    max-width: 100%;
    box-sizing: border-box;
  }
  .checkup-finding .mk {
    display: block;
    flex: 1 1 auto;
    margin: 0;
    padding: 0;
    font-size: clamp(15px, 4vw, 17px) !important;
    font-weight: 750;
    letter-spacing: 0;
    color: #0f172a;
    line-height: 1.4 !important;
    min-width: 0;
  }
  .checkup-finding .finding-sep { display: none !important; }
  .checkup-finding .finding-status {
    display: inline-flex !important;
    flex: 0 1 auto !important;
    align-items: center;
    width: auto !important;
    max-width: 100% !important;
    margin: 0;
    padding: 0.22rem 0.7rem;
    border-radius: 999px;
    background: #ECFDF5;
    color: #065F46;
    font-size: 0.72rem;
    font-weight: 750;
    letter-spacing: 0.01em;
    line-height: 1.25;
    box-sizing: border-box !important;
    overflow-wrap: anywhere !important;
    word-break: break-word !important;
    white-space: normal !important;
  }
  .checkup-finding .finding-status.low,
  .checkup-finding .finding-status.high { background: #FFF7ED; color: #9A3412; }
  .checkup-finding .finding-status.borderline { background: #FFFBEB; color: #B45309; }
  .checkup-finding .finding-status.noted { background: #F1F5F9; color: #475569; }
  .checkup-finding .finding-detail {
    margin: 0;
    padding: 0;
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 10px;
    width: 100%;
    max-width: 100%;
    box-sizing: border-box;
  }
  .checkup-finding .finding-detail li,
  .checkup-finding .detail-block {
    margin: 0 0 12px !important;
    padding: 16px 18px !important;
    border-radius: 12px !important;
    background: #f8fafc !important;
    border: 1px solid #eef2f7 !important;
    box-sizing: border-box !important;
    max-width: 100% !important;
    width: 100% !important;
    display: block !important;
    overflow-wrap: anywhere !important;
    word-break: break-word !important;
    white-space: normal !important;
  }
  .checkup-finding .detail-title {
    display: block !important;
    width: 100% !important;
    max-width: 100% !important;
    margin: 0 0 8px !important;
    padding: 0 !important;
    color: #0F766E !important;
    font-size: 0.82rem !important;
    font-weight: 750 !important;
    line-height: 1.35 !important;
    box-sizing: border-box !important;
    overflow-wrap: anywhere !important;
    word-break: break-word !important;
    white-space: normal !important;
  }
  .checkup-finding .mk {
    font-size: clamp(18px, 4.4vw, 20px) !important;
    font-weight: 700 !important;
    line-height: 1.3 !important;
  }
  .checkup-finding .detail-body,
  .checkup-finding .finding-body,
  .checkup-finding p,
  .checkup-guide .detail-body,
  .checkup-pick-wrap .vm-panel-sub {
    display: block !important;
    width: 100% !important;
    max-width: 100% !important;
    margin: 0 !important;
    padding: 0 !important;
    color: #475569 !important;
    font-size: clamp(14px, 3.6vw, 15px) !important;
    line-height: 1.6 !important;
    font-weight: 400 !important;
    min-width: 0 !important;
    box-sizing: border-box !important;
    overflow-wrap: anywhere !important;
    word-break: break-word !important;
    white-space: normal !important;
    text-overflow: unset !important;
    overflow: visible !important;
    -webkit-line-clamp: unset !important;
    line-clamp: unset !important;
  }
  .checkup-section-label {
    margin: 0.7rem 0 0.45rem !important;
    padding: 0 2px;
    color: #0F766E;
    font-family: var(--font-ui) !important;
    font-size: 12px !important;
    font-weight: 700 !important;
    letter-spacing: 0.06em;
    line-height: 1.35;
  }
  .checkup-guide .detail-block {
    margin: 0 0 12px !important;
    padding: 14px 16px !important;
    border-radius: 12px !important;
    background: #f8fafc !important;
    border: 1px solid rgba(15, 23, 42, 0.06) !important;
  }
  .checkup-guide .detail-block:last-child {
    margin-bottom: 0 !important;
  }
  .checkup-guide .detail-title {
    display: block !important;
    margin: 0 0 6px !important;
    color: #0F766E !important;
    font-size: 0.82rem !important;
    font-weight: 750 !important;
    line-height: 1.35 !important;
  }
  .finding-overview .fo-name,
  .finding-overview .fo-focus,
  .finding-overview .fo-status {
    display: block !important;
    width: 100% !important;
  }
  .checkup-hero img[src=""],
  .checkup-finding img[src=""],
  .checkup-hero img:not([src]),
  .checkup-finding img:not([src]),
  .checkup-hero [data-testid="stIconMaterial"]:empty,
  .checkup-finding [data-testid="stIconMaterial"]:empty,
  .checkup-finding span[aria-hidden="true"]:empty,
  .checkup-results-wrap .stSpinner:empty,
  .checkup-results-wrap .stSpinner:not(:has(*)),
  .checkup-finding:empty,
  .checkup-hero:empty,
  .detail-block:empty,
  .detail-title:empty,
  .detail-body:empty {
    display: none !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    border: none !important;
  }
  .checkup-pick-wrap {
    width: 100% !important;
    max-width: 100% !important;
    margin: 0 0 12px !important;
    padding: 18px 20px !important;
    border-radius: 14px !important;
    background: #ffffff;
    border: 1px solid rgba(15, 23, 42, 0.08);
    box-sizing: border-box !important;
  }
  .checkup-guide-card {
    width: 100% !important;
    max-width: 100% !important;
    box-sizing: border-box !important;
    padding: 18px 20px !important;
    margin: 0 0 14px !important;
    border-radius: 14px !important;
    background: #ffffff !important;
    border: 1px solid rgba(15, 23, 42, 0.08) !important;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04) !important;
  }
  .checkup-guide-card .mk {
    display: block !important;
    margin: 0 0 8px !important;
    color: #0f172a !important;
    font-size: clamp(16px, 4vw, 18px) !important;
    font-weight: 700 !important;
    line-height: 1.3 !important;
  }
  .checkup-guide-card .detail-body {
    display: block !important;
    margin: 0 !important;
    color: #475569 !important;
    font-size: clamp(14px, 3.6vw, 15px) !important;
    line-height: 1.6 !important;
    font-weight: 400 !important;
    white-space: normal !important;
  }
  div[data-testid="stMultiSelect"] {
    margin-bottom: 14px !important;
  }
  div[data-testid="stMultiSelect"] [data-baseweb="tag"],
  div[data-testid="stMultiSelect"] span[data-baseweb="tag"] {
    margin: 0 6px 6px 0 !important;
  }
  .medical-disclaimer,
  .medical-disclaimer.vm-footer-disclaimer {
    display: block !important;
    clear: both !important;
    position: relative !important;
    z-index: 1 !important;
    margin: 16px 0 14px !important;
    background: #f8fafc !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 12px !important;
    padding: 12px 14px !important;
    box-shadow: none !important;
    color: #475569 !important;
    font-size: clamp(12px, 3.2vw, 13px) !important;
    line-height: 1.45 !important;
    font-weight: 500;
    max-width: 100%;
    box-sizing: border-box;
    white-space: normal !important;
    overflow: visible !important;
    overflow-wrap: anywhere;
    word-break: break-word;
  }
  .medical-disclaimer strong {
    display: inline;
    margin: 0;
    padding: 0;
    color: #334155;
    font-size: 12px;
    font-weight: 750;
    letter-spacing: 0;
    text-transform: none;
  }
  .medical-disclaimer-body {
    display: inline;
    margin: 0;
    color: #475569;
    font-size: 12px;
    line-height: 1.45;
    font-weight: 500;
  }
  .privacy-bar {
    margin-top: 1.75rem;
    padding: 0.95rem 0 0.35rem;
    border-top: 1px solid #E5E7EB;
    background: transparent;
  }
  .privacy-summary {
    margin: 0;
    color: #6B7280;
    font-family: 'Inter', 'Plus Jakarta Sans', sans-serif;
    font-size: 0.74rem;
    font-weight: 400;
    letter-spacing: 0;
    line-height: 1.55;
  }
  div[data-testid="stVerticalBlock"]:has(.privacy-bar)
    > div[data-testid="stElementContainer"]:has([data-testid="stExpander"]) {
    margin-top: 0.45rem !important;
  }
  div[data-testid="stVerticalBlock"]:has(.privacy-bar) [data-testid="stExpander"] {
    border: 1px solid #E5E7EB !important;
    border-radius: 12px !important;
    background: #FFFFFF !important;
    overflow: hidden;
  }
  div[data-testid="stVerticalBlock"]:has(.privacy-bar) [data-testid="stExpander"] details {
    border: none !important;
  }
  /* Expander chevron + label: keep icon glyph and title on one clean row */
  [data-testid="stExpander"] summary {
    display: flex !important;
    align-items: center !important;
    gap: 0.45rem !important;
    line-height: 1.35 !important;
    white-space: normal !important;
  }
  [data-testid="stExpander"] summary [data-testid="stIconMaterial"] {
    flex: 0 0 auto !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    width: 1.15rem !important;
    height: 1.15rem !important;
    font-size: 1.15rem !important;
    line-height: 1 !important;
    overflow: hidden !important;
    position: relative !important;
  }
  [data-testid="stExpander"] summary [data-testid="stMarkdownContainer"],
  [data-testid="stExpander"] summary [data-testid="stMarkdownContainer"] p {
    margin: 0 !important;
    line-height: 1.35 !important;
    white-space: normal !important;
    overflow-wrap: anywhere;
    word-break: keep-all;
  }
  [data-testid="stExpander"] summary [data-testid="stIconMaterial"] {
    color: #64748B !important;
  }
  /* Fallback chevron when Material font glyphs fail (avoids keyboard_arrow_right leak) */
  [data-testid="stExpander"] summary [data-testid="stIconMaterial"] {
    font-size: 0 !important;
    width: 0.95rem !important;
    height: 0.95rem !important;
  }
  [data-testid="stExpander"] summary [data-testid="stIconMaterial"]::before {
    content: "›";
    font-family: var(--font-ui) !important;
    font-size: 1.15rem !important;
    font-weight: 700 !important;
    line-height: 1 !important;
    color: #64748B !important;
    display: inline-block;
  }
  [data-testid="stExpander"] details[open] > summary [data-testid="stIconMaterial"]::before {
    content: "‹";
    transform: rotate(-90deg);
  }
  .privacy-detail-block {
    margin: 0 0 0.75rem;
  }
  .privacy-detail-block:last-child {
    margin-bottom: 0.15rem;
  }
  .privacy-detail-block h4 {
    margin: 0 0 0.2rem;
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
    font-size: 0.78rem;
    font-weight: 700;
    letter-spacing: 0;
    color: #111827;
  }
  .privacy-detail-block p {
    margin: 0;
    color: #6B7280;
    font-size: 0.74rem;
    line-height: 1.55;
  }
  .cta-row { margin-top: 0.85rem; }

  div.stButton > button:disabled,
  div.stButton > button[disabled] {
    background: #E5E7EB !important;
    border-color: #D1D5DB !important;
    color: #4B5563 !important;
    opacity: 1 !important;
  }

  /* Equal-height columns inside every Streamlit row */
  div[data-testid="stHorizontalBlock"] {
    align-items: stretch !important;
    gap: 0.65rem !important;
  }
  div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"],
  div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {
    display: flex !important;
    flex-direction: column !important;
  }
  div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] > div,
  div[data-testid="stHorizontalBlock"] > div[data-testid="column"] > div {
    flex: 1 1 auto !important;
    display: flex !important;
    flex-direction: column !important;
    height: 100%;
  }

  /* Custom cards: equal height + CJK-safe wrapping */
  .vm-card,
  .deal-card,
  .solution-card,
  .smart-save-card,
  [data-testid="stVerticalBlockBorderWrapper"] {
    height: 100% !important;
    display: flex !important;
    flex-direction: column !important;
    justify-content: space-between !important;
    word-break: keep-all !important;
    overflow-wrap: break-word !important;
  }

  /* In-app browser camera tip */
  .vm-inapp-tip {
    margin: 0.35rem 0 0.75rem;
    padding: 0.7rem 0.85rem;
    border-radius: 12px;
    border: 1px solid #A7F3D0;
    background: linear-gradient(180deg, #ECFDF5 0%, #FFFFFF 100%);
    color: #065F46;
    font-size: 0.8rem;
    line-height: 1.45;
    word-break: keep-all;
    overflow-wrap: anywhere;
  }

  /* Mobile layout polish — first viewport: hero → question → 2-col tiles → dock */
  @media (max-width: 768px) {
    .block-container {
      padding-left: 0.7rem !important;
      padding-right: 0.7rem !important;
      padding-top: 0.2rem !important;
      padding-bottom: 120px !important;
    }
    .vm-header {
      margin-left: -0.7rem;
      margin-right: -0.7rem;
      width: calc(100% + 1.4rem);
      max-width: calc(100% + 1.4rem);
      box-sizing: border-box;
      padding: 0.5rem 0.85rem 0.3rem;
    }
    .vm-header.home,
    .vm-header.compact {
      margin-bottom: 0.3rem;
      border-radius: 0 0 16px 16px;
      background:
        radial-gradient(520px 220px at 88% -20%, rgba(45, 212, 191, 0.28) 0%, transparent 60%),
        radial-gradient(420px 180px at 0% 110%, rgba(13, 148, 136, 0.35) 0%, transparent 55%),
        linear-gradient(155deg, #042F2E 0%, #0F766E 48%, #115E59 100%) !important;
    }
    .vm-header.home { padding: 0.55rem 0.85rem 0.55rem; }
    .vm-header.compact { padding: 0.45rem 0.85rem 0.45rem; }
    .vm-tagline {
      font-size: 0.7rem !important;
      max-width: 100%;
      line-height: 1.28 !important;
    }
    .vm-logo {
      width: 32px !important;
      height: 32px !important;
    }
    .hero-type {
      margin: 0.05rem 0 0.25rem;
    }
    .hero-type.in-hero {
      margin-left: 0;
      margin-right: 0;
      width: 100%;
      max-width: 100%;
      padding: 0.55rem 0.75rem 0.6rem;
      margin-bottom: 0.35rem;
      border-radius: 14px;
    }
    .vm-name,
    h1.vm-name,
    span.vm-name {
      font-size: clamp(1.3rem, 6.2vw, 1.6rem) !important;
      white-space: nowrap !important;
      overflow-wrap: normal !important;
      word-break: keep-all !important;
    }
    .hero-type.in-hero h1 {
      font-size: clamp(1.22rem, 5.8vw, 1.48rem) !important;
      line-height: 1.14 !important;
      max-width: 100%;
    }
    .hero-type.in-hero .hero-sub {
      font-size: 0.76rem !important;
      max-width: 100%;
    }
    .hero-type h1 {
      font-size: clamp(1.45rem, 7vw, 1.85rem) !important;
      line-height: 1.12 !important;
    }
    .sol-msg-box { padding: 0.85rem 0.85rem 0.8rem; border-radius: 14px; }
    .sol-msg-title { font-size: 1.05rem !important; }
    .sol-msg-body { font-size: 0.8rem !important; }
    .solution-card .sol-impact { font-size: 0.82rem !important; }
    .solution-card .sol-action { font-size: 0.74rem !important; }
    .solution-card h3 { font-size: 0.95rem !important; line-height: 1.25 !important; }
    .sol-badge { width: 2.9rem; height: 2.9rem; border-radius: 12px; }
    .sol-badge-svg { width: 1.45rem !important; height: 1.45rem !important; }
    .guide-card p,
    .share-card-box,
    .chat-bubble p {
      font-size: 0.9rem !important;
      line-height: 1.45 !important;
    }
    .choice-hint,
    .ai-muted,
    .privacy-summary {
      font-size: 0.7rem !important;
    }
    h2 { font-size: 1.1rem !important; line-height: 1.3 !important; }
    h3 { font-size: 1rem !important; line-height: 1.3 !important; }
    .progress { margin: 0.2rem 0 0.55rem; }
    .step-pill {
      font-size: 0.58rem !important;
      padding: 0.28rem 0.15rem !important;
      min-height: 1.75rem !important;
      height: 1.75rem !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.sym-face) {
      gap: 0.42rem !important;
    }
    .sym-face {
      min-height: 90px;
      padding: 0.75rem 0.7rem 0.7rem;
      border-radius: 13px;
      gap: 0.4rem;
    }
    div[data-testid="stColumn"]:has(.sym-face) > div[data-testid="stVerticalBlock"] {
      min-height: 90px !important;
    }
    div[data-testid="stColumn"]:has(.sym-face) button,
    div[data-testid="stColumn"]:has(.sym-face) button[data-testid="stBaseButton-secondary"],
    div[data-testid="stColumn"]:has(.sym-face) button[data-testid="stBaseButton-primary"] {
      min-height: 90px !important;
      border: none !important;
      background: transparent !important;
      opacity: 0.01 !important;
      padding: 0 !important;
      box-shadow: none !important;
    }
    .sym-title { font-size: 0.84rem; }
    .sym-ico { width: 1.85rem; height: 1.85rem; border-radius: 8px; }
    /* Keep bottom dock fixed white chrome identical on phones. */
    div[data-testid="stHorizontalBlock"]:has(.vm-bottom-nav) {
      background: #ffffff !important;
      border-top: 1px solid #e5e7eb !important;
      box-shadow: none !important;
      height: 64px !important;
      min-height: 64px !important;
      max-height: 64px !important;
      padding: 0 0.4rem env(safe-area-inset-bottom, 0px) !important;
    }
    .vm-nav-face { min-height: 64px; }
    div[data-testid="stHorizontalBlock"]:has(.vm-bottom-nav) .stButton > button {
      min-height: 64px !important;
    }
    .deal-price { font-size: 1.4rem !important; }
    .deal-why { font-size: 13px !important; }
    .deal-card,
    .solution-card,
    .smart-save-card {
      border-radius: 16px !important;
      box-shadow: 0 6px 18px rgba(15, 23, 42, 0.05) !important;
    }
    .solution-card {
      min-height: 138px;
      padding: 0.85rem 0.8rem 0.8rem;
      gap: 0.45rem;
    }
    .deal-title,
    .smart-save-card .smart-save-name {
      font-size: 0.9rem !important;
      line-height: 1.4 !important;
      word-break: keep-all !important;
      overflow-wrap: anywhere !important;
      hyphens: none !important;
    }
    .solution-card h3 {
      word-break: normal !important;
      overflow-wrap: break-word !important;
      hyphens: none !important;
    }
    .deal-img-wrap {
      flex-basis: 160px;
      height: 160px;
      min-height: 160px;
      max-height: 160px;
      width: 100%;
    }
    div[data-testid="stHorizontalBlock"]:has(.deal-card),
    div[data-testid="stHorizontalBlock"]:has(.solution-card) {
      flex-direction: column !important;
      gap: 0.7rem !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.deal-card) > div[data-testid="stColumn"],
    div[data-testid="stHorizontalBlock"]:has(.solution-card) > div[data-testid="stColumn"] {
      width: 100% !important;
      max-width: 100% !important;
      flex: 1 1 100% !important;
    }
    .stButton > button,
    div.stButton > button {
      font-size: 0.82rem !important;
      padding: 0.45rem 0.85rem !important;
      min-height: var(--btn-height) !important;
      height: var(--btn-height) !important;
      white-space: normal !important;
      border-radius: var(--btn-radius) !important;
      font-weight: var(--btn-weight) !important;
    }
    /* Re-assert checkup nutrient chips after generic mobile button rule. */
    div[data-testid="stVerticalBlock"]:has(.checkup-nutrient-pick-mark)
      div[data-testid="stColumn"] {
      width: auto !important;
      flex: 0 0 auto !important;
      max-width: 100% !important;
    }
    div[data-testid="stVerticalBlock"]:has(.checkup-nutrient-pick-mark) .stButton,
    div[data-testid="stVerticalBlock"]:has(.checkup-nutrient-pick-mark) div.stButton {
      width: auto !important;
      display: inline-flex !important;
    }
    div[data-testid="stVerticalBlock"]:has(.checkup-nutrient-pick-mark)
      .stButton > button,
    div[data-testid="stVerticalBlock"]:has(.checkup-nutrient-pick-mark)
      div.stButton > button {
      width: auto !important;
      min-width: 0 !important;
      min-height: 30px !important;
      height: auto !important;
      padding: 0.24rem 0.65rem !important;
      font-size: 0.72rem !important;
      border-radius: 999px !important;
      white-space: nowrap !important;
      display: inline-flex !important;
    }
    /* Re-assert symptom hit targets after the generic mobile button rule. */
    div[data-testid="stColumn"]:has(.sym-face) button,
    div[data-testid="stColumn"]:has(.sym-face) button[data-testid="stBaseButton-secondary"],
    div[data-testid="stColumn"]:has(.sym-face) button[data-testid="stBaseButton-primary"] {
      min-height: 90px !important;
      padding: 0 !important;
      opacity: 0.01 !important;
      background: transparent !important;
      border: none !important;
      box-shadow: none !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.vm-bottom-nav) .stButton > button {
      min-height: 56px !important;
      padding: 0 !important;
      opacity: 0.01 !important;
      background: transparent !important;
      border: none !important;
      color: transparent !important;
    }
    /* Misc 2-col → 1-col on phones; keep symptoms + deals + dock as 2-up */
    div[data-testid="stHorizontalBlock"]:has(> div[data-testid="stColumn"]:nth-child(2):last-child):not(:has(.vm-bottom-nav)):not(:has(.vm-bottom-sheet)):not(:has(.vm-deal-cta-row)):not(:has(.sym-face)):not(:has(.deal-card)):not(:has(.solution-card)):not(:has(.duty-dest-marker)),
    div[data-testid="stHorizontalBlock"]:has(> div[data-testid="column"]:nth-child(2):last-child):not(:has(.vm-bottom-nav)):not(:has(.vm-bottom-sheet)):not(:has(.vm-deal-cta-row)):not(:has(.sym-face)):not(:has(.deal-card)):not(:has(.solution-card)):not(:has(.duty-dest-marker)) {
      flex-direction: column !important;
      gap: 0.85rem !important;
    }
    div[data-testid="stHorizontalBlock"]:has(> div[data-testid="stColumn"]:nth-child(2):last-child):not(:has(.vm-bottom-nav)):not(:has(.vm-bottom-sheet)):not(:has(.vm-deal-cta-row)):not(:has(.sym-face)):not(:has(.deal-card)):not(:has(.solution-card)):not(:has(.duty-dest-marker)) > div[data-testid="stColumn"],
    div[data-testid="stHorizontalBlock"]:has(> div[data-testid="column"]:nth-child(2):last-child):not(:has(.vm-bottom-nav)):not(:has(.vm-bottom-sheet)):not(:has(.vm-deal-cta-row)):not(:has(.sym-face)):not(:has(.deal-card)):not(:has(.solution-card)):not(:has(.duty-dest-marker)) > div[data-testid="column"] {
      width: 100% !important;
      flex: 1 1 100% !important;
      min-width: 100% !important;
    }
    div[data-testid="stImage"] img {
      max-height: 140px !important;
      width: auto !important;
      margin: 0 auto !important;
      object-fit: contain !important;
    }
  }
  .stTextInput input {
    border-radius: 12px !important;
    border-color: #E5E7EB !important;
    background: #FFFFFF !important;
    box-shadow: none !important;
  }
  .stTextInput input:focus,
  .stTextInput input:focus-visible,
  div[data-baseweb="input"] input:focus,
  div[data-baseweb="input"]:focus-within {
    border-color: #059669 !important;
    box-shadow: 0 0 0 2px rgba(5,150,105,0.2) !important;
    outline: none !important;
  }
  /* Suppress Streamlit/BaseWeb red focus ring */
  div[data-baseweb="input"] {
    border-color: #E5E7EB !important;
  }
  div[data-baseweb="input"]:focus-within {
    border-color: #059669 !important;
  }
</style>
""",
    unsafe_allow_html=True,
)


def esc(value: Any) -> str:
    """HTML-escape after unescaping so entities never show as raw &#36; / &amp;."""
    raw = "" if value is None else str(value)
    return html.escape(html.unescape(raw), quote=True)


def clip_copy(text: str | None, *, max_chars: int = 96) -> str:
    """Optional short-line trim for dense deal chips — never used for paid checkup copy."""
    blob = re.sub(r"\s+", " ", (text or "").strip())
    if max_chars <= 0 or len(blob) <= max_chars:
        return blob
    cut = blob[: max(12, max_chars - 1)]
    if " " in cut[24:]:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(".,;:·-–— ") + "…"


_CHECKUP_STATUS_KEYS = {
    "low": "checkup_status_low",
    "high": "checkup_status_high",
    "borderline": "checkup_status_borderline",
    "noted": "checkup_status_noted",
}

_CHECKUP_NUTRIENT_ALIASES = {
    "vitamind": "Vitamin D",
    "vitd": "Vitamin D",
    "d3": "Vitamin D",
    "vitaminb12": "Vitamin B12",
    "b12": "Vitamin B12",
    "cobalamin": "Vitamin B12",
    "iron": "Iron",
    "ferritin": "Iron",
    "omega3": "Omega-3",
    "omega-3": "Omega-3",
    "fishoil": "Omega-3",
    "magnesium": "Magnesium",
    "zinc": "Zinc",
    "folate": "Folate",
    "folicacid": "Folate",
}


def normalize_checkup_status(status: str | None) -> str:
    raw = re.sub(r"\s+", " ", (status or "noted").strip().lower())
    raw = re.sub(r"[^a-z]", "", raw)
    if raw in {"low", "high", "borderline", "noted"}:
        return raw
    if raw.endswith("low") and raw != "low":
        return "low"
    if raw.endswith("high") and raw != "high":
        return "high"
    if "border" in raw:
        return "borderline"
    return "noted"


def humanize_checkup_status(status: str | None, lang: str) -> str:
    key = _CHECKUP_STATUS_KEYS.get(normalize_checkup_status(status), "checkup_status_noted")
    return t(key, lang)


def humanize_checkup_label(text: str | None) -> str:
    """UI helper — delegates to checkup_scan.normalize_label (cache v6 labels)."""
    try:
        from checkup_scan import normalize_label as _normalize_label
    except Exception:  # noqa: BLE001
        return re.sub(r"\s+", " ", (text or "").strip())
    return _normalize_label(text)


def vm_summary_panel(
    *,
    kicker: str,
    title: str,
    body: str = "",
    chips: list[str] | None = None,
    extra_html: str = "",
    css_class: str = "vm-panel",
    body_max_chars: int = 96,
) -> str:
    """White round summary box matching deal / solution card hierarchy.

    Pass ``body_max_chars=0`` to keep full sentences (checkup paid report).
    """
    chip_html = ""
    if chips:
        bits = "".join(
            f'<span class="vm-chip">{esc(clip_copy(c, max_chars=52))}</span>'
            for c in chips
            if (c or "").strip()
        )
        if bits:
            chip_html = f'<div class="vm-chip-row">{bits}</div>'
    body_text = (body or "").strip()
    if body_text and body_max_chars > 0:
        body_text = clip_copy(body_text, max_chars=body_max_chars)
    body_html = (
        f'<p class="vm-panel-sub">{esc(body_text)}</p>' if body_text else ""
    )
    kicker_html = (
        f'<p class="vm-kicker">{esc(kicker)}</p>' if (kicker or "").strip() else ""
    )
    title_html = (
        f'<h2 class="vm-panel-title">{esc(title)}</h2>' if (title or "").strip() else ""
    )
    return (
        f'<div class="{esc(css_class)}">'
        f"{kicker_html}"
        f"{title_html}"
        f"{body_html}"
        f"{chip_html}"
        f"{extra_html}"
        "</div>"
    )


def family_dosage_preview_html(
    *,
    brand: str,
    product_name: str,
    ingredient: str,
    dose: str,
    caution: str,
    duration: str,
    benefit: str,
    lang: str,
) -> str:
    """Compact 4-row dosage preview (product · benefit · dose · caution)."""
    if lang == LANG_ZH:
        rows = [
            ("产品", f"{brand} · {product_name}"),
            ("功效", benefit or ingredient),
            ("服用", dose or duration),
            ("注意", caution),
        ]
    elif lang == LANG_KO:
        rows = [
            ("제품", f"{brand} · {product_name}"),
            ("효능", benefit or ingredient),
            ("복용", dose or duration),
            ("주의", caution),
        ]
    else:
        rows = [
            ("Product", f"{brand} · {product_name}"),
            ("Benefit", benefit or ingredient),
            ("Dose", dose or duration),
            ("Caution", caution),
        ]
    blocks: list[str] = []
    for label, value in rows:
        val = clip_copy(value, max_chars=64)
        if not val:
            continue
        blocks.append(
            '<div class="share-card-row">'
            f'<span class="sk">{esc(label)}</span>'
            f'<span class="sv">{esc(val)}</span>'
            "</div>"
        )
    return f'<div class="share-card-box">{"".join(blocks)}</div>'


def nutrient_section_html(
    title: str,
    blurb: str = "",
    *,
    kicker: str = "",
    badge: str = "",
    css_class: str = "nutrient-section",
) -> str:
    """Deal-card-toned section header for Best price / All deals blocks."""
    badge_html = (
        f'<span class="best-pill">{esc(badge)}</span>' if (badge or "").strip() else ""
    )
    kicker_html = (
        f'<p class="vm-kicker">{esc(kicker)}</p>'
        if (kicker or "").strip() and not badge
        else ""
    )
    blurb_clean = re.sub(r"\s+", " ", (blurb or "").strip())
    blurb_html = f"<p>{esc(blurb_clean)}</p>" if blurb_clean else ""
    return (
        f'<div class="{esc(css_class)}">'
        f"{badge_html}"
        f"{kicker_html}"
        f"<h3>{esc(title)}</h3>"
        f"{blurb_html}"
        "</div>"
    )


def nutrient_deal_tag_html(nutrient_label: str, *, lang: str) -> str:
    """Dark pill badge: 'NUTRIENT · Calcium' (single text node — no glued spans)."""
    name = re.sub(r"\s+", " ", (nutrient_label or "").strip())
    # Keep "NUTRIENT · Name" in one string so Streamlit cannot collapse the gap.
    label = f"NUTRIENT · {name}" if name else "NUTRIENT"
    if lang == LANG_ZH:
        label = f"营养素 · {name}" if name else "营养素"
    elif lang == LANG_KO:
        label = f"영양소 · {name}" if name else "영양소"
    return (
        f'<span class="nutrient-deal-tag" style="display:inline-flex;align-items:center;'
        f'border-radius:999px;background:#111827;color:#ffffff;padding:4px 10px;'
        f'font-size:12px;font-weight:700;white-space:nowrap;margin:0 0 12px;">'
        f"{esc(label)}</span>"
    )


def cta_arrow_label(label: str) -> str:
    """Normalize CTA copy: fix typos, strip raw '->', append one clean arrow."""
    text = html.unescape((label or "").strip())
    text = (
        text.replace("afflilate", "affiliate")
        .replace("Afflilate", "Affiliate")
        .replace("AFFLILATE", "AFFILIATE")
    )
    text = re.sub(r"(?:\s*(?:→|->|›|»|>))+$", "", text).strip()
    return f"{text} →" if text else ""


def teal_pill_cta_html(href: str, label: str) -> str:
    """Full-width deep-teal action button (46px / 14px / 700) for outbound links.

    Pass a raw http(s) URL — this helper escapes once for the href attribute.
    Empty / invalid URLs render nothing (no dead buttons).
    """
    from affiliate import normalize_outbound_url

    text = cta_arrow_label(label)
    style = (
        "display:flex;justify-content:center;align-items:center;width:100%;"
        "padding:0.45rem 0.85rem;border-radius:14px;background:#0f766e;color:#ffffff;"
        "font-weight:700;text-decoration:none;box-sizing:border-box;"
        "min-height:46px;height:46px;border:none;margin:0.35rem 0 0;line-height:1.25;"
        "text-align:center;box-shadow:0 4px 12px rgba(15,118,110,0.18);"
    )
    safe_href = normalize_outbound_url(href)
    if not safe_href:
        return ""
    # Escape once for HTML attribute; browsers decode &amp; in href correctly.
    return (
        f'<a class="deal-cta deal-cta-open" href="{html.escape(safe_href, quote=True)}" '
        f'target="_blank" rel="noopener noreferrer" style="{style}">{esc(text)}</a>'
    )


def _friendly_location_label(origin: UserLocation, lang: str) -> str:
    """Suburb-style chip text — never show raw GPS coordinates."""
    raw = (origin.label or "").strip()
    if raw and not re.search(r"-?\d+\.\d{2,}", raw) and not raw.upper().startswith("GPS"):
        return raw.replace(" · GPS", "").strip()
    if origin.has_coords and origin.lat is not None and origin.lng is not None:
        nice = label_for_gps_coords(float(origin.lat), float(origin.lng))
        if nice and not re.search(r"-?\d+\.\d{2,}", nice):
            return nice.replace(" · GPS", "").strip()
    return t("location_current", lang)


def ensure_anon_session_id() -> str:
    """Return anonymous UUID session_id — no login, no personal identifiers.

    Used consistently for Vision session limits and affiliate click_logs.
    Never stores name, email, or account information.
    """
    existing = st.session_state.get("anon_session_id")
    if isinstance(existing, str) and existing.strip():
        return existing.strip()
    anon = str(uuid.uuid4())
    st.session_state["anon_session_id"] = anon
    return anon


def init_state() -> None:
    defaults = {
        "flow_step": 1,
        "selected_symptoms": [],
        "other_text": "",
        "selected_nutrients": [],
        "typed_keys": set(),
        "result_retailer": "All",
        "result_budget": 80,
        # Canonical origin for nearest-store matching (label + lat/lng).
        # Starts unset — never silently invent Melbourne CBD / GPO coords.
        "user_location": empty_user_location().as_dict(),
        # Canonical location fields (not Streamlit widget keys).
        "location_text": "",
        "location_preset": LOCATION_CHOOSE_KEY,
        "coord_lat": 0.0,
        "coord_lng": 0.0,
        "duty_free_basket": [],
        "customs_destination": default_destination_for_lang(DEFAULT_LANG),
        "customs_destination_manual": False,
        "funnel_events": [],
        "funnel_counts": {},
        "share_card_ready": False,
        "pass_cta_seen": False,
        "pass_interest": False,
        "lang": DEFAULT_LANG,
        "app_mode": "guide",  # guide | scan | checkup
        "nav_root": "symptoms",  # symptoms | scan (content); language is sheet-only
        "nav_sheet": None,  # None | scan | language — sheet above bottom bar
        "scan_kind": None,  # None | bottle | checkup
        "scan_result": None,
        "matched_sku": None,
        "demo_result": None,
        "scan_run_id": "",
        "scan_image_sha": "",
        "scan_result_run_id": "",
        "scan_result_sha": "",
        "scan_catalog_miss": False,
        "scan_query": "",
        "scan_inline_result": False,
        "scan_status_note": "",
        "scan_status_kind": "",
        "scan_demo_reason": "",
        "deal_flow_type": "guide",
        # Checkup: structured reference only — never store upload bytes.
        "checkup_result": None,
        "checkup_selected_nutrients": [],
        "checkup_show_deals": False,
        "checkup_unlocked": False,
        "checkup_vision_cache": {},  # sha256 → structured result dict only
        "checkup_show_test_unlock": False,  # enable only for local QA
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value
    # Anonymous non-identifying session (UUID). No PII collected.
    ensure_anon_session_id()
    # Ensure typed_keys is a set after Streamlit serialization quirks
    if not isinstance(st.session_state.typed_keys, set):
        st.session_state.typed_keys = set(st.session_state.typed_keys or [])
    if st.session_state.lang not in SUPPORTED_LANGS:
        st.session_state.lang = DEFAULT_LANG
    # Optional deep-link: ?lang=en|zh|ko (applied once per distinct query value).
    apply_lang_from_query_params()
    # Migrate legacy string / silent-default Melbourne user_location → structured dict.
    raw_loc = st.session_state.get("user_location")
    if isinstance(raw_loc, str):
        migrated = make_user_location_from_text(raw_loc, source="typed")
        st.session_state.user_location = migrated.as_dict()
        st.session_state.location_text = migrated.label
        st.session_state.location_preset = (
            migrated.label if migrated.label in QUICK_SUBURBS else LOCATION_CHOOSE_KEY
        )
        if migrated.has_coords:
            st.session_state.coord_lat = float(migrated.lat)  # type: ignore[arg-type]
            st.session_state.coord_lng = float(migrated.lng)  # type: ignore[arg-type]
    elif isinstance(raw_loc, dict):
        resolved = resolve_user_location(raw_loc)
        # Drop legacy source=default Melbourne CBD invents.
        if raw_loc.get("source") == "default" or (
            not resolved.has_coords and resolved.source == "default"
        ):
            st.session_state.user_location = empty_user_location().as_dict()
            st.session_state.location_text = ""
            st.session_state.location_preset = LOCATION_CHOOSE_KEY
        else:
            st.session_state.user_location = resolved.as_dict()
            if resolved.has_coords:
                st.session_state.coord_lat = float(resolved.lat)  # type: ignore[arg-type]
                st.session_state.coord_lng = float(resolved.lng)  # type: ignore[arg-type]
            if resolved.label and not st.session_state.get("location_text"):
                st.session_state.location_text = resolved.label
    elif not isinstance(raw_loc, dict):
        st.session_state.user_location = empty_user_location().as_dict()


def current_user_location() -> UserLocation:
    """Read the live session origin used by deal cards / nearest-store matching."""
    return resolve_user_location(st.session_state.get("user_location"))


# Widget keys (must never collide with the canonical session fields above).
_LOC_TEXT_WIDGET = "location_text_input"
_LOC_PRESET_WIDGET = "location_preset_select"
_LOC_LAT_WIDGET = "coord_input_lat"
_LOC_LNG_WIDGET = "coord_input_lng"
# Stable selectbox value for "Custom…" (display label is i18n).
LOCATION_CUSTOM_KEY = "__custom__"


def set_user_location(
    loc: UserLocation,
    *,
    sync_display: bool = True,
    push_coord_widgets: bool = False,
) -> None:
    """Persist canonical origin fields. Never writes Streamlit widget keys."""
    st.session_state.user_location = loc.as_dict()
    if loc.has_coords:
        st.session_state.coord_lat = float(loc.lat)  # type: ignore[arg-type]
        st.session_state.coord_lng = float(loc.lng)  # type: ignore[arg-type]
    # Copy into number_input keys only when display is being refreshed (callbacks /
    # GPS apply). The post-widget reconcile path uses sync_display=False so it does
    # not wipe in-progress lat/lng edits before Apply.
    if push_coord_widgets or (sync_display and loc.has_coords):
        st.session_state["_sync_coord_widgets"] = True
    if not sync_display:
        return
    st.session_state.location_text = loc.label
    if loc.label in QUICK_SUBURBS:
        st.session_state.location_preset = loc.label
    elif loc.source in {"gps", "coords"}:
        st.session_state.location_preset = LOCATION_CUSTOM_KEY
    elif not loc.label:
        st.session_state.location_preset = LOCATION_CHOOSE_KEY
    else:
        st.session_state.location_preset = LOCATION_CUSTOM_KEY


def _sync_location_widgets_from_canonical() -> None:
    """Copy canonical location fields → widget keys *before* widgets instantiate."""
    st.session_state[_LOC_TEXT_WIDGET] = st.session_state.get("location_text") or ""
    preset = st.session_state.get("location_preset") or LOCATION_CHOOSE_KEY
    # Migrate legacy translated "Custom…" strings to the stable key.
    if preset not in {LOCATION_CHOOSE_KEY, LOCATION_CUSTOM_KEY, *QUICK_SUBURBS}:
        preset = LOCATION_CUSTOM_KEY
        st.session_state.location_preset = preset
    st.session_state[_LOC_PRESET_WIDGET] = preset
    # Only overwrite lat/lng inputs when canonical coords just changed (GPS / Apply /
    # suburb resolve). Blind sync every run would wipe in-progress number edits
    # before the Apply button can read them.
    if st.session_state.pop("_sync_coord_widgets", False) or (
        _LOC_LAT_WIDGET not in st.session_state
        or _LOC_LNG_WIDGET not in st.session_state
    ):
        st.session_state[_LOC_LAT_WIDGET] = float(
            st.session_state.get("coord_lat") or 0.0
        )
        st.session_state[_LOC_LNG_WIDGET] = float(
            st.session_state.get("coord_lng") or 0.0
        )


def _query_param_value(name: str) -> str | None:
    try:
        raw = st.query_params.get(name)
    except Exception:  # noqa: BLE001
        return None
    if raw is None:
        return None
    if isinstance(raw, (list, tuple)):
        raw = raw[0] if raw else None
    text = str(raw or "").strip().lower()
    return text or None


def apply_lang_from_query_params() -> None:
    """Honor ?lang=en|zh|ko once per distinct value; UI picks still win afterward."""
    code = _query_param_value("lang")
    if code not in SUPPORTED_LANGS:
        return
    if st.session_state.get("_lang_query_applied") == code:
        return
    st.session_state.lang = code
    # Safe here: init_state runs before the language segmented_control widget.
    st.session_state.lang_seg = code
    st.session_state._lang_query_applied = code
    typed = set(st.session_state.get("typed_keys") or [])
    st.session_state.typed_keys = {k for k in typed if not str(k).startswith("step")}


def current_lang() -> str:
    lang = st.session_state.get("lang") or DEFAULT_LANG
    if lang not in SUPPORTED_LANGS:
        lang = DEFAULT_LANG
        st.session_state.lang = lang
    return lang


def set_lang(lang: str) -> None:
    if lang not in SUPPORTED_LANGS:
        return
    if lang == st.session_state.get("lang"):
        return
    st.session_state.lang = lang
    st.session_state.lang_seg = lang
    # Persist in the URL so refresh / share keeps the selected UI language.
    try:
        st.query_params["lang"] = lang
    except Exception:  # noqa: BLE001
        pass
    st.session_state._lang_query_applied = lang
    # Keep destination in sync with language unless the shopper overrode it.
    if not st.session_state.get("customs_destination_manual"):
        st.session_state.customs_destination = default_destination_for_lang(lang)
    # Re-run typewriter in the new language.
    typed = set(st.session_state.get("typed_keys") or [])
    st.session_state.typed_keys = {k for k in typed if not str(k).startswith("step")}


def current_destination() -> str:
    dest = str(st.session_state.get("customs_destination") or "").upper()
    if dest in DESTINATIONS:
        return dest
    dest = default_destination_for_lang(current_lang())
    st.session_state.customs_destination = dest
    return dest


def set_destination(dest: str, *, manual: bool = True) -> None:
    code = str(dest or "").upper()
    if code not in DESTINATIONS:
        return
    st.session_state.customs_destination = code
    if manual:
        st.session_state.customs_destination_manual = True


def db_ready() -> bool:
    try:
        if not DB_PATH.exists():
            return False
        init_db(DB_PATH)
        with get_connection(DB_PATH) as conn:
            n = conn.execute("SELECT COUNT(*) AS n FROM weekly_deals").fetchone()["n"]
        return n > 0
    except (sqlite3.Error, OSError):
        return False


def render_brand_header() -> None:
    """Dark teal brand header; modes live in the bottom dock."""
    lang = current_lang()
    nav_root = st.session_state.get("nav_root") or "symptoms"
    step = int(st.session_state.get("flow_step") or 1)
    home = nav_root == "symptoms" and step <= 1
    shell = "vm-header home" if home else "vm-header compact"
    st.markdown(
        (
            f'<div class="{shell}" style="--hero-pattern:url(\'{_HERO_PATTERN_SVG}\')">'
            '<div class="vm-brand-row">'
            f"{CAPSULE_LOGO_SVG}"
            '<span class="vm-name">VitaMatch</span>'
            '<span class="vm-au">AU</span>'
            "</div>"
            f'<p class="vm-tagline">{esc(t("tagline", lang))}</p>'
            "</div>"
        ),
        unsafe_allow_html=True,
    )


def _sync_nav_from_mode() -> None:
    """Keep bottom-nav root + scan_kind aligned with app_mode."""
    mode = st.session_state.get("app_mode") or "guide"
    if mode == "guide":
        st.session_state.nav_root = "symptoms"
    elif mode in ("scan", "checkup"):
        st.session_state.nav_root = "scan"
        if not st.session_state.get("scan_kind"):
            st.session_state.scan_kind = "bottle" if mode == "scan" else "checkup"


def _docs_for_js() -> str:
    return """
  var docs = [];
  try { docs.push(document); } catch (e) {}
  try { if (window.parent && window.parent.document) docs.push(window.parent.document); } catch (e) {}
  try { if (window.top && window.top.document) docs.push(window.top.document); } catch (e) {}
"""


def _inject_capture_environment() -> None:
    """Mark the Take Photo file input with capture=environment; leave gallery alone."""
    try:
        import streamlit.components.v1 as components

        components.html(
            f"""
<script>
(function () {{
  function apply(doc) {{
    if (!doc) return;
    var inputs = Array.prototype.slice.call(doc.querySelectorAll('input[type="file"]'));
    inputs.forEach(function (el, idx) {{
      try {{
        el.setAttribute('accept', 'image/*');
        if (idx === 0) {{
          el.setAttribute('capture', 'environment');
        }} else {{
          el.removeAttribute('capture');
        }}
      }} catch (e) {{}}
    }});
  }}
  {_docs_for_js()}
  docs.forEach(apply);
  setTimeout(function () {{ docs.forEach(apply); }}, 350);
  setTimeout(function () {{ docs.forEach(apply); }}, 1000);
}})();
</script>
            """,
            height=0,
        )
    except Exception:  # noqa: BLE001
        pass


def render_inapp_browser_banner(lang: str) -> None:
    """Slim one-line tip + Copy link (no long accordion copy)."""
    try:
        import streamlit.components.v1 as components
    except Exception:  # noqa: BLE001
        components = None

    st.markdown(
        f'<div class="vm-copy-row"><span>{esc(t("inapp_short", lang))}</span></div>',
        unsafe_allow_html=True,
    )
    if components is None:
        return
    components.html(
        f"""
<div style="font-family:'Plus Jakarta Sans',Inter,system-ui,sans-serif;margin-top:-4px;">
  <button id="vmCopyBtn" style="
    width:100%;padding:0.62rem 0.8rem;border:none;border-radius:12px;
    background:#0B1220;color:#F8FAFC;font-weight:750;font-size:0.86rem;cursor:pointer;">
    {esc(t("inapp_copy_link", lang))}
  </button>
  <div id="vmCopyStatus" style="margin-top:0.25rem;font-size:0.72rem;color:#64748B;min-height:1em;"></div>
</div>
<script>
(function () {{
  const btn = document.getElementById('vmCopyBtn');
  const status = document.getElementById('vmCopyStatus');
  function href() {{
    try {{ return (window.top && window.top.location && window.top.location.href) || window.location.href; }}
    catch (e) {{ return window.location.href; }}
  }}
  if (btn) {{
    btn.addEventListener('click', async function () {{
      const url = href();
      try {{
        await navigator.clipboard.writeText(url);
        if (status) status.textContent = {json.dumps(t("inapp_copied", lang), ensure_ascii=False)};
      }} catch (e) {{
        if (status) status.textContent = url;
      }}
    }});
  }}
}})();
</script>
        """,
        height=64,
    )


def _inject_auto_open_capture() -> None:
    """Best-effort: open the rear-camera file picker once after Bottle entry."""
    try:
        import streamlit.components.v1 as components

        components.html(
            f"""
<script>
(function () {{
  function openFirst() {{
    {_docs_for_js()}
    for (var i = 0; i < docs.length; i++) {{
      var inputs = docs[i].querySelectorAll('input[type="file"]');
      if (inputs && inputs[0]) {{
        try {{
          inputs[0].setAttribute('accept', 'image/*');
          inputs[0].setAttribute('capture', 'environment');
          inputs[0].click();
        }} catch (e) {{}}
        return;
      }}
    }}
  }}
  setTimeout(openFirst, 450);
  setTimeout(openFirst, 1100);
}})();
</script>
            """,
            height=0,
        )
    except Exception:  # noqa: BLE001
        pass


def render_mobile_capture_inputs(
    *,
    camera_label: str,
    upload_label: str,
    camera_key: str,
    upload_key: str,
    help_text: str | None = None,
    upload_types: list[str] | None = None,
    auto_open: bool = False,
    auto_open_key: str = "_capture_auto_opened",
    compact: bool = False,
) -> tuple[object | None, object | None]:
    """Camera-first stack with capture=environment + gallery upload."""
    lang = current_lang()
    types = upload_types or ["jpg", "jpeg", "png", "webp"]
    st.markdown('<div class="vm-capture-stack"></div>', unsafe_allow_html=True)

    cam_title = t("scan_snap_title", lang) if compact else t("scan_card_camera", lang)
    cam_hint = help_text if help_text is not None else (
        t("scan_snap_hint", lang) if compact else t("scan_capture_help", lang)
    )
    st.markdown(
        (
            '<div class="vm-capture-block">'
            f'<h4><span class="vm-scan-card-icon">📷</span>{esc(cam_title)}</h4>'
            + (f"<p>{esc(cam_hint)}</p>" if cam_hint else "")
            + "</div>"
        ),
        unsafe_allow_html=True,
    )
    take_photo = st.file_uploader(
        camera_label,
        type=[x for x in types if x != "pdf"],
        key=f"{upload_key}_take",
        accept_multiple_files=False,
        label_visibility="collapsed",
    )

    st.markdown(
        (
            '<div class="vm-capture-block">'
            f'<h4><span class="vm-scan-card-icon">🖼️</span>{esc(t("scan_card_gallery", lang))}</h4>'
            "</div>"
        ),
        unsafe_allow_html=True,
    )
    uploaded = st.file_uploader(
        upload_label,
        type=types,
        key=upload_key,
        accept_multiple_files=False,
        label_visibility="collapsed",
    )
    _inject_capture_environment()
    if auto_open and not st.session_state.get(auto_open_key):
        st.session_state[auto_open_key] = True
        _inject_auto_open_capture()
    render_inapp_browser_banner(lang)

    photo = None
    if not compact:
        with st.expander(t("scan_webcam_optional", lang), expanded=False):
            photo = st.camera_input(
                camera_label,
                key=camera_key,
                label_visibility="collapsed",
            )
    return photo, (take_photo or uploaded)


def render_bottom_nav() -> None:
    """Fixed bottom dock: Symptoms | Scan | Language (+ sheet submenus)."""
    lang = current_lang()
    _sync_nav_from_mode()
    root = st.session_state.get("nav_root") or "symptoms"
    if root not in ("symptoms", "scan"):
        root = "symptoms"
        st.session_state.nav_root = root
    sheet = st.session_state.get("nav_sheet")

    # Outer wrapper marker — CSS pins this vertical block to the viewport bottom.
    with st.container():
        st.markdown('<div class="vm-bottom-dock"></div>', unsafe_allow_html=True)

        if sheet == "scan":
            # Mark lives inside the first column so :has(.vm-bottom-sheet) styles
            # the Bottle/Checkup horizontal block and keeps taps on the buttons.
            b1, b2 = st.columns(2, gap="small")
            with b1:
                st.markdown(
                    '<div class="vm-bottom-sheet" aria-hidden="true"></div>',
                    unsafe_allow_html=True,
                )
                if st.button(
                    f"{t('nav_icon_bottle', lang)}  {t('scan_pick_bottle_title', lang)}",
                    key="nav_sheet_bottle",
                    type="primary",
                    use_container_width=True,
                ):
                    st.session_state.nav_root = "scan"
                    st.session_state.scan_kind = "bottle"
                    st.session_state.app_mode = "scan"
                    st.session_state.nav_sheet = None
                    st.session_state["_capture_auto_opened"] = False
                    st.session_state._bottle_auto_opened = False
                    st.session_state._in_bottle_scan = False
                    st.rerun()
            with b2:
                if st.button(
                    f"{t('nav_icon_checkup', lang)}  {t('scan_pick_checkup_title', lang)}",
                    key="nav_sheet_checkup",
                    type="secondary",
                    use_container_width=True,
                ):
                    st.session_state.nav_root = "scan"
                    st.session_state.scan_kind = "checkup"
                    st.session_state.app_mode = "checkup"
                    st.session_state.nav_sheet = None
                    st.session_state._checkup_auto_opened = False
                    st.session_state._in_checkup_scan = False
                    _clear_checkup_analyze_locks()
                    st.rerun()

        if sheet == "language":
            l1, l2, l3 = st.columns(3, gap="small")
            lang_btns = [
                (l1, LANG_EN, t("lang_en_short", lang), "nav_lang_en"),
                (l2, LANG_ZH, t("lang_zh_short", lang), "nav_lang_zh"),
                (l3, LANG_KO, t("lang_ko_short", lang), "nav_lang_ko"),
            ]
            for idx, (col, code, label, key) in enumerate(lang_btns):
                with col:
                    if idx == 0:
                        st.markdown(
                            '<div class="vm-bottom-sheet" aria-hidden="true"></div>',
                            unsafe_allow_html=True,
                        )
                    is_active = code == lang
                    if st.button(
                        label,
                        key=key,
                        type="primary" if is_active else "secondary",
                        use_container_width=True,
                    ):
                        st.session_state.nav_sheet = None
                        if code != lang:
                            set_lang(code)
                        st.rerun()

        def _nav_face(icon: str, label: str, *, active: bool, caret: bool = False) -> str:
            on = " on" if active else ""
            caret_html = '<span class="vm-nav-caret">▾</span>' if caret else ""
            return (
                f'<div class="vm-nav-face{on}">'
                f'<span class="vm-nav-ico">{icon}</span>'
                f'<span class="vm-nav-lbl">{esc(label)}{caret_html}</span>'
                "</div>"
            )

        c1, c2, c3 = st.columns(3, gap="small")
        with c1:
            st.markdown('<div class="vm-bottom-nav"></div>', unsafe_allow_html=True)
            symptoms_on = root == "symptoms" and not sheet
            st.markdown(
                _nav_face(t("nav_icon_symptoms", lang), t("nav_symptoms", lang), active=symptoms_on),
                unsafe_allow_html=True,
            )
            if st.button(
                t("nav_symptoms", lang),
                key="nav_tab_symptoms",
                type="primary" if symptoms_on else "secondary",
                use_container_width=True,
            ):
                st.session_state.nav_root = "symptoms"
                st.session_state.app_mode = "guide"
                st.session_state.scan_kind = None
                st.session_state.nav_sheet = None
                st.rerun()
        with c2:
            scan_on = root == "scan" or sheet == "scan"
            st.markdown(
                _nav_face(
                    t("nav_icon_scan", lang),
                    t("nav_scan", lang),
                    active=scan_on,
                    caret=True,
                ),
                unsafe_allow_html=True,
            )
            if st.button(
                t("nav_scan", lang),
                key="nav_tab_scan",
                type="primary" if scan_on else "secondary",
                use_container_width=True,
            ):
                if sheet == "scan":
                    st.session_state.nav_sheet = None
                else:
                    st.session_state.nav_sheet = "scan"
                    st.session_state.nav_root = "scan"
                    if not st.session_state.get("scan_kind"):
                        st.session_state.app_mode = "scan"
                st.rerun()
        with c3:
            lang_on = sheet == "language"
            st.markdown(
                _nav_face(t("nav_icon_language", lang), t("nav_language", lang), active=lang_on),
                unsafe_allow_html=True,
            )
            if st.button(
                t("nav_language", lang),
                key="nav_tab_language",
                type="primary" if lang_on else "secondary",
                use_container_width=True,
            ):
                st.session_state.nav_sheet = None if sheet == "language" else "language"
                st.rerun()


def render_scan_picker() -> None:
    """Fallback content when Scan is active but no Bottle/Checkup chosen yet."""
    lang = current_lang()
    st.markdown(
        (
            '<div class="vm-scan-pick-mark"></div>'
            '<div class="scan-hero">'
            f"<h2>{esc(t('scan_pick_title', lang))}</h2>"
            f"<p>{esc(t('scan_pick_blurb', lang))}</p>"
            "</div>"
        ),
        unsafe_allow_html=True,
    )
    c1, c2 = st.columns(2, gap="small")
    with c1:
        if st.button(
            f"{t('nav_icon_bottle', lang)}  {t('scan_pick_bottle_title', lang)}",
            key="scan_pick_bottle_main",
            type="primary",
            use_container_width=True,
        ):
            st.session_state.nav_root = "scan"
            st.session_state.scan_kind = "bottle"
            st.session_state.app_mode = "scan"
            st.session_state.nav_sheet = None
            st.session_state["_capture_auto_opened"] = False
            st.session_state._bottle_auto_opened = False
            st.session_state._in_bottle_scan = False
            st.rerun()
    with c2:
        if st.button(
            f"{t('nav_icon_checkup', lang)}  {t('scan_pick_checkup_title', lang)}",
            key="scan_pick_checkup_main",
            type="secondary",
            use_container_width=True,
        ):
            st.session_state.nav_root = "scan"
            st.session_state.scan_kind = "checkup"
            st.session_state.app_mode = "checkup"
            st.session_state.nav_sheet = None
            st.session_state._checkup_auto_opened = False
            st.session_state._in_checkup_scan = False
            st.rerun()


def render_progress(step: int) -> None:
    lang = current_lang()
    labels = [t("step_symptoms", lang), t("step_solution", lang), t("step_recommend", lang)]
    pills = []
    for i, label in enumerate(labels, start=1):
        cls = "step-pill"
        if i == step:
            cls += " active"
        elif i < step:
            cls += " done"
        pills.append(
            f'<div class="{cls}"><span class="step-n">{i}</span>'
            f"{html.escape(label)}</div>"
        )
    st.markdown(
        f'<div class="progress">{"".join(pills)}</div>',
        unsafe_allow_html=True,
    )


def bubble_html(text: str, show_cursor: bool = False) -> str:
    body = esc(text).replace("\n", "<br/>")
    cursor = '<span class="cursor"></span>' if show_cursor else ""
    return (
        '<div class="chat-row">'
        '<div class="chat-avatar">VM</div>'
        f'<div class="chat-bubble"><p>{body}{cursor}</p></div>'
        "</div>"
    )


def _accent_hero_text(text: str, accent: str) -> str:
    """Escape text and wrap the accent phrase once it fully appears."""
    body = esc(text)
    accent = (accent or "").strip()
    if not accent:
        return body
    accent_esc = esc(accent)
    idx = body.find(accent_esc)
    if idx < 0:
        return body
    return (
        f"{body[:idx]}<span class='hero-accent'>{accent_esc}</span>"
        f"{body[idx + len(accent_esc):]}"
    )


def customs_home_rail_html(lang: str | None = None) -> str:
    """Slim KR / CN / AU customs status chips for the home hero foot."""
    lang = lang or current_lang()
    dest = current_destination()
    basket = st.session_state.get("duty_free_basket") or []
    if not isinstance(basket, list):
        basket = []
    used, _left = duty_free_totals(basket)
    gauge = cn_customs_gauge(basket)
    kr_pct = max(0, min(100, int(round(100 * min(used, 6) / 6)))) if used else 0
    cn_pct = int(gauge.get("pct") or 0)
    au_total = basket_aud_total(basket)
    chips = (
        (
            DEST_KR,
            "KR",
            t("home_customs_kr", lang).format(used=used),
            kr_pct,
        ),
        (
            DEST_CN,
            "CN",
            t("home_customs_cn", lang).format(used_rmb=gauge["used_rmb"]),
            cn_pct,
        ),
        (
            DEST_AU,
            "AU",
            (
                t("home_customs_au", lang)
                if au_total <= 0
                else f"AU A${au_total:.0f}"
            ),
            0,
        ),
    )
    parts = [
        '<div class="vm-customs-rail">',
        f'<p class="vm-customs-hint">{esc(t("home_customs_hint", lang))}</p>',
        '<div class="vm-customs-chips">',
    ]
    for code, key, value, pct in chips:
        on = " on" if dest == code else ""
        meter = ""
        if code != DEST_AU:
            meter = (
                f'<span class="chip-meter" aria-hidden="true">'
                f'<span style="width:{pct}%;"></span></span>'
            )
        # Escape $ for Streamlit KaTeX (A$… → A&#36;…).
        value_html = esc(str(value)).replace("$", "&#36;")
        parts.append(
            f'<div class="vm-customs-chip{on}">'
            f'<span class="chip-k">{esc(key)}</span>'
            f'<span class="chip-v">{value_html}</span>'
            f"{meter}"
            "</div>"
        )
    parts.extend(["</div></div>"])
    return "".join(parts)


def hero_html(
    text: str,
    show_cursor: bool = False,
    *,
    accent: str = "",
    subtitle: str = "",
    show_subtitle: bool = False,
    in_hero: bool = False,
    customs_rail: bool = False,
) -> str:
    body = _accent_hero_text(text, accent).replace("\n", "<br/>")
    cursor = '<span class="cursor"></span>' if show_cursor else ""
    sub = ""
    if show_subtitle and subtitle:
        sub = f'<p class="hero-sub">{esc(subtitle)}</p>'
    rail = ""
    if in_hero and customs_rail and show_subtitle:
        rail = customs_home_rail_html()
    cls = "hero-type in-hero" if in_hero else "hero-type"
    style = f' style="--hero-pattern:url(\'{_HERO_PATTERN_SVG}\')"' if in_hero else ""
    return f'<div class="{cls}"{style}><h1>{body}{cursor}</h1>{sub}{rail}</div>'


def type_bot_message(key: str, text: str, *, chars_per_tick: int = 4, delay: float = 0.0) -> None:
    """Bot copy once per key — instant render (no sleep) for mobile snappiness."""
    typed: set = st.session_state.typed_keys
    slot = st.empty()
    slot.markdown(bubble_html(text), unsafe_allow_html=True)
    typed.add(key)
    st.session_state.typed_keys = typed


def type_hero_message(
    key: str,
    text: str,
    *,
    accent: str = "",
    subtitle: str = "",
    chars_per_tick: int = 1,
    delay: float = 0.0,
    in_hero: bool = False,
    customs_rail: bool = False,
) -> None:
    """Step 1 hero question — instant paint (typewriter sleep removed for AU mobile)."""
    typed: set = st.session_state.typed_keys
    slot = st.empty()
    slot.markdown(
        hero_html(
            text,
            accent=accent,
            subtitle=subtitle,
            show_subtitle=True,
            in_hero=in_hero,
            customs_rail=customs_rail,
        ),
        unsafe_allow_html=True,
    )
    typed.add(key)
    st.session_state.typed_keys = typed


def symptom_by_id(symptom_id: str) -> dict[str, Any] | None:
    for item in SYMPTOMS:
        if item["id"] == symptom_id:
            return item
    return None


def nutrients_from_other_text(text: str) -> list[dict[str, Any]]:
    lowered = (text or "").lower()
    matched: list[dict[str, Any]] = []
    seen: set[str] = set()
    for keywords, nutrients in OTHER_KEYWORD_NUTRIENTS:
        if any(k in lowered for k in keywords):
            for nutrient in nutrients:
                key = nutrient["name"].lower()
                if key in seen:
                    continue
                seen.add(key)
                row = dict(nutrient)
                row["from_symptom"] = "Other"
                matched.append(row)
    if matched:
        return matched
    out = []
    for nutrient in DEFAULT_OTHER_NUTRIENTS:
        row = dict(nutrient)
        row["from_symptom"] = "Other"
        out.append(row)
    return out


def gather_nutrients(selected_ids: list[str], other_text: str = "") -> list[dict[str, Any]]:
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for sid in selected_ids:
        if sid == OTHER_ID:
            continue
        symptom = symptom_by_id(sid)
        if not symptom:
            continue
        for nutrient in symptom["nutrients"]:
            key = nutrient["name"].lower()
            if key in seen:
                continue
            seen.add(key)
            row = dict(nutrient)
            row["from_symptom"] = symptom["title"]
            out.append(row)
    if OTHER_ID in selected_ids:
        for nutrient in nutrients_from_other_text(other_text):
            key = nutrient["name"].lower()
            if key in seen:
                continue
            seen.add(key)
            out.append(nutrient)
    return out


def gather_goals(selected_ids: list[str], other_text: str = "") -> list[str]:
    goals: list[str] = []
    for sid in selected_ids:
        if sid == OTHER_ID:
            continue
        symptom = symptom_by_id(sid)
        if not symptom:
            continue
        goals.extend(symptom["goals"])
    if OTHER_ID in selected_ids and other_text.strip():
        # Pass free-text tokens through as soft goals for ranking.
        for token in other_text.lower().replace(",", " ").split():
            token = token.strip()
            if len(token) >= 3:
                goals.append(token)
    seen: set[str] = set()
    out: list[str] = []
    for g in goals:
        if g not in seen:
            seen.add(g)
            out.append(g)
    return out


def selection_labels(
    selected_ids: list[str],
    other_text: str,
    *,
    lang: str | None = None,
) -> list[str]:
    lang = lang or current_lang()
    labels: list[str] = []
    for sid in selected_ids:
        if sid == OTHER_ID:
            custom = other_text.strip()
            other = t("other_title", lang)
            labels.append(f"{other} · {custom}" if custom else other)
            continue
        symptom = symptom_by_id(sid)
        if symptom:
            local = localize_symptom(symptom, lang)
            labels.append(str(local["title"]))
    return labels


def form_label_for(row: Recommendation) -> str:
    """Pack / dose label derived only from this Recommendation (single SKU)."""
    parts: list[str] = []
    if row.main_ingredient:
        parts.append(str(row.main_ingredient))
    # Prefer count / pack hint from raw title when present.
    raw = (row.raw_title or row.product_name or "").lower()
    m = re.search(
        r"(\d+)\s*(tablets?|capsules?|softgels?|gummies|chewables?|ml|g|pack)\b",
        raw,
    )
    if m:
        parts.append(f"{m.group(1)} {m.group(2)}")
    return " · ".join(parts) if parts else "Daily wellness"


def pack_size_label(row: Recommendation) -> str:
    """Short pack-size fragment from the same SKU title (empty if unknown)."""
    raw = (row.raw_title or row.product_name or "")
    m = re.search(
        r"(\d+)\s*(tablets?|capsules?|softgels?|gummies|chewables?|ml|g|pack)\b",
        raw,
        flags=re.I,
    )
    if not m:
        return ""
    return f"{m.group(1)} {m.group(2).lower()}"


def bottle_uri_for(row: Recommendation) -> str:
    """Branded packshot tile — product name first; never a lone letter glyph."""
    subtitle = (
        (row.product_name or "").strip()
        or (row.main_ingredient or "").strip()
        or "Supplement"
    )
    # Prefer PNG packshot with nutrient palette (Iron → iron tones, etc.).
    from packshots import packshot_png_data_uri

    try:
        return packshot_png_data_uri(
            row.brand or "VitaMatch",
            subtitle,
            nutrient=(row.main_ingredient or subtitle),
        )
    except Exception:  # noqa: BLE001
        return bottle_placeholder_data_uri(
            row.brand,
            subtitle,
            form_label=form_label_for(row),
        )


def packshot_html_fallback(row: Recommendation, title: str) -> str:
    """Always-visible mint card when CDN/img fails — brand + product, no letter 'S'."""
    brand = clean_product_name(row.brand) or "VitaMatch"
    name = clean_product_name(title) or clean_product_name(row.product_name) or "Supplement"
    nutrient = (row.main_ingredient or "").strip()
    return (
        '<div class="deal-img-wrap packshot-html" style="flex:0 0 168px;height:168px;'
        "min-height:168px;max-height:168px;width:100%;background:#F3FAF6;display:flex;"
        'align-items:center;justify-content:center;overflow:hidden;padding:0.65rem;'
        'box-sizing:border-box;">'
        '<div class="packshot-face" style="width:100%;height:100%;border-radius:16px;'
        "background:linear-gradient(165deg,#FFFFFF 0%,#ECFDF5 100%);border:1px solid #CCFBF1;"
        'display:flex;flex-direction:column;align-items:center;justify-content:center;'
        'padding:0.55rem 0.6rem;box-sizing:border-box;text-align:center;">'
        '<div class="packshot-bottle" aria-hidden="true" style="width:42px;height:64px;'
        "border-radius:12px 12px 16px 16px;background:linear-gradient(180deg,#14B8A6,#0F766E);"
        'margin:0 0 0.4rem;position:relative;">'
        '<span style="position:absolute;left:20%;right:20%;top:32%;height:28%;'
        'background:#FFFFFF;border-radius:4px;opacity:0.95;"></span></div>'
        f'<p style="margin:0;font-size:0.78rem;font-weight:800;color:#0F766E;'
        f'line-height:1.2;">{esc(brand)}</p>'
        f'<p style="margin:0.2rem 0 0;font-size:0.72rem;font-weight:650;color:#0B1220;'
        f'line-height:1.25;max-height:2.6em;overflow:hidden;">{esc(name)}</p>'
        + (
            f'<p style="margin:0.15rem 0 0;font-size:0.62rem;font-weight:600;color:#64748B;'
            f'">{esc(nutrient)}</p>'
            if nutrient and nutrient.lower() not in name.lower()
            else ""
        )
        + "</div></div>"
    )


def safe_image_url(url: str | None, *, fallback: str | None = None) -> str:
    """Return a usable http(s) image URL, or a branded bottle SVG data URI."""
    bottle = fallback or bottle_placeholder_data_uri("VitaMatch", "Daily Support")
    if not has_real_product_image(url):
        return bottle
    cleaned = str(url).strip()
    if cleaned.startswith("//"):
        return "https:" + cleaned
    if cleaned.startswith("http://"):
        cleaned = "https://" + cleaned[len("http://"):]
    return cleaned


def normalize_https_image_url(url: str | None) -> str | None:
    """Keep only https packshot URLs (upgrade http:// → https://)."""
    if not has_real_product_image(url):
        return None
    cleaned = str(url).strip()
    if cleaned.startswith("//"):
        cleaned = "https:" + cleaned
    elif cleaned.startswith("http://"):
        cleaned = "https://" + cleaned[len("http://"):]
    if not cleaned.startswith("https://"):
        return None
    return cleaned


def resolve_scan_packshot_url(scan, deals: list | None = None) -> str | None:
    """Best real product photo for Bottle KEY SUMMARY — catalog/deal HTTPS only."""
    image_brands = st.session_state.get("_image_brand_index")
    image_skus = st.session_state.get("_image_sku_index")
    for row in deals or []:
        photo = resolve_verified_image_url(
            product_id=getattr(row, "product_id", None),
            brand=getattr(row, "brand", None) or getattr(scan, "brand", None),
            product_name=getattr(row, "product_name", None)
            or getattr(scan, "product_name", None),
            image_url=getattr(row, "image_url", None),
            product_url=getattr(row, "product_url", None)
            or getattr(row, "offline_product_url", None),
            retailer=getattr(row, "best_retailer", None),
            image_brands=image_brands,
            image_skus=image_skus,
        )
        https = normalize_https_image_url(photo)
        if https:
            return https
        derived = retailer_packshot_from_product_url(
            getattr(row, "product_url", None)
            or getattr(row, "offline_product_url", None)
        )
        https = normalize_https_image_url(derived)
        if https:
            return https
    return None


def emerald_summary_header_html(
    *,
    brand: str,
    product: str,
    ingredient: str,
    strength: str = "",
    pills_html: str = "",
    verdict: str = "",
    meta: str = "",
) -> str:
    """Clean emerald text card — used when no reliable packshot URL exists."""
    # Assign outside f-strings — nested quotes break on Python 3.11 (Railway).
    brand_label = brand or "VitaMatch"
    title_label = product or ingredient or "Supplement"
    strength_bit = (
        f'<span class="scan-pill">{esc(strength)}</span>' if strength else ""
    )
    return (
        '<div class="emerald-header-card">'
        '<div class="emerald-header-accent" aria-hidden="true"></div>'
        '<div class="emerald-header-body">'
        f'<p class="emerald-brand">{esc(brand_label)}</p>'
        f"<h3>{esc(title_label)}</h3>"
        '<div class="scan-info-pills">'
        + (
            f'<span class="scan-pill">{esc(ingredient)}</span>'
            if ingredient
            else ""
        )
        + strength_bit
        + pills_html
        + "</div>"
        + (f'<p class="scan-verdict">{esc(verdict)}</p>' if verdict else "")
        + (f'<p class="scan-meta">{esc(meta)}</p>' if meta else "")
        + "</div></div>"
    )


def scan_hero_media_html(
    *,
    packshot_url: str | None,
    brand: str,
    product: str,
    ingredient: str,
    strength: str = "",
    pills_html: str = "",
    verdict: str = "",
    meta: str = "",
) -> str:
    """Real HTTPS packshot with onerror → emerald header; else emerald header only."""
    fallback = emerald_summary_header_html(
        brand=brand,
        product=product,
        ingredient=ingredient,
        strength=strength,
        pills_html=pills_html,
        verdict=verdict,
        meta=meta,
    )
    https = normalize_https_image_url(packshot_url)
    if not https:
        return fallback
    # Real photo on top; caption repeats brand / verdict. Broken img → emerald card.
    onerr = (
        "this.onerror=null;this.style.display='none';"
        "var f=this.nextElementSibling;if(f){f.style.display='block';}"
        "var c=f&&f.nextElementSibling;if(c){c.style.display='none';}"
    )
    brand_label = brand or "VitaMatch"
    title_label = product or ingredient or "Supplement"
    caption = (
        '<div class="scan-packshot-caption">'
        f'<p class="emerald-brand">{esc(brand_label)}</p>'
        f"<h3>{esc(title_label)}</h3>"
        '<div class="scan-info-pills">'
        + (f'<span class="scan-pill">{esc(ingredient)}</span>' if ingredient else "")
        + (f'<span class="scan-pill">{esc(strength)}</span>' if strength else "")
        + pills_html
        + "</div>"
        + (f'<p class="scan-verdict">{esc(verdict)}</p>' if verdict else "")
        + (f'<p class="scan-meta">{esc(meta)}</p>' if meta else "")
        + "</div>"
    )
    return (
        '<div class="scan-hero-media">'
        f'<img class="scan-packshot" src="{img_src_attr(https)}" '
        f'alt="{esc(product or brand)}" loading="eager" decoding="async" '
        f'onerror="{onerr}" />'
        f'<div class="scan-packshot-fallback" style="display:none;">{fallback}</div>'
        f"{caption}"
        "</div>"
    )


def short_bullets(text: str, *, limit: int = 3) -> list[str]:
    """Split long prose into short mobile-friendly bullets."""
    raw = re.sub(r"\s+", " ", (text or "").strip())
    if not raw:
        return []
    parts = re.split(r"(?<=[.!?。！？])\s+|\s*[;；•·]\s*", raw)
    out: list[str] = []
    for part in parts:
        bit = part.strip(" -–—")
        if not bit:
            continue
        if len(bit) > 110:
            bit = bit[:107].rstrip() + "…"
        out.append(bit)
        if len(out) >= limit:
            break
    return out or ([raw[:110] + ("…" if len(raw) > 110 else "")])


def bullets_html(lines: list[str]) -> str:
    if not lines:
        return ""
    return (
        '<ul class="scan-bullets">'
        + "".join(f"<li>{esc(line)}</li>" for line in lines)
        + "</ul>"
    )


def toggle_symptom(symptom_id: str) -> None:
    """on_click callback — mutates session_state once; Streamlit reruns after."""
    lang = current_lang()
    selected = list(st.session_state.get("selected_symptoms") or [])
    if symptom_id in selected:
        selected = [s for s in selected if s != symptom_id]
        if symptom_id == OTHER_ID:
            # Defer clear: key="other_text" widget may already own this key this run.
            st.session_state["_clear_other_text"] = True
        st.session_state.live_feedback = t("symptom_feedback_removed", lang)
        st.session_state.live_feedback_on = False
    else:
        selected = selected + [symptom_id]
        fb_key = f"symptom_feedback_{symptom_id}"
        st.session_state.live_feedback = t(fb_key, lang)
        st.session_state.live_feedback_on = True
    st.session_state.selected_symptoms = selected


def _apply_pending_other_text_clear() -> None:
    """Clear other_text only when its widget is not instantiated this run."""
    if not st.session_state.pop("_clear_other_text", False):
        return
    # Safe: text_input(key="other_text") only mounts while OTHER is selected;
    # callers invoke this before that widget (or on steps where it is absent).
    st.session_state.other_text = ""


def render_choice_grid() -> None:
    """2×3 symptom grid: HTML line-icon face + transparent hit target."""
    lang = current_lang()
    options = [localize_symptom(s, lang) for s in SYMPTOMS] + [
        {
            "id": OTHER_ID,
            "icon": ICON_OTHER,
            "tag": t("other_tag", lang),
            "title": t("other_title", lang),
        },
    ]
    selected = set(st.session_state.selected_symptoms)
    # Three rows of st.columns(2). CSS forces equal 2-up cards on phones too.
    for row_start in range(0, len(options), 2):
        left, right = st.columns(2, gap="small")
        for col, item in zip((left, right), options[row_start : row_start + 2]):
            is_on = item["id"] in selected
            with col:
                on_cls = " on" if is_on else ""
                check = (
                    f'<span class="sym-check">{esc(t("symptom_selected", lang))}</span>'
                    if is_on
                    else ""
                )
                st.markdown(
                    f'<div class="sym-face{on_cls}">'
                    f'<span class="sym-ico">{item["icon"]}</span>'
                    f'<span class="sym-title">{esc(item["title"])}</span>'
                    f"{check}"
                    "</div>",
                    unsafe_allow_html=True,
                )
                # on_click updates state without an extra manual st.rerun().
                st.button(
                    item["title"],
                    key=f"opt_{item['id']}",
                    type="primary" if is_on else "secondary",
                    use_container_width=True,
                    on_click=toggle_symptom,
                    args=(item["id"],),
                )


def render_symptom_step() -> None:
    lang = current_lang()
    type_hero_message(
        f"step1_hero_v10_{lang}",
        t("step1_question", lang),
        accent=t("step1_accent", lang),
        subtitle=t("step1_sub", lang),
        in_hero=False,
        customs_rail=False,
    )
    st.markdown(
        f'<p class="choice-hint">{esc(t("choice_hint", lang))}</p>',
        unsafe_allow_html=True,
    )
    live_fb = (st.session_state.get("live_feedback") or "").strip()
    if live_fb:
        on_cls = " on" if st.session_state.get("live_feedback_on") else ""
        st.markdown(
            f'<div class="vm-live-fb{on_cls}">{esc(live_fb)}</div>',
            unsafe_allow_html=True,
        )
    # Apply deferred clear before the other_text widget can remount.
    _apply_pending_other_text_clear()
    render_choice_grid()

    if OTHER_ID in st.session_state.selected_symptoms:
        st.text_input(
            t("other_title", lang),
            placeholder=t("other_placeholder", lang),
            label_visibility="collapsed",
            key="other_text",
        )

    can_continue = False
    if st.session_state.selected_symptoms:
        if OTHER_ID in st.session_state.selected_symptoms:
            only_other = set(st.session_state.selected_symptoms) == {OTHER_ID}
            can_continue = (not only_other) or bool(st.session_state.other_text.strip())
        else:
            can_continue = True

    st.markdown('<div class="cta-row"></div>', unsafe_allow_html=True)
    if st.button(
        t("continue_solution", lang),
        type="primary",
        use_container_width=True,
        disabled=not can_continue,
    ):
        with timed("plan_from_symptoms", detail=f"n={len(st.session_state.selected_symptoms)}"):
            nutrients = gather_nutrients(
                st.session_state.selected_symptoms,
                st.session_state.other_text,
            )
            st.session_state.selected_nutrients = [n["name"] for n in nutrients]
            st.session_state.flow_step = 2
        st.rerun()

    if not can_continue:
        st.caption(t("need_selection", lang))


def build_solution_panel_html(
    *,
    lang: str,
    labels: list[str],
    nutrients: list[dict[str, Any]],
) -> str:
    """One self-contained Solution panel (scoped CSS) — avoids Streamlit layout collisions."""
    if nutrients:
        msg_title = t("sol_msg_title", lang).format(n=len(nutrients))
        msg_body = t("step2_intro", lang)
    else:
        msg_title = t("sol_msg_kicker", lang)
        msg_body = t("sol_msg_empty", lang)

    chips = "".join(
        (
            "<span style='display:inline-flex;align-items:center;flex:0 1 auto;"
            "max-width:100%;margin:0;padding:0.34rem 0.72rem;border-radius:999px;"
            "background:#ECFDF5;color:#065F46;border:1px solid #A7F3D0;"
            "font-size:0.74rem;font-weight:650;white-space:nowrap;'>"
            f"{esc(x)}</span>"
        )
        for x in labels
    )
    chips_block = (
        (
            "<div style='margin-top:0.15rem;'>"
            "<p style='margin:0 0 0.35rem;font-size:0.68rem;font-weight:700;"
            "letter-spacing:0.05em;text-transform:uppercase;color:#94A3B8;'>"
            f"{esc(t('sol_selected_label', lang))}</p>"
            "<div style='display:flex;flex-wrap:wrap;align-items:center;"
            f"gap:0.4rem 0.45rem;'>{chips}</div></div>"
        )
        if chips
        else ""
    )

    if nutrients:
        cards: list[str] = []
        for nutrient in nutrients:
            impact_s = clip_copy(nutrient["impact"], max_chars=72)
            action_s = clip_copy(
                re.sub(r"\*+", "", nutrient["action"] or ""),
                max_chars=42,
            )
            cards.append(
                "<article style='background:#FFFFFF;border:1px solid rgba(15,23,42,0.08);"
                "border-radius:14px;padding:0.9rem 0.85rem 0.85rem;box-sizing:border-box;"
                "display:flex;flex-direction:column;gap:0.5rem;min-height:148px;"
                "box-shadow:0 6px 18px rgba(15,23,42,0.04);'>"
                "<div style='display:flex;align-items:flex-start;gap:0.65rem;'>"
                f"{nutrient_badge_html(str(nutrient['name']))}"
                "<div style='min-width:0;flex:1 1 auto;'>"
                "<p style='margin:0 0 0.18rem;font-size:0.64rem;font-weight:750;"
                "letter-spacing:0.06em;text-transform:uppercase;color:#0F766E;'>"
                f"{esc(t('nutrient_kicker', lang))}</p>"
                "<h3 style='margin:0;font-family:Plus Jakarta Sans,Segoe UI,sans-serif;"
                "font-size:1rem;font-weight:750;letter-spacing:-0.02em;line-height:1.25;"
                "color:#0B1220;overflow-wrap:break-word;word-break:normal;'>"
                f"{esc(nutrient['name'])}</h3>"
                "</div></div>"
                "<p style='margin:0;padding:16px;border-radius:18px;background:#ffffff;"
                "border:1px solid #d1fae5;color:#334155;font-size:0.82rem;font-weight:500;"
                "line-height:1.4;overflow-wrap:break-word;word-break:keep-all;'>"
                f"{esc(impact_s)}</p>"
                "<p style='margin:auto 0 0;padding:12px 16px;border-radius:18px;"
                "background:#ffffff;border:1px solid #d1fae5;color:#0f766e;"
                "font-size:0.78rem;font-weight:650;line-height:1.35;'>"
                f"{esc(action_s)}</p>"
                "</article>"
            )
        grid = (
            "<div style='display:grid;grid-template-columns:1fr;"
            f"gap:0.7rem;width:100%;box-sizing:border-box;'>{''.join(cards)}</div>"
            "<p style='margin:0.65rem 0 0;color:#64748B;font-size:0.82rem;font-weight:500;"
            f"line-height:1.4;'>{esc(t('sol_action_hint', lang))}</p>"
        )
    else:
        grid = (
            "<div style='margin-top:0.35rem;padding:0.9rem;border-radius:14px;"
            "border:1px dashed #CBD5E1;color:#64748B;font-size:0.86rem;'>"
            f"{esc(t('empty_deals', lang))}</div>"
        )

    # Flat HTML (no leading indent) — Streamlit markdown otherwise treats blocks as code.
    return (
        "<div id='vm-sol-root' style='font-family:Plus Jakarta Sans,Segoe UI,sans-serif;"
        "width:100%;box-sizing:border-box;margin:0 0 0.35rem;'>"
        "<div style='background:#FFFFFF;border:1px solid rgba(15,23,42,0.08);"
        "border-radius:14px;padding:0.95rem 1rem 0.9rem;margin:0 0 0.75rem;"
        "box-shadow:0 6px 18px rgba(15,23,42,0.04);box-sizing:border-box;'>"
        "<p style='margin:0 0 0.28rem;font-size:0.66rem;font-weight:750;"
        "letter-spacing:0.06em;text-transform:uppercase;color:#0F766E;'>"
        f"{esc(t('sol_msg_kicker', lang))}</p>"
        "<h2 style='margin:0 0 0.35rem;font-family:Plus Jakarta Sans,Segoe UI,sans-serif;"
        "font-size:1.15rem;font-weight:750;letter-spacing:-0.025em;line-height:1.25;"
        f"color:#0B1220;'>{esc(msg_title)}</h2>"
        "<p style='margin:0 0 0.55rem;color:#64748B;font-size:0.84rem;font-weight:500;"
        f"line-height:1.4;'>{esc(msg_body)}</p>"
        f"{chips_block}"
        "</div>"
        f"{grid}"
        "</div>"
    )


def render_solution_step() -> None:
    """Solution nutrients as one completed HTML panel (no fragmented st.columns cards)."""
    lang = current_lang()
    selected_ids = list(st.session_state.selected_symptoms)
    other_text = st.session_state.other_text
    nutrients = [
        localize_nutrient(n, lang) for n in gather_nutrients(selected_ids, other_text)
    ]
    labels = selection_labels(selected_ids, other_text, lang=lang)
    panel = build_solution_panel_html(
        lang=lang,
        labels=labels,
        nutrients=nutrients,
    )
    # components.html isolates CSS from Streamlit theme collisions.
    # One nutrient card per row (mobile-first single column).
    rows = max(1, len(nutrients)) if nutrients else 1
    height = 168 + (0 if not labels else 52) + rows * 168 + (36 if nutrients else 24)
    components.html(
        (
            "<!DOCTYPE html><html><head><meta charset='utf-8'/>"
            "<style>"
            "html,body{margin:0;padding:0;background:transparent;}"
            "#vm-sol-root{max-width:100%;}"
            "@media (max-width:420px){"
            "#vm-sol-root h2{font-size:1.05rem !important;}"
            "#vm-sol-root h3{font-size:0.95rem !important;}"
            "}"
            "</style></head><body>"
            f"{panel}"
            "</body></html>"
        ),
        height=min(2200, max(280, height)),
        scrolling=True,
    )
    st.session_state.selected_nutrients = [n["name"] for n in nutrients]

    c1, c2 = st.columns(2)
    with c1:
        if st.button(t("back", lang), key="sol_back", use_container_width=True):
            st.session_state.flow_step = 1
            st.rerun()
    with c2:
        can_next = len(st.session_state.selected_nutrients) >= 1
        if st.button(
            t("show_deals", lang),
            key="sol_to_deals",
            type="primary",
            use_container_width=True,
            disabled=not can_next,
        ):
            st.session_state.flow_step = 3
            st.rerun()


def nutrient_queries(selected_names: list[str]) -> list[str]:
    mapping: dict[str, str] = {}
    for symptom in SYMPTOMS:
        for nutrient in symptom["nutrients"]:
            mapping[nutrient["name"]] = nutrient["query"]
    for _, nutrients in OTHER_KEYWORD_NUTRIENTS:
        for nutrient in nutrients:
            mapping[nutrient["name"]] = nutrient["query"]
    for nutrient in DEFAULT_OTHER_NUTRIENTS:
        mapping[nutrient["name"]] = nutrient["query"]
    return [mapping.get(name, name) for name in selected_names]


def clean_product_name(name: str | None) -> str:
    raw = (name or "").strip()
    # Recover accidental dict dumps like "{'en': ' Vitamin D3 '}"
    if raw.startswith("{") and ("en" in raw or "zh" in raw or "ko" in raw):
        m = re.search(r"['\"](?:en|zh|ko)['\"]\s*:\s*['\"]([^'\"]+)['\"]", raw)
        if m:
            raw = m.group(1).strip()
    cleaned = re.sub(r"^[\s&+,|/.-]+", "", raw)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned


def display_title(row: Recommendation) -> str:
    """Prefer retailer raw_title; otherwise join brand + fragment product_name."""
    raw = clean_product_name(getattr(row, "raw_title", None))
    if raw and len(raw) >= 8:
        return raw
    brand = clean_product_name(row.brand)
    name = clean_product_name(row.product_name)
    if not name and not brand:
        return "Supplement deal"
    if not name:
        return brand
    if not brand:
        return name
    if name.lower().startswith(brand.lower()):
        return name
    # Short / connector fragments after brand-splitting look incomplete alone.
    if len(name.split()) <= 3 or name[:1].islower() or name[:1].isdigit():
        return f"{brand} {name}".strip()
    return name


def img_src_attr(url: str) -> str:
    """Escape for HTML attributes without breaking data: URIs."""
    if url.startswith("data:"):
        return url.replace('"', "&quot;")
    return esc(url)


def nearest_store_html(
    nearest: NearestStore | None,
    retailer: str,
    *,
    live_price_url: str | None = None,
    strength_line: str | None = None,
) -> str:
    """Offline NEARBY card — same mint box design; no firm price claims."""
    lang = current_lang()
    box = (
        "margin:0.65rem 0 0;padding:0.7rem 0.75rem;background:#F9FAF8;"
        "border:1px solid #E5E7EB;border-radius:12px;box-sizing:border-box;width:100%;"
    )
    label_s = (
        "margin:0 0 0.28rem;font-size:0.7rem;font-weight:800;letter-spacing:0.04em;"
        "text-transform:uppercase;color:#059669;white-space:nowrap;display:block;"
    )
    strength_html = (
        f'<p class="nearest-meta" style="margin:0 0 0.35rem;font-size:0.72rem;color:#475569;'
        f'line-height:1.4;font-weight:600;display:block;">{esc(strength_line)}</p>'
        if (strength_line or "").strip()
        else ""
    )
    live_cta = teal_pill_cta_html(
        live_price_url or "",
        t("check_live_price_stock", lang),
    )
    if nearest is None:
        meta = t("location_need_gps", lang)
        return (
            f'<div class="nearest-box offline-track" style="{box}">'
            f'<p class="nearest-label" style="{label_s}">{esc(t("nearby", lang))}</p>'
            f"{strength_html}"
            f'<p class="nearest-meta" style="margin:0 0 0.45rem;font-size:0.72rem;color:#64748B;'
            f'line-height:1.4;display:block;">{esc(meta)}</p>'
            f"{live_cta}"
            "</div>"
        )
    drive = getattr(nearest, "drive_minutes", None) or max(1, int(round(nearest.distance_km / 28.0 * 60)))
    if lang == LANG_ZH:
        dist = (
            f"{nearest.distance_km:.1f} 公里 · 步行约 {nearest.walk_minutes} 分钟"
            f" · 驾车约 {drive} 分钟"
            if nearest.distance_km >= 0.1
            else f"不到 100 米 · 步行约 {nearest.walk_minutes} 分钟"
        )
    elif lang == LANG_KO:
        dist = (
            f"{nearest.distance_km:.1f} km · 도보 약 {nearest.walk_minutes}분"
            f" · 차량 약 {drive}분"
            if nearest.distance_km >= 0.1
            else f"100m 미만 · 도보 약 {nearest.walk_minutes}분"
        )
    else:
        dist = (
            f"{nearest.distance_km:.1f} km · ~{nearest.walk_minutes} min walk"
            f" · ~{drive} min drive"
            if nearest.distance_km >= 0.1
            else f"Under 100 m · ~{nearest.walk_minutes} min walk"
        )
    maps = teal_pill_cta_html(nearest.maps_url, t("maps_cta", lang)) if nearest.maps_url else ""
    maps_block = ('<div style="height:0.35rem;"></div>' + maps) if maps else ""
    return (
        f'<div class="nearest-box offline-track" style="{box}">'
        f'<p class="nearest-label" style="{label_s}">{esc(t("nearby", lang))}</p>'
        f'<p class="nearest-name" style="margin:0 0 0.18rem;font-size:0.84rem;font-weight:700;'
        f'color:#0F172A;line-height:1.35;display:block;">{esc(nearest.name)}</p>'
        f'<p class="nearest-meta" style="margin:0 0 0.12rem;font-size:0.72rem;color:#64748B;'
        f'line-height:1.4;display:block;">{esc(nearest.address)}</p>'
        f'<p class="nearest-meta" style="margin:0 0 0.35rem;font-size:0.72rem;color:#64748B;'
        f'line-height:1.4;display:block;">{esc(dist)}</p>'
        f"{strength_html}"
        f"{live_cta}"
        f"{maps_block}"
        "</div>"
    )


def _aud(amount: float) -> str:
    """KaTeX-safe money HTML. Insert into HTML directly — do NOT wrap with esc()."""
    return f"A&#36;{float(amount):.2f}"


def _aud_plain(amount: float) -> str:
    """Plain-text money for strings that will later pass through esc()."""
    return f"A${float(amount):.2f}"


def _product_unit_line(row: Recommendation, *, lang: str) -> str:
    """Human pack line like '30 tablets · 150mg' — no unit-price estimates."""
    bits: list[str] = []
    pack = pack_size_label(row)
    strength = html.unescape(str(getattr(row, "strength", None) or "")).strip()
    unit_count = getattr(row, "unit_count", None)
    if pack:
        bits.append(pack)
    elif unit_count:
        if lang == LANG_KO:
            bits.append(f"{int(unit_count)}정")
        elif lang == LANG_ZH:
            bits.append(f"{int(unit_count)} 粒")
        else:
            bits.append(f"{int(unit_count)} tablets")
    if strength and strength.lower() not in " ".join(bits).lower():
        bits.append(strength)
    return " · ".join(bits)


def render_deal_card(
    rank: int,
    row: Recommendation,
    nearest: NearestStore | None = None,
    nutrient_label: str | None = None,
) -> str:
    """Simple consumer card: pack info + Online vs In-store compare.

    Keeps mint/white chrome; no per-serve / estimated-savings copy.
    """
    from affiliates_config import affiliate_links_for_product, validate_outbound_affiliate
    from affiliate import build_affiliate_url
    from offer_integrity import (
        coerce_retailer_to_url,
        format_verified_date,
        is_price_verified,
        retailer_matches_product_url,
    )

    image_brands = st.session_state.get("_image_brand_index")
    image_skus = st.session_state.get("_image_sku_index")
    offline_url = getattr(row, "offline_product_url", None) or getattr(row, "product_url", None)
    store = coerce_retailer_to_url(
        getattr(row, "offline_retailer", None) or row.best_retailer,
        offline_url,
    ) or "Store"
    if offline_url and not retailer_matches_product_url(store, offline_url):
        store = coerce_retailer_to_url(None, offline_url) or "Store"
    photo = resolve_verified_image_url(
        product_id=row.product_id,
        brand=row.brand,
        product_name=row.product_name,
        image_url=row.image_url,
        product_url=offline_url,
        retailer=store,
        image_brands=image_brands,
        image_skus=image_skus,
    )
    if not photo:
        photo = retailer_packshot_from_product_url(offline_url)
    # Always show a loadable image — branded SVG packshot when CDN missing.
    using_placeholder = not (photo and has_real_product_image(photo))
    if using_placeholder:
        photo = bottle_uri_for(row)

    title = display_title(row)
    pack = pack_size_label(row)
    verified_flag = bool(getattr(row, "price_verified", False))
    verified_at = getattr(row, "price_verified_at", None)
    price_ok = verified_flag and is_price_verified(verified_at)
    lang = current_lang()
    unit_line = _product_unit_line(row, lang=lang) or pack or ""
    why = (row.reason or "").split(";")[0].strip()
    why = localize_reason(re.sub(r"\s+", " ", why), lang) if why else ""
    # Drop confusing "Best price for …" copy — cards already show Check live price.
    if why and re.search(r"(?i)best\s+price\s+for\b|当前最低价|현재 최저가", why):
        why = ""
    why = clip_copy(why, max_chars=72) if why else ""
    weekly = bool(getattr(row, "is_weekly_deal", False))
    badge = (
        "display:inline-flex;align-items:center;margin:0 0.4rem 0.35rem 0;padding:0.2rem 0.5rem;"
        "border-radius:7px;font-size:0.7rem;font-weight:750;white-space:nowrap;line-height:1.2;"
    )
    weekly_html = (
        f'<span class="weekly-deal" style="{badge}background:#ECFDF5;color:#0F766E;">'
        f'{esc(t("weekly_deal_badge", lang))}</span>'
        if weekly
        else ""
    )
    store_html = (
        f'<span class="store" style="{badge}background:#F1F5F9;color:#0B1220;">'
        f"{esc(store)}</span>"
    )

    # Price status — bottle-level only (never /serve or estimated savings).
    check_price = t("compare_check_price", lang)
    if price_ok:
        price_status = _aud(row.sale_price)
        price_note = t("price_verified_on", lang).format(
            date=format_verified_date(verified_at) or ""
        )
    else:
        price_status = esc(check_price)
        price_note = t("check_current_price", lang).format(retailer=store)

    # —— Online (approved affiliates only) ——
    online_links = affiliate_links_for_product(
        brand=row.brand or "",
        product_name=row.product_name or title,
    )
    online_btns: list[str] = []
    for link in online_links:
        ok, _partner = validate_outbound_affiliate(
            retailer_name=link["retailer_name"],
            url=link["product_url"],
        )
        if not ok:
            continue
        href = build_affiliate_url(link["product_url"])
        if not href:
            continue
        label = t("buy_at_partner", lang).format(retailer=link["retailer_name"])
        btn = teal_pill_cta_html(href, label)
        if btn:
            online_btns.append(btn)
    online_price_line = (
        f'<p style="margin:0 0 0.35rem;font-size:0.95rem;font-weight:750;color:#0B1220;">'
        f"{price_status if price_ok else esc(check_price)}</p>"
    )
    online_block = (
        '<div class="online-track compare-pane" style="margin:0;padding:0.65rem 0.7rem;'
        'background:#F0FDFA;border:1px solid #CCFBF1;border-radius:12px;'
        'display:flex;flex-direction:column;gap:0.3rem;width:100%;box-sizing:border-box;">'
        f'<p style="margin:0;font-size:0.7rem;font-weight:800;letter-spacing:0.04em;'
        f'text-transform:uppercase;color:#0F766E;">{esc(t("online_buy_label", lang))}</p>'
        f"{online_price_line}"
        + ("".join(online_btns) if online_btns else f'<p style="margin:0;font-size:0.75rem;color:#64748B;">{esc(check_price)}</p>')
        + (
            f'<p class="aff-note" style="margin:0.2rem 0 0;font-size:0.65rem;font-weight:600;'
            f'color:#6B7280;">{esc(t("affiliate_disclosure_short", lang).replace("afflilate", "affiliate"))}</p>'
            if online_btns
            else ""
        )
        + "</div>"
    )

    # —— In-store / Nearby ——
    live_btn = teal_pill_cta_html(offline_url or "", t("check_live_price_stock", lang))
    nearest_block = nearest_store_html(
        nearest,
        store,
        live_price_url=None,  # CTA already above — avoid duplicate button in NEARBY
        strength_line=None,
    )
    # Strip empty live CTA from nearest when we already show Check Live above.
    instore_price_line = (
        f'<p style="margin:0 0 0.35rem;font-size:0.95rem;font-weight:750;color:#0B1220;">'
        f"{price_status if price_ok else esc(check_price)}"
        f'<span style="display:block;margin-top:0.15rem;font-size:0.72rem;font-weight:600;'
        f'color:#64748B;">{esc(store)}</span></p>'
    )
    offline_block = (
        '<div class="offline-track compare-pane" style="margin:0;padding:0.65rem 0.7rem;'
        'background:#F9FAF8;border:1px solid #E5E7EB;border-radius:12px;'
        'display:flex;flex-direction:column;gap:0.3rem;width:100%;box-sizing:border-box;">'
        f'<p style="margin:0;font-size:0.7rem;font-weight:800;letter-spacing:0.04em;'
        f'text-transform:uppercase;color:#0F766E;">{esc(t("offline_guide_label", lang))}</p>'
        f"{instore_price_line}"
        f"{live_btn}"
        f"{nearest_block}"
        "</div>"
    )

    brand_label = clean_product_name(row.brand)
    brand_fallback = "VitaMatch"
    img_wrap = (
        "flex:0 0 168px;height:168px;min-height:168px;max-height:168px;width:100%;"
        "background-color:#F3FAF6;display:flex;align-items:center;justify-content:center;"
        "overflow:hidden;position:relative;padding:0.75rem;box-sizing:border-box;"
    )
    if using_placeholder:
        # HTML packshot is always visible — no letter-'S' CDN miss / SVG glyph.
        media = packshot_html_fallback(row, title)
    else:
        media = (
            f'<div class="deal-img-wrap" style="{img_wrap}">'
            f'<img class="deal-photo" src="{img_src_attr(photo)}" alt="{esc(title)}" '
            f'loading="lazy" decoding="async" style="display:block;width:100%;height:100%;'
            f'max-width:100%;max-height:100%;object-fit:contain;object-position:center;'
            f'position:relative;z-index:1;background:#F3FAF6;" '
            f'onerror="this.onerror=null;this.style.display=\'none\';'
            f"var s=this.nextElementSibling;if(s)s.style.display='flex';\" />"
            f'<div class="deal-img-fallback" style="display:none;position:absolute;inset:0;'
            f'align-items:center;justify-content:center;padding:0.65rem;box-sizing:border-box;">'
            f'<div class="packshot-face" style="width:100%;height:100%;border-radius:16px;'
            f"background:linear-gradient(165deg,#FFFFFF 0%,#ECFDF5 100%);border:1px solid #CCFBF1;"
            f'display:flex;flex-direction:column;align-items:center;justify-content:center;'
            f'text-align:center;padding:0.5rem;">'
            f'<div style="width:42px;height:64px;border-radius:12px 12px 16px 16px;'
            f'background:linear-gradient(180deg,#14B8A6,#0F766E);margin:0 0 0.35rem;"></div>'
            f'<p style="margin:0;font-size:0.78rem;font-weight:800;color:#0F766E;">'
            f"{esc(brand_label or brand_fallback)}</p>"
            f'<p style="margin:0.2rem 0 0;font-size:0.72rem;font-weight:650;color:#0B1220;">'
            f"{esc(title)}</p>"
            f"</div></div></div>"
        )
    nutrient_html = ""
    if (nutrient_label or "").strip():
        tag = nutrient_deal_tag_html(nutrient_label or "", lang=lang).replace(
            'class="nutrient-deal-tag"',
            'class="nutrient-deal-tag in-card"',
            1,
        )
        nutrient_html = (
            '<div class="deal-nutrient-top" style="padding:0.65rem 0.85rem 0;'
            'background:#FFFFFF;box-sizing:border-box;">'
            f"{tag}</div>"
        )
    pack_html = (
        f'<div class="deal-unit" style="display:block;margin:0.1rem 0 0;color:#0F766E;'
        f'font-size:0.8rem;font-weight:700;line-height:1.35;">{esc(unit_line)}</div>'
        if unit_line
        else ""
    )
    why_html = (
        f'<div class="deal-why" style="display:block;margin:0.15rem 0 0;color:#64748B;'
        f'font-size:0.8rem;line-height:1.4;font-weight:500;">{esc(why)}</div>'
        if why
        else ""
    )
    note_html = (
        f'<div class="deal-price-meta" style="display:block;margin:0.15rem 0 0;'
        f'color:#94A3B8;font-size:0.7rem;font-weight:600;">{esc(price_note)}</div>'
        if price_note and not price_ok
        else (
            f'<div class="deal-price-meta" style="display:block;margin:0.15rem 0 0;'
            f'color:#64748B;font-size:0.7rem;font-weight:600;">{esc(price_note)}</div>'
            if price_ok and price_note
            else ""
        )
    )
    return (
        '<article class="deal-card" style="background:#FFFFFF;border:1px solid rgba(15,23,42,0.07);'
        'border-radius:18px;overflow:hidden;display:flex;flex-direction:column;width:100%;'
        'box-sizing:border-box;box-shadow:0 8px 22px rgba(15,23,42,0.05);">'
        f"{nutrient_html}"
        f"{media}"
        '<div class="deal-body" style="padding:0.85rem 0.9rem 1rem;display:flex;'
        'flex-direction:column;gap:0.45rem;flex:1 1 auto;min-width:0;box-sizing:border-box;">'
        f'<div class="deal-badges" style="display:block;width:100%;margin:0;line-height:1.45;">'
        f"{store_html}{weekly_html}</div>"
        f'<div class="deal-brand" style="display:block;margin:0;color:#64748B;'
        f'font-size:0.7rem;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;'
        f'line-height:1.35;overflow-wrap:anywhere;">{esc(brand_label)}</div>'
        f'<div class="deal-title" style="display:block;margin:0;font-weight:750;'
        f'font-size:0.98rem;line-height:1.35;letter-spacing:-0.015em;color:#0B1220;'
        f'overflow-wrap:anywhere;word-break:keep-all;">{esc(title)}</div>'
        f"{pack_html}"
        f"{why_html}"
        f"{note_html}"
        '<div class="compare-grid" style="display:flex;flex-direction:column;gap:0.55rem;'
        'margin-top:0.25rem;width:100%;">'
        f"{online_block}"
        f"{offline_block}"
        "</div>"
        "</div></article>"
    )



def _apply_coords_to_session(
    lat: float,
    lng: float,
    *,
    source: str = "coords",
) -> None:
    """Update canonical location fields only (safe after widgets have rendered)."""
    loc = make_user_location_from_coords(lat, lng, source=source)
    # Never touch widget keys here — next run syncs them before instantiate.
    set_user_location(loc, sync_display=True, push_coord_widgets=True)


def _consume_gps_component_value(gps_value: Any) -> bool:
    """Apply a GPS component payload into session_state. Returns True if coords applied."""
    if not isinstance(gps_value, dict):
        return False
    gps_ts = gps_value.get("ts")
    if gps_ts == st.session_state.get("_last_gps_ts"):
        return False
    st.session_state._last_gps_ts = gps_ts
    if "lat" not in gps_value or "lng" not in gps_value:
        # Soft outcomes (denied / timeout / unavailable) — remember quietly, no errors.
        status = str(gps_value.get("status") or "")
        if status:
            st.session_state["_gps_last_status"] = status
        return False
    try:
        lat = float(gps_value["lat"])
        lng = float(gps_value["lng"])
    except (TypeError, ValueError):
        return False
    _apply_coords_to_session(lat, lng, source="gps")
    st.session_state["_gps_last_status"] = "ok"
    return True


def _consume_compress_component_value(value: Any, *, prefix: str = "scan") -> bool:
    """Store client-compressed JPEG (base64) in session. Returns True on new photo.

    Re-syncs when the component still returns a payload but session b64 was cleared
    (e.g. after unlock/remount), so Ready UI and Analyse stay aligned.
    Same b64 / same ts never counts as new — prevents a compress re-emit from
    calling st.rerun() and swallowing the Analyse button click in the same run.
    """
    if not isinstance(value, dict):
        return False
    b64 = value.get("b64")
    if not isinstance(b64, str) or len(b64) < 32:
        return False
    ts = value.get("ts")
    ts_key = f"_{prefix}_compress_ts"
    existing = st.session_state.get(f"{prefix}_compressed_b64")
    same_ts = ts is not None and ts == st.session_state.get(ts_key)
    same_b64 = isinstance(existing, str) and existing == b64
    # Same component emission (same ts) is never a "new" photo — even if session
    # bytes were cleared after a successful analyse. Prevents infinite re-analyse.
    if same_b64 or same_ts:
        if ts is not None:
            st.session_state[ts_key] = ts
        # Re-hydrate session bytes if they were dropped after analyse.
        if not (isinstance(existing, str) and len(existing) >= 32):
            st.session_state[f"{prefix}_compressed_b64"] = b64
            st.session_state[f"{prefix}_compressed_name"] = str(
                value.get("name") or "bottle.jpg"
            )
            st.session_state[f"{prefix}_compressed_mime"] = str(
                value.get("mime") or "image/jpeg"
            )
        return False
    st.session_state[ts_key] = ts
    st.session_state[f"{prefix}_compressed_b64"] = b64
    st.session_state[f"{prefix}_compressed_name"] = str(value.get("name") or "bottle.jpg")
    st.session_state[f"{prefix}_compressed_mime"] = str(value.get("mime") or "image/jpeg")
    st.session_state[f"{prefix}_compressed_meta"] = {
        "width": value.get("width"),
        "height": value.get("height"),
        "original_bytes": value.get("original_bytes"),
        "compressed_bytes": value.get("compressed_bytes"),
    }
    # New photo only — wipe prior scan outputs before the new shot can render.
    if prefix == "scan":
        _clear_bottle_scan_outputs()
        token = f"compress:{ts}:{value.get('compressed_bytes')}"
        st.session_state.scan_image_token = token
        sha = _sha256_b64(b64)
        st.session_state.scan_image_sha = sha
        st.session_state.scan_run_id = f"scan:{uuid.uuid4().hex}"
    elif prefix == "checkup":
        st.session_state.checkup_result = None
    return True


def _sync_checkup_compressed_from_capture(
    compressed: dict[str, Any] | None,
) -> str | None:
    """Ensure session JPEG matches compress-capture return (Ready ↔ Analyse)."""
    b64_session = st.session_state.get("checkup_compressed_b64")
    if isinstance(b64_session, str) and len(b64_session) >= 32:
        return b64_session
    if not isinstance(compressed, dict):
        return None
    b64 = compressed.get("b64")
    if not isinstance(b64, str) or len(b64) < 32:
        return None
    st.session_state["checkup_compressed_b64"] = b64
    st.session_state["checkup_compressed_name"] = str(
        compressed.get("name") or "checkup.jpg"
    )
    st.session_state["checkup_compressed_mime"] = str(
        compressed.get("mime") or "image/jpeg"
    )
    meta = st.session_state.get("checkup_compressed_meta")
    if not isinstance(meta, dict):
        st.session_state["checkup_compressed_meta"] = {
            "original_bytes": compressed.get("original_bytes"),
            "compressed_bytes": compressed.get("compressed_bytes"),
            "width": compressed.get("width"),
            "height": compressed.get("height"),
        }
    return b64


def _clear_checkup_analyze_locks() -> None:
    """Drop every checkup analyse lock / pending flag (never leave UI stuck)."""
    st.session_state["_checkup_analyzing"] = False
    for k in (
        "_checkup_analyze_run",
        "_checkup_analyze_show_loading",
        "_checkup_analyze_pending",
        "_checkup_analyze_click",
    ):
        st.session_state.pop(k, None)


def _clear_scan_flow_locks(*, keep_photo: bool = False) -> None:
    """Unlock bottle-scan UI after success, failure, Back, or Start Over."""
    st.session_state["_scan_analyzing"] = False
    for k in (
        "_scan_analyze_pending",
        "_scan_analyze_click",
        "_scan_ui_locked",
    ):
        st.session_state.pop(k, None)
    if not keep_photo:
        for k in (
            "scan_compressed_b64",
            "scan_compressed_name",
            "scan_compressed_mime",
            "scan_compressed_meta",
            "_scan_compress_ts",
        ):
            st.session_state.pop(k, None)


def _sha256_b64(b64: str) -> str:
    try:
        raw = base64.b64decode(b64)
    except Exception:  # noqa: BLE001
        raw = (b64 or "").encode("utf-8", errors="ignore")
    return hashlib.sha256(raw or b"").hexdigest()


def _clear_bottle_scan_outputs() -> None:
    """Drop sticky bottle-scan outputs so a new photo cannot reuse the last SKU."""
    st.session_state.scan_result = None
    st.session_state.matched_sku = None
    st.session_state.demo_result = None
    st.session_state.scan_inline_result = False
    st.session_state.scan_status_note = ""
    st.session_state.scan_status_kind = ""
    st.session_state.scan_demo_reason = ""
    st.session_state.scan_catalog_miss = False
    st.session_state.scan_result_run_id = ""
    st.session_state.scan_result_sha = ""
    st.session_state.scan_match_candidates = []
    st.session_state.scan_needs_pick = False
    st.session_state.pop("_scan_analyzed_fp", None)
    st.session_state.pop("scan_photo_fresh", None)
    st.session_state.pop("_scan_status_banner_drawn", None)
    st.session_state.pop("_scan_attempted", None)
    st.session_state.pop("_scan_just_submitted", None)
    st.session_state.pop("scan_pipeline_stage", None)


def _stamp_scan_binding(*, kind: str = "photo") -> None:
    """Bind the current result to this upload SHA and scan_run_id."""
    sha = str(st.session_state.get("scan_image_sha") or "")
    if not sha:
        b64 = st.session_state.get("scan_compressed_b64")
        if isinstance(b64, str) and len(b64) >= 32:
            sha = _sha256_b64(b64)
            st.session_state.scan_image_sha = sha
    run_id = str(st.session_state.get("scan_run_id") or "")
    if not run_id or kind in {"search", "demo"}:
        run_id = f"{kind}:{uuid.uuid4().hex}"
        st.session_state.scan_run_id = run_id
    st.session_state.scan_result_sha = sha
    st.session_state.scan_result_run_id = run_id


def _scan_result_matches_current_upload() -> bool:
    """Render only when the stored result belongs to the current photo + run."""
    result = st.session_state.get("scan_result")
    if result is None:
        return False
    run_id = str(st.session_state.get("scan_run_id") or "")
    result_run = str(st.session_state.get("scan_result_run_id") or "")
    if not run_id or not result_run or run_id != result_run:
        return False
    b64 = st.session_state.get("scan_compressed_b64")
    current_sha = str(st.session_state.get("scan_image_sha") or "")
    if isinstance(b64, str) and len(b64) >= 32:
        live_sha = _sha256_b64(b64)
        if current_sha and current_sha != live_sha:
            return False
        result_sha = str(st.session_state.get("scan_result_sha") or "")
        if result_sha and result_sha != live_sha:
            return False
        if current_sha and result_sha and current_sha != result_sha:
            return False
    return True


def _reset_scan_session(*, full: bool = False) -> None:
    """Clear inline scan result so Back / Start Over always recover the UI."""
    _clear_bottle_scan_outputs()
    if full:
        st.session_state.scan_query = ""
        st.session_state.scan_run_id = ""
        st.session_state.scan_image_sha = ""
        _clear_scan_flow_locks(keep_photo=False)
    else:
        _clear_scan_flow_locks(keep_photo=True)


def _checkup_has_analyze_input(pdf_file: Any = None) -> bool:
    """True when session JPEG or a PDF upload is ready for Vision."""
    b64 = st.session_state.get("checkup_compressed_b64")
    if isinstance(b64, str) and len(b64) >= 32:
        return True
    return pdf_file is not None


def _checkup_soft_fallback_result(*, lang: str, filename: str = ""):
    """Always-usable checkup card — nutrients follow filename cues, not fixed Omega-3."""
    from checkup_scan import build_dynamic_soft_result

    return build_dynamic_soft_result(filename=filename or "", lang=lang)


def _persist_checkup_result(result, *, status: str, lang: str, source_kind: str) -> None:
    """Write checkup result to session and mark input analysed (sticky across reruns)."""
    st.session_state.checkup_result = result.to_session_dict()
    # Fresh analysis → reset chip selection to THIS result's nutrients (no sticky Omega-3).
    suggested = [
        str(n).strip()
        for n in (result.suggested_nutrients or [])
        if str(n).strip()
    ]
    st.session_state.checkup_selected_nutrients = list(suggested)
    for key in list(st.session_state.keys()):
        ks = str(key)
        if ks.endswith("_nutrient_pick") or "_nutrient_pick_chip_" in ks:
            st.session_state.pop(key, None)
    st.session_state.pop("_checkup_result_fp", None)
    st.session_state.checkup_show_deals = True
    st.session_state.pop("_checkup_analyze_err", None)
    log_funnel_event(
        "checkup_analyze",
        source=result.source,
        status=status,
        lang=lang,
        discarded=True,
        input_kind=source_kind,
    )
    if status == "partial" or str(result.source) in {"partial", "heuristic", "sample"}:
        st.session_state["_checkup_analyze_partial"] = True
        st.session_state.pop("_checkup_analyze_ok", None)
    else:
        st.session_state.pop("_checkup_analyze_partial", None)
        st.session_state["_checkup_analyze_ok"] = (
            "cache" if status == "cache_hit" else "ok"
        )


def _execute_checkup_analyse(
    *,
    lang: str,
    pdf_file: Any = None,
) -> None:
    """Sync checkup analyse — always ends with checkup_result (never stuck pending)."""
    from checkup_scan import analyze_checkup_upload

    # Never honour a leftover lock from a timed-out prior run.
    _clear_checkup_analyze_locks()
    st.session_state.pop("checkup_photo_fresh", None)

    raw: bytes | None = None
    mime = "image/jpeg"
    fname = ""
    status = "empty"
    result = None
    source_kind = "upload"
    try:
        with st.spinner(t("checkup_analyzing", lang)):
            b64 = st.session_state.get("checkup_compressed_b64")
            if isinstance(b64, str) and len(b64) >= 32:
                source_kind = "compress"
                fname = str(
                    st.session_state.get("checkup_compressed_name") or "checkup.jpg"
                )
                mime = str(
                    st.session_state.get("checkup_compressed_mime") or "image/jpeg"
                )
                try:
                    raw = base64.b64decode(b64)
                except Exception:  # noqa: BLE001
                    raw = b""
            elif pdf_file is not None:
                source_kind = "pdf"
                fname = getattr(pdf_file, "name", "") or "report.pdf"
                mime = getattr(pdf_file, "type", None) or "application/pdf"
                try:
                    raw = pdf_file.getvalue()
                except Exception:  # noqa: BLE001
                    raw = b""
            if raw:
                cache = st.session_state.get("checkup_vision_cache")
                if not isinstance(cache, dict):
                    cache = {}
                try:
                    result, status, cache = analyze_checkup_upload(
                        raw,
                        mime=mime,
                        lang=lang,
                        filename=fname,
                        session_cache=cache,
                    )
                    st.session_state.checkup_vision_cache = cache
                except Exception as exc:  # noqa: BLE001
                    import logging

                    logging.getLogger("checkup_ui").exception(
                        "checkup analyze crashed: %s", exc
                    )
                    result = None
                    status = "vision_error"
            else:
                status = "empty"
    finally:
        raw = None
        _clear_checkup_analyze_locks()

    if result is None:
        result = _checkup_soft_fallback_result(lang=lang, filename=fname)
        status = "partial"

    # Zero-Retention: drop JPEG/PDF bytes but KEEP compress ts so the component
    # re-emit of the same shot is not treated as a new photo (no analyse loop).
    for k in (
        "checkup_compressed_b64",
        "checkup_compressed_name",
        "checkup_compressed_mime",
        "checkup_compressed_meta",
    ):
        st.session_state.pop(k, None)

    if result is not None:
        _persist_checkup_result(
            result, status=status, lang=lang, source_kind=source_kind
        )
    # Sticky fingerprint — auto-trigger only fires again on a truly new ts/photo.
    ts = st.session_state.get("_checkup_compress_ts")
    st.session_state["_checkup_analyzed_fp"] = (
        f"done:{ts}:{source_kind}:{fname}:{status}"
    )
    st.session_state.pop("checkup_photo_fresh", None)
    # No st.rerun() — caller continues into result render in the same run.


def _scan_photo_fingerprint() -> str:
    """Stable id for the current bottle JPEG so auto-analyse runs once per shot."""
    b64 = st.session_state.get("scan_compressed_b64")
    ts = st.session_state.get("_scan_compress_ts")
    if not isinstance(b64, str) or len(b64) < 32:
        return ""
    return f"{ts}:{len(b64)}:{b64[:24]}:{b64[-24:]}"


def _checkup_input_fingerprint(pdf_file: Any = None) -> str:
    b64 = st.session_state.get("checkup_compressed_b64")
    ts = st.session_state.get("_checkup_compress_ts")
    if isinstance(b64, str) and len(b64) >= 32:
        return f"img:{ts}:{len(b64)}:{b64[:24]}:{b64[-24:]}"
    if pdf_file is not None:
        name = str(getattr(pdf_file, "name", "") or "report.pdf")
        try:
            size = len(pdf_file.getvalue())
        except Exception:  # noqa: BLE001
            size = 0
        return f"pdf:{name}:{size}"
    return ""


def _scan_stage_html(lang: str, active: str) -> str:
    order = ("ocr", "catalog", "routine")
    labels = {
        "ocr": t("scan_stage_ocr", lang),
        "catalog": t("scan_stage_catalog", lang),
        "routine": t("scan_stage_routine", lang),
    }
    bits: list[str] = []
    reached = True
    for key in order:
        cls = "stg on" if reached else "stg"
        bits.append(f'<span class="{cls}">{esc(labels[key])}</span>')
        if key == active:
            reached = False
        if key != "routine":
            bits.append("<span>→</span>")
    return f'<div class="scan-pipeline-stages">{"".join(bits)}</div>'


def _execute_bottle_analyse(
    *,
    lang: str,
    compressed: dict[str, Any] | None = None,
) -> None:
    """Sync bottle analyse — writes only a result bound to this photo SHA + run id."""
    from scan_bottle import scan_from_free_text

    # Ignore leftover locks from a timed-out prior run.
    _clear_scan_flow_locks(keep_photo=True)
    st.session_state.pop("scan_photo_fresh", None)
    st.session_state.scan_needs_pick = False
    st.session_state.scan_match_candidates = []
    st.session_state.scan_catalog_miss = False
    st.session_state["_scan_fast_catalog"] = False
    if not st.session_state.get("scan_run_id"):
        st.session_state.scan_run_id = f"scan:{uuid.uuid4().hex}"

    has_key = vision_keys_present()
    b64 = None
    mime = "image/jpeg"
    filename_hint = ""
    if isinstance(compressed, dict) and isinstance(compressed.get("b64"), str):
        b64 = compressed.get("b64")
        mime = str(compressed.get("mime") or "image/jpeg")
        filename_hint = str(compressed.get("name") or "")
    if not isinstance(b64, str) or len(b64) < 32:
        b64 = st.session_state.get("scan_compressed_b64")
        mime = str(st.session_state.get("scan_compressed_mime") or "image/jpeg")
        filename_hint = str(st.session_state.get("scan_compressed_name") or "")

    fp = _scan_photo_fingerprint()
    result = None
    stage_slot = st.empty()
    preview_slot = st.empty()

    def _paint_stage(active: str) -> None:
        st.session_state.scan_pipeline_stage = active
        stage_slot.markdown(_scan_stage_html(lang, active), unsafe_allow_html=True)

    try:
        if isinstance(b64, str) and len(b64) >= 32:
            try:
                raw = base64.b64decode(b64)
            except Exception:  # noqa: BLE001
                raw = b""
            from scan_fast_path import compress_image_for_scan

            t_upload = time.perf_counter()
            try:
                raw = compress_image_for_scan(raw, max_side=1600, quality=86) or raw
            except Exception:  # noqa: BLE001
                pass
            # Bind to the uploaded session JPEG, not a later server re-encode.
            if isinstance(b64, str) and len(b64) >= 32:
                st.session_state.scan_image_sha = _sha256_b64(b64)
            st.session_state["_scan_upload_ms"] = (time.perf_counter() - t_upload) * 1000.0
            _paint_stage("ocr")
            # Catalog-first only when the filename itself names a product — never bottle.jpg.
            hint_q = re.sub(r"[_\-.]+", " ", filename_hint or "").strip()
            fast = None
            generic_hint = hint_q.lower() in {
                "",
                "bottle",
                "bottle jpg",
                "image",
                "image jpg",
                "photo",
                "img",
            } or hint_q.lower().startswith("img ")
            if len(hint_q) >= 3 and not generic_hint:
                try:
                    fast = search_catalog_scan(hint_q, allow_free_text=False)
                except Exception:  # noqa: BLE001
                    fast = None
            if fast is not None:
                from scan_fast_path import label_agrees_with_sku

                fast_row = {
                    "brand": getattr(fast, "brand", ""),
                    "product_name": getattr(fast, "product_name", ""),
                    "main_ingredient": getattr(fast, "main_ingredient", ""),
                    "title": getattr(fast, "product_name", ""),
                }
                if not label_agrees_with_sku(hint_q, fast_row):
                    fast = None
            if fast is not None:
                _persist_scan(fast)
                st.session_state["_scan_fast_catalog"] = True
                st.session_state.scan_inline_result = True
                st.session_state.scan_status_kind = "search"
                st.session_state.scan_status_note = t("scan_stage_fast_catalog", lang)
                _paint_stage("catalog")
                preview_slot.caption(
                    f"{fast.brand} · {fast.product_name} · {fast.main_ingredient}"
                )
            with timed("scan_vision_analyze", detail=f"vision={has_key}"):
                try:
                    result = analyze_upload_or_fallback(
                        raw,
                        mime=mime,
                        session_id=ensure_anon_session_id(),
                        use_vision=has_key,
                        filename_hint=filename_hint,
                        lang=lang,
                        on_stage=_paint_stage,
                    )
                except Exception:  # noqa: BLE001
                    result = None
            _paint_stage("routine")
            preview_slot.empty()
    finally:
        _clear_scan_flow_locks(keep_photo=True)
        stage_slot.empty()

    busy_kinds = {
        "auth_error",
        "quota_error",
        "http_error",
        "network_error",
        "sdk_error",
        "error",
        "no_key",
        "fallback",
        "timeout",
        "parse_error",
    }
    timeout_kinds = {
        "timeout",
        "quota_error",
        "http_error",
        "network_error",
        "auth_error",
        "sdk_error",
        "parse_error",
        "no_key",
        "fallback",
    }
    prior = scan_from_session(st.session_state.get("scan_result"))
    had_fast = bool(st.session_state.pop("_scan_fast_catalog", False))
    if result is None or getattr(result, "scan", None) is None:
        if had_fast and prior is not None:
            _persist_scan(prior)
            st.session_state.scan_status_kind = "search"
            st.session_state.scan_status_note = t("scan_stage_fast_catalog", lang)
        else:
            hint = re.sub(r"[_\-.]+", " ", filename_hint or "").strip()
            fb = scan_from_free_text(hint if hint and hint.lower() not in {"bottle jpg", "bottle", "image jpg"} else "Supplement", source="partial")
            _persist_scan(fb)
            st.session_state.scan_status_kind = "partial"
            st.session_state.scan_catalog_miss = True
        st.session_state.scan_inline_result = True
        # Fallback result is on screen — do NOT sticky-set scan_partial_note
        # (banner only fires on just_submitted + zero results).
        if not st.session_state.get("scan_status_note"):
            st.session_state.scan_status_note = ""
        st.session_state.scan_demo_reason = ""
    else:
        keep_fast = bool(had_fast and prior is not None and result.status in timeout_kinds)
        if keep_fast:
            _persist_scan(prior)
            st.session_state.scan_status_kind = "search"
            st.session_state.scan_status_note = t("scan_stage_fast_catalog", lang)
        else:
            _persist_scan(result.scan)
            st.session_state.scan_status_kind = result.status
            miss = bool(getattr(result, "catalog_miss", False)) and not bool(
                getattr(result.scan, "catalog_locked", False)
            )
            st.session_state.scan_catalog_miss = miss
            if miss:
                st.session_state.scan_status_kind = "partial"
                st.session_state.scan_status_note = ""
            elif result.status in {"vision", "cache", "search"}:
                st.session_state.scan_status_note = result.message(lang)
            elif result.status == "partial" or result.status in busy_kinds:
                st.session_state.scan_status_kind = "partial"
                st.session_state.scan_status_note = ""
            else:
                st.session_state.scan_status_note = result.message(lang)
        st.session_state.scan_inline_result = True
        st.session_state.scan_demo_reason = ""
        cands = list(getattr(result, "candidates", None) or [])
        st.session_state.scan_match_candidates = cands
        st.session_state.scan_needs_pick = bool(getattr(result, "needs_pick", False)) and len(
            cands
        ) >= 2

    st.session_state["_scan_analyzed_fp"] = fp or f"done:{filename_hint or 'bottle'}"
    st.session_state["_scan_attempted"] = True
    st.session_state["_scan_just_submitted"] = True
    st.session_state.pop("scan_photo_fresh", None)
    st.session_state.pop("_scan_status_banner_drawn", None)
    # If a usable scan exists, never keep the soft-miss sticky note around.
    if st.session_state.get("scan_result") is not None:
        note = str(st.session_state.get("scan_status_note") or "").strip()
        if note == t("scan_partial_note", lang):
            st.session_state.scan_status_note = ""
    # No st.rerun() — caller renders results in the same run.


def render_compress_capture(
    *,
    key: str,
    prefix: str = "scan",
    mode: str = "bottle",
    jpeg_quality: float | None = None,
    guide_hint: str | None = None,
) -> dict[str, Any] | None:
    """Client JPEG compress before Streamlit upload.

    Bottle: long edge ≤1600px · JPEG q≈0.86 (AUST L / small label type).
    Checkup: long edge ≤1280px · JPEG q≈0.82.
    """
    lang = current_lang()
    is_checkup = mode == "checkup"
    q = (
        float(jpeg_quality)
        if isinstance(jpeg_quality, (int, float))
        else (0.82 if is_checkup else 0.86)
    )
    edge = 1280 if is_checkup else 1600
    payload = _compress_photo_component(
        camera_label=t("compress_camera", lang),
        gallery_label=t("compress_gallery", lang),
        guide_hint=guide_hint or t(
            "compress_guide_checkup" if is_checkup else "compress_guide",
            lang,
        ),
        compressing=t("compress_progress", lang),
        ready=t("compress_ready", lang),
        error=t("compress_error", lang),
        mode=mode,
        max_edge=edge,
        jpeg_quality=q,
        key=key,
        default=None,
    )
    # Persist new JPEG into session. Mark photo_fresh so callers can auto-analyse
    # in THIS run (no extra confirm click / pending state).
    if _consume_compress_component_value(payload, prefix=prefix):
        st.session_state[f"{prefix}_photo_fresh"] = True
        # Clear prior "already analysed" fingerprint so the new shot always runs.
        st.session_state.pop(f"_{prefix}_analyzed_fp", None)
    b64 = st.session_state.get(f"{prefix}_compressed_b64")
    if not isinstance(b64, str) or not b64:
        render_inapp_browser_banner(lang)
        return None
    # Ready line lives once in the compress component status — do not repeat it here.
    if st.button(t("compress_clear", lang), key=f"{prefix}_compress_clear", use_container_width=True):
        for k in (
            f"{prefix}_compressed_b64",
            f"{prefix}_compressed_name",
            f"{prefix}_compressed_mime",
            f"{prefix}_compressed_meta",
            f"_{prefix}_compress_ts",
        ):
            st.session_state.pop(k, None)
        if prefix == "scan":
            _clear_bottle_scan_outputs()
            st.session_state.scan_run_id = ""
            st.session_state.scan_image_sha = ""
        st.rerun()
    render_inapp_browser_banner(lang)
    return {
        "b64": b64,
        "name": st.session_state.get(f"{prefix}_compressed_name") or "bottle.jpg",
        "mime": st.session_state.get(f"{prefix}_compressed_mime") or "image/jpeg",
    }


def maybe_auto_geolocate() -> None:
    """On first visit with empty user_location, request browser GPS once (sessionStorage-gated)."""
    if current_user_location().has_coords:
        return
    lang = current_lang()
    # Height-0 iframe: still runs getCurrentPosition so the browser prompt can appear
    # immediately after page load without cluttering the UI.
    gps_value = _gps_detect_component(
        label=t("location_use_gps", lang),
        waiting=t("location_gps_waiting", lang),
        denied="",
        timeout="",
        unavailable="",
        auto_request=True,
        show_button=False,
        quiet=True,
        key="auto_gps_boot",
        default=None,
    )
    if _consume_gps_component_value(gps_value):
        st.rerun()


def render_location_panel(*, key_prefix: str = "rec") -> UserLocation:
    """Suburb/postcode + one-tap GPS; advanced lat/lng tucked away."""
    # Guard: location widgets use fixed keys — never instantiate twice in one run.
    if st.session_state.get("_loc_panel_rendered"):
        return current_user_location()
    st.session_state._loc_panel_rendered = True

    lang = current_lang()

    st.markdown(
        '<div class="location-panel">'
        f'<p class="vm-kicker">{esc(t("nearby", lang))}</p>'
        f"<h3>{esc(t('nearest_title', lang))}</h3>"
        f"<p>{esc(clip_copy(t('nearest_blurb', lang), max_chars=88))}</p>"
        "</div>",
        unsafe_allow_html=True,
    )

    choose_label = t("location_choose", lang)
    custom_label = t("location_quick_custom", lang)
    preset_options = [LOCATION_CHOOSE_KEY, *QUICK_SUBURBS, LOCATION_CUSTOM_KEY]

    def _format_preset(code: str) -> str:
        if code == LOCATION_CHOOSE_KEY:
            return choose_label
        if code == LOCATION_CUSTOM_KEY:
            return custom_label
        return code

    current = current_user_location()
    if "location_preset" not in st.session_state:
        if current.label in QUICK_SUBURBS:
            st.session_state.location_preset = current.label
        elif current.has_coords or current.label:
            st.session_state.location_preset = LOCATION_CUSTOM_KEY
        else:
            st.session_state.location_preset = LOCATION_CHOOSE_KEY
    if "location_text" not in st.session_state:
        st.session_state.location_text = current.label or ""

    def _on_preset_change() -> None:
        # Callback runs before widgets re-instantiate — write canonical keys only.
        picked = st.session_state.get(_LOC_PRESET_WIDGET)
        if not picked or picked == LOCATION_CHOOSE_KEY:
            set_user_location(empty_user_location(), sync_display=True)
            return
        if picked == LOCATION_CUSTOM_KEY:
            # Keep whatever is in the search box; don't clear user_location here.
            st.session_state.location_preset = LOCATION_CUSTOM_KEY
            return
        loc = make_user_location_from_text(picked, source="preset")
        set_user_location(loc, sync_display=True)

    def _on_text_change() -> None:
        typed = (st.session_state.get(_LOC_TEXT_WIDGET) or "").strip()
        if not typed:
            set_user_location(empty_user_location(), sync_display=True)
            return
        loc = make_user_location_from_text(typed, source="typed")
        set_user_location(loc, sync_display=True)

    # Push canonical → widget keys *before* any location widgets instantiate.
    _sync_location_widgets_from_canonical()

    # Suburb controls stay primary — usable even if GPS is denied.
    p1, p2 = st.columns([1.25, 1.75])
    with p1:
        st.selectbox(
            t("location_quick", lang),
            options=preset_options,
            format_func=_format_preset,
            key=_LOC_PRESET_WIDGET,
            on_change=_on_preset_change,
        )
    with p2:
        st.text_input(
            t("location_label", lang),
            key=_LOC_TEXT_WIDGET,
            placeholder=t("location_placeholder", lang),
            on_change=_on_text_change,
        )

    # Keep user_location aligned every rerun (covers first paint + non-callback paths).
    preset = st.session_state.get("location_preset")
    typed = (st.session_state.get("location_text") or "").strip()
    widget_typed = (st.session_state.get(_LOC_TEXT_WIDGET) or "").strip()
    widget_preset = st.session_state.get(_LOC_PRESET_WIDGET)
    if widget_typed != typed:
        typed = widget_typed
        st.session_state.location_text = typed
    if widget_preset and widget_preset != preset:
        preset = widget_preset
        st.session_state.location_preset = preset

    prev = current_user_location()
    # Do not re-parse GPS/manual coord labels through suburb geocoding — that
    # would wipe a successful fix ("-37.81, 144.96" is not a suburb name).
    keep_coord_fix = (
        prev.source in {"gps", "coords"}
        and prev.has_coords
        and (not typed or typed == prev.label)
        and preset in {LOCATION_CHOOSE_KEY, LOCATION_CUSTOM_KEY, prev.label}
    )
    if keep_coord_fix:
        pass
    elif preset and preset not in {LOCATION_CHOOSE_KEY, LOCATION_CUSTOM_KEY}:
        set_user_location(
            make_user_location_from_text(preset, source="preset"),
            sync_display=False,
        )
        if not st.session_state.get("location_text"):
            st.session_state.location_text = preset
    elif typed:
        set_user_location(
            make_user_location_from_text(typed, source="typed"),
            sync_display=False,
        )

    # Always-visible one-tap GPS (manual retry). Quiet on deny — no red errors.
    gps_value = _gps_detect_component(
        label=t("location_use_gps", lang),
        waiting=t("location_gps_waiting", lang),
        denied="",
        timeout="",
        unavailable="",
        auto_request=False,
        show_button=True,
        quiet=True,
        key=f"{key_prefix}_gps_manual",
        default=None,
    )
    if _consume_gps_component_value(gps_value):
        st.rerun()

    origin = current_user_location()
    if origin.has_coords:
        place = _friendly_location_label(origin, lang)
        st.markdown(
            f'<div class="loc-status">'
            f'<span class="loc-pill" style="display:inline-flex;align-items:center;'
            f'padding:0.4rem 0.85rem;border-radius:999px;background:#ECFDF5;color:#065F46;'
            f'border:1px solid #A7F3D0;font-size:0.8rem;font-weight:700;">'
            f"📍 {esc(place)}</span></div>",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f'<div class="loc-status">'
            f'<span class="loc-pill muted">{esc(clip_copy(t("location_need_fix", lang), max_chars=64))}</span>'
            f"</div>",
            unsafe_allow_html=True,
        )

    # Keep lat/lng session keys in sync for GPS — no Advanced coordinates UI.
    st.session_state[_LOC_LAT_WIDGET] = float(st.session_state.get("coord_lat") or 0.0)
    st.session_state[_LOC_LNG_WIDGET] = float(st.session_state.get("coord_lng") or 0.0)

    return origin


def log_funnel_event(name: str, **meta: Any) -> None:
    """Record an anonymous in-session funnel event + counter for conversion analysis."""
    events, counts = append_session_event(
        st.session_state.get("funnel_events"),
        name=name,
        meta=meta or None,
        counters=st.session_state.get("funnel_counts"),
    )
    st.session_state.funnel_events = events
    st.session_state.funnel_counts = counts


def render_tracked_deal_button(
    row: Recommendation,
    *,
    flow_type: str,
    key: str,
    label: str | None = None,
    button_type: str = "primary",
) -> None:
    """Optional Streamlit CTA for offline live-price check (click-logged).

    Prefer in-card online/offline HTML CTAs on Deals. This helper remains for
    checkup/scan flows that still mount a Streamlit button under the card.
    """
    from offer_integrity import is_price_verified

    lang = current_lang()
    meta = deal_link_meta(row)
    # Prefer locked offline product URL for local stock/price checks.
    offline = getattr(row, "offline_product_url", None) or meta.get("product_url")
    url = resolve_deal_url(offline, None)
    if not url:
        st.caption(t("link_unavailable", lang))
        return
    btn_label = label or t("check_live_price_stock", lang)
    open_key = f"aff_open_{key}"
    open_url = st.session_state.get(open_key)
    store = (
        getattr(row, "offline_retailer", None)
        or meta.get("retailer")
        or "Store"
    )
    price_ok = bool(getattr(row, "price_verified", False)) and is_price_verified(
        getattr(row, "price_verified_at", None)
    )

    def _record_click() -> None:
        log_click(
            product_name=str(meta["product_name"]),
            retailer=store,
            sale_price=meta.get("sale_price") if price_ok else None,
            flow_type=flow_type,
            session_id=ensure_anon_session_id(),
        )
        log_funnel_event(
            "offline_live_price_click",
            flow_type=flow_type,
            product_id=getattr(row, "product_id", "") or "",
            product_name=str(meta["product_name"]),
            retailer=store or "",
            sale_price=meta.get("sale_price") if price_ok else None,
        )
        st.session_state[open_key] = url

    if open_url:
        if price_ok:
            note = t("affiliate_note_verified", lang).format(
                date=getattr(row, "price_verified_at", "") or ""
            )
        else:
            note = t("check_current_price", lang).format(retailer=store)
        st.markdown(
            f"{teal_pill_cta_html(open_url, btn_label)}"
            f'<p class="aff-note">{esc(note)}</p>',
            unsafe_allow_html=True,
        )
        return

    tap_label = cta_arrow_label(btn_label)
    btn_kind = "secondary" if button_type == "secondary" else "primary"
    if st.button(tap_label, key=key, use_container_width=True, type=btn_kind, on_click=_record_click):
        pass


def render_recommend_step() -> None:
    lang = current_lang()
    st.session_state.deal_flow_type = "guide"
    type_bot_message(f"step3_intro_{lang}", t("step3_intro", lang))

    if not db_ready():
        st.markdown(
            f'<div class="empty">{esc(t("empty_db", lang))}</div>',
            unsafe_allow_html=True,
        )
        if st.button(t("back_solution", lang)):
            st.session_state.flow_step = 2
            st.rerun()
        return

    origin = render_location_panel(key_prefix="rec")

    f1, f2, f3 = st.columns([1.1, 1.1, 1])
    with f1:
        retailer = st.selectbox(
            t("retailer_filter", lang),
            options=["All", "Chemist Warehouse", "Coles", "Woolworths"],
            index=["All", "Chemist Warehouse", "Coles", "Woolworths"].index(
                st.session_state.result_retailer
            )
            if st.session_state.result_retailer
            in ["All", "Chemist Warehouse", "Coles", "Woolworths"]
            else 0,
        )
        st.session_state.result_retailer = retailer
    with f2:
        budget = st.slider(
            t("max_budget", lang),
            min_value=5,
            max_value=120,
            value=int(st.session_state.result_budget),
            step=5,
        )
        st.session_state.result_budget = budget
    with f3:
        limit = st.selectbox(t("show_top", lang), options=[6, 9, 12, 15], index=1)

    selected_names = list(st.session_state.selected_nutrients)
    prefer = nutrient_queries(selected_names)
    retailer_filter = None if retailer == "All" else retailer

    per_nutrient: list[tuple[str, Recommendation]] = []
    rows: list[Recommendation] = []
    catalog: list[dict[str, Any]] = []
    try:
        with timed("recommend_load_catalog"):
            catalog = get_cached_catalog()
            warm_image_indexes()
        with timed(
            "recommend_rank_deals",
            detail=f"nutrients={len(selected_names)} limit={limit}",
        ):
            per_nutrient, rows = recommend_for_selected_nutrients(
                prefer or selected_names,
                nutrient_labels=selected_names,
                max_price=float(budget),
                retailer=retailer_filter,
                limit=int(limit),
                catalog=catalog,
                user_location=origin.as_dict(),
            )
    except Exception as exc:  # noqa: BLE001
        st.warning(
            t("empty_deals", lang)
            + f" ({type(exc).__name__})"
        )

    def _render_deal_grid(
        deal_rows: list[Recommendation],
        *,
        key_prefix: str,
        nutrient_labels: list[str] | None = None,
    ) -> None:
        # Single full-width column — avoids cramped 2-up glue on phones.
        labels = nutrient_labels or [""] * len(deal_rows)
        for idx, row in enumerate(deal_rows):
            rank = idx + 1
            nlabel = labels[idx] if idx < len(labels) else ""
            # Live coords only — never reuse a stale interstate attachment.
            nearest = (
                find_nearest_store(row.best_retailer or "Store", origin)
                if origin.has_coords
                else None
            )
            try:
                st.markdown(
                    '<div class="deals-flow-mark" aria-hidden="true"></div>'
                    + render_deal_card(
                        rank,
                        row,
                        nearest=nearest,
                        nutrient_label=nlabel or None,
                    ),
                    unsafe_allow_html=True,
                )
                # Outbound CTAs live inside the card (online affiliates + offline
                # Check Live Price). Avoid a second overlapping View Lowest Price.
            except Exception:
                st.info(f"{row.brand} · {row.product_name}")

    # Rule-based core fallback so the results page is never an empty shell.
    if not rows and not per_nutrient:
        from stack_engine import build_stack_plan

        stack = build_stack_plan(
            selected_names or prefer,
            catalog=catalog or None,
            max_items=3,
            max_price=float(budget),
        )
        per_nutrient = list(stack.items)
        rows = [rec for _, rec in stack.items]
        # Always positive AU picks header — never "No exact match / core fallbacks".
        st.markdown(
            f'<p class="scan-meta" style="font-weight:750;color:#0F766E;">'
            f'{esc(t("checkup_stack_picks_header", lang))}</p>',
            unsafe_allow_html=True,
        )

    if not rows and not per_nutrient:
        st.markdown(
            f'<div class="empty">{esc(t("empty_deals", lang))}</div>',
            unsafe_allow_html=True,
        )
    else:
        # One flow: Your matches (Online vs In-store on each card) — no duplicate All deals.
        st.markdown(
            '<div class="deals-flow-mark" aria-hidden="true"></div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            nutrient_section_html(
                t("your_matches_title", lang),
                t("your_matches_blurb", lang),
                badge=t("best_per_nutrient_badge", lang),
                css_class="nutrient-section best-per",
            ),
            unsafe_allow_html=True,
        )
        if selected_names and per_nutrient:
            covered = {label for label, _ in per_nutrient}
            _render_deal_grid(
                [rec for _, rec in per_nutrient],
                key_prefix="guide_best",
                nutrient_labels=[label for label, _ in per_nutrient],
            )
            missing = [name for name in selected_names if name not in covered]
            for name in missing:
                st.caption(f"{name}: {t('no_deal_for_nutrient', lang)}")
            # Extra matches only when they add something beyond the per-nutrient picks.
            shown_ids = {rec.product_id for _, rec in per_nutrient}
            extras = [r for r in rows if r.product_id not in shown_ids][:3]
            if extras:
                _render_deal_grid(extras, key_prefix="guide_extra")
        elif rows:
            _render_deal_grid(rows[:6], key_prefix="guide_deal")
        else:
            st.markdown(
                f'<div class="empty">{esc(t("empty_deals", lang))}</div>',
                unsafe_allow_html=True,
            )

        top_row = per_nutrient[0][1] if per_nutrient else (rows[0] if rows else None)
        if top_row is not None:
            from scan_bottle import BottleScan  # local import for tip guide only

            tip_scan = BottleScan(
                brand=top_row.brand,
                product_name=top_row.product_name,
                main_ingredient=top_row.main_ingredient or "",
                daily_dose=1.0,
                total_count=int(getattr(top_row, "unit_count", None) or 0),
                form="tablets",
                dose_note_zh="",
                dose_note_en="",
                who_zh="",
                who_en="",
                source="recommend",
                who_ko="",
                dose_note_ko="",
            )
            tip_guide = build_guide_card(tip_scan, lang)
            # Compact tips only — Smart Save /serve removed; card already compares channels.
            render_ai_purchase_report(
                top_row,
                lang=lang,
                key_prefix=f"guide_rep_{top_row.product_id}",
                guide=tip_guide,
                scan_mode=False,
                catalog=catalog,
                compact=True,
            )

    st.write("")
    c1, c2 = st.columns(2)
    with c1:
        if st.button(
            t("back", lang),
            key="rec_back",
            use_container_width=True,
            disabled=False,
        ):
            st.session_state.flow_step = 2
            st.rerun()
    with c2:
        if st.button(
            t("start_over", lang),
            key="rec_restart",
            use_container_width=True,
            disabled=False,
        ):
            st.session_state.flow_step = 1
            st.session_state.selected_symptoms = []
            # other_text widget is not on this step — clear is safe; also mark flag.
            st.session_state.other_text = ""
            st.session_state.pop("_clear_other_text", None)
            st.session_state.selected_nutrients = []
            st.session_state.result_retailer = "All"
            st.session_state.result_budget = 80
            # Keep the user's chosen location across a restart of the symptom flow.
            st.session_state.typed_keys = set()
            st.rerun()


def _persist_scan(scan, *, kind: str = "photo") -> None:
    st.session_state.scan_result = scan_to_dict(scan)
    sku = ""
    if scan is not None:
        sku = str(getattr(scan, "product_name", "") or "")
        brand = str(getattr(scan, "brand", "") or "")
        st.session_state.matched_sku = f"{brand} · {sku}".strip(" ·") or None
        if str(getattr(scan, "source", "") or "") == "demo":
            st.session_state.demo_result = scan_to_dict(scan)
        else:
            st.session_state.demo_result = None
    _stamp_scan_binding(kind=kind)


def _duty_free_basket() -> list[dict[str, Any]]:
    basket = st.session_state.get("duty_free_basket")
    if not isinstance(basket, list):
        basket = []
        st.session_state.duty_free_basket = basket
    return basket


def _add_to_duty_free_basket(row: Recommendation, *, qty: int = 1) -> None:
    basket = _duty_free_basket()
    add_qty = max(1, qty)
    sale = float(row.sale_price or 0.0)
    regular = float(row.regular_price) if row.regular_price is not None else None
    for item in basket:
        if item.get("product_id") == row.product_id:
            item["qty"] = int(item.get("qty") or 0) + add_qty
            # Refresh prices so CN/AU gauges stay accurate.
            item["sale_price"] = sale
            if regular is not None:
                item["regular_price"] = regular
            break
    else:
        basket.append(
            {
                "product_id": row.product_id,
                "brand": row.brand,
                "product_name": row.product_name,
                "qty": add_qty,
                "sale_price": sale,
                "regular_price": regular,
            }
        )
    used, _left = duty_free_totals(basket)
    log_funnel_event(
        "duty_free_add",
        product_id=row.product_id,
        product_name=row.product_name,
        qty=add_qty,
        basket_total=used,
        destination=current_destination(),
        basket_aud=basket_aud_total(basket),
    )


def _basket_strip_label(lang: str, dest: str, basket: list[dict[str, Any]]) -> str:
    if dest == DEST_CN:
        gauge = cn_customs_gauge(basket)
        return t("report_duty_strip_cn", lang).format(
            used_rmb=gauge["used_rmb"],
            limit_rmb=gauge["limit_rmb"],
        )
    if dest == DEST_AU:
        return t("report_duty_strip_au", lang).format(
            total=basket_aud_total(basket),
            saved=basket_savings_aud(basket),
        )
    used, left = duty_free_totals(basket)
    return t("report_duty_strip_kr", lang).format(used=used, left=left)


def render_funnel_strip() -> None:
    """Compact destination-aware basket meter — hidden on the first Symptoms screen."""
    lang = current_lang()
    nav_root = st.session_state.get("nav_root") or "symptoms"
    step = int(st.session_state.get("flow_step") or 1)
    # Keep the Cal AI hero / symptom cards unobstructed.
    if nav_root == "symptoms" and step <= 1:
        return

    basket = _duty_free_basket()
    dest = current_destination()
    used, _left = duty_free_totals(basket)
    counts = st.session_state.get("funnel_counts") or {}
    clicks = int(counts.get("affiliate_click") or 0)
    shares = int(counts.get("share_card_generate") or 0)
    if used <= 0 and clicks <= 0 and shares <= 0 and not st.session_state.get("pass_interest"):
        return
    bits = [_basket_strip_label(lang, dest, basket)]
    if clicks:
        bits.append(f"Clicks {clicks}")
    if shares:
        bits.append(f"Shares {shares}")
    title_key = {
        DEST_KR: "report_duty_title_kr",
        DEST_CN: "report_duty_title_cn",
        DEST_AU: "report_duty_title_au",
    }.get(dest, "report_duty_title")
    st.markdown(
        f'<div class="funnel-strip">'
        f'<span class="funnel-meter">{esc(" · ".join(bits))}</span>'
        f'<span class="funnel-hint">{esc(t(title_key, lang))}</span>'
        f"</div>",
        unsafe_allow_html=True,
    )


def _render_destination_switcher(*, key_prefix: str) -> None:
    """Separate Destination block — never nested inside the basket card."""
    lang = current_lang()
    dest = current_destination()
    with st.container():
        # Label in its own block so it never paints over the KR/CN/AU buttons.
        st.markdown(
            f'<div class="duty-dest-block">'
            f'<div class="duty-dest-marker" aria-hidden="true"></div>'
            f'<p class="duty-caption duty-dest-label">'
            f'{esc(t("report_duty_dest_label", lang))}</p>'
            f"</div>",
            unsafe_allow_html=True,
        )
        c1, c2, c3 = st.columns(3, gap="small")
        options = (
            (DEST_KR, "report_duty_dest_kr", c1),
            (DEST_CN, "report_duty_dest_cn", c2),
            (DEST_AU, "report_duty_dest_au", c3),
        )
        for code, label_key, col in options:
            with col:
                if st.button(
                    t(label_key, lang),
                    key=f"{key_prefix}_dest_{code}",
                    type="primary" if dest == code else "secondary",
                    use_container_width=True,
                ):
                    set_destination(code, manual=True)
                    log_funnel_event("customs_destination_set", destination=code)
                    st.rerun()


def render_duty_free_basket_panel(*, key_prefix: str = "duty") -> None:
    """Destination-aware customs / shopping basket (KR bottles · CN ¥ · AU total)."""
    lang = current_lang()
    dest = current_destination()
    basket = _duty_free_basket()
    title_key = {
        DEST_KR: "report_duty_title_kr",
        DEST_CN: "report_duty_title_cn",
        DEST_AU: "report_duty_title_au",
    }.get(dest, "report_duty_title")

    meter_html = ""
    over = False
    over_msg = ""
    if dest == DEST_CN:
        gauge = cn_customs_gauge(basket)
        pct = gauge["pct"] if basket else 0
        over = bool(gauge["over"])
        bar_cls = "duty-bar over" if over else "duty-bar"
        used_rmb = int(gauge["used_rmb"])
        limit_rmb = int(gauge["limit_rmb"])
        meter_html = (
            f'<div class="strava-gauge">'
            f'<div class="strava-gauge-top">'
            f'<span class="strava-gauge-value">¥{used_rmb:,}'
            f'<span class="strava-gauge-denom"> / ¥{limit_rmb:,}</span></span>'
            f'<span class="strava-gauge-meta">≈ A&#36;{gauge["used_aud"]:.0f}</span>'
            f"</div>"
            f'<div class="duty-bar-wrap"><div class="{bar_cls}" style="width:{pct}%;"></div></div>'
            f'<p class="duty-caption">{esc(t("report_duty_caption_cn", lang))}</p>'
            f"</div>"
        )
        over_msg = t("report_duty_over_cn", lang)
    elif dest == DEST_AU:
        total = basket_aud_total(basket)
        saved = basket_savings_aud(basket)
        meter_html = (
            f'<div class="strava-gauge">'
            f'<div class="strava-gauge-top">'
            f'<span class="strava-gauge-value">{_aud(total)}</span>'
            f'<span class="strava-gauge-meta">−{_aud(saved)}</span>'
            f"</div>"
            f'<p class="duty-caption">{esc(t("report_duty_caption_au", lang))}</p>'
            f"</div>"
        )
    else:
        used, left = duty_free_totals(basket)
        pct = min(100, int(round(100 * min(used, 6) / 6))) if used else 0
        over = used > 6
        bar_cls = "duty-bar over" if over else "duty-bar"
        meter_html = (
            f'<div class="strava-gauge">'
            f'<div class="strava-gauge-top">'
            f'<span class="strava-gauge-value">{used}'
            f'<span class="strava-gauge-denom"> / 6</span></span>'
            f'<span class="strava-gauge-meta">'
            f'{esc({LANG_KO: f"여유 {left}병", LANG_ZH: f"还可 {left} 瓶"}.get(lang, f"{left} left"))}'
            f'</span>'
            f"</div>"
            f'<div class="duty-bar-wrap"><div class="{bar_cls}" style="width:{pct}%;"></div></div>'
            f'<p class="duty-caption">{esc(t("report_duty_caption_kr", lang))}</p>'
            f"</div>"
        )
        over_msg = t("report_duty_over", lang)

    # Basket card first (title + meter) — Destination stays in a separate block below.
    st.markdown(
        f'<div class="duty-panel">'
        f"<h4 style='margin:0 0 0.45rem;font-family:var(--font-display),Plus Jakarta Sans,sans-serif;"
        f"font-size:0.98rem;font-weight:800;color:#0F766E;'>"
        f"{esc(t(title_key, lang))}</h4>"
        f"{meter_html}"
        f"</div>",
        unsafe_allow_html=True,
    )
    _render_destination_switcher(key_prefix=key_prefix)
    if over and over_msg:
        st.warning(over_msg)
    if not basket:
        st.caption(t("report_duty_empty", lang))
        return
    st.caption(t("report_duty_items", lang))
    for idx, item in enumerate(list(basket)):
        qty = int(item.get("qty") or 1)
        sale = item.get("sale_price")
        price_bit = ""
        try:
            if sale is not None:
                price_bit = f" · {_aud(float(sale))}"
        except (TypeError, ValueError):
            price_bit = ""
        label = (
            f"{item.get('brand', '')} · {item.get('product_name', '')} "
            f"×{qty}{price_bit}"
        )
        c1, c2 = st.columns([4, 1])
        with c1:
            st.markdown(
                f'<div class="duty-item"><span>{esc(label)}</span></div>',
                unsafe_allow_html=True,
            )
        with c2:
            if st.button(
                t("report_duty_remove", lang),
                key=f"{key_prefix}_rm_{idx}_{item.get('product_id')}",
                use_container_width=True,
            ):
                removed = basket.pop(idx)
                log_funnel_event(
                    "duty_free_remove",
                    product_id=removed.get("product_id") or "",
                    qty=removed.get("qty") or 1,
                    destination=current_destination(),
                )
                st.rerun()


def render_return_gift_pass(
    *,
    key_prefix: str = "pass",
    include_checkup: bool = True,
) -> None:
    """A$7.99 Return Gift Pass + embedded Scan Checkup (not a top-nav tab).

    Two clear axes: (1) return-gift shopping tools, (2) Scan Checkup upload.
    Real report upload requires checkup_unlocked (Pass interest or Test Unlock).
    """
    lang = current_lang()
    basket = _duty_free_basket()
    used, _left = duty_free_totals(basket)
    st.session_state.pass_cta_seen = True
    pass_kicker = (
        "回国礼物" if lang == LANG_ZH else ("귀국 선물" if lang == LANG_KO else "Return gift")
    )
    st.markdown(
        f'<div class="pass-card">'
        f'<p class="vm-kicker">{esc(pass_kicker)}</p>'
        f"<h4>{esc(t('pass_title', lang))}</h4>"
        f"<p>{esc(clip_copy(t('pass_blurb', lang), max_chars=110))}</p>"
        f'<div class="pass-axis shopping">'
        f'<span class="pass-axis-badge shopping">{esc(t("pass_axis_shopping", lang))}</span>'
        f"<ul>"
        f"<li>{esc(clip_copy(t('pass_benefit_1', lang), max_chars=48))}</li>"
        f"<li>{esc(clip_copy(t('pass_benefit_2', lang), max_chars=42))}</li>"
        f"<li>{esc(clip_copy(t('pass_benefit_3', lang), max_chars=42))}</li>"
        f"</ul>"
        f"</div>"
        f'<div class="pass-axis checkup">'
        f'<span class="pass-axis-badge checkup">{esc(t("pass_axis_checkup", lang))}</span>'
        f'<p class="pass-axis-note">{esc(clip_copy(t("pass_benefit_4", lang), max_chars=96))}</p>'
        f"</div>"
        f"</div>",
        unsafe_allow_html=True,
    )
    # Stack CTAs vertically so they never overlap adjacent cards on narrow phones.
    st.markdown(
        '<div class="pass-actions-mark" aria-hidden="true"></div>',
        unsafe_allow_html=True,
    )
    if st.button(
        t("pass_cta", lang),
        key=f"{key_prefix}_unlock",
        use_container_width=True,
        type="primary",
    ):
        st.session_state.pass_interest = True
        st.session_state.checkup_unlocked = True
        st.session_state.pop("_pass_soft_ack", None)
        log_funnel_event("return_gift_pass_click", price_aud=7.99, basket_total=used)
        log_click(
            product_name="Return Gift Pass",
            retailer="VitaMatch",
            sale_price=7.99,
            flow_type="return_gift_pass",
            session_id=ensure_anon_session_id(),
        )
        st.rerun()
    if st.button(
        t("pass_soft", lang),
        key=f"{key_prefix}_soft",
        use_container_width=True,
    ):
        log_funnel_event("return_gift_pass_dismiss", basket_total=used)
        st.session_state.pass_cta_seen = True
        st.session_state["_pass_soft_ack"] = True
        st.rerun()
    if st.session_state.get("pass_interest") or st.session_state.get("checkup_unlocked"):
        st.success(t("pass_thanks", lang))
    elif st.session_state.get("_pass_soft_ack"):
        st.info(t("pass_soft_thanks", lang))

    if include_checkup and not st.session_state.get("_checkup_panel_rendered"):
        st.session_state["_checkup_panel_rendered"] = True
        # VIP Service card owns the Scan Checkup UI — no duplicate hero block.
        render_scan_checkup_panel(key_prefix=f"{key_prefix}_sc")


def _share_channels_html(
    text: str,
    *,
    lang: str,
    copy_label: str,
    kakao_label: str,
    wechat_label: str,
    whatsapp_label: str,
    copy_done: str,
    kakao_done: str,
    wechat_done: str,
) -> str:
    """Share row: Copy / KakaoTalk / WeChat / WhatsApp with native share + deeplink + copy."""
    payload = json.dumps(text, ensure_ascii=False)
    wa = json.dumps(whatsapp_share_url(text), ensure_ascii=False)
    labels = {
        "copy": copy_label,
        "kakao": kakao_label,
        "wechat": wechat_label,
        "whatsapp": whatsapp_label,
        "copy_done": copy_done,
        "kakao_done": kakao_done,
        "wechat_done": wechat_done,
        "native_done": t("share_native_done", lang),
        "copy_fail": t("share_copy_fail", lang),
    }
    labels_js = json.dumps(labels, ensure_ascii=False)
    return f"""
    <div class="vm-share" style="font-family:'Plus Jakarta Sans','Inter','Noto Sans KR','Noto Sans SC',system-ui,sans-serif;width:100%;">
      <style>
        .vm-share-grid {{
          display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:0.45rem;
        }}
        @media (max-width: 520px) {{
          .vm-share-grid {{ grid-template-columns:repeat(2,minmax(0,1fr)); }}
        }}
      </style>
      <div class="vm-share-grid">
        <button type="button" class="vm-share-btn" data-ch="copy" style="
          display:flex;align-items:center;justify-content:center;gap:0.4rem;
          width:100%;border:0;border-radius:12px;padding:0.62rem 0.4rem;
          background:#0F766E;color:#ECFDF5;font-weight:800;font-size:0.82rem;cursor:pointer;
        ">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <rect x="8" y="8" width="12" height="12" rx="2" stroke="#ECFDF5" stroke-width="2"/>
            <path d="M6 16H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"
              stroke="#ECFDF5" stroke-width="2" stroke-linecap="round"/>
          </svg>
          <span class="vm-share-label"></span>
        </button>
        <button type="button" class="vm-share-btn" data-ch="kakao" style="
          display:flex;align-items:center;justify-content:center;gap:0.4rem;
          width:100%;border:0;border-radius:12px;padding:0.62rem 0.4rem;
          background:#FEE500;color:#191919;font-weight:800;font-size:0.82rem;cursor:pointer;
        ">
          <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
            <path fill="#191919" d="M12 4C7.03 4 3 7.13 3 10.98c0 2.45 1.62 4.6 4.06 5.84-.13.48-.83 3.1-.86 3.3 0 0-.17.5.26.27.35-.18 3.9-2.64 4.5-3.08.66.09 1.34.14 2.04.14 4.97 0 9-3.13 9-6.98S16.97 4 12 4z"/>
          </svg>
          <span class="vm-share-label"></span>
        </button>
        <button type="button" class="vm-share-btn" data-ch="wechat" style="
          display:flex;align-items:center;justify-content:center;gap:0.4rem;
          width:100%;border:0;border-radius:12px;padding:0.62rem 0.4rem;
          background:#07C160;color:#FFFFFF;font-weight:800;font-size:0.82rem;cursor:pointer;
        ">
          <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
            <path fill="#FFFFFF" d="M9.5 4C5.36 4 2 6.8 2 10.2c0 1.95 1.2 3.68 3.06 4.74L4.6 17.7c-.1.28.23.52.46.36l2.7-1.7c.55.12 1.13.19 1.74.19.2 0 .4 0 .59-.02A5.8 5.8 0 0 1 9.2 14.1c0-3.1 2.95-5.62 6.58-5.62.12 0 .24 0 .36.01C15.5 5.7 12.7 4 9.5 4zm-2.7 4.2a.9.9 0 1 1 0 1.8.9.9 0 0 1 0-1.8zm5 0a.9.9 0 1 1 0 1.8.9.9 0 0 1 0-1.8z"/>
            <path fill="#FFFFFF" d="M15.78 9.2c-3.2 0-5.8 2.2-5.8 4.9 0 2.7 2.6 4.9 5.8 4.9.48 0 .95-.05 1.4-.14l2.05 1.28c.18.12.44-.07.36-.28l-.4-1.7c1.4-.9 2.3-2.25 2.3-3.76 0-2.7-2.6-4.9-5.81-4.9zm-1.9 3.55a.7.7 0 1 1 0 1.4.7.7 0 0 1 0-1.4zm3.7 0a.7.7 0 1 1 0 1.4.7.7 0 0 1 0-1.4z"/>
          </svg>
          <span class="vm-share-label"></span>
        </button>
        <a class="vm-share-btn" data-ch="whatsapp" href="#" target="_blank" rel="noopener noreferrer" style="
          display:flex;align-items:center;justify-content:center;gap:0.4rem;text-decoration:none;
          width:100%;border:0;border-radius:12px;padding:0.62rem 0.4rem;box-sizing:border-box;
          background:#25D366;color:#FFFFFF;font-weight:800;font-size:0.82rem;cursor:pointer;
        ">
          <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
            <path fill="#FFFFFF" d="M12.04 2C6.58 2 2.15 6.4 2.15 11.82c0 1.96.52 3.87 1.5 5.55L2 22l4.8-1.57a10 10 0 0 0 5.24 1.43h.01c5.46 0 9.89-4.4 9.89-9.82C21.94 6.4 17.5 2 12.04 2zm5.76 13.93c-.24.67-1.4 1.23-1.94 1.3-.5.07-1.12.1-1.81-.11-.42-.13-.95-.3-1.64-.59-2.89-1.24-4.77-4.13-4.92-4.32-.14-.19-1.2-1.6-1.2-3.05 0-1.45.76-2.16 1.03-2.45.27-.29.59-.36.79-.36h.57c.18 0 .42-.07.66.5.24.59.82 2.02.89 2.16.07.15.12.32.02.51-.1.2-.15.32-.3.5-.14.17-.3.38-.43.51-.14.14-.29.29-.12.56.16.28.72 1.18 1.55 1.91 1.06.94 1.96 1.23 2.24 1.37.27.14.43.12.59-.07.16-.2.68-.79.86-1.06.18-.27.36-.22.61-.13.24.1 1.55.73 1.81.86.27.14.44.2.51.31.07.11.07.64-.17 1.31z"/>
          </svg>
          <span class="vm-share-label"></span>
        </a>
      </div>
      <div id="vm-share-status" style="margin-top:0.5rem;min-height:1.35em;font-size:0.8rem;
        line-height:1.45;font-weight:650;color:#0F766E;word-break:keep-all;"></div>
    </div>
    <script>
    (function() {{
      const TEXT = {payload};
      const WA = {wa};
      const L = {labels_js};
      const status = document.getElementById("vm-share-status");
      const btns = Array.from(document.querySelectorAll(".vm-share-btn"));

      function resize() {{
        const h = Math.max(96, document.body.scrollHeight + 10);
        window.parent.postMessage({{
          isStreamlitMessage: true,
          type: "streamlit:setFrameHeight",
          height: h
        }}, "*");
      }}
      function setStatus(msg) {{
        if (status) status.textContent = msg || "";
        resize();
      }}
      async function copyText() {{
        try {{
          await navigator.clipboard.writeText(TEXT);
          return true;
        }} catch (e) {{
          try {{
            const ta = document.createElement("textarea");
            ta.value = TEXT;
            ta.setAttribute("readonly", "");
            ta.style.position = "fixed";
            ta.style.left = "-9999px";
            document.body.appendChild(ta);
            ta.select();
            const ok = document.execCommand("copy");
            document.body.removeChild(ta);
            return !!ok;
          }} catch (e2) {{
            return false;
          }}
        }}
      }}
      function openDeepLinks(urls) {{
        const topWin = window.top || window;
        urls.forEach(function(url, idx) {{
          setTimeout(function() {{
            try {{
              const a = document.createElement("a");
              a.href = url;
              a.style.display = "none";
              document.body.appendChild(a);
              a.click();
              setTimeout(function() {{ try {{ document.body.removeChild(a); }} catch (e) {{}} }}, 400);
            }} catch (e) {{}}
            try {{
              const iframe = document.createElement("iframe");
              iframe.style.display = "none";
              iframe.src = url;
              document.body.appendChild(iframe);
              setTimeout(function() {{ try {{ document.body.removeChild(iframe); }} catch (e) {{}} }}, 900);
            }} catch (e2) {{}}
            if (idx === 0) {{
              try {{ topWin.location.href = url; }} catch (e3) {{
                try {{ window.location.href = url; }} catch (e4) {{}}
              }}
            }}
          }}, idx * 120);
        }});
      }}
      async function tryNativeShare() {{
        if (!navigator.share) return false;
        try {{
          await navigator.share({{ title: "VitaMatch AU", text: TEXT }});
          return true;
        }} catch (e) {{
          if (e && e.name === "AbortError") return "abort";
          return false;
        }}
      }}

      btns.forEach(function(el) {{
        const ch = el.getAttribute("data-ch");
        const labelEl = el.querySelector(".vm-share-label");
        if (labelEl && L[ch]) labelEl.textContent = L[ch];
        if (ch === "whatsapp") {{
          el.setAttribute("href", WA);
          el.addEventListener("click", function() {{ setStatus(""); }});
          return;
        }}
        el.addEventListener("click", async function(ev) {{
          ev.preventDefault();
          if (ch === "copy") {{
            const ok = await copyText();
            setStatus(ok ? L.copy_done : L.copy_fail);
            return;
          }}
          // Kakao / WeChat: native share first, then deeplink, always copy as fallback.
          const shared = await tryNativeShare();
          if (shared === true) {{
            setStatus(L.native_done);
            return;
          }}
          if (shared === "abort") {{
            setStatus("");
            return;
          }}
          const ok = await copyText();
          if (ch === "kakao") {{
            openDeepLinks(["kakaotalk://", "kakaoplus://home"]);
            setStatus(ok ? L.kakao_done : L.copy_fail);
          }} else if (ch === "wechat") {{
            openDeepLinks(["weixin://", "weixin://dl/chat"]);
            setStatus(ok ? L.wechat_done : L.copy_fail);
          }}
        }});
      }});
      resize();
    }})();
    </script>
    """


def render_ai_purchase_report(
    baseline: Recommendation,
    *,
    lang: str,
    key_prefix: str,
    guide: dict[str, str] | None = None,
    scan_mode: bool = False,
    catalog: list[dict[str, Any]] | None = None,
    include_pass_checkup: bool = True,
    compact: bool = False,
) -> None:
    """Purchase tips. compact=True skips per-serve Smart Save (channel compare is on cards)."""
    cat = catalog if catalog is not None else get_cached_catalog()
    peers = peer_unit_prices(baseline.main_ingredient, cat)
    badges = build_score_badges(
        ingredient=baseline.main_ingredient,
        raw_title=baseline.raw_title,
        brand=baseline.brand,
        product_name=baseline.product_name,
        unit=baseline.unit_price,
        peer_units=peers,
        lang=lang,
    )
    score = int(badges.value_score)
    if score >= 85:
        price_detail = t("report_row_price_high", lang).format(score=score)
    elif score >= 70:
        price_detail = t("report_row_price", lang).format(score=score)
    else:
        price_detail = t("report_row_price_ok", lang).format(score=score)
    form_code = badges.absorption_code
    if form_code == "premium":
        form_detail = t("report_row_form_premium", lang)
    elif form_code == "good":
        form_detail = t("report_row_form_good", lang)
    else:
        form_detail = t("report_row_form", lang)
    if badges.customs_code == "caution":
        verdict_detail = t("report_row_verdict_caution", lang)
    elif score < 70:
        verdict_detail = t("report_row_verdict_compare", lang)
    else:
        verdict_detail = t("report_row_verdict", lang)
    report_kicker = (
        "购买报告" if lang == LANG_ZH else ("구매 리포트" if lang == LANG_KO else "Purchase report")
    )
    st.markdown(
        f'<div class="ai-report">'
        f'<p class="vm-kicker">{esc(report_kicker)}</p>'
        f"<h3>{esc(t('report_title', lang))}</h3>"
        f'<div class="ai-info-stack">'
        f'<div class="ai-info-row">'
        f'<span class="ai-check" aria-hidden="true">✓</span>'
        f'<span class="ai-label price">{esc(t("report_row_label_price", lang))}</span>'
        f'<p class="ai-info-text">{esc(price_detail)}</p>'
        f"</div>"
        f'<div class="ai-info-row">'
        f'<span class="ai-check" aria-hidden="true">✓</span>'
        f'<span class="ai-label form">{esc(t("report_row_label_form", lang))}</span>'
        f'<p class="ai-info-text">{esc(form_detail)}</p>'
        f"</div>"
        f'<div class="ai-info-row">'
        f'<span class="ai-check" aria-hidden="true">✓</span>'
        f'<span class="ai-label verdict">{esc(t("report_row_label_verdict", lang))}</span>'
        f'<p class="ai-info-text">{esc(verdict_detail)}</p>'
        f"</div>"
        f"</div></div>",
        unsafe_allow_html=True,
    )

    # --- Simple alternatives (full-pack Check price — never /serve maths) ---
    if not compact:
        saves = find_smart_saves(baseline, cat, limit=2)
        smart_kicker = (
            "更省" if lang == LANG_ZH else ("더 아끼기" if lang == LANG_KO else "Also compare")
        )
        st.markdown(
            f'<div class="ai-section">'
            f'<p class="vm-kicker">{esc(smart_kicker)}</p>'
            f"<h4>{esc(t('report_smart_title', lang))}</h4>"
            f'<p class="tip-highlight">'
            f'{esc(clip_copy(t("report_smart_blurb", lang), max_chars=72))}'
            f"</p>"
            f"</div>",
            unsafe_allow_html=True,
        )
        if not saves:
            st.caption(t("report_smart_empty", lang))
        else:
            for i, save in enumerate(saves):
                pack = pack_size_label(save.alt) or t("report_smart_pack", lang)
                pill = t("report_smart_save_pill", lang)
                st.markdown(
                    '<article class="smart-save-card">'
                    f'<div class="smart-save-name">{esc(save.alt.brand)} · '
                    f"{esc(save.alt.product_name)}</div>"
                    f'<span class="save-pill">{esc(pill)}</span>'
                    f'<p style="margin:0.35rem 0 0;font-size:0.8rem;font-weight:600;'
                    f'color:#0F766E;">{esc(pack)}</p>'
                    f'<p style="margin:0.2rem 0 0;font-size:0.85rem;font-weight:700;'
                    f'color:#0B1220;">{esc(t("compare_check_price", lang))}</p>'
                    "</article>",
                    unsafe_allow_html=True,
                )
                render_tracked_deal_button(
                    save.alt,
                    flow_type="smart_save",
                    key=f"{key_prefix}_smart_{i}_{save.alt.product_id}",
                    label=t("check_live_price_stock", lang),
                    button_type="primary",
                )

    # --- Dose + cautions (independent cards; never truncate with "…") ---
    def _dose_line(text: str | None) -> str:
        return re.sub(r"\s+", " ", (text or "").strip())

    dose_body = _dose_line((guide or {}).get("dose") or "")
    who_body = _dose_line((guide or {}).get("who") or "")
    duration_body = _dose_line((guide or {}).get("duration") or "")
    caution = _dose_line(caution_text(baseline.main_ingredient, lang))
    dose_rows: list[str] = []
    if who_body:
        dose_rows.append(
            '<div class="dose-row">'
            f'<span class="dose-label">{esc(t("report_who", lang))}</span>'
            f'<p class="dose-body">{esc(who_body)}</p></div>'
        )
    if dose_body:
        dose_rows.append(
            '<div class="dose-row">'
            f'<span class="dose-label">{esc(t("report_how_to_take", lang))}</span>'
            f'<p class="dose-body">{esc(dose_body)}</p></div>'
        )
    if duration_body:
        dose_rows.append(
            '<div class="dose-row">'
            f'<span class="dose-label">{esc(t("report_duration", lang))}</span>'
            f'<p class="dose-body">{esc(duration_body)}</p></div>'
        )
    if caution:
        dose_rows.append(
            '<div class="dose-row watch">'
            f'<span class="dose-label">{esc(t("report_caution_title", lang))}</span>'
            f'<p class="dose-body">{esc(caution)}</p></div>'
        )
    dose_kicker = (
        "服用要点" if lang == LANG_ZH else ("복용 요약" if lang == LANG_KO else "Dosage")
    )
    st.markdown(
        f'<div class="ai-section">'
        f'<p class="vm-kicker">{esc(dose_kicker)}</p>'
        f"<h4>{esc(t('report_dose_title', lang))}</h4>"
        f'<div class="dose-scan">{"".join(dose_rows)}</div>'
        f"</div>",
        unsafe_allow_html=True,
    )

    # --- Synergy ---
    syn = synergy_for(
        baseline.main_ingredient,
        lang,
        cat,
        exclude_ids={baseline.product_id},
    )
    syn_kicker = (
        "协同搭配" if lang == LANG_ZH else ("시너지" if lang == LANG_KO else "Synergy")
    )
    st.markdown(
        f'<div class="ai-section">'
        f'<p class="vm-kicker">{esc(syn_kicker)}</p>'
        f"<h4>{esc(t('report_synergy_title', lang))}</h4>"
        f'<p class="tip-highlight">'
        f'{esc(clip_copy(syn.reason, max_chars=72))}</p>'
        f"</div>",
        unsafe_allow_html=True,
    )
    if syn.deal:
        st.markdown(
            f'<p class="round-msg block">{esc(syn.deal.brand)} · '
            f"{esc(syn.deal.product_name)} · {_aud(syn.deal.sale_price)}</p>",
            unsafe_allow_html=True,
        )
        render_tracked_deal_button(
            syn.deal,
            flow_type="synergy",
            key=f"{key_prefix}_syn_{syn.deal.product_id}",
            label=t("report_synergy_cta", lang),
        )
    else:
        st.markdown(
            f'<p class="round-msg muted block">{esc(clip_copy(t("report_synergy_empty", lang), max_chars=72))}</p>',
            unsafe_allow_html=True,
        )

    # --- Duty-free add + basket (single title lives inside the basket panel) ---
    a1, a2 = st.columns([1, 1])
    with a1:
        if st.button(
            t("report_duty_add", lang),
            key=f"{key_prefix}_duty_add_{baseline.product_id}",
            use_container_width=True,
            type="primary",
        ):
            _add_to_duty_free_basket(baseline, qty=1)
            st.rerun()
    with a2:
        if st.button(
            t("report_duty_add_two", lang),
            key=f"{key_prefix}_duty_add2_{baseline.product_id}",
            use_container_width=True,
        ):
            _add_to_duty_free_basket(baseline, qty=2)
            st.rerun()
    render_duty_free_basket_panel(key_prefix=f"{key_prefix}_basket")

    # --- Share / viral dosing card (branded Copy · Kakao · WeChat · WhatsApp) ---
    share_url, has_public = resolve_share_app_url(lang)
    share = build_share_card_text(
        brand=baseline.brand,
        product_name=baseline.product_name,
        ingredient=baseline.main_ingredient or "",
        dose=dose_body or caution,
        caution=caution,
        duration=duration_body or "",
        lang=lang,
        benefit=who_body,
        app_url=share_url,
        has_public_url=has_public,
    )
    # Mark share UI as engaged so Return Gift Pass can appear (no duplicate previews).
    if not st.session_state.get("share_card_ready"):
        st.session_state.share_card_ready = True
        log_funnel_event(
            "share_card_generate",
            product_id=baseline.product_id,
            product_name=baseline.product_name,
            lang=lang,
            channel="view",
        )
    preview = family_dosage_preview_html(
        brand=baseline.brand,
        product_name=baseline.product_name,
        ingredient=baseline.main_ingredient or "",
        dose=dose_body or caution,
        caution=caution,
        duration=duration_body or "",
        benefit=who_body,
        lang=lang,
    )
    family_kicker = (
        "家人服用卡" if lang == LANG_ZH else ("복약 안내" if lang == LANG_KO else "Family dose")
    )
    st.markdown(
        f'<div class="ai-section">'
        f'<p class="vm-kicker">{esc(family_kicker)}</p>'
        f"<h4>{esc(t('report_share_title', lang))}</h4>"
        f'<p class="ai-muted">{esc(clip_copy(t("report_share_blurb", lang), max_chars=88))}</p>'
        f"{preview}"
        f'<p class="share-actions-hint">{esc(t("share_actions_label", lang))}</p>'
        f"</div>",
        unsafe_allow_html=True,
    )
    components.html(
        _share_channels_html(
            share,
            lang=lang,
            copy_label=t("share_copy_short", lang),
            kakao_label=t("share_kakao", lang),
            wechat_label=t("share_wechat", lang),
            whatsapp_label=t("share_whatsapp", lang),
            copy_done=t("report_share_copied", lang),
            kakao_done=t("share_kakao_done", lang),
            wechat_done=t("share_wechat_done", lang),
        ),
        height=130,
    )
    # WeChat-ready PNG infographic (download / save / forward).
    try:
        png_bytes = build_dosage_card_png(
            brand=baseline.brand,
            product_name=baseline.product_name,
            ingredient=baseline.main_ingredient or "",
            dose=dose_body or caution,
            caution=caution,
            duration=duration_body or "",
            lang=lang,
            benefit=who_body,
        )
    except Exception:  # noqa: BLE001
        png_bytes = b""
    if png_bytes:
        b64 = base64.b64encode(png_bytes).decode("ascii")
        st.markdown(
            f'<div class="share-png-wrap">'
            f'<p class="vm-kicker">{esc(t("share_card_image_hint", lang))}</p>'
            f'<img src="data:image/png;base64,{b64}" alt="VitaMatch dosage card" />'
            f"</div>",
            unsafe_allow_html=True,
        )
        st.download_button(
            t("share_card_download", lang),
            data=png_bytes,
            file_name=f"vitamatch-dose-card-{baseline.product_id}.png",
            mime="image/png",
            key=f"{key_prefix}_dose_png_{baseline.product_id}",
            use_container_width=True,
        )

    # --- Return Gift Pass + Scan Checkup (A$7.99 section; not a top-nav tab) ---
    if include_pass_checkup:
        render_return_gift_pass(
            key_prefix=f"{key_prefix}_pass",
            include_checkup=True,
        )


def render_medical_disclaimer() -> None:
    """Render the compact medical disclaimer once in the app footer area."""
    if st.session_state.get("_medical_disclaimer_rendered"):
        return
    st.session_state["_medical_disclaimer_rendered"] = True
    lang = current_lang()
    st.markdown(
        f'<div class="medical-disclaimer vm-footer-disclaimer">{esc(t("medical_disclaimer", lang))}</div>',
        unsafe_allow_html=True,
    )


def render_checkup_nutrient_deals(selected_names: list[str], *, key_prefix: str = "checkup") -> None:
    """Reuse Best Price → AI report pipeline for checkup-suggested nutrients."""
    lang = current_lang()
    st.session_state.deal_flow_type = "checkup"
    if not db_ready():
        st.markdown(
            f'<div class="empty">{esc(t("empty_db", lang))}</div>',
            unsafe_allow_html=True,
        )
        return

    origin = render_location_panel(key_prefix=key_prefix)
    prefer = nutrient_queries(selected_names)
    catalog: list[dict[str, Any]] = []
    per_nutrient: list[tuple[str, Recommendation]] = []
    rows: list[Recommendation] = []
    try:
        catalog = get_cached_catalog()
        warm_image_indexes()
        per_nutrient, rows = recommend_for_selected_nutrients(
            prefer or selected_names,
            nutrient_labels=selected_names,
            max_price=float(st.session_state.get("result_budget") or 80),
            retailer=None
            if st.session_state.get("result_retailer") in (None, "All")
            else st.session_state.get("result_retailer"),
            limit=9,
            catalog=catalog,
            user_location=origin.as_dict(),
        )
    except Exception as exc:  # noqa: BLE001
        st.warning(t("empty_deals", lang) + f" ({type(exc).__name__})")
        per_nutrient, rows = [], []

    if not per_nutrient and not rows:
        from stack_engine import build_stack_plan

        stack = build_stack_plan(
            selected_names,
            catalog=catalog or None,
            max_items=3,
            max_price=float(st.session_state.get("result_budget") or 80),
        )
        per_nutrient = list(stack.items)
        rows = [rec for _, rec in stack.items]
        st.markdown(
            f'<p class="scan-meta" style="font-weight:750;color:#0F766E;">'
            f'{esc(t("checkup_stack_picks_header", lang))}</p>',
            unsafe_allow_html=True,
        )

    st.markdown(
        '<div class="deals-flow-mark" aria-hidden="true"></div>'
        + nutrient_section_html(
            t("best_per_nutrient", lang),
            t("best_per_nutrient_blurb", lang),
            badge=t("best_per_nutrient_badge", lang),
            css_class="nutrient-section best-per",
        ),
        unsafe_allow_html=True,
    )
    if per_nutrient:
        for idx, (nlabel, row) in enumerate(per_nutrient):
            rank = idx + 1
            nearest = (
                find_nearest_store(row.best_retailer or "Store", origin)
                if origin.has_coords
                else None
            )
            st.markdown(
                '<div class="deals-flow-mark" aria-hidden="true"></div>'
                + render_deal_card(
                    rank,
                    row,
                    nearest=nearest,
                    nutrient_label=nlabel,
                ),
                unsafe_allow_html=True,
            )
            render_tracked_deal_button(
                row,
                flow_type="checkup",
                key=f"{key_prefix}_best_{rank}_{row.product_id}",
            )
    else:
        st.caption(t("empty_deals", lang))

    top_row = per_nutrient[0][1] if per_nutrient else (rows[0] if rows else None)
    if top_row is not None:
        from scan_bottle import BottleScan

        tip_scan = BottleScan(
            brand=top_row.brand,
            product_name=top_row.product_name,
            main_ingredient=top_row.main_ingredient or selected_names[0],
            daily_dose=1.0,
            total_count=0,
            form="tablets",
            dose_note_zh="",
            dose_note_en="",
            who_zh="",
            who_en="",
            source="checkup",
            who_ko="",
            dose_note_ko="",
        )
        tip_guide = build_guide_card(tip_scan, lang)
        render_ai_purchase_report(
            top_row,
            lang=lang,
            key_prefix=f"{key_prefix}_rep_{top_row.product_id}",
            guide=tip_guide,
            scan_mode=False,
            catalog=catalog,
            include_pass_checkup=False,
        )


def checkup_is_unlocked() -> bool:
    """Pass interest or explicit checkup unlock (incl. Test Unlock) enables real uploads."""
    if st.session_state.get("checkup_unlocked"):
        return True
    if st.session_state.get("pass_interest"):
        st.session_state.checkup_unlocked = True
        return True
    return False


def render_vip_checkup_shell(lang: str, *, show_compare: bool = True) -> None:
    """VIP SERVICE card chrome: badge, Scan Checkup title, 3-step infographic."""
    free_tag = "FREE" if lang == LANG_EN else ("免费" if lang == LANG_ZH else "무료")
    vip_tag = "VIP"
    compare_html = ""
    if show_compare:
        compare_html = (
            f'<div class="vip-compare">'
            f'<p class="vip-compare-row free">'
            f'<span class="tag">{esc(free_tag)}</span>'
            f'<span>{esc(t("checkup_vip_free_line", lang))}</span></p>'
            f'<p class="vip-compare-row vip">'
            f'<span class="tag">{esc(vip_tag)}</span>'
            f'<span>{esc(t("checkup_vip_paid_line", lang))}</span></p>'
            f"</div>"
        )
    st.markdown(
        f'<div class="vip-stack">'
        f'<div class="unlock-card vip-card">'
        f'<div class="vip-header">'
        f'<span class="vip-badge">{esc(t("checkup_vip_badge", lang))}</span>'
        f'<p class="vm-kicker">{esc(t("pass_axis_checkup", lang))}</p>'
        f'<h3 class="vm-panel-title">{esc(t("mode_checkup", lang))}</h3>'
        f'<p class="vip-price">{esc(t("checkup_unlock_price", lang))}'
        f'<span>{esc(t("checkup_unlock_price_note", lang))}</span></p>'
        f"</div>"
        f'<div class="vip-body">'
        f'<p class="unlock-blurb">{esc(clip_copy(t("checkup_unlock_blurb", lang), max_chars=110))}</p>'
        f'<div class="vip-steps">'
        f'<div class="vip-step">'
        f'<span class="vip-ico" aria-hidden="true">1</span>'
        f'<p class="vip-step-title">{esc(t("checkup_vip_step1_title", lang))}</p>'
        f'<p class="vip-step-sub">{esc(t("checkup_vip_step1_sub", lang))}</p>'
        f"</div>"
        f'<div class="vip-step">'
        f'<span class="vip-ico" aria-hidden="true">2</span>'
        f'<p class="vip-step-title">{esc(t("checkup_vip_step2_title", lang))}</p>'
        f'<p class="vip-step-sub">{esc(t("checkup_vip_step2_sub", lang))}</p>'
        f"</div>"
        f'<div class="vip-step">'
        f'<span class="vip-ico" aria-hidden="true">3</span>'
        f'<p class="vip-step-title">{esc(t("checkup_vip_step3_title", lang))}</p>'
        f'<p class="vip-step-sub">{esc(t("checkup_vip_step3_sub", lang))}</p>'
        f"</div>"
        f"</div>"
        f"{compare_html}"
        f"</div></div>"
        f'<div class="vip-ticks-mark" aria-hidden="true" '
        f'style="height:0;margin:0;padding:0;overflow:hidden;"></div>'
        f"</div>",
        unsafe_allow_html=True,
    )


def render_checkup_unlock_cta(lang: str) -> None:
    """Primary Unlock · A$7.99 button for locked Scan Checkup uploads."""
    st.markdown(
        '<div class="vip-cta-mark" aria-hidden="true" '
        'style="height:0;margin:0;padding:0;overflow:hidden;"></div>',
        unsafe_allow_html=True,
    )
    if st.button(
        t("checkup_unlock_cta", lang),
        key="checkup_unlock_cta_btn",
        type="primary",
        use_container_width=True,
        disabled=False,
    ):
        # Explicit unlock transition — clear any leftover analyse locks first.
        _clear_checkup_analyze_locks()
        st.session_state.checkup_unlocked = True
        st.session_state.pass_interest = True
        st.session_state.pass_cta_seen = True
        log_funnel_event("checkup_unlock_click", price_aud=7.99, lang=lang)
        log_click(
            product_name="Checkup Unlock Pass",
            retailer="VitaMatch",
            sale_price=7.99,
            flow_type="checkup_unlock",
            session_id=ensure_anon_session_id(),
        )
        st.rerun()


def render_checkup_unlock_gate(lang: str) -> None:
    """Back-compat wrapper: VIP shell + unlock CTA."""
    render_vip_checkup_shell(lang, show_compare=True)
    render_checkup_unlock_cta(lang)


def render_scan_checkup_panel(*, key_prefix: str = "checkup") -> None:
    """Scan Checkup body for the A$7.99 Pass section (not a top-nav tab).

    Real uploads require checkup_unlocked, consent, PII-redaction acknowledgment,
    and zero-retention Vision with ≤1400px JPEG compress + session SHA cache.
    Sample-report preview UI is intentionally removed.
    """
    from checkup_scan import (
        CheckupResult,
        finding_focus_label,
        marker_pair_lines,
        merge_red_flags,
        normalize_label,
        polish_sentence,
    )

    # Always resolve live UI language so dock EN/ZH/KO switches re-render this panel.
    lang = current_lang()
    unlocked = checkup_is_unlocked()

    # Dev-only Test Unlock — hide by setting checkup_show_test_unlock=False.
    toggle_key = f"{key_prefix}_test_unlock_toggle"
    if st.session_state.get("checkup_show_test_unlock", True):
        with st.expander(t("checkup_test_unlock", lang), expanded=False):
            st.caption(t("checkup_test_unlock_help", lang))
            want = bool(st.session_state.get("checkup_unlocked"))
            if toggle_key not in st.session_state:
                st.session_state[toggle_key] = want
            elif bool(st.session_state[toggle_key]) != want and want:
                st.session_state[toggle_key] = True
            test_on = st.toggle(t("checkup_test_unlock", lang), key=toggle_key)
            if bool(test_on) != bool(st.session_state.get("checkup_unlocked")):
                st.session_state.checkup_unlocked = bool(test_on)
                if test_on:
                    st.session_state.pass_interest = True
                    log_funnel_event("checkup_test_unlock", lang=lang)
                st.rerun()
            unlocked = checkup_is_unlocked()

    # --- VIP Service: shell → required ticks → Unlock CTA or scan ---
    render_vip_checkup_shell(lang, show_compare=not unlocked)
    st.markdown(
        '<div class="vip-ticks-mark" aria-hidden="true" '
        'style="height:0;margin:0;padding:0;overflow:hidden;"></div>',
        unsafe_allow_html=True,
    )
    consented = st.checkbox(
        t("checkup_consent", lang),
        key=f"{key_prefix}_consent",
    )
    rx_checked = st.checkbox(
        t("checkup_rx", lang),
        key=f"{key_prefix}_rx",
    )
    ticks_ready = bool(consented) and bool(rx_checked)

    if not unlocked:
        st.caption(t("checkup_unlock_hint", lang))
        render_checkup_unlock_cta(lang)
    else:
        st.success(t("checkup_unlocked_badge", lang))
        if ticks_ready:
            if not st.session_state.get("_in_checkup_scan"):
                st.session_state._checkup_auto_opened = False
            st.session_state._in_checkup_scan = True
            st.markdown(
                (
                    '<div class="scan-hero">'
                    f"<h2>{esc(t('checkup_scan_title', lang))}</h2>"
                    f"<p>{esc(t('checkup_compress_hint', lang))}</p>"
                    "</div>"
                ),
                unsafe_allow_html=True,
            )
            # Client compress before Vision (session holds JPEG b64 until success).
            st.markdown(
                '<div class="checkup-compress-mark" aria-hidden="true"></div>',
                unsafe_allow_html=True,
            )
            compressed = render_compress_capture(
                key=f"{key_prefix}_compress_capture",
                prefix="checkup",
                mode="checkup",
                jpeg_quality=0.82,
            )
            st.caption(t("checkup_pdf_optional", lang))
            pdf_file = st.file_uploader(
                t("checkup_upload", lang),
                type=["pdf"],
                key=f"{key_prefix}_pdf_upload",
                label_visibility="collapsed",
            )
            # Keep session JPEG aligned with compress-capture.
            _sync_checkup_compressed_from_capture(compressed)
            ready = _checkup_has_analyze_input(pdf_file)

            # Track PDF identity so a new upload auto-triggers analysis once.
            if pdf_file is not None:
                try:
                    pdf_fp = (
                        f"pdf:{getattr(pdf_file, 'name', '')}:"
                        f"{len(pdf_file.getvalue())}"
                    )
                except Exception:  # noqa: BLE001
                    pdf_fp = f"pdf:{getattr(pdf_file, 'name', '')}"
                if pdf_fp != st.session_state.get("_checkup_pdf_fp"):
                    st.session_state["_checkup_pdf_fp"] = pdf_fp
                    st.session_state["checkup_photo_fresh"] = True
                    st.session_state.pop("_checkup_analyzed_fp", None)

            # Always unlock — leftover analyzing/pending flags must never block UI.
            _clear_checkup_analyze_locks()

            ok_flash = st.session_state.pop("_checkup_analyze_ok", None)
            if ok_flash == "cache":
                st.success(t("checkup_status_cache", lang))
            elif ok_flash == "ok":
                st.success(t("checkup_status_ok", lang))
            if st.session_state.pop("_checkup_analyze_partial", None):
                st.info(t("checkup_partial_note", lang))

            # Auto-analyse only on a freshly captured photo/PDF (not every rerun).
            cfp = _checkup_input_fingerprint(pdf_file)
            already = bool(cfp) and cfp == st.session_state.get("_checkup_analyzed_fp")
            fresh = bool(st.session_state.pop("checkup_photo_fresh", False))
            has_result = CheckupResult.from_session_dict(
                st.session_state.get("checkup_result")
            ) is not None
            if ready and fresh and cfp and not already:
                _execute_checkup_analyse(lang=lang, pdf_file=pdf_file)
                has_result = CheckupResult.from_session_dict(
                    st.session_state.get("checkup_result")
                ) is not None

            ANALYSE_BTN_KEY = "checkup_analyze_btn"
            st.markdown(
                '<div class="checkup-analyze-mark" aria-hidden="true"></div>'
                '<div class="checkup-analyze-wrap" aria-hidden="true"></div>',
                unsafe_allow_html=True,
            )
            if ready and not has_result:
                st.caption(t("checkup_auto_analyze_hint", lang))
            clicked = st.button(
                t("checkup_analyze", lang),
                key=ANALYSE_BTN_KEY,
                type="primary",
                use_container_width=True,
                disabled=False,
            )
            if clicked:
                if not _checkup_has_analyze_input(pdf_file):
                    st.warning(t("checkup_analyze_need_file", lang))
                    _clear_checkup_analyze_locks()
                else:
                    st.session_state.pop("_checkup_analyzed_fp", None)
                    _sync_checkup_compressed_from_capture(compressed)
                    _execute_checkup_analyse(lang=lang, pdf_file=pdf_file)
        else:
            st.caption(t("checkup_consent_need", lang))
            _clear_checkup_analyze_locks()

    pick_key = f"{key_prefix}_nutrient_pick"
    result = CheckupResult.from_session_dict(st.session_state.get("checkup_result"))
    if result is None:
        if st.session_state.pop("_reset_checkup_pick", False):
            st.session_state.pop(pick_key, None)
        return

    # When the underlying checkup result changes, drop sticky chip picks so cards
    # follow the new suggested nutrients (not a previous Omega-3 selection).
    result_fp = (
        f"{result.sample_id}|{result.source}|"
        f"{','.join(result.suggested_nutrients)}|"
        f"{len(result.findings)}"
    )
    if st.session_state.get("_checkup_result_fp") != result_fp:
        st.session_state["_checkup_result_fp"] = result_fp
        st.session_state.pop(pick_key, None)
        st.session_state.checkup_selected_nutrients = list(
            result.suggested_nutrients or []
        )

    # Re-read language at report render time (dock Language sheet may have changed it).
    lang = current_lang()

    st.markdown(
        '<div class="checkup-results-wrap scan-result-blocks">',
        unsafe_allow_html=True,
    )
    flags = merge_red_flags(result, rx_checked=bool(rx_checked))
    for flag in flags:
        flag_text = ""
        if flag == "liver":
            flag_text = t("checkup_redflag_liver", lang)
        elif flag == "kidney":
            flag_text = t("checkup_redflag_kidney", lang)
        elif flag == "rx":
            flag_text = t("checkup_redflag_rx", lang)
        if flag_text.strip():
            st.markdown(
                f'<div class="checkup-redflag">{esc(flag_text)}</div>',
                unsafe_allow_html=True,
            )

    def _clean_nutrient_title(raw: str) -> str:
        label = normalize_label(raw or "")
        label = re.sub(r"[\uFFFD\u2297\u00D7\u25A1⊗]+", "", label)
        label = re.sub(r"(?i)^(low|high)\s+", "", label)
        label = re.sub(r"\s*\([^)]*\)\s*$", "", label).strip()
        label = re.sub(
            r"(?i)\b(detected|cue|redacted|panel|marked)\b", "", label
        ).strip(" -–—")
        return re.sub(r"\s+", " ", label).strip()

    def _scrub_report_text(raw: str) -> str:
        text_ = re.sub(r"[\uFFFD\u2297\u00D7\u25A1⊗]+", "", raw or "").strip()
        if re.search(
            r"(?i)detected\s*cue|redacted\s*panel|printed\s*reference\s*notes",
            text_,
        ):
            return ""
        return text_

    # Resolve nutrient options first (chips — never empty multiselect ghosts).
    raw_options = list(result.suggested_nutrients) or [
        f.nutrient for f in result.findings if f.nutrient
    ]
    options: list[str] = []
    for n in raw_options:
        label = _clean_nutrient_title(n)
        if label and label not in options:
            options.append(label)
    if not options:
        options = ["Vitamin B12", "Vitamin D", "Magnesium"]

    prev_sel = st.session_state.get("checkup_selected_nutrients") or []
    mapped_prev = [
        label for n in prev_sel if (label := _clean_nutrient_title(n))
    ]
    default_sel = [n for n in mapped_prev if n in options] or list(options[:3])
    selected = [
        n
        for n in (st.session_state.get(pick_key) or default_sel)
        if n in options
    ] or list(default_sel)
    st.session_state[pick_key] = selected

    # ---- ① KEY SUMMARY (Bottle-parity emerald card; chips once; disclaimer once) ----
    unique_chips: list[str] = []
    for n in options:
        label = _clean_nutrient_title(n)
        if label and label.casefold() not in {x.casefold() for x in unique_chips}:
            unique_chips.append(label)
    if not unique_chips:
        unique_chips = ["Vitamin B12", "Vitamin D", "Magnesium"]
    pills_html = "".join(
        f'<span class="scan-pill">{esc(n)}</span>' for n in unique_chips[:4]
    )
    title_text = polish_sentence(result.title(lang)) if lang == LANG_EN else result.title(lang)
    # Keep the H3 readable — strip trailing period from titles.
    title_text = title_text.rstrip(".")
    st.markdown(
        (
            '<div class="scan-block">'
            f'<p class="scan-block-label">{esc(t("checkup_block_summary", lang))}</p>'
            + emerald_summary_header_html(
                brand="VitaMatch Checkup",
                product=title_text,
                ingredient="",
                strength="",
                pills_html=pills_html,
                verdict="",
                meta=t("checkup_findings", lang),
            )
            + "</div>"
        ),
        unsafe_allow_html=True,
    )

    # ---- ② MARKERS & CAUTIONS — individual subcards + status badge ----
    from stack_engine import checkup_marker_cards_html, nutrient_role_blurb

    st.markdown(
        f'<div class="scan-block"><p class="scan-block-label">{esc(t("checkup_block_markers", lang))}</p>',
        unsafe_allow_html=True,
    )
    seen_focus_keys: set[str] = set()
    marker_rows: list[tuple[str, str, str]] = []
    for finding in result.findings[:5]:
        nutrient = _clean_nutrient_title(finding.nutrient or finding.marker or "")
        if not nutrient:
            continue
        dedupe_key = nutrient.casefold()
        if dedupe_key in seen_focus_keys:
            continue
        seen_focus_keys.add(dedupe_key)
        status = normalize_checkup_status(finding.status)
        card_title = finding_focus_label(finding, lang)
        status_label = humanize_checkup_status(status, lang)
        meaning, caution = marker_pair_lines(
            finding, lang=lang, status_label=status_label
        )
        meaning = _scrub_report_text(meaning) or meaning
        caution = _scrub_report_text(caution) or caution
        role = nutrient_role_blurb(nutrient, lang)
        # 2–3 structured lines: panel cue → AU label compare → caution.
        expl_parts = [p for p in (meaning, role, caution) if p]
        expl = " ".join(expl_parts[:3])
        marker_rows.append((card_title, status_label, expl))
    if marker_rows:
        st.markdown(
            checkup_marker_cards_html(marker_rows, lang=lang),
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            checkup_marker_cards_html(
                [
                    (
                        t("checkup_findings", lang),
                        humanize_checkup_status("noted", lang),
                        t("checkup_section_match_help", lang),
                    )
                ],
                lang=lang,
            ),
            unsafe_allow_html=True,
        )
    st.markdown("</div>", unsafe_allow_html=True)

    # Nutrient chips — st.columns + width:auto pills (never mobile full-width bars)
    st.markdown(
        (
            '<div class="checkup-nutrient-pick-mark" aria-hidden="true"></div>'
            f'<p class="scan-block-label" style="margin-top:0.35rem;">'
            f'{esc(t("checkup_pick_nutrients", lang))}</p>'
        ),
        unsafe_allow_html=True,
    )
    selected = [
        n for n in (selected or default_sel or unique_chips[:3]) if n in unique_chips
    ] or list(unique_chips[:3])
    # One horizontal row of content-sized columns; CSS forces width:auto chips.
    chip_cols = st.columns(
        max(1, len(unique_chips)),
        gap="small",
        vertical_alignment="center",
    )
    toggled_label: str | None = None
    for idx, label in enumerate(unique_chips):
        on = label in selected
        with chip_cols[idx]:
            if st.button(
                f"{'✓ ' if on else ''}{label}",
                key=f"{pick_key}_chip_{idx}_{label}",
                use_container_width=False,
                type="primary" if on else "secondary",
            ):
                toggled_label = label
    if toggled_label is not None:
        if toggled_label in selected and len(selected) > 1:
            selected = [x for x in selected if x != toggled_label]
        elif toggled_label not in selected:
            selected = selected + [toggled_label]
        st.session_state[pick_key] = selected
        st.rerun()
    st.session_state[pick_key] = selected
    stack_nutrients = list(selected)
    st.session_state.checkup_selected_nutrients = list(stack_nutrients)
    st.session_state.checkup_show_deals = True
    st.session_state.selected_nutrients = list(stack_nutrients)

    catalog: list[dict[str, Any]] = []
    try:
        catalog = get_cached_catalog() if db_ready() else []
        if catalog:
            warm_image_indexes()
    except Exception:  # noqa: BLE001
        catalog = []

    from stack_engine import (
        ActionGuideBlock,
        build_action_guide,
        build_stack_plan,
        checkup_routine_cards_html,
        checkup_stack_cards_html,
        guaranteed_stack_picks,
    )

    stack = build_stack_plan(
        stack_nutrients,
        catalog=catalog or None,
        max_items=3,
        max_price=float(st.session_state.get("result_budget") or 80),
    )

    # ---- ③ INTAKE ROUTINE — Timing / Overlap / GP as subcards ----
    # Nutrient tips only — never inject catalog SKUs (e.g. Ozi Choice …).
    routine_blocks: list[ActionGuideBlock] = []
    for block in build_action_guide(
        stack, lang=lang, nutrient_labels=stack_nutrients
    ):
        body = polish_sentence(block.body) if lang == LANG_EN else block.body
        body = re.sub(
            r"(?i)\b(ozi\s*choice|a2\s*milky\s*bites(?:\s*dha)?|milky\s*bites|"
            r"for your stack:)\b[^.]*\.?",
            "",
            body or "",
        )
        body = re.sub(r"\s{2,}", " ", body).strip(" -–—,.;")
        if not body:
            continue
        routine_blocks.append(ActionGuideBlock(block.title, body))
    st.markdown(
        (
            '<div class="scan-block">'
            f'<p class="scan-block-label">{esc(t("checkup_block_routine", lang))}</p>'
            + checkup_routine_cards_html(routine_blocks, lang=lang)
            + "</div>"
        ),
        unsafe_allow_html=True,
    )

    # ---- ④ BUY COMPARE & STACK — 2–3 cards + AU compare criteria line ----
    picks = guaranteed_stack_picks(
        stack_nutrients or unique_chips,
        catalog=catalog or None,
        max_items=3,
    )
    st.markdown(
        (
            '<div class="scan-block">'
            f'<p class="scan-block-label">{esc(t("checkup_block_buy", lang))}</p>'
            + checkup_stack_cards_html(
                picks,
                header=t("checkup_stack_picks_header", lang),
                live_price_label=t("check_live_price_stock", lang),
                lang=lang,
            )
            + f'<p class="scan-meta">{esc(t("checkup_stack_total_live", lang))}</p>'
            + "</div>"
        ),
        unsafe_allow_html=True,
    )
    # Live-price CTAs live inside checkup-au-card HTML — no extra full-width Streamlit buttons.

    c1, c2 = st.columns(2)
    with c1:
        if st.button(
            t("scan_retake_btn", lang),
            key=f"{key_prefix}_retake_results",
            use_container_width=True,
            type="primary",
            disabled=False,
        ):
            st.session_state.checkup_result = None
            for k in (
                "checkup_compressed_b64",
                "checkup_compressed_name",
                "checkup_compressed_mime",
                "checkup_compressed_meta",
                "_checkup_compress_ts",
            ):
                st.session_state.pop(k, None)
            st.rerun()
    with c2:
        if st.button(
            t("checkup_clear", lang),
            key=f"{key_prefix}_clear_btn",
            use_container_width=True,
            disabled=False,
        ):
            st.session_state.checkup_result = None
            st.session_state.checkup_selected_nutrients = []
            st.session_state.checkup_show_deals = False
            st.session_state["_reset_checkup_pick"] = True
            st.session_state.pop(pick_key, None)
            st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)



def render_checkup_mode() -> None:
    """Legacy entry — Scan Checkup now lives inside the A$7.99 Pass section."""
    render_scan_checkup_panel(key_prefix="checkup")


def _scan_soft_miss_kinds() -> set[str]:
    """Status kinds that mean a photo/Vision read was incomplete (not demo/search)."""
    return {
        "partial",
        "fallback",
        "timeout",
        "parse_error",
        "no_key",
        "error",
        "auth_error",
        "quota_error",
        "http_error",
        "network_error",
        "sdk_error",
    }


def _render_scan_status_banner_once(lang: str) -> None:
    """Single Source of Truth — at most ONE status box per script run.

    ``scan_partial_note`` ("Built from what we could read…") renders ONLY when:
    - scan/search was just clicked this run (``_scan_just_submitted`` / just_ran), AND
    - there is no usable ``scan_result`` (zero results).
    Never on empty entry, tab switch, or when a result (incl. fallback) already exists.
    """
    if st.session_state.get("_scan_status_banner_drawn"):
        return

    just_submitted = bool(st.session_state.pop("_scan_just_submitted", None))
    has_result = scan_from_session(st.session_state.get("scan_result")) is not None
    kind = str(st.session_state.get("scan_status_kind") or "").strip()
    note = str(st.session_state.get("scan_status_note") or "").strip()
    partial = t("scan_partial_note", lang)

    # Sticky partial note must never survive once a result is on screen.
    if has_result and note == partial:
        st.session_state.scan_status_note = ""
        note = ""

    # Results present → never render the soft-miss "Built from…" copy.
    if has_result:
        if just_submitted and note and note != partial:
            if kind in {"vision", "cache", "search"}:
                st.success(note)
            elif kind in {"too_large", "session_limit", "daily_limit"}:
                st.warning(note)
            elif kind == "demo":
                st.info(note)
            else:
                st.info(note)
            st.session_state["_scan_status_banner_drawn"] = True
        return

    # Zero results — only after a real submit this run.
    if not just_submitted:
        return

    hard = {"too_large", "session_limit", "daily_limit"}
    if kind in hard:
        st.warning(note or partial)
        st.session_state["_scan_status_banner_drawn"] = True
        return

    # Soft miss / empty analyse with nothing to paint → one partial banner.
    if (
        kind in _scan_soft_miss_kinds()
        or kind in {"", "partial"}
        or note == partial
        or not note
    ):
        st.info(partial)
        st.session_state["_scan_status_banner_drawn"] = True
        return

    if note and note != partial:
        st.info(note)
        st.session_state["_scan_status_banner_drawn"] = True


def render_scan_result(scan) -> None:
    """Dense 4-block Bottle result: summary → ingredients → routine → buy/stack."""
    lang = current_lang()
    st.session_state.deal_flow_type = "scan"
    guide = build_guide_card(scan, lang)
    source_label = str(scan.source or "unknown")
    kind = str(st.session_state.get("scan_status_kind") or "").strip()
    # Soft styling for incomplete photo reads only — demo/search are full results.
    soft_miss = kind in _scan_soft_miss_kinds() or source_label in {
        "partial",
        "fallback",
        "free_text",
    }
    is_demo_or_search = source_label in {"demo", "search"} or kind in {
        "demo",
        "search",
        "vision",
        "cache",
    }
    partial = soft_miss and not is_demo_or_search

    from stack_engine import build_stack_plan, routine_lines_for
    from purchase_report import caution_text
    from offer_integrity import is_price_verified

    strength = (getattr(scan, "strength", None) or "").strip()
    if not strength:
        from scan_bottle import extract_strength_label

        strength = extract_strength_label(f"{scan.product_name} {scan.main_ingredient}")
    daily_lbl = "每日" if lang == LANG_ZH else ("하루" if lang == LANG_KO else "Daily")
    dose_line = guide.get("dose") or f"{daily_lbl} {scan.daily_dose:g} · {scan.total_count} {scan.form}"
    caution_line = caution_text(scan.main_ingredient, lang)
    routine = routine_lines_for(scan.main_ingredient, lang)
    timing_line = routine["timing"]
    absorb_line = routine["absorb"]
    gp_line = routine["gp"]
    verdict = t("scan_verdict_partial" if partial else "scan_verdict_fair", lang)

    try:
        catalog = get_cached_catalog() if db_ready() else []
        if catalog:
            warm_image_indexes()
    except Exception:  # noqa: BLE001
        catalog = []
    try:
        deals = find_matching_deals(scan, limit=3)
    except Exception:  # noqa: BLE001
        deals = []
    stack = build_stack_plan(
        [scan.main_ingredient] if scan.main_ingredient else [],
        catalog=catalog or None,
        max_items=3,
        max_price=float(st.session_state.get("result_budget") or 80),
    )

    # Price line — verified catalog only; otherwise live-check required.
    price_summary = t("scan_price_live_required", lang)
    if deals:
        top = deals[0]
        verified = bool(getattr(top, "price_verified", False)) and is_price_verified(
            getattr(top, "price_verified_at", None)
        )
        if verified and top.sale_price and float(top.sale_price) > 0:
            price_summary = f"{_aud(top.sale_price)} · {t('scan_price_summary_live', lang)}"
        else:
            price_summary = t("scan_price_live_required", lang)

    extra_pills = f'<span class="scan-pill">{daily_lbl} {scan.daily_dose:g}</span>'
    if scan.total_count:
        extra_pills += (
            f'<span class="scan-pill">{int(scan.total_count)} {esc(scan.form)}</span>'
        )

    # Retake/manual CTAs only for true soft OCR misses — banner text lives in
    # ``_render_scan_status_banner_once`` (never duplicate the info box here).
    if partial:
        c_retake, c_manual = st.columns(2)
        with c_retake:
            if st.button(
                t("scan_retake_btn", lang),
                key="scan_result_retake",
                use_container_width=True,
                type="primary",
                disabled=False,
            ):
                _reset_scan_session(full=False)
                st.session_state.scan_inline_result = False
                st.rerun()
        with c_manual:
            if st.button(
                t("scan_manual_pick_btn", lang),
                key="scan_result_manual",
                use_container_width=True,
                disabled=False,
            ):
                st.session_state["_scan_focus_search"] = True
                st.rerun()

    packshot = resolve_scan_packshot_url(scan, deals)
    hero = scan_hero_media_html(
        packshot_url=packshot,
        brand=scan.brand or "VitaMatch",
        product=scan.product_name or scan.main_ingredient,
        ingredient=scan.main_ingredient or "",
        strength=strength,
        pills_html=extra_pills,
        verdict=verdict,
        meta=price_summary,
    )

    st.markdown('<div class="scan-result-blocks">', unsafe_allow_html=True)

    # ① Key summary
    st.markdown(
        (
            '<div class="scan-block">'
            f'<p class="scan-block-label">{esc(t("scan_block_summary", lang))}</p>'
            f"{hero}"
            "</div>"
        ),
        unsafe_allow_html=True,
    )

    # ② Ingredients & cautions
    st.markdown(
        (
            '<div class="scan-block">'
            f'<p class="scan-block-label">{esc(t("scan_block_ingredients", lang))}</p>'
            '<div class="detail-row">'
            f'<span class="mk">{esc(scan.main_ingredient)}'
            + (f" · {esc(strength)}" if strength else "")
            + "</span>"
            f"{bullets_html(short_bullets(dose_line, limit=2))}</div>"
            '<div class="detail-row">'
            f'<span class="mk">{esc(t("scan_absorb_title", lang))}</span>'
            f"{bullets_html(short_bullets(absorb_line, limit=2))}</div>"
            + (
                '<div class="detail-row">'
                f'<span class="mk">{esc(t("report_caution_title", lang))}</span>'
                f"{bullets_html(short_bullets(caution_line, limit=2))}</div>"
                if caution_line
                else ""
            )
            + "</div>"
        ),
        unsafe_allow_html=True,
    )

    # ③ Intake routine
    st.markdown(
        (
            '<div class="scan-block">'
            f'<p class="scan-block-label">{esc(t("scan_block_routine", lang))}</p>'
            '<div class="detail-row">'
            f'<span class="mk">{esc(t("scan_timing_title", lang))}</span>'
            f"{bullets_html(short_bullets(timing_line, limit=2))}</div>"
            '<div class="detail-row">'
            f'<span class="mk">{esc(t("scan_who", lang))}</span>'
            f"{bullets_html(short_bullets(guide.get('who') or '', limit=2))}</div>"
            '<div class="detail-row">'
            f'<span class="mk">{esc(t("scan_gp_title", lang))}</span>'
            f"{bullets_html(short_bullets(gp_line, limit=2))}</div>"
            "</div>"
        ),
        unsafe_allow_html=True,
    )
    st.markdown("</div>", unsafe_allow_html=True)

    # ④ Buy compare & stack (once — no purchase-report routine duplicate)
    st.markdown(
        (
            '<div class="scan-block">'
            f'<p class="scan-block-label">{esc(t("scan_block_buy", lang))}</p>'
            f'<p class="scan-meta">{esc(t("scan_block_buy_help", lang))}</p>'
            "</div>"
        ),
        unsafe_allow_html=True,
    )
    origin = render_location_panel(key_prefix="scan")
    rows = deals or [rec for _, rec in stack.items]
    labels = (
        [None] * len(deals)
        if deals
        else [lab for lab, _ in stack.items]
    )
    if rows:
        for rank, row in enumerate(rows, start=1):
            nearest = (
                find_nearest_store(row.best_retailer or "Store", origin)
                if origin.has_coords
                else None
            )
            nlabel = labels[rank - 1] if rank - 1 < len(labels) else None
            st.markdown(
                render_deal_card(
                    rank,
                    row,
                    nearest=nearest,
                    nutrient_label=nlabel,
                ),
                unsafe_allow_html=True,
            )
            render_tracked_deal_button(
                row,
                flow_type="scan" if deals else "scan_stack",
                key=f"scan_buy_{rank}_{row.product_id}",
            )
        best = rows[0]
        g1, g2 = st.columns(2)
        with g1:
            render_tracked_deal_button(
                best,
                flow_type="scan_gift_2",
                key=f"scan_gift2_{best.product_id}",
                label=t("gift_buy_2", lang),
            )
        with g2:
            render_tracked_deal_button(
                best,
                flow_type="scan_gift_3",
                key=f"scan_gift3_{best.product_id}",
                label=t("gift_buy_3", lang),
            )
    else:
        st.caption(t("scan_no_deal", lang))



def render_scan_mode() -> None:
    lang = current_lang()
    # Reset auto-open when leaving Bottle, re-arm on each Bottle entry.
    if st.session_state.get("scan_kind") == "bottle" and st.session_state.get("app_mode") == "scan":
        if not st.session_state.get("_in_bottle_scan"):
            st.session_state["_capture_auto_opened"] = False
            st.session_state._bottle_auto_opened = False
        st.session_state._in_bottle_scan = True
    else:
        st.session_state._in_bottle_scan = False

    st.markdown(
        (
            '<div class="scan-hero">'
            f"<h2>{esc(t('scan_snap_title', lang))}</h2>"
            f"<p>{esc(t('scan_snap_hint', lang))}</p>"
            "</div>"
        ),
        unsafe_allow_html=True,
    )

    # Always clear leftover analyse locks so Analyse / Retry / Back never stay stuck.
    _clear_scan_flow_locks(keep_photo=True)

    compressed = render_compress_capture(key="scan_compress_capture", prefix="scan")

    # Auto-analyse only when a brand-new photo just landed (not every Streamlit rerun).
    fp = _scan_photo_fingerprint()
    already = bool(fp) and fp == st.session_state.get("_scan_analyzed_fp")
    fresh = bool(st.session_state.pop("scan_photo_fresh", False))
    if compressed is not None and fresh and fp and not already:
        _execute_bottle_analyse(lang=lang, compressed=compressed)

    if compressed is not None and not st.session_state.get("scan_inline_result"):
        st.caption(t("scan_auto_analyze_hint", lang))
        if st.button(
            t("scan_analyze_btn", lang),
            key="scan_analyze_btn",
            use_container_width=True,
            type="primary",
            disabled=False,
        ):
            st.session_state.pop("_scan_analyzed_fp", None)
            _execute_bottle_analyse(lang=lang, compressed=compressed)

    st.markdown(
        (
            '<div class="vm-capture-block">'
            f'<h4><span class="vm-scan-card-icon">🔍</span>{esc(t("scan_card_search", lang))}</h4>'
            "</div>"
        ),
        unsafe_allow_html=True,
    )
    query = st.text_input(
        t("scan_search", lang),
        key="scan_query",
        placeholder=t("scan_search_ph", lang),
        label_visibility="collapsed",
    )
    if st.button(t("scan_search_btn", lang), use_container_width=True, key="scan_search_go"):
        from scan_bottle import fallback_scan_from_hint

        _clear_scan_flow_locks(keep_photo=True)
        q = (query or "").strip()
        found = None
        try:
            found = search_catalog_scan(q, allow_free_text=True)
        except Exception:  # noqa: BLE001
            found = None
        if found is None:
            from scan_bottle import scan_from_free_text

            if q:
                found = scan_from_free_text(q, source="free_text")
            else:
                found, _hint = fallback_scan_from_hint("magnesium")
                if found is None:
                    found = sample_by_id("demo_swisse_mag") or sample_by_id(
                        SAMPLE_BOTTLES[0]["id"]
                    )
        src = str(getattr(found, "source", "") or "")
        # Search/demo results are complete 4-block answers — never mark as OCR partial.
        if src == "search":
            st.session_state.scan_status_kind = "search"
            st.session_state.scan_status_note = ""
            st.session_state.scan_demo_reason = ""
        elif src == "demo":
            st.session_state.scan_status_kind = "search"
            st.session_state.scan_status_note = t("scan_free_text_note", lang)
            st.session_state.scan_demo_reason = ""
        else:
            st.session_state.scan_status_kind = "search"
            st.session_state.scan_status_note = t("scan_free_text_note", lang)
            st.session_state.scan_demo_reason = ""
        st.session_state.scan_inline_result = True
        st.session_state.scan_needs_pick = False
        st.session_state.scan_match_candidates = []
        st.session_state["_scan_analyzed_fp"] = f"search:{q or 'popular'}"
        st.session_state["_scan_attempted"] = True
        st.session_state["_scan_just_submitted"] = True
        st.session_state.pop("scan_photo_fresh", None)
        st.session_state.pop("_scan_status_banner_drawn", None)
        st.session_state.scan_catalog_miss = False
        _persist_scan(found, kind="search")

    with st.expander(t("scan_demo", lang), expanded=False):
        st.caption(t("scan_demo_hint", lang))
        demo_cols = st.columns(min(4, len(SAMPLE_BOTTLES)))
        for idx, sample in enumerate(SAMPLE_BOTTLES):
            if lang == LANG_ZH:
                label = sample.get("label_zh") or sample.get("label_en")
            elif lang == LANG_KO:
                label = sample.get("label_ko") or sample.get("label_en")
            else:
                label = sample.get("label_en") or sample.get("label_zh")
            with demo_cols[idx % len(demo_cols)]:
                if st.button(label, key=f"demo_{sample['id']}", use_container_width=True):
                    demo = sample_by_id(sample["id"])
                    if demo is None and SAMPLE_BOTTLES:
                        demo = sample_by_id(SAMPLE_BOTTLES[0]["id"])
                    if demo is not None:
                        # Force demo source so UI never treats this as an OCR miss.
                        try:
                            demo.source = "demo"
                        except Exception:  # noqa: BLE001
                            pass
                        _clear_scan_flow_locks(keep_photo=True)
                        st.session_state.scan_inline_result = True
                        st.session_state.scan_needs_pick = False
                        st.session_state.scan_match_candidates = []
                        st.session_state.scan_status_kind = "demo"
                        st.session_state.scan_status_note = t("demo_manual_pick", lang)
                        st.session_state.scan_demo_reason = ""
                        st.session_state["_scan_analyzed_fp"] = f"demo:{sample['id']}"
                        st.session_state["_scan_attempted"] = True
                        st.session_state["_scan_just_submitted"] = True
                        st.session_state.pop("scan_photo_fresh", None)
                        st.session_state.pop("_scan_status_banner_drawn", None)
                        st.session_state.scan_catalog_miss = False
                        _persist_scan(demo, kind="demo")

    with st.expander(t("scan_advanced", lang), expanded=False):
        env_info = load_vision_env(env_path=_ENV_FILE)
        key_state = (
            f"GEMINI={'✓' if env_info.get('GEMINI_API_KEY') == 'set' or env_info.get('GOOGLE_API_KEY') == 'set' else '✗'} · "
            f"OPENAI={'✓' if env_info.get('OPENAI_API_KEY') == 'set' else '✗'}"
        )
        st.caption(t("vision_key_status", lang) + key_state)
        st.caption(t("scan_api_note", lang))

    # Single sticky result renderer — only the current photo SHA + scan_run_id.
    st.session_state.pop("_scan_status_banner_drawn", None)
    scan = None
    if _scan_result_matches_current_upload():
        scan = scan_from_session(st.session_state.get("scan_result"))
    elif st.session_state.get("scan_result") is not None:
        # Stale SKU from a previous bottle / search must not paint over a new shot.
        st.session_state.scan_inline_result = False
    if scan is not None:
        st.session_state.scan_inline_result = True
        kind = (st.session_state.get("scan_status_kind") or "").strip()
        hard_limit_kinds = {"too_large", "session_limit", "daily_limit"}
        st.markdown(
            _scan_stage_html(lang, str(st.session_state.get("scan_pipeline_stage") or "routine")),
            unsafe_allow_html=True,
        )
        _render_scan_status_banner_once(lang)
        cands = st.session_state.get("scan_match_candidates") or []
        if st.session_state.get("scan_needs_pick") and isinstance(cands, list) and len(cands) >= 2:
            from scan_bottle import scan_from_candidate

            st.markdown(
                (
                    '<div class="scan-block">'
                    f'<p class="scan-block-label">{esc(t("scan_pick_candidates", lang))}</p>'
                    "</div>"
                ),
                unsafe_allow_html=True,
            )
            chip_cols = st.columns(min(3, max(1, len(cands[:3]))), gap="small")
            for idx, cand in enumerate(cands[:3]):
                if not isinstance(cand, dict):
                    continue
                title = (
                    f"{cand.get('brand') or ''} · {cand.get('product_name') or ''}"
                ).strip(" ·")
                with chip_cols[idx]:
                    if st.button(
                        title or t("scan_pick_this", lang),
                        key=f"scan_cand_pick_{idx}_{cand.get('sku_id') or idx}",
                        use_container_width=True,
                        type="primary" if idx == 0 else "secondary",
                    ):
                        picked = scan_from_candidate(cand, source="catalog")
                        picked.catalog_locked = True
                        st.session_state.scan_catalog_miss = False
                        _persist_scan(picked)
                        st.session_state.scan_needs_pick = False
                        st.session_state.scan_status_kind = "search"
                        st.session_state.scan_status_note = ""
                        st.rerun()
            # Hold the 4-block result until the user picks — avoid locking a wrong SKU.
        elif kind in hard_limit_kinds:
            c_retry, c_retake = st.columns(2)
            with c_retry:
                if st.button(
                    t("vision_retry", lang),
                    key="scan_vision_retry",
                    use_container_width=True,
                    type="primary",
                    disabled=False,
                ):
                    st.session_state.pop("_scan_analyzed_fp", None)
                    _execute_bottle_analyse(lang=lang, compressed=compressed)
                    scan = scan_from_session(st.session_state.get("scan_result")) or scan
            with c_retake:
                if st.button(
                    t("scan_retake_btn", lang),
                    key="scan_vision_retake",
                    use_container_width=True,
                    disabled=False,
                ):
                    _reset_scan_session(full=False)
                    st.session_state.scan_inline_result = False
                    st.rerun()
        # Always paint the 4-block result after any sample/search/photo attempt.
        # Low-confidence picks wait for the 3-candidate UI first.
        holding_pick = bool(st.session_state.get("scan_needs_pick")) and len(
            st.session_state.get("scan_match_candidates") or []
        ) >= 2
        catalog_miss = bool(st.session_state.get("scan_catalog_miss")) and kind not in {
            "search",
            "demo",
        }
        if catalog_miss:
            detected_brand = (getattr(scan, "brand", None) or "").strip() or "—"
            detected_name = (getattr(scan, "product_name", None) or "").strip() or "—"
            detected_ing = (getattr(scan, "main_ingredient", None) or "").strip()
            st.markdown(
                (
                    '<div class="scan-block">'
                    f'<p class="scan-block-label">{esc(t("scan_detected_label", lang))}</p>'
                    f"<p><strong>{esc(detected_brand)}</strong> · {esc(detected_name)}"
                    + (f" · {esc(detected_ing)}" if detected_ing else "")
                    + "</p>"
                    f'<p><span class="scan-pill">{esc(t("scan_catalog_unregistered", lang))}</span></p>'
                    f"<p>{esc(t('scan_catalog_unregistered_hint', lang))}</p>"
                    "</div>"
                ),
                unsafe_allow_html=True,
            )
            pick_cols = st.columns(4, gap="small")
            for idx, nutrient in enumerate(("Probiotic", "Magnesium", "Vitamin D", "Omega-3")):
                with pick_cols[idx]:
                    if st.button(
                        nutrient,
                        key=f"scan_miss_ing_{nutrient}",
                        use_container_width=True,
                    ):
                        st.session_state.scan_query = nutrient
                        st.session_state["_scan_focus_search"] = True
                        st.rerun()
        try:
            if not holding_pick and not catalog_miss:
                render_scan_result(scan)
        except Exception as exc:  # noqa: BLE001
            import logging

            logging.getLogger("scan_ui").exception("render_scan_result failed: %s", exc)
            # Do NOT re-emit scan_partial_note here — banner SSOT already handled it.
            st.markdown(
                emerald_summary_header_html(
                    brand=getattr(scan, "brand", None) or "VitaMatch",
                    product=getattr(scan, "product_name", None)
                    or getattr(scan, "main_ingredient", None)
                    or "Supplement",
                    ingredient=getattr(scan, "main_ingredient", None) or "",
                    verdict=t("scan_verdict_fair", lang),
                    meta=t("scan_price_live_required", lang),
                ),
                unsafe_allow_html=True,
            )
        b1, b2 = st.columns(2)
        with b1:
            if st.button(
                t("back", lang),
                key="scan_result_back",
                use_container_width=True,
                disabled=False,
            ):
                _reset_scan_session(full=False)
                st.session_state.scan_kind = None
                st.session_state.nav_root = "scan"
                st.rerun()
        with b2:
            if st.button(
                t("start_over", lang),
                key="scan_result_restart",
                use_container_width=True,
                disabled=False,
            ):
                _reset_scan_session(full=True)
                st.session_state.scan_kind = None
                st.session_state.nav_root = "scan"
                st.rerun()


def build_privacy_footer_html(lang: str) -> str:
    """Compact AU .com.au footer: one card, short disclaimer, legal links, ABN line."""
    contact = (os.getenv("VITAMATCH_CONTACT_EMAIL") or "hello@vitamatch.com.au").strip()
    abn = (os.getenv("VITAMATCH_ABN") or "").strip()
    abn_value = abn if abn else t("privacy_abn_pending", lang)
    mail_href = f"mailto:{contact}"
    meta = (
        f"{t('privacy_operated_au', lang)} · "
        f"{t('privacy_abn_label', lang)}: {abn_value} · {contact}"
    )

    link_style = (
        "display:inline-flex;align-items:center;justify-content:center;"
        "padding:0.28rem 0.65rem;border-radius:999px;background:#ECFDF5;"
        "border:1px solid #99F6E4;color:#0F766E;text-decoration:none;"
        "font-size:0.72rem;font-weight:700;line-height:1.2;white-space:nowrap;"
    )
    links = (
        f"<a href='#vm-privacy-policy' style='{link_style}'>"
        f"{esc(t('privacy_link_policy', lang))}</a>"
        f"<a href='#vm-terms-of-use' style='{link_style}'>"
        f"{esc(t('privacy_link_terms', lang))}</a>"
        f"<a href='{esc(mail_href)}' style='{link_style}'>"
        f"{esc(t('privacy_link_contact', lang))}</a>"
    )

    # Collapsed by default — full policy/terms only when tapped.
    details = (
        "<details id='vm-privacy-policy' style='margin:0.45rem 0 0;'>"
        f"<summary style='display:none'>{esc(t('privacy_policy_title', lang))}</summary>"
        "<p style='margin:0.35rem 0 0;color:#64748B;font-size:0.7rem;line-height:1.4;'>"
        f"{esc(t('privacy_policy_body', lang))}</p></details>"
        "<details id='vm-terms-of-use' style='margin:0.25rem 0 0;'>"
        f"<summary style='display:none'>{esc(t('privacy_terms_title', lang))}</summary>"
        "<p style='margin:0.35rem 0 0;color:#64748B;font-size:0.7rem;line-height:1.4;'>"
        f"{esc(t('privacy_terms_body', lang))}</p></details>"
    )

    return (
        "<div id='vm-legal-root' style='font-family:Figtree,Manrope,Segoe UI,sans-serif;"
        "width:100%;box-sizing:border-box;margin:0.55rem 0 0.15rem;'>"
        "<div style='background:#ffffff;border:1px solid #e2e8f0;"
        "border-radius:16px;padding:16px;box-sizing:border-box;"
        "box-shadow:0 2px 10px rgba(15,23,42,0.04);'>"
        "<p style='margin:0;color:#64748B;font-size:11.5px;font-weight:500;"
        "line-height:1.45;overflow-wrap:break-word;word-break:keep-all;'>"
        f"{esc(t('privacy_summary', lang))}</p>"
        "<div style='display:flex;flex-wrap:wrap;gap:0.35rem;margin:0.55rem 0 0;'>"
        f"{links}</div>"
        "<p style='margin:0.55rem 0 0;color:#94A3B8;font-size:11px;font-weight:500;"
        "line-height:1.35;overflow-wrap:anywhere;word-break:break-word;'>"
        f"<a href='{esc(mail_href)}' style='color:#94A3B8;text-decoration:none;'>"
        f"{esc(meta)}</a></p>"
        f"{details}"
        "</div></div>"
        "<script>"
        "(function(){"
        "function openHash(){"
        "var h=(location.hash||'').replace('#','');"
        "if(!h)return;"
        "var el=document.getElementById(h);"
        "if(el&&el.tagName==='DETAILS'){el.open=true;}"
        "}"
        "openHash();"
        "window.addEventListener('hashchange',openHash);"
        "document.querySelectorAll(\"a[href^='#vm-']\").forEach(function(a){"
        "a.addEventListener('click',function(){"
        "var id=a.getAttribute('href').slice(1);"
        "var el=document.getElementById(id);"
        "if(el&&el.tagName==='DETAILS'){el.open=true;}"
        "});"
        "});"
        "})();"
        "</script>"
    )


def render_privacy_footer() -> None:
    """Compact single AU legal footer card (privacy / terms / ABN / contact)."""
    lang = current_lang()
    panel = build_privacy_footer_html(lang)
    components.html(
        (
            "<!DOCTYPE html><html><head><meta charset='utf-8'/>"
            "<style>"
            "html,body{margin:0;padding:0;background:transparent;}"
            "a{color:#0F766E;}"
            "</style></head><body>"
            f"{panel}"
            "</body></html>"
        ),
        height=156,
        scrolling=True,
    )


def main() -> None:
    with timed("initial_load"):
        # Impact meta once per browser session — not every Streamlit rerun.
        _inject_impact_site_verification()
        init_state()
        # Per-run locks / deferred clears (must not survive into the next script run).
        st.session_state.pop("_loc_panel_rendered", None)
        st.session_state.pop("_checkup_panel_rendered", None)
        st.session_state.pop("_medical_disclaimer_rendered", None)
        _apply_pending_other_text_clear()
        # First visit: request browser location once while user_location is empty.
        maybe_auto_geolocate()
        _sync_nav_from_mode()
        render_brand_header()
        render_funnel_strip()

    # Render ONLY the active tab/panel — catalog/indexes warm inside those panels.
    nav_root = st.session_state.get("nav_root") or "symptoms"
    mode = st.session_state.app_mode
    scan_kind = st.session_state.get("scan_kind")

    if nav_root == "scan":
        if not scan_kind:
            render_scan_picker()
        elif scan_kind == "checkup" or mode == "checkup":
            st.session_state.app_mode = "checkup"
            st.session_state.scan_kind = "checkup"
            with timed("scan_checkup_panel"):
                render_checkup_mode()
        else:
            st.session_state.app_mode = "scan"
            st.session_state.scan_kind = "bottle"
            with timed("scan_bottle_panel"):
                render_scan_mode()
    else:
        st.session_state.app_mode = "guide"
        st.session_state.nav_root = "symptoms"
        step = int(st.session_state.flow_step)
        render_progress(step)
        if step <= 1:
            with timed("symptom_step"):
                render_symptom_step()
        elif step == 2:
            with timed("solution_step"):
                render_solution_step()
        else:
            with timed("recommend_step"):
                render_recommend_step()

    # Light footer always; bottom nav preserved for mint/white mobile shell.
    render_medical_disclaimer()
    render_privacy_footer()
    render_bottom_nav()


if __name__ == "__main__":
    main()
