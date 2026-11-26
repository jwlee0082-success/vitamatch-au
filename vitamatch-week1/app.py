#!/usr/bin/env python3
"""VitaMatch AU — English interactive symptom → solution → deals flow."""

from __future__ import annotations

import html
import sqlite3
from pathlib import Path
from typing import Any

import streamlit as st

from database import DB_PATH, get_connection, init_db
from recommend import Recommendation, load_catalog, recommend_supplements

PLACEHOLDER_SVG = (
    "data:image/svg+xml,"
    + html.escape(
        """
<svg xmlns='http://www.w3.org/2000/svg' width='640' height='640' viewBox='0 0 640 640'>
  <defs>
    <linearGradient id='g' x1='0' y1='0' x2='1' y2='1'>
      <stop offset='0%' stop-color='#E8F5F0'/>
      <stop offset='100%' stop-color='#DCE8F5'/>
    </linearGradient>
  </defs>
  <rect width='640' height='640' fill='url(#g)'/>
  <circle cx='320' cy='250' r='78' fill='#B7D8C9'/>
  <rect x='210' y='360' width='220' height='28' rx='14' fill='#A9C3D8'/>
  <rect x='240' y='410' width='160' height='18' rx='9' fill='#C5D6E4'/>
  <text x='320' y='520' text-anchor='middle' font-family='Inter,Arial' font-size='28' fill='#5B6B7A'>No image</text>
</svg>
""".replace("\n", "")
    )
)

SYMPTOMS: list[dict[str, Any]] = [
    {
        "id": "tiredness",
        "emoji": "😮‍💨",
        "title": "Tiredness & Low Energy",
        "blurb": "Afternoon crashes, sluggish mornings, or feeling drained.",
        "goals": ["피로", "fatigue", "energy"],
        "nutrients": [
            {
                "name": "Vitamin B12",
                "query": "vitamin b12",
                "impact": "Low B12 can contribute to fatigue, weakness, and brain fog.",
                "action": "Supporting your levels with **Vitamin B12** may help restore steady energy.",
            },
            {
                "name": "Iron",
                "query": "iron",
                "impact": "Insufficient iron can leave you feeling tired because oxygen delivery drops.",
                "action": "Getting more **Iron** (when appropriate) can be a practical next step.",
            },
            {
                "name": "CoQ10",
                "query": "coq10",
                "impact": "CoQ10 supports cellular energy pathways that power everyday stamina.",
                "action": "**CoQ10** is often considered when energy feels persistently low.",
            },
        ],
    },
    {
        "id": "immunity",
        "emoji": "🤧",
        "title": "Frequent Colds & Low Immunity",
        "blurb": "Catching every office bug or taking longer to bounce back.",
        "goals": ["면역", "immune", "immunity"],
        "nutrients": [
            {
                "name": "Vitamin C",
                "query": "vitamin c",
                "impact": "Vitamin C supports normal immune cell function and recovery.",
                "action": "Prioritising **Vitamin C** can be a simple daily foundation.",
            },
            {
                "name": "Vitamin D",
                "query": "vitamin d",
                "impact": "Low Vitamin D is linked with weaker seasonal immune resilience.",
                "action": "Topping up **Vitamin D** is especially relevant for indoor city lifestyles.",
            },
            {
                "name": "Zinc",
                "query": "zinc",
                "impact": "Zinc plays a role in immune signalling and tissue repair.",
                "action": "A well-dosed **Zinc** product may complement your immunity routine.",
            },
        ],
    },
    {
        "id": "bone_joint",
        "emoji": "🦴",
        "title": "Bone, Joint & Muscle Aches",
        "blurb": "Stiff joints, sore muscles, or worries about bone strength.",
        "goals": ["뼈건강", "관절", "bone", "joint"],
        "nutrients": [
            {
                "name": "Vitamin D",
                "query": "vitamin d",
                "impact": "If you lack Vitamin D, it can lead to low bone density, muscle weakness, fatigue, and reduced immune support.",
                "action": "To help improve your symptoms, getting more **Vitamin D** could be a great start.",
            },
            {
                "name": "Calcium",
                "query": "calcium",
                "impact": "Calcium is a core building block for bone mineralisation.",
                "action": "Pairing lifestyle habits with **Calcium** support can help long-term bone health.",
            },
            {
                "name": "Glucosamine",
                "query": "glucosamine",
                "impact": "Joint comfort routines often focus on cartilage-supportive nutrients.",
                "action": "**Glucosamine** is a common option people explore for joint aches.",
            },
            {
                "name": "Magnesium",
                "query": "magnesium",
                "impact": "Magnesium supports normal muscle function and recovery after activity.",
                "action": "Adding **Magnesium** may help with muscle tightness and evening wind-down.",
            },
        ],
    },
    {
        "id": "sleep_stress",
        "emoji": "😴",
        "title": "Poor Sleep & Stress",
        "blurb": "Racing thoughts at night or restless, shallow sleep.",
        "goals": ["수면", "sleep", "stress", "calm"],
        "nutrients": [
            {
                "name": "Magnesium",
                "query": "magnesium",
                "impact": "Low magnesium intake is often associated with tension and restless sleep.",
                "action": "**Magnesium** is a popular first nutrient people try for calmer evenings.",
            },
            {
                "name": "Ashwagandha",
                "query": "ashwagandha",
                "impact": "Adaptogens are sometimes used when stress feels constantly 'on'.",
                "action": "Look for products highlighting **Ashwagandha** if stress support is your focus.",
            },
        ],
    },
    {
        "id": "focus",
        "emoji": "🧠",
        "title": "Brain Fog & Focus",
        "blurb": "Hard to concentrate through long study or work days.",
        "goals": ["두뇌", "brain", "focus", "memory"],
        "nutrients": [
            {
                "name": "Omega-3",
                "query": "omega-3",
                "impact": "EPA/DHA from fish oil support normal brain and nerve function.",
                "action": "An **Omega-3 / Fish Oil** option is a classic focus-friendly pick.",
            },
            {
                "name": "Vitamin B12",
                "query": "vitamin b12",
                "impact": "B12 helps maintain healthy nerve metabolism tied to mental clarity.",
                "action": "Checking **Vitamin B12** intake can be useful if fogginess lingers.",
            },
        ],
    },
    {
        "id": "circulation",
        "emoji": "❤️",
        "title": "Circulation & Heart Health",
        "blurb": "Want everyday support for heart and blood flow habits.",
        "goals": ["혈행", "heart", "circulation"],
        "nutrients": [
            {
                "name": "Omega-3",
                "query": "omega-3",
                "impact": "Omega-3 fatty acids are widely used in heart-conscious routines.",
                "action": "Choosing a quality **Omega-3 / Fish Oil** deal is a practical starting point.",
            },
            {
                "name": "CoQ10",
                "query": "coq10",
                "impact": "CoQ10 is involved in cellular energy production in high-demand tissues.",
                "action": "**CoQ10** may complement circulation-focused wellness plans.",
            },
        ],
    },
    {
        "id": "eyes",
        "emoji": "👀",
        "title": "Eye Strain & Dry Eyes",
        "blurb": "Screen-heavy days leaving your eyes tired or dry.",
        "goals": ["피부", "focus", "eye"],
        "nutrients": [
            {
                "name": "Vitamin A / Eye-support blends",
                "query": "vitamin a",
                "impact": "Screen fatigue is common; nutrient support is only one piece of eye care.",
                "action": "Look for eye-support formulas and keep **Vitamin A / lutein-style** blends in mind while resting your eyes.",
            },
            {
                "name": "Omega-3",
                "query": "omega-3",
                "impact": "Omega-3s are sometimes included in routines for tear film comfort.",
                "action": "An **Omega-3** product can be a complementary option for eye comfort habits.",
            },
        ],
    },
    {
        "id": "gut",
        "emoji": "🥗",
        "title": "Gut & Digestion",
        "blurb": "Bloating, irregular digestion, or wanting microbiome support.",
        "goals": ["장건강", "gut", "digest", "probiotic"],
        "nutrients": [
            {
                "name": "Probiotics",
                "query": "probiotic",
                "impact": "Gut balance can influence comfort, regularity, and how resilient you feel day to day.",
                "action": "A targeted **Probiotic** is the most direct supplement angle for digestion goals.",
            },
            {
                "name": "Vitamin C",
                "query": "vitamin c",
                "impact": "Overall wellness stacks often include antioxidants alongside gut habits.",
                "action": "**Vitamin C** can sit alongside diet and probiotic choices.",
            },
        ],
    },
]

st.set_page_config(
    page_title="VitaMatch AU",
    page_icon="💊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

CAPSULE_LOGO_SVG = (
    '<svg class="vm-logo" width="44" height="44" viewBox="4 4 56 56" fill="none" '
    'xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
    '<defs>'
    '<linearGradient id="capLeft" x1="8" y1="12" x2="34" y2="52" gradientUnits="userSpaceOnUse">'
    '<stop stop-color="#34D399"/><stop offset="1" stop-color="#10B981"/>'
    '</linearGradient>'
    '<linearGradient id="capRight" x1="28" y1="8" x2="56" y2="48" gradientUnits="userSpaceOnUse">'
    '<stop stop-color="#ECFDF5"/><stop offset="0.45" stop-color="#A7F3D0"/>'
    '<stop offset="1" stop-color="#6EE7B7"/>'
    '</linearGradient>'
    '<linearGradient id="capShine" x1="18" y1="14" x2="28" y2="36" gradientUnits="userSpaceOnUse">'
    '<stop stop-color="#FFFFFF" stop-opacity="0.55"/>'
    '<stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>'
    '</linearGradient>'
    '</defs>'
    '<g transform="rotate(-32 32 32)">'
    '<rect x="12" y="16" width="40" height="32" rx="16" fill="#059669" opacity="0.12"/>'
    '<path d="M12 32c0-8.837 7.163-16 16-16h0c8.837 0 16 7.163 16 16v0c0 8.837-7.163 16-16 16h0C19.163 48 12 40.837 12 32z" '
    'fill="url(#capLeft)" stroke="#059669" stroke-opacity="0.28" stroke-width="1.2"/>'
    '<path d="M28 16h8c8.837 0 16 7.163 16 16v0c0 8.837-7.163 16-16 16h-8V16z" '
    'fill="url(#capRight)" stroke="#6EE7B7" stroke-opacity="0.85" stroke-width="1.2"/>'
    '<path d="M18 20c2.4-3.8 6.2-5.8 9.8-5.8 1.5 0 2.7.2 3.8.7-4.6 1.1-8.2 4.6-9.8 9.2-.9 2.6-1.1 4.8-.9 6.8-2.4-2.8-3.3-6.4-2.9-11z" '
    'fill="url(#capShine)"/>'
    '<circle cx="42" cy="25.5" r="2.4" fill="#FFFFFF" fill-opacity="0.55"/>'
    '</g></svg>'
)

st.markdown(
    """
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap');

  :root {
    --bg: #F8FAFC;
    --bg-tint: #F2F7F5;
    --card: #FFFFFF;
    --ink: #0F172A;
    --muted: #64748B;
    --line: #E2E8F0;
    --mint: #10B981;
    --mint-deep: #059669;
    --mint-soft: #ECFDF5;
    --sage: #A7F3D0;
    --coral: #F43F5E;
    --coral-soft: #FFF1F2;
    --navy: #0F172A;
    --radius: 18px;
  }

  html, body, [class*="css"] {
    font-family: 'Inter', 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
    color: var(--ink);
    letter-spacing: -0.01em;
  }
  .stApp {
    background:
      radial-gradient(920px 420px at 8% -12%, #E8F8F1 0%, transparent 58%),
      radial-gradient(760px 380px at 100% 0%, #EEF4FF 0%, transparent 52%),
      linear-gradient(180deg, var(--bg-tint) 0%, var(--bg) 42%, #F8FAFC 100%);
  }
  header[data-testid="stHeader"] { background: transparent; }
  #MainMenu, footer, [data-testid="stDeployButton"], [data-testid="stStatusWidget"],
  section[data-testid="stSidebar"] { display: none !important; }
  .block-container {
    max-width: 980px;
    padding-top: 1.15rem !important;
    padding-bottom: 3rem !important;
  }

  .vm-header {
    display: flex;
    flex-direction: column;
    gap: 0.18rem;
    margin-bottom: 0.35rem;
  }
  .vm-brand-row {
    display: flex;
    align-items: center;
    gap: 0.75rem;
  }
  .vm-logo {
    flex-shrink: 0;
    display: block;
    filter: drop-shadow(0 6px 14px rgba(16,185,129,0.18));
  }
  .vm-title-row {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    min-height: 44px;
  }
  .vm-name {
    margin: 0 !important;
    padding: 0 !important;
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
    font-size: 1.55rem;
    font-weight: 800;
    letter-spacing: -0.04em;
    color: #0F172A;
    line-height: 1 !important;
  }
  .vm-au {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    background: #ECFDF5;
    color: #059669;
    border: 1px solid #A7F3D0;
    border-radius: 999px;
    padding: 0.18rem 0.55rem;
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
    font-size: 0.78rem;
    font-weight: 800;
    letter-spacing: 0.04em;
  }
  .vm-tagline {
    margin: 0;
    padding-left: calc(44px + 0.75rem);
    color: var(--muted);
    font-family: 'Inter', sans-serif;
    font-size: 0.9rem;
    font-weight: 500;
    letter-spacing: -0.01em;
  }

  .progress {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 0.55rem;
    margin: 1rem 0 1.35rem;
  }
  .step-pill {
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 999px;
    padding: 0.58rem 0.85rem;
    text-align: center;
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
    font-size: 0.8rem;
    font-weight: 700;
    letter-spacing: -0.01em;
    color: var(--muted);
    box-shadow: 0 1px 2px rgba(15,23,42,0.03);
  }
  .step-pill.active {
    background: #0F172A;
    border-color: #0F172A;
    color: #fff;
  }
  .step-pill.done {
    background: var(--mint-soft);
    border-color: #A7F3D0;
    color: var(--mint-deep);
  }

  .hero-copy h2 {
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
    font-size: clamp(1.4rem, 3vw, 1.85rem);
    font-weight: 800;
    letter-spacing: -0.035em;
    margin: 0 0 0.45rem;
    color: #0F172A;
  }
  .hero-copy p {
    color: var(--muted);
    margin: 0 0 1rem;
    line-height: 1.6;
    font-weight: 400;
    font-size: 0.98rem;
  }

  .symptom-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.75rem;
  }
  @media (max-width: 720px) {
    .symptom-grid { grid-template-columns: 1fr; }
  }
  .symptom-card {
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 20px;
    padding: 1rem 1rem 0.85rem;
    min-height: 132px;
    transition: border-color .15s ease, transform .15s ease, box-shadow .15s ease;
  }
  .symptom-card:hover {
    transform: translateY(-2px);
    box-shadow: 0 10px 24px rgba(15,23,42,0.05);
  }
  .symptom-card.selected {
    border-color: #10B981;
    background: linear-gradient(180deg, #ECFDF5 0%, #FFFFFF 68%);
    box-shadow: 0 0 0 3px rgba(16,185,129,0.12);
  }
  .symptom-emoji { font-size: 1.45rem; }
  .symptom-title {
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
    font-weight: 750;
    font-size: 1.02rem;
    margin: 0.35rem 0 0.2rem;
    letter-spacing: -0.02em;
  }
  .symptom-blurb { color: var(--muted); font-size: 0.86rem; line-height: 1.45; margin: 0; font-weight: 400; }
  .selected-dot {
    display: inline-block;
    margin-top: 0.55rem;
    font-size: 0.75rem;
    font-weight: 700;
    color: var(--mint);
  }

  .solution-card {
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 20px;
    padding: 1rem 1.05rem;
    margin-bottom: 0.75rem;
  }
  .solution-card h3 {
    margin: 0 0 0.35rem;
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
    font-size: 1.05rem;
    font-weight: 750;
    letter-spacing: -0.02em;
  }
  .solution-card p { color: var(--muted); margin: 0.25rem 0; line-height: 1.55; font-size: 0.92rem; font-weight: 400; }

  .deal-card {
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 20px;
    overflow: hidden;
    height: 100%;
    display: flex;
    flex-direction: column;
    box-shadow: 0 1px 2px rgba(15,23,42,0.03);
  }
  .deal-img-wrap {
    background: #EEF3F0;
    aspect-ratio: 1 / 1;
    display: grid;
    place-items: center;
    overflow: hidden;
  }
  .deal-img-wrap img {
    width: 100%;
    height: 100%;
    object-fit: contain;
    background: #fff;
  }
  .deal-body { padding: 0.85rem 0.9rem 1rem; display: flex; flex-direction: column; gap: 0.35rem; flex: 1; }
  .rank {
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
    background: var(--navy);
    color: #fff;
    border-radius: 999px;
    padding: 0.15rem 0.5rem;
    font-size: 0.72rem;
    font-weight: 700;
  }
  .rank.best { background: #059669; }
  .store {
    display: inline-flex;
    border-radius: 999px;
    padding: 0.15rem 0.5rem;
    font-size: 0.72rem;
    font-weight: 700;
    background: #F1F4F2;
    color: var(--navy);
  }
  .off {
    display: inline-flex;
    border-radius: 999px;
    padding: 0.15rem 0.5rem;
    font-size: 0.72rem;
    font-weight: 700;
    background: var(--coral-soft);
    color: var(--coral);
  }
  .deal-brand { color: var(--muted); font-size: 0.75rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; }
  .deal-title {
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
    font-weight: 750;
    font-size: 0.98rem;
    line-height: 1.3;
    margin: 0;
    min-height: 2.5em;
    letter-spacing: -0.02em;
  }
  .deal-price {
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
    font-size: 1.35rem;
    font-weight: 800;
    letter-spacing: -0.03em;
  }
  .deal-was { color: var(--muted); text-decoration: line-through; font-size: 0.82rem; margin-left: 0.35rem; }
  .deal-unit { color: var(--muted); font-size: 0.78rem; font-weight: 600; }
  .deal-why { color: #4F5F58; font-size: 0.8rem; line-height: 1.4; min-height: 2.4em; }
  .deal-cta {
    margin-top: auto;
    display: inline-flex;
    justify-content: center;
    width: 100%;
    background: #0F172A;
    color: #fff !important;
    text-decoration: none !important;
    border-radius: 14px;
    padding: 0.65rem 0.8rem;
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
    font-weight: 700;
    font-size: 0.88rem;
    letter-spacing: -0.01em;
  }
  .empty {
    background: var(--card);
    border: 1px dashed var(--line);
    border-radius: 20px;
    padding: 1.4rem;
    text-align: center;
    color: var(--muted);
  }
  .disclaimer {
    color: var(--muted);
    font-size: 0.78rem;
    margin-top: 1.2rem;
    font-weight: 400;
  }

  div.stButton > button {
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif !important;
    font-weight: 700 !important;
    border-radius: 999px !important;
    letter-spacing: -0.01em;
  }
  div.stButton > button[kind="primary"] {
    background: #0F172A !important;
    border-color: #0F172A !important;
  }
</style>
""",
    unsafe_allow_html=True,
)


def esc(value: Any) -> str:
    return html.escape("" if value is None else str(value))


def init_state() -> None:
    defaults = {
        "flow_step": 1,
        "selected_symptoms": [],
        "selected_nutrients": [],
        "result_retailer": "All",
        "result_budget": 80,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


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
    # Keep header HTML on one unindented line so Streamlit markdown
    # does not treat indented markup as a fenced code block.
    header = (
        '<div class="vm-header">'
        '<div class="vm-brand-row">'
        f"{CAPSULE_LOGO_SVG}"
        '<div class="vm-title-row">'
        '<h1 class="vm-name">VitaMatch</h1>'
        '<span class="vm-au">AU</span>'
        "</div></div>"
        '<p class="vm-tagline">Smart supplement guide &amp; lowest AU prices</p>'
        "</div>"
    )
    st.markdown(header, unsafe_allow_html=True)


def render_progress(step: int) -> None:
    labels = ["1. Symptoms", "2. Solution", "3. Recommend"]
    pills = []
    for i, label in enumerate(labels, start=1):
        cls = "step-pill"
        if i == step:
            cls += " active"
        elif i < step:
            cls += " done"
        pills.append(f'<div class="{cls}">{html.escape(label)}</div>')
    st.markdown(
        f'<div class="progress">{"".join(pills)}</div>',
        unsafe_allow_html=True,
    )


def symptom_by_id(symptom_id: str) -> dict[str, Any] | None:
    for item in SYMPTOMS:
        if item["id"] == symptom_id:
            return item
    return None


def gather_nutrients(selected_ids: list[str]) -> list[dict[str, Any]]:
    """Deduplicate nutrients across selected symptoms, preserving order."""
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for sid in selected_ids:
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
    return out


def gather_goals(selected_ids: list[str]) -> list[str]:
    goals: list[str] = []
    for sid in selected_ids:
        symptom = symptom_by_id(sid)
        if not symptom:
            continue
        goals.extend(symptom["goals"])
    # unique preserve order
    seen: set[str] = set()
    out = []
    for g in goals:
        if g not in seen:
            seen.add(g)
            out.append(g)
    return out


def safe_image_url(url: str | None) -> str:
    if not url:
        return PLACEHOLDER_SVG
    cleaned = str(url).strip()
    if not cleaned or "static.example" in cleaned:
        return PLACEHOLDER_SVG
    if cleaned.startswith("//"):
        return "https:" + cleaned
    if cleaned.startswith("http://") or cleaned.startswith("https://") or cleaned.startswith("data:"):
        return cleaned
    return PLACEHOLDER_SVG


def render_symptom_step() -> None:
    st.markdown(
        """
        <div class="hero-copy">
          <h2>What symptoms or health concerns are you experiencing right now?</h2>
          <p>
            We take supplements to maintain and improve our health.
            What symptoms are you feeling right now? Select one or more cards to continue.
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    selected: list[str] = list(st.session_state.selected_symptoms)
    cols = st.columns(2, gap="medium")
    for idx, symptom in enumerate(SYMPTOMS):
        col = cols[idx % 2]
        is_on = symptom["id"] in selected
        with col:
            st.markdown(
                f"""
                <div class="symptom-card {'selected' if is_on else ''}">
                  <div class="symptom-emoji">{symptom['emoji']}</div>
                  <div class="symptom-title">{esc(symptom['title'])}</div>
                  <p class="symptom-blurb">{esc(symptom['blurb'])}</p>
                  <div class="selected-dot">{'✓ Selected' if is_on else '&nbsp;'}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            label = "Deselect" if is_on else "Select"
            if st.button(
                f"{label} · {symptom['title']}",
                key=f"sym_{symptom['id']}",
                use_container_width=True,
            ):
                if is_on:
                    selected = [s for s in selected if s != symptom["id"]]
                else:
                    selected = selected + [symptom["id"]]
                st.session_state.selected_symptoms = selected
                st.rerun()

    st.write("")
    disabled = len(st.session_state.selected_symptoms) < 1
    if st.button(
        "Next: See My Solution →",
        type="primary",
        use_container_width=True,
        disabled=disabled,
    ):
        # Seed nutrient selections from chosen symptoms
        nutrients = gather_nutrients(st.session_state.selected_symptoms)
        st.session_state.selected_nutrients = [n["name"] for n in nutrients]
        st.session_state.flow_step = 2
        st.rerun()
    if disabled:
        st.caption("Select at least one symptom to continue.")


def render_solution_step() -> None:
    selected_ids = st.session_state.selected_symptoms
    nutrients = gather_nutrients(selected_ids)
    titles = [
        symptom_by_id(sid)["title"]
        for sid in selected_ids
        if symptom_by_id(sid)
    ]

    st.markdown(
        f"""
        <div class="hero-copy">
          <h2>Here is what your body may need</h2>
          <p>
            Based on <b>{esc(', '.join(titles))}</b>, these nutrients are commonly discussed
            as supportive options. This is educational guidance — not medical advice.
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not nutrients:
        st.markdown(
            '<div class="empty">No nutrient suggestions found. Go back and pick symptoms again.</div>',
            unsafe_allow_html=True,
        )
    else:
        current = set(st.session_state.selected_nutrients)
        updated: list[str] = []
        for nutrient in nutrients:
            checked = st.checkbox(
                f"{nutrient['name']} (from {nutrient['from_symptom']})",
                value=nutrient["name"] in current or not current,
                key=f"nut_{nutrient['name']}",
            )
            action_html = (
                esc(nutrient["action"])
                .replace("**", "")
            )
            # Re-emphasize nutrient name if present in plain action text
            action_html = action_html.replace(
                esc(nutrient["name"]),
                f"<b>{esc(nutrient['name'])}</b>",
            )
            st.markdown(
                f"""
                <div class="solution-card">
                  <h3>{esc(nutrient['name'])}</h3>
                  <p>{esc(nutrient['impact'])}</p>
                  <p>{action_html}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if checked:
                updated.append(nutrient["name"])
        st.session_state.selected_nutrients = updated

    c1, c2 = st.columns(2)
    with c1:
        if st.button("← Back", use_container_width=True):
            st.session_state.flow_step = 1
            st.rerun()
    with c2:
        can_next = len(st.session_state.selected_nutrients) >= 1
        if st.button(
            "Find Cheapest Stores →",
            type="primary",
            use_container_width=True,
            disabled=not can_next,
        ):
            st.session_state.flow_step = 3
            st.rerun()


def nutrient_queries(selected_names: list[str]) -> list[str]:
    mapping = {
        n["name"]: n["query"]
        for s in SYMPTOMS
        for n in s["nutrients"]
    }
    return [mapping.get(name, name) for name in selected_names]


def render_deal_card(rank: int, row: Recommendation) -> str:
    img = safe_image_url(row.image_url)
    store = row.best_retailer or "Store"
    off = (
        f'<span class="off">{int(round(row.discount_pct))}% OFF</span>'
        if row.discount_pct is not None and row.discount_pct > 0
        else ""
    )
    was = (
        f'<span class="deal-was">A${row.regular_price:.2f}</span>'
        if row.regular_price is not None and row.regular_price > row.sale_price
        else ""
    )
    unit = (
        f"A${row.unit_price:.4f} / unit"
        if row.unit_price is not None
        else "Unit price n/a"
    )
    why = (row.reason or "Matched to your selected nutrients and current deals.").split(";")[0].strip()
    if len(why) > 140:
        why = why[:137] + "…"
    rank_cls = "rank best" if rank == 1 else "rank"
    rank_label = "Lowest price" if rank == 1 else f"#{rank} by price"
    cta = (
        f'<a class="deal-cta" href="{esc(row.product_url)}" target="_blank" rel="noopener noreferrer">View Deal ↗</a>'
        if row.product_url
        else '<span class="deal-cta" style="opacity:.5">Link unavailable</span>'
    )
    # Use onerror placeholder via JS-free approach: wrap in object? Streamlit markdown img onerror doesn't work well.
    # We'll inject via components later per-card if needed; for now use safe URL.
    return f"""
    <article class="deal-card">
      <div class="deal-img-wrap">
        <img src="{esc(img)}" alt="{esc(row.product_name)}" loading="lazy"
             onerror="this.onerror=null;this.src='{PLACEHOLDER_SVG}';" />
      </div>
      <div class="deal-body">
        <div style="display:flex;gap:0.35rem;flex-wrap:wrap;align-items:center;">
          <span class="{rank_cls}">{rank_label}</span>
          <span class="store">{esc(store)}</span>
          {off}
        </div>
        <div class="deal-brand">{esc(row.brand)}</div>
        <h3 class="deal-title">{esc(row.product_name)}</h3>
        <div class="deal-unit">{esc(row.main_ingredient or 'Supplement')} · {esc(unit)}</div>
        <div>
          <span class="deal-price">A${row.sale_price:.2f}</span>{was}
        </div>
        <div class="deal-why">{esc(why)}</div>
        {cta}
      </div>
    </article>
    """


def render_recommend_step() -> None:
    st.markdown(
        """
        <div class="hero-copy">
          <h2>Best deals for your plan — sorted by lowest price</h2>
          <p>
            We matched your selected nutrients to live retailer deals and ranked them
            from cheapest sale price to higher ones.
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not db_ready():
        st.markdown(
            '<div class="empty">No deal data found yet. Run the scrapers and '
            "<code>normalize_products.py</code> first, then refresh this page.</div>",
            unsafe_allow_html=True,
        )
        if st.button("← Back to Solution"):
            st.session_state.flow_step = 2
            st.rerun()
        return

    f1, f2, f3 = st.columns([1.1, 1.1, 1])
    with f1:
        retailer = st.selectbox(
            "Retailer filter",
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
            "Max budget (AUD)",
            min_value=5,
            max_value=120,
            value=int(st.session_state.result_budget),
            step=5,
        )
        st.session_state.result_budget = budget
    with f3:
        limit = st.selectbox("Show top", options=[6, 9, 12, 15], index=1)

    goals = gather_goals(st.session_state.selected_symptoms)
    prefer = nutrient_queries(st.session_state.selected_nutrients)

    try:
        catalog = load_catalog(DB_PATH)
        rows = recommend_supplements(
            health_goal=goals or None,
            prefer_ingredients=prefer or None,
            max_price=float(budget),
            retailer=None if retailer == "All" else retailer,
            limit=max(limit * 3, 30),  # fetch extra then hard-sort by price
            catalog=catalog,
        )
    except Exception as exc:  # noqa: BLE001
        st.error(f"Could not load recommendations: {exc}")
        rows = []

    # Hard sort by lowest sale price for the Step 3 experience
    rows = sorted(rows, key=lambda r: (r.sale_price, -(r.discount_pct or 0), r.brand))
    rows = rows[: int(limit)]

    if not rows:
        st.markdown(
            '<div class="empty">No matching deals for this combination. '
            "Try raising your budget, clearing the retailer filter, or adjusting nutrients.</div>",
            unsafe_allow_html=True,
        )
    else:
        # Render in rows of 3
        for i in range(0, len(rows), 3):
            cols = st.columns(3, gap="medium")
            chunk = rows[i : i + 3]
            for col, row, rank in zip(cols, chunk, range(i + 1, i + 1 + len(chunk))):
                with col:
                    try:
                        st.markdown(render_deal_card(rank, row), unsafe_allow_html=True)
                    except Exception:
                        st.info(f"{row.brand} · {row.product_name} · A${row.sale_price:.2f}")

    st.write("")
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("← Back", use_container_width=True):
            st.session_state.flow_step = 2
            st.rerun()
    with c2:
        if st.button("Start Over", use_container_width=True):
            st.session_state.flow_step = 1
            st.session_state.selected_symptoms = []
            st.session_state.selected_nutrients = []
            st.session_state.result_retailer = "All"
            st.session_state.result_budget = 80
            st.rerun()
    with c3:
        st.caption("Educational demo only")


def main() -> None:
    init_state()
    render_brand_header()
    step = int(st.session_state.flow_step)
    render_progress(step)

    if step <= 1:
        render_symptom_step()
    elif step == 2:
        render_solution_step()
    else:
        render_recommend_step()

    st.markdown(
        '<p class="disclaimer">Not medical advice. Speak with a qualified clinician before starting supplements, '
        "especially if you are pregnant, taking medication, or managing a condition.</p>",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
