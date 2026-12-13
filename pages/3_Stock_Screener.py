import streamlit as st
import pandas as pd
import plotly.express as px
from src.config import ALL_DEFAULT_TICKERS
from src.data_loader import fetch_fundamentals
from src.charts import apply_pro_layout, COLOR_PALETTE

st.set_page_config(page_title="Fundamental Screener", page_icon="🔍", layout="wide")
st.title("🔍 Fundamental Valuation & Growth Quadrant Screener")
st.caption("Compare valuation multiples (Forward P/E), profitability (ROE), and top-line revenue growth across equities")

with st.sidebar:
    st.header("🎛️ Screening Filters")
    universe_input = st.text_input(
        "Add Tickers to Universe (comma-separated)",
        placeholder="e.g. CRM, UNH, V, MA, LLY",
    )
    universe = ALL_DEFAULT_TICKERS.copy()
    if universe_input:
        universe.extend([t.strip().upper() for t in universe_input.split(",") if t.strip()])
    universe = sorted(list(set(universe)))

    max_fpe = st.slider("Max Forward P/E", 10.0, 150.0, 80.0, step=5.0)
    min_rev_growth = st.slider("Min Revenue Growth (%)", -20.0, 100.0, 0.0, step=5.0)

with st.spinner("Fetching fundamental valuation multiples..."):
    fund_df = fetch_fundamentals(universe)

if fund_df.empty:
    st.error("Fundamental metadata unavailable right now.")
    st.stop()

# Filter out ETFs without P/E or growth multiples for quadrant plotting
equities = fund_df.dropna(subset=["forward_pe", "revenue_growth"]).copy()
equities["revenue_growth_pct"] = equities["revenue_growth"] * 100.0
equities["roe_pct"] = equities["roe"].fillna(0) * 100.0
equities["market_cap_b"] = equities["market_cap"].fillna(0) / 1e9

filtered = equities[
    (equities["forward_pe"] <= max_fpe)
    & (equities["forward_pe"] > 0)
    & (equities["revenue_growth_pct"] >= min_rev_growth)
].copy()

if not filtered.empty:
    fig_quad = px.scatter(
        filtered,
        x="revenue_growth_pct",
        y="forward_pe",
        size="market_cap_b",
        color="sector",
        text="ticker",
        color_discrete_sequence=COLOR_PALETTE,
        hover_data={
            "name": True,
            "trailing_pe": ":.1f",
            "forward_pe": ":.1f",
            "roe_pct": ":.1f",
            "revenue_growth_pct": ":.1f",
            "market_cap_b": ":.1f",
        },
        labels={
            "revenue_growth_pct": "YoY Revenue Growth (%)",
            "forward_pe": "Forward P/E Multiple",
            "market_cap_b": "Market Cap ($B)",
            "sector": "Sector",
        },
    )
    fig_quad.update_traces(textposition="top center", textfont=dict(size=11, color="#FFFFFF"))
    fig_quad.add_hline(y=filtered["forward_pe"].median(), line_dash="dash", line_color="rgba(255,255,255,0.3)", annotation_text="Median Forward P/E")
    fig_quad.add_vline(x=filtered["revenue_growth_pct"].median(), line_dash="dash", line_color="rgba(255,255,255,0.3)", annotation_text="Median Growth")
    fig_quad.update_layout(hovermode="closest")
    st.plotly_chart(apply_pro_layout(fig_quad, title="Growth vs. Valuation Quadrant (Size = Market Cap $B)", height=480), use_container_width=True)
else:
    st.warning("No equities match the current filter thresholds. Try relaxing Max Forward P/E or Min Revenue Growth.")

st.subheader("📋 Fundamental Valuation Table")
display_cols = [
    "ticker",
    "name",
    "sector",
    "market_cap_b",
    "trailing_pe",
    "forward_pe",
    "peg_ratio",
    "roe_pct",
    "revenue_growth_pct",
    "beta",
]
table_df = filtered[display_cols].rename(
    columns={
        "ticker": "Ticker",
        "name": "Company",
        "sector": "Sector",
        "market_cap_b": "Market Cap ($B)",
        "trailing_pe": "Trailing P/E",
        "forward_pe": "Forward P/E",
        "peg_ratio": "PEG Ratio",
        "roe_pct": "ROE (%)",
        "revenue_growth_pct": "Rev Growth (%)",
        "beta": "Beta",
    }
)
st.dataframe(table_df.round(2), use_container_width=True, hide_index=True)
