#!/usr/bin/env python3
"""VitaMatch AU — Streamlit curation & lowest-price matching demo."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from database import BASE_DIR, DB_PATH, get_connection, init_db
from recommend import Recommendation, recommend_supplements

PRICE_CSV = BASE_DIR / "price_comparison.csv"

GOAL_OPTIONS = [
    "피로",
    "면역",
    "뼈건강",
    "혈행",
    "수면",
    "관절",
    "피부",
    "두뇌",
    "장건강",
    "임신",
    "여성건강",
    "남성건강",
]
RETAILER_OPTIONS = ["Any", "Chemist Warehouse", "Coles", "Woolworths"]

st.set_page_config(
    page_title="VitaMatch AU",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
<style>
  :root {
    --pine: #1b3a2f;
    --leaf: #3f7a62;
    --mist: #d9ebe3;
    --citrus: #d6e86a;
    --foam: #f3faf6;
  }
  .stApp {
    background:
      radial-gradient(ellipse 70% 40% at 0% 0%, #d9ebe3 0%, transparent 55%),
      radial-gradient(ellipse 50% 30% at 100% 0%, #e7efd8 0%, transparent 50%),
      linear-gradient(180deg, #eef6f1 0%, #f7fcf9 100%);
  }
  h1, h2, h3 { color: #1b3a2f !important; }
  div[data-testid="stMetricValue"] { color: #1b3a2f; }
  .vm-card {
    background: rgba(255,255,255,0.88);
    border: 1px solid #c5d9ce;
    border-radius: 16px;
    padding: 1rem 1.1rem;
    margin-bottom: 0.75rem;
  }
  .vm-brand {
    font-size: 0.75rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #3f7a62;
    font-weight: 700;
  }
  .vm-title { font-size: 1.15rem; font-weight: 700; color: #1b3a2f; margin: 0.15rem 0 0.4rem; }
  .vm-meta { color: #3d5349; font-size: 0.92rem; }
  .vm-reason { color: #3f7a62; font-size: 0.88rem; margin-top: 0.45rem; }
  .vm-pill {
    display: inline-block;
    background: #d9ebe3;
    color: #1b3a2f;
    border-radius: 999px;
    padding: 0.15rem 0.55rem;
    margin-right: 0.35rem;
    font-size: 0.78rem;
    font-weight: 600;
  }
  .vm-hero {
    padding: 0.4rem 0 0.8rem;
  }
  .vm-hero h1 {
    font-size: 2.2rem;
    margin-bottom: 0.2rem;
  }
  .vm-hero p { color: #3d5349; margin-top: 0; }
</style>
""",
    unsafe_allow_html=True,
)


def safe_query_df(sql: str, db_path: Path = DB_PATH) -> pd.DataFrame:
    try:
        if not db_path.exists():
            return pd.DataFrame()
        init_db(db_path)
        with get_connection(db_path) as conn:
            return pd.read_sql_query(sql, conn)
    except (sqlite3.Error, pd.errors.DatabaseError, ValueError, OSError) as exc:
        st.warning(f"DB 조회 중 문제가 있었습니다: {exc}")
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
        st.info(f"요약 지표를 불러오지 못했습니다. ({exc})")
    return metrics


def load_price_comparison(path: Path = PRICE_CSV) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    try:
        df = pd.read_csv(path)
        return df
    except Exception as exc:  # noqa: BLE001
        st.warning(f"price_comparison.csv를 읽지 못했습니다: {exc}")
        return pd.DataFrame()


def recommendations_frame(rows: list[Recommendation]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame(
            columns=[
                "brand",
                "product_name",
                "main_ingredient",
                "health_tags",
                "best_retailer",
                "sale_price",
                "discount_pct",
                "unit_price",
                "score",
                "reason",
            ]
        )
    data = []
    for r in rows:
        data.append(
            {
                "brand": r.brand,
                "product_name": r.product_name,
                "main_ingredient": r.main_ingredient,
                "health_tags": r.health_tags,
                "best_retailer": r.best_retailer,
                "sale_price": r.sale_price,
                "discount_pct": r.discount_pct,
                "unit_price": r.unit_price,
                "score": r.score,
                "reason": r.reason,
                "product_url": r.product_url,
            }
        )
    return pd.DataFrame(data)


def render_recommendation_cards(rows: list[Recommendation]) -> None:
    if not rows:
        st.info(
            "조건에 맞는 추천이 없습니다. 건강 목표를 바꾸거나 예산·할인율 필터를 완화해 보세요."
        )
        return
    for r in rows:
        tags = []
        if r.health_tags:
            tags = [t.strip() for t in str(r.health_tags).split(",") if t.strip()]
        pills = "".join(f'<span class="vm-pill">{t}</span>' for t in tags[:6])
        disc = f"{r.discount_pct:.0f}%" if r.discount_pct is not None else "-"
        unit = f"A${r.unit_price:.4f}" if r.unit_price is not None else "-"
        st.markdown(
            f"""
            <div class="vm-card">
              <div class="vm-brand">{r.brand} · score {r.score:.1f}</div>
              <div class="vm-title">{r.product_name}</div>
              <div class="vm-meta">
                주성분: {r.main_ingredient or "-"} ·
                최저가: <b>{r.best_retailer}</b> A${r.sale_price:.2f}
                ({disc}) · 단위당 {unit}
              </div>
              <div style="margin-top:0.45rem">{pills}</div>
              <div class="vm-reason">추천 이유: {r.reason}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def main() -> None:
    st.markdown(
        """
        <div class="vm-hero">
          <h1>VitaMatch AU</h1>
          <p>호주 거주 아시안을 위한 맞춤 영양제 큐레이션 & 최저가 매칭 데모</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not DB_PATH.exists():
        st.warning(
            f"`vitamatch.db`가 없습니다 (`{DB_PATH}`). "
            "`python database.py` 후 스크레이퍼·정규화 스크립트를 먼저 실행하세요."
        )

    with st.sidebar:
        st.header("필터")
        st.caption("한인·중화권·동남아 거주자 목표에 맞춰 딜을 좁혀보세요.")
        goals = st.multiselect(
            "건강 목표 (health_goal)",
            options=GOAL_OPTIONS,
            default=["피로", "면역"],
        )
        prefer = st.text_input(
            "선호 성분 키워드",
            value="",
            placeholder="예: magnesium, vitamin d, 오메가",
        )
        exclude = st.text_input(
            "제외 성분",
            value="",
            placeholder="예: iron, fish oil",
        )
        max_price = st.slider("최대 예산 max_price (AUD)", 5, 100, 30, 1)
        retailer = st.selectbox("선호 판매처 retailer", RETAILER_OPTIONS, index=0)
        min_discount = st.slider("최소 할인율 (%)", 0, 70, 0, 5)
        limit = st.slider("추천 개수", 3, 20, 8, 1)
        use_budget = st.checkbox("예산 필터 사용", value=True)
        use_discount = st.checkbox("최소 할인율 필터 사용", value=False)
        st.divider()
        st.caption("데이터 경로")
        st.code(str(DB_PATH), language="text")

    metrics = load_metrics()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("마스터 상품", f"{metrics['master_count']:,}")
    c2.metric("주간 딜", f"{metrics['deal_count']:,}")
    c3.metric(
        "최대 할인율",
        f"{metrics['max_discount']:.1f}%"
        if metrics["max_discount"] is not None
        else "—",
    )
    c4.metric(
        "평균 할인가",
        f"A${metrics['avg_sale']:.2f}"
        if metrics["avg_sale"] is not None
        else "—",
    )

    if metrics["master_count"] == 0 or metrics["deal_count"] == 0:
        st.info(
            "마스터/딜 데이터가 비어 있습니다. "
            "`scrape_*.py` → `normalize_products.py` → `compare_prices.py` 순으로 채워주세요. "
            "필터 UI는 계속 사용할 수 있습니다."
        )

    tab_reco, tab_compare, tab_data = st.tabs(
        ["맞춤 추천", "판매처 가격 비교", "원본 데이터"]
    )

    with tab_reco:
        st.subheader("실시간 추천")
        try:
            rows = recommend_supplements(
                health_goal=goals or None,
                prefer_ingredients=prefer or None,
                exclude_ingredients=exclude or None,
                max_price=float(max_price) if use_budget else None,
                retailer=None if retailer == "Any" else retailer,
                min_discount_pct=float(min_discount) if use_discount else None,
                limit=limit,
                db_path=DB_PATH,
            )
        except Exception as exc:  # noqa: BLE001
            st.error(f"추천 엔진 오류: {exc}")
            rows = []

        view = st.radio("보기 방식", ["카드", "표"], horizontal=True)
        if view == "카드":
            render_recommendation_cards(rows)
        else:
            df = recommendations_frame(rows)
            if df.empty:
                st.info("표시할 추천 행이 없습니다.")
            else:
                show = df.copy()
                if "sale_price" in show.columns:
                    show["sale_price"] = show["sale_price"].map(
                        lambda x: f"A${x:.2f}" if pd.notna(x) else "-"
                    )
                if "discount_pct" in show.columns:
                    show["discount_pct"] = show["discount_pct"].map(
                        lambda x: f"{x:.0f}%" if pd.notna(x) else "-"
                    )
                if "unit_price" in show.columns:
                    show["unit_price"] = show["unit_price"].map(
                        lambda x: f"A${x:.4f}" if pd.notna(x) else "-"
                    )
                st.dataframe(
                    show[
                        [
                            c
                            for c in [
                                "brand",
                                "product_name",
                                "main_ingredient",
                                "health_tags",
                                "best_retailer",
                                "sale_price",
                                "discount_pct",
                                "unit_price",
                                "score",
                                "reason",
                            ]
                            if c in show.columns
                        ]
                    ],
                    use_container_width=True,
                    hide_index=True,
                )

    with tab_compare:
        st.subheader("판매처별 가격 비교")
        cmp_df = load_price_comparison()
        if cmp_df.empty:
            st.info(
                "`price_comparison.csv`가 없거나 비어 있습니다. "
                "`python compare_prices.py`를 실행하면 이 탭에 결과가 채워집니다."
            )
        else:
            needed = [
                "brand",
                "product_name",
                "best_retailer",
                "min_sale_price",
                "max_sale_price",
                "save_amount_vs_max",
                "save_pct_vs_max",
                "max_discount_pct",
                "retailer_count",
                "cw_sale_price",
                "coles_sale_price",
                "woolworths_sale_price",
            ]
            present = [c for c in needed if c in cmp_df.columns]
            missing = [c for c in needed if c not in cmp_df.columns]
            if missing:
                st.caption(f"일부 컬럼 없음(무시하고 표시): {', '.join(missing)}")

            multi = (
                cmp_df[cmp_df["retailer_count"] >= 2]
                if "retailer_count" in cmp_df.columns
                else cmp_df
            )
            st.markdown("**교차 판매처 매칭 (2곳 이상)**")
            if multi.empty:
                st.write("교차 매칭 결과가 아직 없습니다.")
            else:
                st.dataframe(
                    multi[present].head(50),
                    use_container_width=True,
                    hide_index=True,
                )

            if "max_discount_pct" in cmp_df.columns:
                st.markdown("**할인율 Top 15**")
                top = cmp_df.dropna(subset=["max_discount_pct"]).sort_values(
                    "max_discount_pct", ascending=False
                )
                st.dataframe(
                    top[present].head(15),
                    use_container_width=True,
                    hide_index=True,
                )

            # Simple retailer coverage chart if columns exist
            price_cols = [
                c
                for c in ["cw_sale_price", "coles_sale_price", "woolworths_sale_price"]
                if c in cmp_df.columns
            ]
            if price_cols:
                coverage = {
                    "Chemist Warehouse": int(cmp_df["cw_sale_price"].notna().sum())
                    if "cw_sale_price" in cmp_df.columns
                    else 0,
                    "Coles": int(cmp_df["coles_sale_price"].notna().sum())
                    if "coles_sale_price" in cmp_df.columns
                    else 0,
                    "Woolworths": int(cmp_df["woolworths_sale_price"].notna().sum())
                    if "woolworths_sale_price" in cmp_df.columns
                    else 0,
                }
                st.markdown("**판매처별 비교표 커버리지**")
                st.bar_chart(pd.Series(coverage, name="products"))

    with tab_data:
        st.subheader("원본 테이블 미리보기")
        masters = safe_query_df(
            "SELECT product_id, brand, product_name, main_ingredient, "
            "dose_amount, dose_unit, total_count, health_tags FROM products_master LIMIT 100"
        )
        deals = safe_query_df(
            "SELECT deal_id, product_id, retailer, raw_title, sale_price, "
            "regular_price, discount_pct FROM weekly_deals "
            "ORDER BY discount_pct DESC NULLS LAST LIMIT 100"
        )
        st.markdown("**products_master**")
        if masters.empty:
            st.info("products_master가 비어 있거나 조회할 수 없습니다.")
        else:
            st.dataframe(masters, use_container_width=True, hide_index=True)
        st.markdown("**weekly_deals**")
        if deals.empty:
            st.info("weekly_deals가 비어 있거나 조회할 수 없습니다.")
        else:
            st.dataframe(deals, use_container_width=True, hide_index=True)

    st.divider()
    st.caption(
        "교육용 데모입니다. 의학적 조언이 아니며, 복용 전 전문가와 상담하세요. "
        "실행: `streamlit run app.py --server.port 8501 --server.address 0.0.0.0` → "
        "포트 **8501**"
    )


if __name__ == "__main__":
    main()
