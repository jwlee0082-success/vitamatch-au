#!/usr/bin/env python3
"""VitaMatch AU — dark modern editorial Streamlit dashboard."""

from __future__ import annotations

import html
import io
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from database import BASE_DIR, DB_PATH, get_connection, init_db
from recommend import Recommendation, recommend_supplements

PRICE_CSV = BASE_DIR / "price_comparison.csv"

# Keep filters compact — primary goals only
GOAL_OPTIONS = ["피로", "면역", "뼈건강", "혈행", "수면", "관절", "피부", "장건강"]
RETAILER_FILTERS = ["전체", "Chemist Warehouse", "Coles", "Woolworths"]
DISCOUNT_FILTERS = ["전체", "30%+", "50%+"]
SORT_OPTIONS = {
    "매칭 점수": "score",
    "낮은 가격": "price_asc",
    "높은 할인율": "discount",
    "낮은 단가": "unit",
}

RETAILER_LABEL = {
    "Chemist Warehouse": "CHEMIST WAREHOUSE",
    "Coles": "COLES",
    "Woolworths": "WOOLWORTHS",
}

st.set_page_config(
    page_title="VitaMatch AU",
    page_icon="◆",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
<style>
  @import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css');
  @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@500;600&family=Inter:wght@400;500;600;700&display=swap');

  :root {
    --bg: #0B0D10;
    --surface: #13171D;
    --surface-2: #181C23;
    --ink: #F4F6F8;
    --muted: #8B939E;
    --hair: rgba(255,255,255,0.09);
    --hair-soft: rgba(255,255,255,0.06);
    --mint: #2EE59D;
    --coral: #FF5C77;
    --radius: 14px;
  }

  html, body, [class*="css"] {
    font-family: 'Inter', 'Pretendard', -apple-system, BlinkMacSystemFont, sans-serif;
    color: var(--ink);
  }
  .stApp {
    background: radial-gradient(1200px 500px at 10% -10%, #152018 0%, transparent 55%),
                radial-gradient(900px 400px at 100% 0%, #1A1420 0%, transparent 50%),
                var(--bg);
  }

  /* Hide Streamlit chrome / sidebar */
  header[data-testid="stHeader"] { background: transparent; }
  #MainMenu, footer,
  div[data-testid="stDecoration"],
  [data-testid="stStatusWidget"],
  [data-testid="stDeployButton"],
  [data-testid="stToolbarModeToggle"],
  a[href*="streamlit.io"] { display: none !important; }
  section[data-testid="stSidebar"] { display: none !important; }
  .block-container {
    padding-top: 1rem !important;
    padding-bottom: 2.5rem !important;
    max-width: 1180px;
  }

  /* Header */
  .vm-top {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    justify-content: space-between;
    gap: 0.85rem 1.25rem;
    margin-bottom: 0.85rem;
  }
  .vm-brand {
    font-family: 'IBM Plex Mono', ui-monospace, monospace;
    font-size: 0.92rem;
    font-weight: 600;
    letter-spacing: 0.18em;
    color: var(--ink);
  }
  .vm-sub {
    margin-top: 0.2rem;
    color: var(--muted);
    font-size: 0.86rem;
    font-weight: 500;
  }

  /* Compact KPI strip */
  .kpi-strip {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.45rem;
    min-width: min(560px, 100%);
  }
  .kpi-cell {
    background: var(--surface);
    border: 1px solid var(--hair);
    border-radius: 10px;
    padding: 0.45rem 0.65rem;
    display: flex;
    flex-direction: column;
    gap: 0.1rem;
  }
  .kpi-label {
    color: var(--muted);
    font-size: 0.68rem;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: uppercase;
  }
  .kpi-value {
    font-family: 'IBM Plex Mono', ui-monospace, monospace;
    font-size: 0.92rem;
    font-weight: 600;
    color: var(--ink);
  }
  .kpi-value.mint { color: var(--mint); }
  .kpi-value.coral { color: var(--coral); }

  /* Compact filter bar */
  .filter-bar {
    background: var(--surface);
    border: 1px solid var(--hair);
    border-radius: var(--radius);
    padding: 0.55rem 0.75rem 0.15rem;
    margin-bottom: 0.85rem;
  }
  .ctrl-label {
    color: var(--muted);
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    margin-bottom: 0.1rem;
  }

  /* Product cards */
  .pc {
    background: var(--surface);
    border: 1px solid var(--hair);
    border-radius: var(--radius);
    padding: 0.9rem 0.95rem 0.95rem;
    height: 100%;
    min-height: 268px;
    display: flex;
    flex-direction: column;
    gap: 0.55rem;
    transition: border-color .15s ease, transform .15s ease;
  }
  .pc:hover {
    border-color: rgba(46,229,157,0.35);
    transform: translateY(-2px);
  }
  .pc-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.4rem;
  }
  .pc-badges { display: flex; gap: 0.3rem; flex-wrap: wrap; align-items: center; }
  .chip {
    display: inline-flex;
    align-items: center;
    border-radius: 999px;
    padding: 0.14rem 0.42rem;
    font-size: 0.66rem;
    font-weight: 700;
    letter-spacing: 0.02em;
  }
  .chip-off {
    background: rgba(255,92,119,0.14);
    color: var(--coral);
    border: 1px solid rgba(255,92,119,0.28);
  }
  .chip-store {
    background: rgba(255,255,255,0.04);
    color: #C9D0D8;
    border: 1px solid var(--hair);
    font-family: 'IBM Plex Mono', ui-monospace, monospace;
    letter-spacing: 0.04em;
  }
  .chip-score {
    background: rgba(46,229,157,0.12);
    color: var(--mint);
    border: 1px solid rgba(46,229,157,0.28);
    font-family: 'IBM Plex Mono', ui-monospace, monospace;
  }
  .pc-brand {
    color: var(--muted);
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: uppercase;
  }
  .pc-title {
    margin: 0.12rem 0 0;
    color: var(--ink);
    font-size: 0.98rem;
    font-weight: 700;
    letter-spacing: -0.02em;
    line-height: 1.3;
    height: 2.6em;
    overflow: hidden;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
  }
  .pc-spec {
    color: var(--muted);
    font-size: 0.76rem;
    font-weight: 500;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .pc-price-row {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    gap: 0.5rem;
    padding-top: 0.15rem;
    border-top: 1px solid var(--hair-soft);
  }
  .pc-now {
    font-family: 'IBM Plex Mono', ui-monospace, monospace;
    font-size: 1.28rem;
    font-weight: 600;
    color: var(--ink);
    letter-spacing: -0.03em;
    line-height: 1;
  }
  .pc-was {
    margin-left: 0.35rem;
    color: var(--muted);
    font-size: 0.76rem;
    text-decoration: line-through;
  }
  .pc-unit {
    color: #A7B0BB;
    font-size: 0.72rem;
    font-weight: 600;
    font-family: 'IBM Plex Mono', ui-monospace, monospace;
  }
  .pc-why {
    color: #9AA3AE;
    font-size: 0.76rem;
    line-height: 1.4;
    min-height: 2.2em;
  }
  .pc-link {
    margin-top: auto;
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
    color: var(--mint) !important;
    text-decoration: none !important;
    font-size: 0.8rem;
    font-weight: 700;
  }
  .pc-link:hover { opacity: 0.85; }
  .empty {
    border: 1px dashed var(--hair);
    border-radius: var(--radius);
    background: var(--surface);
    color: var(--muted);
    padding: 1.4rem;
    text-align: center;
    font-size: 0.9rem;
  }
  .section-h {
    font-size: 0.95rem;
    font-weight: 700;
    letter-spacing: -0.01em;
    color: var(--ink);
    margin: 0.15rem 0 0.65rem;
  }

  /* Dark widgets */
  div[data-testid="stTabs"] button {
    color: var(--muted) !important;
    font-weight: 650 !important;
  }
  div[data-testid="stTabs"] button[aria-selected="true"] {
    color: var(--ink) !important;
  }
  div[data-baseweb="select"] > div,
  div[data-testid="stTextInput"] input,
  div[data-testid="stNumberInput"] input {
    background: var(--surface-2) !important;
    border-color: var(--hair) !important;
    color: var(--ink) !important;
    border-radius: 10px !important;
  }
  div[data-testid="stSlider"] > div > div {
    color: var(--mint) !important;
  }
  .stCaption, [data-testid="stCaptionContainer"] {
    color: var(--muted) !important;
  }
  div[data-testid="stDataFrame"] {
    border: 1px solid var(--hair);
    border-radius: 12px;
    overflow: hidden;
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
        st.caption(f"DB 조회 건너뜀 · {exc}")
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
        st.caption(f"KPI 일부 생략 · {exc}")
    return metrics


def load_price_comparison(path: Path = PRICE_CSV) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception as exc:  # noqa: BLE001
        st.caption(f"CSV 읽기 실패 · {exc}")
        return pd.DataFrame()


def discount_threshold(label: str | None) -> float | None:
    if label == "30%+":
        return 30.0
    if label == "50%+":
        return 50.0
    return None


def summarize_reason(reason: str | None) -> str:
    if not reason:
        return "현재 딜 기준 추천"
    parts = [p.strip() for p in str(reason).split(";") if p.strip()]
    short = parts[:2]
    text = " · ".join(short)
    return text if len(text) <= 110 else text[:107] + "…"


def sort_rows(rows: list[Recommendation], mode: str) -> list[Recommendation]:
    if mode == "price_asc":
        return sorted(rows, key=lambda r: (r.sale_price, -r.score))
    if mode == "discount":
        return sorted(
            rows,
            key=lambda r: (
                -(r.discount_pct or -1),
                r.sale_price,
            ),
        )
    if mode == "unit":
        return sorted(
            rows,
            key=lambda r: (
                r.unit_price if r.unit_price is not None else 1e9,
                r.sale_price,
            ),
        )
    return sorted(rows, key=lambda r: (-r.score, r.sale_price))


def render_header(metrics: dict[str, Any]) -> None:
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
        <div class="vm-top">
          <div>
            <div class="vm-brand">VITAMATCH AU</div>
            <div class="vm-sub">호주 아시안 맞춤 영양제 &amp; 최저가 매칭</div>
          </div>
          <div class="kpi-strip">
            <div class="kpi-cell">
              <div class="kpi-label">SKUs</div>
              <div class="kpi-value">{metrics.get('master_count', 0):,}</div>
            </div>
            <div class="kpi-cell">
              <div class="kpi-label">Deals</div>
              <div class="kpi-value mint">{metrics.get('deal_count', 0):,}</div>
            </div>
            <div class="kpi-cell">
              <div class="kpi-label">Max OFF</div>
              <div class="kpi-value coral">Up to {max_d}</div>
            </div>
            <div class="kpi-cell">
              <div class="kpi-label">Avg price</div>
              <div class="kpi-value">Avg {avg_s}</div>
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_cards(rows: list[Recommendation]) -> None:
    if not rows:
        st.markdown(
            '<div class="empty">조건에 맞는 추천이 없습니다. 필터를 조금 완화해 보세요.</div>',
            unsafe_allow_html=True,
        )
        return

    for i in range(0, len(rows), 3):
        cols = st.columns(3, gap="small")
        chunk = rows[i : i + 3]
        for col, r in zip(cols, chunk):
            store = RETAILER_LABEL.get(r.best_retailer or "", (r.best_retailer or "STORE").upper())
            off = (
                f'<span class="chip chip-off">-{int(round(r.discount_pct))}%</span>'
                if r.discount_pct is not None and r.discount_pct > 0
                else ""
            )
            was = (
                f'<span class="pc-was">A${r.regular_price:.2f}</span>'
                if r.regular_price is not None and r.regular_price > r.sale_price
                else ""
            )
            unit = (
                f"A${r.unit_price:.3f}/정"
                if r.unit_price is not None
                else "—"
            )
            spec_bits = [r.main_ingredient or None]
            # dose/count aren't on Recommendation — keep ingredient + tags
            if r.health_tags:
                spec_bits.append(str(r.health_tags).split(",")[0].strip())
            spec = " · ".join(b for b in spec_bits if b) or "스펙 미정"
            why = summarize_reason(r.reason)
            link = (
                f'<a class="pc-link" href="{esc(r.product_url)}" target="_blank" '
                f'rel="noopener noreferrer">열기 ↗</a>'
                if r.product_url
                else '<span class="pc-link" style="opacity:.45">링크 없음</span>'
            )
            with col:
                st.markdown(
                    f"""
                    <article class="pc">
                      <div class="pc-top">
                        <div class="pc-badges">
                          {off}
                          <span class="chip chip-store">{esc(store)}</span>
                        </div>
                        <span class="chip chip-score">{r.score:.0f}</span>
                      </div>
                      <div>
                        <div class="pc-brand">{esc(r.brand)}</div>
                        <h3 class="pc-title">{esc(r.product_name)}</h3>
                        <div class="pc-spec">{esc(spec)}</div>
                      </div>
                      <div class="pc-price-row">
                        <div>
                          <span class="pc-now">A${r.sale_price:.2f}</span>{was}
                        </div>
                        <div class="pc-unit">{esc(unit)}</div>
                      </div>
                      <div class="pc-why">{esc(why)}</div>
                      {link}
                    </article>
                    """,
                    unsafe_allow_html=True,
                )


def df_to_csv_bytes(df: pd.DataFrame) -> bytes:
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue().encode("utf-8")


def main() -> None:
    metrics = load_metrics()
    render_header(metrics)

    if metrics["master_count"] == 0 or metrics["deal_count"] == 0:
        st.info("데이터가 비어 있습니다. 스크레이프 → 정규화 → 비교 스크립트를 먼저 실행하세요.")

    # Compact filter bar (1–2 rows)
    st.markdown('<div class="filter-bar">', unsafe_allow_html=True)
    r1c1, r1c2, r1c3, r1c4, r1c5 = st.columns([1.6, 1.1, 1.2, 0.9, 1.0], gap="small")
    with r1c1:
        st.markdown('<div class="ctrl-label">건강 목표</div>', unsafe_allow_html=True)
        goals = st.multiselect(
            "goals",
            options=GOAL_OPTIONS,
            default=["피로", "면역"],
            label_visibility="collapsed",
            placeholder="목표 선택",
        )
    with r1c2:
        st.markdown('<div class="ctrl-label">최대 예산</div>', unsafe_allow_html=True)
        max_price = st.slider(
            "budget",
            5,
            100,
            30,
            1,
            label_visibility="collapsed",
        )
    with r1c3:
        st.markdown('<div class="ctrl-label">판매처</div>', unsafe_allow_html=True)
        retailer = st.selectbox(
            "retailer",
            options=RETAILER_FILTERS,
            index=0,
            label_visibility="collapsed",
        )
    with r1c4:
        st.markdown('<div class="ctrl-label">최소 할인</div>', unsafe_allow_html=True)
        discount_label = st.selectbox(
            "discount",
            options=DISCOUNT_FILTERS,
            index=0,
            label_visibility="collapsed",
        )
    with r1c5:
        st.markdown('<div class="ctrl-label">정렬</div>', unsafe_allow_html=True)
        sort_label = st.selectbox(
            "sort",
            options=list(SORT_OPTIONS.keys()),
            index=0,
            label_visibility="collapsed",
        )

    r2c1, r2c2, r2c3 = st.columns([1.2, 1.2, 0.7], gap="small")
    with r2c1:
        prefer = st.text_input(
            "prefer",
            placeholder="선호 성분 · magnesium, vitamin d",
            label_visibility="collapsed",
        )
    with r2c2:
        exclude = st.text_input(
            "exclude",
            placeholder="제외 성분 · iron",
            label_visibility="collapsed",
        )
    with r2c3:
        limit = st.selectbox(
            "limit",
            options=[6, 9, 12, 15],
            index=1,
            label_visibility="collapsed",
        )
    st.markdown("</div>", unsafe_allow_html=True)

    prefer_retailer = None if retailer == "전체" else retailer
    min_discount = discount_threshold(discount_label)

    tab_reco, tab_compare, tab_data = st.tabs(
        ["추천 큐레이션", "가격 비교", "전체 데이터"]
    )

    with tab_reco:
        st.markdown('<div class="section-h">Recommended</div>', unsafe_allow_html=True)
        try:
            rows = recommend_supplements(
                health_goal=goals or None,
                prefer_ingredients=prefer or None,
                exclude_ingredients=exclude or None,
                max_price=float(max_price),
                retailer=prefer_retailer,
                min_discount_pct=min_discount,
                limit=int(limit),
                db_path=DB_PATH,
            )
            rows = sort_rows(rows, SORT_OPTIONS.get(sort_label, "score"))
        except Exception as exc:  # noqa: BLE001
            st.error(f"추천 실패 · {exc}")
            rows = []

        render_cards(rows)

        if rows:
            export_df = pd.DataFrame(
                [
                    {
                        "brand": r.brand,
                        "product_name": r.product_name,
                        "main_ingredient": r.main_ingredient,
                        "health_tags": r.health_tags,
                        "best_retailer": r.best_retailer,
                        "sale_price": r.sale_price,
                        "regular_price": r.regular_price,
                        "discount_pct": r.discount_pct,
                        "unit_price": r.unit_price,
                        "score": r.score,
                        "reason": r.reason,
                        "product_url": r.product_url,
                    }
                    for r in rows
                ]
            )
            st.download_button(
                "추천 결과 CSV",
                data=df_to_csv_bytes(export_df),
                file_name="vitamatch_recommendations.csv",
                mime="text/csv",
            )

    with tab_compare:
        st.markdown('<div class="section-h">Price compare</div>', unsafe_allow_html=True)
        cmp_df = load_price_comparison()
        if cmp_df.empty:
            st.markdown(
                '<div class="empty">price_comparison.csv가 없습니다. '
                "<code>python compare_prices.py</code> 실행 후 다시 열어주세요.</div>",
                unsafe_allow_html=True,
            )
        else:
            c1, c2 = st.columns([2, 1], gap="small")
            with c1:
                q = st.text_input(
                    "search_cmp",
                    placeholder="브랜드·제품 검색",
                    label_visibility="collapsed",
                )
            with c2:
                sort_cmp = st.selectbox(
                    "cmp_sort",
                    options=["절약액", "할인율", "최저가"],
                    index=0,
                    label_visibility="collapsed",
                )

            view = cmp_df.copy()
            if q and q.strip():
                ql = q.strip().lower()
                mask = pd.Series(False, index=view.index)
                for col in ("brand", "product_name", "main_ingredient", "best_retailer"):
                    if col in view.columns:
                        mask |= view[col].astype(str).str.lower().str.contains(ql, na=False)
                view = view[mask]

            if sort_cmp == "할인율" and "max_discount_pct" in view.columns:
                view = view.sort_values("max_discount_pct", ascending=False, na_position="last")
            elif sort_cmp == "최저가" and "min_sale_price" in view.columns:
                view = view.sort_values("min_sale_price", ascending=True, na_position="last")
            elif "save_amount_vs_max" in view.columns:
                view = view.sort_values("save_amount_vs_max", ascending=False, na_position="last")

            if "best_retailer" in view.columns and "retailer_count" in view.columns:
                multi = view[view["retailer_count"].fillna(0) >= 2]
                if not multi.empty:
                    wins = multi["best_retailer"].value_counts()
                    st.caption("교차 매칭 최저가 우위")
                    st.bar_chart(wins, height=180, color="#2EE59D")

            cols = [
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
                ]
                if c in view.columns
            ]
            st.dataframe(
                view[cols].head(100) if cols else view.head(100),
                use_container_width=True,
                hide_index=True,
                height=420,
            )
            st.download_button(
                "비교표 CSV",
                data=df_to_csv_bytes(view[cols] if cols else view),
                file_name="vitamatch_price_comparison_view.csv",
                mime="text/csv",
            )

    with tab_data:
        st.markdown('<div class="section-h">All data</div>', unsafe_allow_html=True)
        q = st.text_input(
            "search_all",
            placeholder="원본 딜·마스터 검색",
            label_visibility="collapsed",
        )
        deals = safe_query_df(
            """
            SELECT retailer, raw_title, sale_price, regular_price, discount_pct, product_id
            FROM weekly_deals
            ORDER BY discount_pct DESC NULLS LAST
            LIMIT 400
            """
        )
        masters = safe_query_df(
            """
            SELECT brand, product_name, main_ingredient, dose_amount, dose_unit,
                   total_count, health_tags, product_id
            FROM products_master
            LIMIT 400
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

        left, right = st.columns(2, gap="small")
        with left:
            st.caption("weekly_deals")
            if deals.empty:
                st.info("딜 없음")
            else:
                st.dataframe(deals, use_container_width=True, hide_index=True, height=420)
                st.download_button(
                    "딜 CSV",
                    data=df_to_csv_bytes(deals),
                    file_name="weekly_deals_view.csv",
                    mime="text/csv",
                )
        with right:
            st.caption("products_master")
            if masters.empty:
                st.info("마스터 없음")
            else:
                st.dataframe(masters, use_container_width=True, hide_index=True, height=420)
                st.download_button(
                    "마스터 CSV",
                    data=df_to_csv_bytes(masters),
                    file_name="products_master_view.csv",
                    mime="text/csv",
                )

    st.caption("VitaMatch AU · demo only · port 8501")


if __name__ == "__main__":
    main()
