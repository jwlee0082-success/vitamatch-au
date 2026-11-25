#!/usr/bin/env python3
"""VitaMatch AU — modern wellness fintech Streamlit dashboard."""

from __future__ import annotations

import html
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from database import BASE_DIR, DB_PATH, get_connection, init_db
from recommend import Recommendation, recommend_supplements

PRICE_CSV = BASE_DIR / "price_comparison.csv"

GOAL_OPTIONS = [
    "전체",
    "피로",
    "면역",
    "뼈건강",
    "혈행",
    "수면",
    "관절",
    "피부",
    "두뇌",
    "장건강",
    "눈건강",
    "간건강",
    "임신",
    "여성건강",
    "남성건강",
]
RETAILER_FILTERS = ["전체", "Chemist Warehouse", "Coles", "Woolworths"]
DISCOUNT_FILTERS = ["전체", "30%+", "50% 하프프라이스"]

RETAILER_STYLE = {
    "Chemist Warehouse": ("#FFF3CD", "#C0392B", "CW"),
    "Coles": ("#FDECEA", "#E01A22", "Coles"),
    "Woolworths": ("#E8F5E9", "#178841", "Woolies"),
}

st.set_page_config(
    page_title="VitaMatch AU",
    page_icon="💊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
<style>
  @import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css');

  :root {
    --bg: #F7F8FA;
    --card: #FFFFFF;
    --ink: #1E272E;
    --muted: #8B95A1;
    --line: #EEF0F3;
    --mint: #00B894;
    --mint-soft: #E6F8F3;
    --coral: #FF4757;
    --coral-soft: #FFE8EA;
    --navy: #1E272E;
    --radius: 20px;
    --shadow: 0 4px 20px rgba(0,0,0,0.04);
    --shadow-hover: 0 12px 28px rgba(0,0,0,0.08);
  }

  html, body, [class*="css"] {
    font-family: 'Pretendard', 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  }

  .stApp { background: var(--bg); color: var(--ink); }

  /* Hide Streamlit chrome */
  header[data-testid="stHeader"] { background: transparent; }
  #MainMenu, footer, header [data-testid="stToolbar"],
  div[data-testid="stDecoration"],
  a[href*="streamlit.io"],
  button[kind="header"],
  [data-testid="stStatusWidget"],
  [data-testid="stDeployButton"],
  [data-testid="stToolbarModeToggle"] {
    display: none !important;
    visibility: hidden !important;
  }
  section[data-testid="stSidebar"] { display: none !important; }
  .block-container {
    padding-top: 1.25rem !important;
    padding-bottom: 3rem !important;
    max-width: 1200px;
  }

  .vm-hero {
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
    margin-bottom: 1.25rem;
  }
  .vm-kicker {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    width: fit-content;
    background: var(--mint-soft);
    color: var(--mint);
    font-size: 0.78rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    padding: 0.35rem 0.7rem;
    border-radius: 999px;
  }
  .vm-hero h1 {
    margin: 0;
    font-size: clamp(1.8rem, 3vw, 2.4rem);
    font-weight: 800;
    letter-spacing: -0.03em;
    color: var(--navy);
  }
  .vm-hero p {
    margin: 0;
    color: var(--muted);
    font-size: 1.02rem;
  }

  .bento {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 0.9rem;
    margin: 0.4rem 0 1.3rem;
  }
  @media (max-width: 960px) {
    .bento { grid-template-columns: repeat(2, 1fr); }
  }
  .bento-card {
    background: var(--card);
    border-radius: var(--radius);
    box-shadow: var(--shadow);
    padding: 1.1rem 1.15rem;
    border: 1px solid var(--line);
    transition: transform .2s ease, box-shadow .2s ease;
    min-height: 112px;
  }
  .bento-card:hover {
    transform: translateY(-3px);
    box-shadow: var(--shadow-hover);
  }
  .bento-icon {
    width: 34px; height: 34px;
    border-radius: 10px;
    display: grid; place-items: center;
    font-size: 1rem;
    margin-bottom: 0.7rem;
  }
  .bento-label {
    color: var(--muted);
    font-size: 0.82rem;
    font-weight: 600;
  }
  .bento-value {
    margin-top: 0.2rem;
    font-size: 1.55rem;
    font-weight: 800;
    letter-spacing: -0.03em;
    color: var(--navy);
  }
  .bento-value.mint { color: var(--mint); }
  .bento-value.coral { color: var(--coral); }

  .filter-shell {
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 24px;
    box-shadow: var(--shadow);
    padding: 1rem 1.1rem 0.35rem;
    margin-bottom: 1.1rem;
  }
  .filter-label {
    font-size: 0.78rem;
    font-weight: 700;
    color: var(--muted);
    letter-spacing: 0.04em;
    text-transform: uppercase;
    margin-bottom: 0.15rem;
  }

  .product-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 1rem;
  }
  @media (max-width: 1100px) {
    .product-grid { grid-template-columns: repeat(2, 1fr); }
  }
  @media (max-width: 700px) {
    .product-grid { grid-template-columns: 1fr; }
  }
  .product-card {
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    box-shadow: var(--shadow);
    padding: 1.05rem 1.1rem 1.15rem;
    display: flex;
    flex-direction: column;
    gap: 0.7rem;
    min-height: 320px;
    transition: transform .2s ease, box-shadow .2s ease;
  }
  .product-card:hover {
    transform: translateY(-3px);
    box-shadow: var(--shadow-hover);
  }
  .badge-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
    align-items: center;
  }
  .badge {
    display: inline-flex;
    align-items: center;
    gap: 0.2rem;
    border-radius: 999px;
    padding: 0.22rem 0.55rem;
    font-size: 0.72rem;
    font-weight: 700;
  }
  .badge-score {
    background: #F1F3F5;
    color: var(--navy);
  }
  .badge-off {
    background: var(--coral-soft);
    color: var(--coral);
  }
  .pc-brand {
    color: var(--muted);
    font-size: 0.8rem;
    font-weight: 700;
    letter-spacing: 0.02em;
  }
  .pc-title {
    margin: 0.1rem 0 0;
    font-size: 1.08rem;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: var(--navy);
    line-height: 1.3;
  }
  .spec-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
  }
  .spec {
    background: #F4F6F8;
    color: #4B5563;
    border-radius: 8px;
    padding: 0.22rem 0.45rem;
    font-size: 0.75rem;
    font-weight: 600;
  }
  .price-box {
    background: linear-gradient(180deg, #F8FFFC 0%, #F3FBF8 100%);
    border: 1px solid #D7F3EA;
    border-radius: 14px;
    padding: 0.75rem 0.85rem;
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    gap: 0.5rem;
  }
  .was {
    color: var(--muted);
    text-decoration: line-through;
    font-size: 0.82rem;
  }
  .now {
    color: var(--navy);
    font-size: 1.45rem;
    font-weight: 800;
    letter-spacing: -0.03em;
    line-height: 1;
  }
  .unit-badge {
    background: #FFFFFF;
    border: 1px solid var(--line);
    border-radius: 999px;
    padding: 0.3rem 0.55rem;
    font-size: 0.72rem;
    font-weight: 700;
    color: #4B5563;
    white-space: nowrap;
  }
  .reason-list {
    list-style: none;
    padding: 0;
    margin: 0;
    display: flex;
    flex-direction: column;
    gap: 0.28rem;
  }
  .reason-list li {
    font-size: 0.82rem;
    color: #4B5563;
    display: flex;
    gap: 0.35rem;
    align-items: flex-start;
  }
  .reason-list li::before {
    content: "✓";
    color: var(--mint);
    font-weight: 800;
    flex-shrink: 0;
  }
  .cta {
    margin-top: auto;
    display: inline-flex;
    justify-content: center;
    align-items: center;
    width: 100%;
    background: var(--navy);
    color: #fff !important;
    text-decoration: none !important;
    border-radius: 12px;
    padding: 0.72rem 0.9rem;
    font-size: 0.9rem;
    font-weight: 700;
    transition: background .15s ease, transform .15s ease;
  }
  .cta:hover {
    background: #2C3A45;
    transform: translateY(-1px);
  }
  .cta.disabled {
    background: #D1D5DB;
    pointer-events: none;
  }
  .empty-panel {
    background: var(--card);
    border: 1px dashed #D8DEE6;
    border-radius: var(--radius);
    padding: 2rem;
    text-align: center;
    color: var(--muted);
  }
  .section-title {
    font-size: 1.15rem;
    font-weight: 800;
    color: var(--navy);
    margin: 0.2rem 0 0.8rem;
    letter-spacing: -0.02em;
  }

  /* Streamlit widget polish */
  div[data-testid="stTabs"] button {
    font-weight: 700 !important;
  }
  div[data-baseweb="select"] > div,
  div[data-testid="stNumberInput"] input,
  div[data-testid="stTextInput"] input {
    border-radius: 12px !important;
  }
</style>
""",
    unsafe_allow_html=True,
)


def esc(value: Any) -> str:
    return html.escape("" if value is None else str(value))


def safe_query_df(sql: str, db_path: Path = DB_PATH) -> pd.DataFrame:
    try:
        if not db_path.exists():
            return pd.DataFrame()
        init_db(db_path)
        with get_connection(db_path) as conn:
            return pd.read_sql_query(sql, conn)
    except (sqlite3.Error, pd.errors.DatabaseError, ValueError, OSError) as exc:
        st.caption(f"DB 조회를 건너뜁니다: {exc}")
        return pd.DataFrame()


def load_metrics(db_path: Path = DB_PATH) -> dict[str, Any]:
    metrics = {
        "master_count": 0,
        "deal_count": 0,
        "max_discount": None,
        "avg_sale": None,
    }
    try:
        if not db_path.exists():
            return metrics
        init_db(db_path)
        with get_connection(db_path) as conn:
            metrics["master_count"] = conn.execute(
                "SELECT COUNT(*) AS n FROM products_master"
            ).fetchone()["n"]
            metrics["deal_count"] = conn.execute(
                "SELECT COUNT(*) AS n FROM weekly_deals"
            ).fetchone()["n"]
            row = conn.execute(
                """
                SELECT MAX(discount_pct) AS max_d, AVG(sale_price) AS avg_s
                FROM weekly_deals
                WHERE sale_price IS NOT NULL
                """
            ).fetchone()
            metrics["max_discount"] = row["max_d"]
            metrics["avg_sale"] = row["avg_s"]
    except Exception as exc:  # noqa: BLE001
        st.caption(f"요약 지표를 일부만 표시합니다 ({exc})")
    return metrics


def load_price_comparison(path: Path = PRICE_CSV) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception as exc:  # noqa: BLE001
        st.caption(f"price_comparison.csv 읽기 실패: {exc}")
        return pd.DataFrame()


def reason_bullets(reason: str | None, limit: int = 3) -> list[str]:
    if not reason:
        return ["현재 딜 기준으로 추천"]
    parts = [p.strip() for p in str(reason).split(";") if p.strip()]
    cleaned: list[str] = []
    for part in parts:
        text = part
        for prefix in ("목표 태그 일치:", "선호 성분 포함:", "예산 적합", "고할인", "할인"):
            if text.startswith(prefix) or prefix in text[:12]:
                break
        cleaned.append(text)
    return cleaned[:limit] or ["현재 딜 기준으로 추천"]


def retailer_badge(retailer: str | None) -> str:
    style = RETAILER_STYLE.get(retailer or "", ("#F1F3F5", "#1E272E", retailer or "Store"))
    bg, fg, label = style
    return (
        f'<span class="badge" style="background:{bg};color:{fg};">'
        f"{esc(label)}</span>"
    )


def render_product_cards(rows: list[Recommendation]) -> None:
    if not rows:
        st.markdown(
            '<div class="empty-panel">조건에 맞는 추천이 없어요. '
            "목표·예산·할인 필터를 조금 느슨하게 바꿔보세요.</div>",
            unsafe_allow_html=True,
        )
        return

    chunks: list[str] = ['<div class="product-grid">']
    for r in rows:
        off = (
            f'<span class="badge badge-off">🔥 {int(round(r.discount_pct))}% OFF</span>'
            if r.discount_pct is not None and r.discount_pct > 0
            else ""
        )
        score = f'<span class="badge badge-score">✨ {r.score:.0f}점</span>'
        was = (
            f'<div class="was">A${r.regular_price:.2f}</div>'
            if r.regular_price is not None and r.regular_price > (r.sale_price or 0)
            else '<div class="was">&nbsp;</div>'
        )
        unit = (
            f"A${r.unit_price:.4f} / ea"
            if r.unit_price is not None
            else "단가 정보 없음"
        )
        specs = []
        if r.main_ingredient:
            specs.append(f'<span class="spec">{esc(r.main_ingredient)}</span>')
        if r.health_tags:
            for tag in str(r.health_tags).split(",")[:3]:
                tag = tag.strip()
                if tag:
                    specs.append(f'<span class="spec">{esc(tag)}</span>')
        bullets = "".join(
            f"<li>{esc(item)}</li>" for item in reason_bullets(r.reason)
        )
        if r.product_url:
            cta = (
                f'<a class="cta" href="{esc(r.product_url)}" target="_blank" '
                f'rel="noopener noreferrer">최저가 보러가기 →</a>'
            )
        else:
            cta = '<span class="cta disabled">링크 없음</span>'

        chunks.append(
            f"""
            <article class="product-card">
              <div class="badge-row">
                {retailer_badge(r.best_retailer)}
                {off}
                {score}
              </div>
              <div>
                <div class="pc-brand">{esc(r.brand)}</div>
                <h3 class="pc-title">{esc(r.product_name)}</h3>
              </div>
              <div class="spec-row">{''.join(specs) or '<span class="spec">스펙 미정</span>'}</div>
              <div class="price-box">
                <div>
                  {was}
                  <div class="now">A${r.sale_price:.2f}</div>
                </div>
                <div class="unit-badge">{esc(unit)}</div>
              </div>
              <ul class="reason-list">{bullets}</ul>
              {cta}
            </article>
            """
        )
    chunks.append("</div>")
    st.markdown("\n".join(chunks), unsafe_allow_html=True)


def render_bento(metrics: dict[str, Any]) -> None:
    max_d = (
        f"{metrics['max_discount']:.0f}%"
        if metrics.get("max_discount") is not None
        else "—"
    )
    avg_s = (
        f"A${metrics['avg_sale']:.2f}"
        if metrics.get("avg_sale") is not None
        else "—"
    )
    st.markdown(
        f"""
        <div class="bento">
          <div class="bento-card">
            <div class="bento-icon" style="background:#E6F8F3;">📦</div>
            <div class="bento-label">총 분석 상품</div>
            <div class="bento-value">{metrics.get('master_count', 0):,}</div>
          </div>
          <div class="bento-card">
            <div class="bento-icon" style="background:#EEF2FF;">🏷️</div>
            <div class="bento-label">이번 주 특가 딜</div>
            <div class="bento-value mint">{metrics.get('deal_count', 0):,}</div>
          </div>
          <div class="bento-card">
            <div class="bento-icon" style="background:#FFE8EA;">🔥</div>
            <div class="bento-label">최대 할인율</div>
            <div class="bento-value coral">{max_d}</div>
          </div>
          <div class="bento-card">
            <div class="bento-icon" style="background:#F1F3F5;">💸</div>
            <div class="bento-label">평균 최저가</div>
            <div class="bento-value">{avg_s}</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def discount_threshold(label: str) -> float | None:
    if label == "30%+":
        return 30.0
    if label == "50% 하프프라이스":
        return 50.0
    return None


def main() -> None:
    st.markdown(
        """
        <div class="vm-hero">
          <div class="vm-kicker">VitaMatch AU · Weekly Deals</div>
          <h1>VitaMatch AU 💊</h1>
          <p>호주 약국·마트 이번 주 반값 영양제 AI 큐레이터</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    metrics = load_metrics()
    render_bento(metrics)

    if metrics["master_count"] == 0 or metrics["deal_count"] == 0:
        st.info(
            "데이터가 비어 있습니다. `scrape_*.py` → `normalize_products.py` → "
            "`compare_prices.py`를 실행하면 추천이 채워집니다."
        )

    # Top filter panel
    st.markdown('<div class="filter-shell">', unsafe_allow_html=True)
    st.markdown('<div class="filter-label">건강 목표</div>', unsafe_allow_html=True)
    try:
        goals = st.pills(
            "건강 목표",
            options=GOAL_OPTIONS,
            selection_mode="multi",
            default=["피로", "면역"],
            label_visibility="collapsed",
        )
    except Exception:
        goals = st.multiselect(
            "건강 목표",
            options=GOAL_OPTIONS,
            default=["피로", "면역"],
            label_visibility="collapsed",
        )

    f1, f2, f3, f4 = st.columns([1.3, 1.1, 1.1, 1])
    with f1:
        st.markdown('<div class="filter-label">최대 예산 (AUD)</div>', unsafe_allow_html=True)
        max_price = st.slider(
            "max_price",
            min_value=5,
            max_value=100,
            value=30,
            step=1,
            label_visibility="collapsed",
        )
    with f2:
        st.markdown('<div class="filter-label">판매처</div>', unsafe_allow_html=True)
        try:
            retailer = st.segmented_control(
                "retailer",
                options=RETAILER_FILTERS,
                default="전체",
                label_visibility="collapsed",
            )
        except Exception:
            retailer = st.selectbox(
                "판매처",
                options=RETAILER_FILTERS,
                index=0,
                label_visibility="collapsed",
            )
    with f3:
        st.markdown('<div class="filter-label">최소 할인율</div>', unsafe_allow_html=True)
        try:
            discount_label = st.segmented_control(
                "discount",
                options=DISCOUNT_FILTERS,
                default="전체",
                label_visibility="collapsed",
            )
        except Exception:
            discount_label = st.selectbox(
                "최소 할인율",
                options=DISCOUNT_FILTERS,
                index=0,
                label_visibility="collapsed",
            )
    with f4:
        st.markdown('<div class="filter-label">추천 개수</div>', unsafe_allow_html=True)
        limit = st.select_slider(
            "limit",
            options=[6, 9, 12, 15, 18],
            value=9,
            label_visibility="collapsed",
        )

    a1, a2 = st.columns(2)
    with a1:
        prefer = st.text_input(
            "선호 성분",
            value="",
            placeholder="예: magnesium, vitamin d, 오메가",
        )
    with a2:
        exclude = st.text_input(
            "제외 성분",
            value="",
            placeholder="예: iron, fish oil",
        )
    st.markdown("</div>", unsafe_allow_html=True)

    selected_goals = [g for g in (goals or []) if g and g != "전체"]
    min_discount = discount_threshold(discount_label or "전체")
    prefer_retailer = None if not retailer or retailer == "전체" else retailer

    tab_reco, tab_compare, tab_explore = st.tabs(
        ["✨ 맞춤 추천", "⚖️ 판매처 가격 비교", "🔎 전체 딜 탐색"]
    )

    with tab_reco:
        st.markdown('<div class="section-title">AI 매칭 추천</div>', unsafe_allow_html=True)
        try:
            rows = recommend_supplements(
                health_goal=selected_goals or None,
                prefer_ingredients=prefer or None,
                exclude_ingredients=exclude or None,
                max_price=float(max_price) if max_price else None,
                retailer=prefer_retailer,
                min_discount_pct=min_discount,
                limit=int(limit),
                db_path=DB_PATH,
            )
        except Exception as exc:  # noqa: BLE001
            st.error(f"추천 엔진을 불러오지 못했습니다: {exc}")
            rows = []
        render_product_cards(rows)

    with tab_compare:
        st.markdown(
            '<div class="section-title">판매처별 최저가 비교</div>',
            unsafe_allow_html=True,
        )
        cmp_df = load_price_comparison()
        if cmp_df.empty:
            st.markdown(
                '<div class="empty-panel">price_comparison.csv가 아직 없습니다. '
                "<code>python compare_prices.py</code>를 실행해 주세요.</div>",
                unsafe_allow_html=True,
            )
        else:
            search = st.text_input(
                "상품·브랜드 검색",
                placeholder="Blackmores, Magnesium, Vitamin D …",
            )
            view = cmp_df.copy()
            if search and search.strip():
                q = search.strip().lower()
                mask = pd.Series(False, index=view.index)
                for col in ("brand", "product_name", "main_ingredient", "best_retailer"):
                    if col in view.columns:
                        mask = mask | view[col].astype(str).str.lower().str.contains(
                            q, na=False
                        )
                view = view[mask]

            # Retailer win share among multi-retailer matches
            if "best_retailer" in view.columns and "retailer_count" in view.columns:
                multi = view[view["retailer_count"].fillna(0) >= 2]
                if not multi.empty:
                    wins = (
                        multi["best_retailer"]
                        .value_counts(normalize=True)
                        .mul(100)
                        .round(1)
                        .rename("최저가 우위 비율(%)")
                    )
                    c1, c2 = st.columns([1, 1.4])
                    with c1:
                        st.caption("교차 매칭 기준 최저가 우위")
                        st.bar_chart(wins)
                    with c2:
                        if "max_discount_pct" in view.columns:
                            disc = (
                                view.dropna(subset=["max_discount_pct"])[
                                    "max_discount_pct"
                                ]
                                .clip(lower=0, upper=100)
                            )
                            bins = pd.cut(
                                disc,
                                bins=[-0.1, 10, 20, 30, 40, 50, 100],
                                labels=["0-10", "10-20", "20-30", "30-40", "40-50", "50+"],
                            )
                            hist = bins.value_counts().sort_index()
                            st.caption("할인율 분포")
                            st.bar_chart(hist)

            show_cols = [
                c
                for c in [
                    "brand",
                    "product_name",
                    "best_retailer",
                    "min_sale_price",
                    "max_sale_price",
                    "save_amount_vs_max",
                    "save_pct_vs_max",
                    "max_discount_pct",
                    "cw_sale_price",
                    "coles_sale_price",
                    "woolworths_sale_price",
                    "retailer_count",
                ]
                if c in view.columns
            ]
            st.dataframe(
                view[show_cols].head(80) if show_cols else view.head(80),
                use_container_width=True,
                hide_index=True,
            )

    with tab_explore:
        st.markdown(
            '<div class="section-title">전체 딜 / 마스터 탐색</div>',
            unsafe_allow_html=True,
        )
        q = st.text_input("원본 데이터 검색", placeholder="원본 타이틀·브랜드 검색")
        deals = safe_query_df(
            """
            SELECT deal_id, retailer, raw_title, sale_price, regular_price,
                   discount_pct, product_id
            FROM weekly_deals
            ORDER BY discount_pct DESC NULLS LAST
            LIMIT 300
            """
        )
        masters = safe_query_df(
            """
            SELECT brand, product_name, main_ingredient, dose_amount, dose_unit,
                   total_count, health_tags, product_id
            FROM products_master
            LIMIT 300
            """
        )
        if q and q.strip():
            ql = q.strip().lower()
            if not deals.empty:
                deals = deals[
                    deals.astype(str)
                    .apply(lambda s: s.str.lower().str.contains(ql, na=False))
                    .any(axis=1)
                ]
            if not masters.empty:
                masters = masters[
                    masters.astype(str)
                    .apply(lambda s: s.str.lower().str.contains(ql, na=False))
                    .any(axis=1)
                ]

        c1, c2 = st.columns(2)
        with c1:
            st.caption("weekly_deals")
            if deals.empty:
                st.info("딜 데이터가 없거나 검색 결과가 없습니다.")
            else:
                st.dataframe(deals, use_container_width=True, hide_index=True)
        with c2:
            st.caption("products_master")
            if masters.empty:
                st.info("마스터 데이터가 없거나 검색 결과가 없습니다.")
            else:
                st.dataframe(masters, use_container_width=True, hide_index=True)

    st.caption(
        "교육용 데모 · 의학적 조언 아님 · "
        "`python3 -m streamlit run app.py --server.port 8501 --server.address 0.0.0.0`"
    )


if __name__ == "__main__":
    main()
