# US Equity Analytics Pro

An interactive US equity research dashboard built with **Python, Streamlit, DuckDB, and Plotly**. Explore watchlist performance, inspect technical indicators, compare portfolio allocations, and screen companies by valuation and revenue growth.

The project brings market data ingestion, SQL warehouse transformations, quantitative calculations, and visualization into one locally runnable application.

## Features

| Page | What you can do |
| --- | --- |
| Market overview | Choose a watchlist, add custom tickers, compare normalized returns with SPY, inspect daily price/volume moves, and export a performance table to CSV. |
| Technical analysis | View linked candlestick, volume, and RSI panels with optional MA20/MA60 and Bollinger Band overlays. |
| Portfolio backtest | Set asset weights, compare quarterly rebalancing with buy-and-hold, and inspect equity growth, drawdown, and return correlations against SPY. |
| Fundamental screener | Filter by maximum forward P/E and minimum revenue growth; compare valuation, profitability, market capitalization, PEG, and beta. |

Built-in watchlists cover the Magnificent 7, core index ETFs, AI and semiconductors, and large technology/cloud companies.

### Market overview

Compare watchlist returns against SPY and explore daily price moves and relative volume.

![Market overview with normalized returns and volume anomaly radar](docs/images/market-overview.png)

### Technical analysis

Inspect a single stock using candlesticks, moving averages, Bollinger Bands, volume, and RSI.

![Technical analysis with candlestick, volume, and RSI panels](docs/images/technical-analysis.png)

### Portfolio backtest

Adjust portfolio weights and compare historical growth, drawdown, and asset correlations.

![Portfolio backtest with allocation controls, equity curve, drawdown, and correlation matrix](docs/images/portfolio-backtest.png)

### Fundamental screener

Explore the growth-versus-valuation quadrant and review the filtered company fundamentals.

![Fundamental screener with growth and valuation scatter plot and company table](docs/images/fundamental-screener.png)

## Quick start

Requires **Python 3.10+** and an internet connection to retrieve Yahoo Finance data. No API key is configured or required by this application.

```bash
git clone https://github.com/JingyiChen1107/us-equity-analytics-pro.git
cd us-equity-analytics-pro
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

On Windows, activate the environment with `.venv\Scripts\activate` instead. Open the local URL printed by Streamlit, normally http://localhost:8501.

Start with the market overview to populate the local warehouse, then use the sidebar to explore the other pages. The first request may take longer while prices and company metadata are downloaded.

## Data flow and warehouse

```mermaid
flowchart TD
    A["Yahoo Finance via yfinance"] --> B["Cached price and metadata loaders"]
    B --> C["DuckDB ODS tables"]
    C --> D["DWD daily price facts"]
    D --> E["DWS rolling metrics"]
    E --> F["Market and technical pages"]
    B --> G["Portfolio and screener pages"]
```

| Layer | Tables | Purpose |
| --- | --- | --- |
| ODS | `ods_raw_prices`, `ods_ticker_dim` | Store the downloaded price batch and company metadata. The loader already removes missing close prices and nonpositive volume. |
| DWD | `dwd_stock_daily` | Join prices to company names and sectors and retain usable daily observations. |
| DWS | `dws_stock_metrics` | Calculate daily returns, 5/20/60-observation moving averages, 20-observation Bollinger Bands, and relative volume with SQL window functions. |

Each build **replaces** the warehouse tables with the requested batch; ingestion is not incremental and there is no background scheduler. Portfolio simulations and fundamental screening use the cached loaders directly.

The database is created automatically at `data/warehouse.duckdb` and is excluded from Git. If the configured Google Drive project folder exists in Colab, `src/config.py` uses that folder instead of the local project root.

## Calculations and assumptions

- Returns and risk metrics use adjusted close prices. Candlesticks use unadjusted OHLC; moving averages and Bollinger Bands use adjusted close, so overlays can differ around corporate actions.
- Annualization uses 252 trading observations per year. CAGR is computed from the first/last price and the number of return observations.
- Sharpe uses mean daily excess return divided by sample daily return volatility, annualized by the square root of 252. Sortino uses downside deviations below the daily risk-free threshold.
- The risk-free input is the latest available `^TNX` yield divided by 100, cached for 24 hours; failures fall back to the configured 4.2%. This single rate is applied across the selected history, rather than using historical daily yields.
- Portfolio weights are normalized to 100%. Quarterly mode resets weights at the first observation of each new calendar quarter; buy-and-hold allows weights to drift.
- Backtests align complete price observations across selected assets and SPY. They exclude transaction costs, taxes, slippage, and financing costs.
- RSI uses exponential smoothing with alpha 1/14. MACD is calculated in the metrics module but is not displayed in the current UI.

## Repository layout

| Path | Responsibility |
| --- | --- |
| `app.py` | Market overview, pipeline execution, KPI cards, and CSV export |
| `pages/1_Technical_Analysis.py` | Single-stock technical charts |
| `pages/2_Portfolio_Backtest.py` | Allocation controls, simulation, and benchmark comparison |
| `pages/3_Stock_Screener.py` | Fundamental filters and growth/valuation chart |
| `src/config.py` | Watchlists, paths, benchmark, and annualization constants |
| `src/data_loader.py` | Cached Yahoo Finance prices, fundamentals, and Treasury yield |
| `src/warehouse.py` | DuckDB tables, SQL transformations, and queries |
| `src/metrics.py` | Performance metrics, RSI/MACD, and portfolio simulation |
| `src/charts.py` | Plotly chart builders and shared styling |
| `.streamlit/config.toml` | Dashboard theme |
| `requirements.txt` | Runtime dependencies |

## Current limitations

- Price data is cached for one hour and fundamentals for two hours. The refresh button reruns the page but does not explicitly invalidate those caches. Use Streamlit's **Clear cache** control when a fresh download is needed.
- The technical page reuses stored history when it has at least 30 rows; changing its chart window does not necessarily reload or trim existing history. A single-ticker warehouse rebuild also replaces the previous watchlist batch.
- Yahoo Finance requests can fail or return incomplete fields. The app has no automatic retry queue, and fundamentals represent current snapshots rather than point-in-time historical data.
- Rolling SQL windows use the available observations before a full window is populated. RSI can be missing when its smoothed loss is zero.
- Equity curves omit an explicit initial value of 1. Some reported portfolio returns omit the first simulated daily return, and drawdowns can miss a loss on the first observation. Treat the current backtest as exploratory pending correction of this baseline alignment.
- Dependencies specify minimum versions rather than a locked environment. The repository does not yet include an automated test suite.

## 中文简介

这是一个美股数据分析与投资组合研究看板，包含行情对比、技术指标、组合回测和基本面筛选四个页面。项目使用 yfinance 获取数据，通过 DuckDB 构建 ODS → DWD → DWS 分层数仓，再用 Streamlit 和 Plotly 展示交互图表。适合用于展示 Python 数据处理、SQL 窗口函数、金融指标计算与 BI 应用开发能力。

当前版本采用按需下载和全量重建，回测为探索性分析工具；具体数据口径与已知限制见上文。
