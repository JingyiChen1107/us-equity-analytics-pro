import streamlit as st
from src.config import ALL_DEFAULT_TICKERS
from src.warehouse import query_dws_metrics
from src.data_loader import fetch_price_history, fetch_fundamentals, fetch_risk_free_rate
from src.warehouse import build_warehouse
from src.metrics import add_technical_indicators, compute_performance_summary
from src.charts import plot_technical_subplots

st.set_page_config(page_title="Technical Analysis", page_icon="📈", layout="wide")
st.title("📈 Single-Stock Technical & Momentum Breakdown")
st.caption("Multi-layer synchronized Candlestick, Moving Averages, Bollinger Bands, Volume, and RSI(14)")

with st.sidebar:
    st.header("🎯 Ticker & Indicator Settings")
    ticker_choice = st.selectbox("Select From Watchlist", ALL_DEFAULT_TICKERS, index=ALL_DEFAULT_TICKERS.index("NVDA") if "NVDA" in ALL_DEFAULT_TICKERS else 0)
    custom_ticker = st.text_input("Or Enter Any US Ticker", placeholder="e.g. AMD, NFLX, BRK-B")
    active_ticker = custom_ticker.strip().upper() if custom_ticker.strip() else ticker_choice

    lookback = st.select_slider("Chart Window", options=["3mo", "6mo", "1y", "2y", "5y"], value="1y")
    show_ma = st.checkbox("Overlay Moving Averages (MA20 / MA60)", value=True)
    show_bb = st.checkbox("Overlay Bollinger Bands (20D, 2σ)", value=True)

# Fetch from DuckDB if available, otherwise sync on demand
df = query_dws_metrics([active_ticker])
if df.empty or len(df) < 30:
    with st.spinner(f"Fetching {active_ticker} history into DuckDB..."):
        p_raw = fetch_price_history([active_ticker], period=lookback)
        f_raw = fetch_fundamentals([active_ticker])
        if not p_raw.empty:
            build_warehouse(p_raw, f_raw)
        df = query_dws_metrics([active_ticker])

if df.empty:
    st.error(f"Could not retrieve data for ticker '{active_ticker}'.")
    st.stop()

df = add_technical_indicators(df)
rf = fetch_risk_free_rate()
perf = compute_performance_summary(df["adj_close"], risk_free_rate=rf)
latest = df.iloc[-1]

# Top Metrics
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Latest Adj Close", f"${latest['adj_close']:.2f}", f"{latest['daily_return']*100:+.2f}%")
c2.metric("Period Return", f"{perf['total_return']*100:.2f}%", f"CAGR: {perf['cagr']*100:.2f}%")
c3.metric("Annual Volatility", f"{perf['annual_volatility']*100:.2f}%")
c4.metric("Sharpe Ratio", f"{perf['sharpe_ratio']:.2f}")
c5.metric("RSI (14-Day)", f"{latest['rsi_14']:.1f}", "Overbought >70" if latest["rsi_14"] > 70 else ("Oversold <30" if latest["rsi_14"] < 30 else "Neutral"))

st.plotly_chart(plot_technical_subplots(df, active_ticker, show_ma=show_ma, show_bb=show_bb), use_container_width=True)