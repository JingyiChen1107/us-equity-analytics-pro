import streamlit as st
import pandas as pd
from src.config import DEFAULT_WATCHLISTS, BENCHMARK_TICKER
from src.data_loader import fetch_price_history, fetch_fundamentals, fetch_risk_free_rate
from src.warehouse import build_warehouse, query_dws_metrics
from src.metrics import compute_performance_summary
from src.charts import plot_normalized_performance, plot_volume_anomaly_bubble

st.set_page_config(
    page_title="US Equity Analytics Pro",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("📊 US Equity Analytics & Portfolio Intelligence")
st.caption("End-to-End Financial Data Warehouse (DuckDB) & Interactive Quantitative BI Terminal")

# --- Sidebar Controls ---
with st.sidebar:
    st.header("⚙️ Market Configuration")
    watchlist_name = st.selectbox("Select Watchlist", list(DEFAULT_WATCHLISTS.keys()), index=0)
    custom_input = st.text_input(
        "Add Custom Tickers (comma-separated)",
        placeholder="e.g. NFLX, COST, JPM",
    )
    period = st.select_slider("Historical Lookback Window", options=["3mo", "6mo", "1y", "2y", "5y"], value="1y")

    base_tickers = DEFAULT_WATCHLISTS[watchlist_name].copy()
    if custom_input:
        extra = [t.strip().upper() for t in custom_input.split(",") if t.strip()]
        base_tickers.extend(extra)
    if BENCHMARK_TICKER not in base_tickers:
        base_tickers.append(BENCHMARK_TICKER)
    selected_tickers = sorted(list(set(base_tickers)))

    refresh_btn = st.button("🔄 Refresh Market Data & Rebuild DW", use_container_width=True)

# --- Data Pipeline Execution ---
with st.spinner("Syncing market data & updating DuckDB analytical layers..."):
    prices_raw = fetch_price_history(selected_tickers, period=period)
    fundamentals_raw = fetch_fundamentals(selected_tickers)
    rf = fetch_risk_free_rate()
    if not prices_raw.empty:
        build_warehouse(prices_raw, fundamentals_raw)
    dws_df = query_dws_metrics(selected_tickers)

if dws_df.empty:
    st.error("No market data retrieved. Please check your network connection or ticker symbols.")
    st.stop()

# --- Top KPI Cards ---
latest_date = dws_df["date"].max()
latest_snapshot = dws_df[dws_df["date"] == latest_date].copy()
latest_snapshot["daily_return_pct"] = latest_snapshot["daily_return"] * 100.0
latest_snapshot["dollar_volume"] = latest_snapshot["adj_close"] * latest_snapshot["volume"]

spy_sub = dws_df[dws_df["ticker"] == BENCHMARK_TICKER].sort_values("date")
spy_metrics = compute_performance_summary(spy_sub["adj_close"], risk_free_rate=rf) if not spy_sub.empty else {}

top_gainer = latest_snapshot.sort_values("daily_return_pct", ascending=False).iloc[0]
top_vol_spike = latest_snapshot.sort_values("volume_ratio", ascending=False).iloc[0]

col1, col2, col3, col4 = st.columns(4)
col1.metric(
    label=f"Benchmark ({BENCHMARK_TICKER}) Return",
    value=f"{spy_metrics.get('total_return', 0)*100:.2f}%",
    delta=f"Sharpe: {spy_metrics.get('sharpe_ratio', 0):.2f} (Rf: {rf*100:.2f}%)",
)
col2.metric(
    label="Watchlist Avg Daily Move",
    value=f"{latest_snapshot['daily_return_pct'].mean():.2f}%",
    delta=f"As of {pd.to_datetime(latest_date).strftime('%Y-%m-%d')}",
)
col3.metric(
    label="Top Session Gainer",
    value=top_gainer["ticker"],
    delta=f"{top_gainer['daily_return_pct']:+.2f}%",
)
col4.metric(
    label="Highest Volume Spike",
    value=top_vol_spike["ticker"],
    delta=f"{top_vol_spike['volume_ratio']:.2f}x 20D Avg",
)

st.divider()

# --- Main Charts ---
tab1, tab2 = st.tabs(["📈 Relative Performance & Anomaly Radar", "📋 Warehouse Summary Table"])

with tab1:
    c_left, c_right = st.columns(2)
    with c_left:
        st.plotly_chart(plot_normalized_performance(dws_df), use_container_width=True)
    with c_right:
        st.plotly_chart(plot_volume_anomaly_bubble(latest_snapshot), use_container_width=True)

with tab2:
    perf_rows = []
    for t in selected_tickers:
        sub = dws_df[dws_df["ticker"] == t].sort_values("date")
        if sub.empty:
            continue
        m = compute_performance_summary(sub["adj_close"], risk_free_rate=rf)
        last_row = sub.iloc[-1]
        perf_rows.append(
            {
                "Ticker": t,
                "Company": last_row["name"],
                "Sector": last_row["sector"],
                "Last Adj Close ($)": round(last_row["adj_close"], 2),
                "Daily Return (%)": round(last_row["daily_return"] * 100, 2),
                "Period Return (%)": round(m["total_return"] * 100, 2),
                "Annual Volatility (%)": round(m["annual_volatility"] * 100, 2),
                "Sharpe Ratio": round(m["sharpe_ratio"], 2),
                "Max Drawdown (%)": round(m["max_drawdown"] * 100, 2),
                "Volume Ratio (vs 20D)": round(last_row["volume_ratio"], 2),
            }
        )
    summary_table = pd.DataFrame(perf_rows)
    st.dataframe(summary_table, use_container_width=True, hide_index=True)
    st.download_button(
        label="⬇️ Export Performance Table (CSV)",
        data=summary_table.to_csv(index=False).encode("utf-8"),
        file_name="us_equity_performance_summary.csv",
        mime="text/csv",
    )
