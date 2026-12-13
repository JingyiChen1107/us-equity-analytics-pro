import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from src.config import ALL_DEFAULT_TICKERS, BENCHMARK_TICKER
from src.data_loader import fetch_price_history, fetch_risk_free_rate
from src.metrics import backtest_portfolio, compute_performance_summary
from src.charts import apply_pro_layout

st.set_page_config(page_title="Portfolio Backtest", page_icon="💼", layout="wide")
st.title("💼 Multi-Asset Portfolio Backtester & Risk Attribution")
st.caption("Simulate custom asset allocations, inspect cross-asset correlations, and stress-test historical drawdowns")

with st.sidebar:
    st.header("⚖️ Portfolio Allocation")
    default_assets = ["VOO", "QQQ", "NVDA", "AAPL"]
    selected_assets = st.multiselect(
        "Choose Portfolio Holdings (2–8 assets)",
        options=sorted(list(set(ALL_DEFAULT_TICKERS + default_assets))),
        default=default_assets,
    )
    bt_period = st.select_slider("Backtest Horizon", options=["6mo", "1y", "2y", "5y"], value="2y")
    rebalance = st.checkbox("Quarterly Auto-Rebalancing", value=True)

    st.subheader("Target Weights (%)")
    raw_weights = {}
    if selected_assets:
        equal_w = int(100 // len(selected_assets))
        for i, asset in enumerate(selected_assets):
            default_val = 100 - equal_w * (len(selected_assets) - 1) if i == 0 else equal_w
            raw_weights[asset] = st.slider(f"{asset} Weight (%)", 0, 100, default_val, step=5)

total_w = sum(raw_weights.values())
if len(selected_assets) < 2:
    st.warning("Please select at least 2 assets in the sidebar to run portfolio analytics.")
    st.stop()
if total_w == 0:
    st.warning("Total portfolio weight must be greater than 0%.")
    st.stop()

if total_w != 100:
    st.info(f"Current weights sum to **{total_w}%** — weights will be automatically normalized to 100% for simulation.")

fetch_list = sorted(list(set(selected_assets + [BENCHMARK_TICKER])))
with st.spinner("Running historical portfolio simulation..."):
    raw_df = fetch_price_history(fetch_list, period=bt_period)

if raw_df.empty:
    st.error("Unable to fetch historical prices for backtesting.")
    st.stop()

pivot_prices = raw_df.pivot(index="date", columns="ticker", values="adj_close").dropna()
bt_df, corr_matrix = backtest_portfolio(pivot_prices, raw_weights, rebalance_quarterly=rebalance)

# Benchmark comparison aligned to exact dates
spy_aligned = pivot_prices[BENCHMARK_TICKER].loc[bt_df.index]
spy_equity = spy_aligned / spy_aligned.iloc[0]

rf = fetch_risk_free_rate()
port_stats = compute_performance_summary(bt_df["equity_curve"], risk_free_rate=rf)
spy_stats = compute_performance_summary(spy_equity, risk_free_rate=rf)

# KPI Comparison Row
c1, c2, c3, c4 = st.columns(4)
c1.metric("Portfolio Total Return", f"{port_stats['total_return']*100:.2f}%", f"vs SPY: {(port_stats['total_return']-spy_stats['total_return'])*100:+.2f}%")
c2.metric("Annualized Volatility", f"{port_stats['annual_volatility']*100:.2f}%", f"SPY: {spy_stats['annual_volatility']*100:.2f}%", delta_color="inverse")
c3.metric("Sharpe Ratio", f"{port_stats['sharpe_ratio']:.2f}", f"Sortino: {port_stats['sortino_ratio']:.2f}")
c4.metric("Max Drawdown", f"{port_stats['max_drawdown']*100:.2f}%", f"SPY MDD: {spy_stats['max_drawdown']*100:.2f}%", delta_color="inverse")

st.divider()

col_left, col_right = st.columns([1.45, 1])

with col_left:
    fig_bt = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.06,
        row_heights=[0.65, 0.35],
    )
    fig_bt.add_trace(
        go.Scatter(x=bt_df.index, y=bt_df["equity_curve"], name="Custom Portfolio", line=dict(color="#00D4AA", width=2.5)),
        row=1,
        col=1,
    )
    fig_bt.add_trace(
        go.Scatter(x=spy_equity.index, y=spy_equity, name="S&P 500 (SPY)", line=dict(color="#3B82F6", width=2.0, dash="dash")),
        row=1,
        col=1,
    )
    fig_bt.add_trace(
        go.Scatter(
            x=bt_df.index,
            y=bt_df["drawdown"] * 100.0,
            name="Drawdown (%)",
            fill="tozeroy",
            line=dict(color="#EF4444", width=1.2),
            fillcolor="rgba(239,68,68,0.25)",
        ),
        row=2,
        col=1,
    )
    fig_bt.update_yaxes(title_text="Growth of $1", row=1, col=1)
    fig_bt.update_yaxes(title_text="Drawdown (%)", row=2, col=1)
    st.plotly_chart(apply_pro_layout(fig_bt, title="Cumulative Growth & Underwater Drawdown", height=500), use_container_width=True)

with col_right:
    fig_corr = px.imshow(
        corr_matrix,
        text_auto=".2f",
        color_continuous_scale="Tealrose",
        zmin=-1,
        zmax=1,
        aspect="auto",
    )
    fig_corr.update_layout(hovermode="closest")
    st.plotly_chart(apply_pro_layout(fig_corr, title="Asset Return Correlation Matrix", height=500), use_container_width=True)
