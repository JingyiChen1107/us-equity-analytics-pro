import time
import logging
from typing import List
import pandas as pd
import yfinance as yf
import streamlit as st
from src.config import RISK_FREE_RATE

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


@st.cache_data(ttl=86400, show_spinner=False)
def fetch_risk_free_rate(fallback: float = RISK_FREE_RATE) -> float:
    """
    Fetch latest 10-Year US Treasury Yield (^TNX) as the dynamic risk-free rate baseline.
    Falls back to the configured static constant if the upstream quote is unavailable.
    """
    try:
        tnx = yf.Ticker("^TNX").history(period="5d")
        if not tnx.empty and "Close" in tnx.columns:
            latest_yield = float(tnx["Close"].dropna().iloc[-1]) / 100.0
            if 0.0 <= latest_yield <= 0.20:
                return round(latest_yield, 4)
    except Exception as exc:
        logger.warning(f"Failed to fetch ^TNX risk-free rate, using fallback {fallback}: {exc}")
    return fallback


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_price_history(tickers: List[str], period: str = "2y") -> pd.DataFrame:
    """
    Fetch historical daily OHLCV and Adjusted Close data from Yahoo Finance.
    Returns a clean long-format DataFrame ready for DuckDB ingestion.
    """
    clean_tickers = sorted(list({t.strip().upper() for t in tickers if t.strip()}))
    if not clean_tickers:
        return pd.DataFrame()

    try:
        raw = yf.download(
            tickers=clean_tickers,
            period=period,
            interval="1d",
            auto_adjust=False,
            group_by="ticker",
            threads=True,
            progress=False,
        )
    except Exception as exc:
        logger.error(f"Failed to download price history: {exc}")
        return pd.DataFrame()

    if raw.empty:
        return pd.DataFrame()

    records = []
    if isinstance(raw.columns, pd.MultiIndex):
        level_0 = raw.columns.get_level_values(0)
        for ticker in clean_tickers:
            if ticker in level_0:
                df_t = raw[ticker].copy().reset_index()
                df_t["ticker"] = ticker
                records.append(df_t)
    else:
        ticker = clean_tickers[0]
        df_t = raw.copy().reset_index()
        df_t["ticker"] = ticker
        records.append(df_t)

    if not records:
        return pd.DataFrame()

    combined = pd.concat(records, ignore_index=True)
    combined.columns = [
        (c[0] if isinstance(c, tuple) else str(c)).lower().replace(" ", "_")
        for c in combined.columns
    ]

    # Standardize date format and drop non-trading / corrupt rows
    combined["date"] = pd.to_datetime(combined["date"]).dt.tz_localize(None)
    combined = combined.dropna(subset=["close", "adj_close"])
    combined = combined[combined["volume"] > 0]

    expected_cols = ["date", "ticker", "open", "high", "low", "close", "adj_close", "volume"]
    combined = combined[[c for c in expected_cols if c in combined.columns]]
    combined = combined.sort_values(["ticker", "date"]).reset_index(drop=True)
    return combined


@st.cache_data(ttl=7200, show_spinner=False)
def fetch_fundamentals(tickers: List[str]) -> pd.DataFrame:
    """
    Fetch company metadata and valuation multiples for fundamental screening.
    """
    clean_tickers = sorted(list({t.strip().upper() for t in tickers if t.strip()}))
    rows = []

    for ticker in clean_tickers:
        try:
            info = yf.Ticker(ticker).info
            rows.append(
                {
                    "ticker": ticker,
                    "name": info.get("shortName") or info.get("longName") or ticker,
                    "sector": info.get("sector") or "ETF / Other",
                    "industry": info.get("industry") or "N/A",
                    "market_cap": info.get("marketCap"),
                    "trailing_pe": info.get("trailingPE"),
                    "forward_pe": info.get("forwardPE"),
                    "peg_ratio": info.get("pegRatio"),
                    "price_to_book": info.get("priceToBook"),
                    "roe": info.get("returnOnEquity"),
                    "profit_margin": info.get("profitMargins"),
                    "revenue_growth": info.get("revenueGrowth"),
                    "dividend_yield": info.get("dividendYield"),
                    "beta": info.get("beta"),
                    "fifty_two_week_high": info.get("fiftyTwoWeekHigh"),
                    "fifty_two_week_low": info.get("fiftyTwoWeekLow"),
                }
            )
            time.sleep(0.15)  # Rate-limit protection
        except Exception as exc:
            logger.warning(f"Metadata unavailable for {ticker}: {exc}")

    return pd.DataFrame(rows)
