from typing import Dict, Tuple
import numpy as np
import pandas as pd
from src.config import TRADING_DAYS_PER_YEAR, RISK_FREE_RATE


def compute_performance_summary(
    price_series: pd.Series, risk_free_rate: float = RISK_FREE_RATE
) -> Dict[str, float]:
    """
    Calculate institutional-grade risk and return metrics from an Adjusted Close series.
    """
    clean = price_series.dropna()
    if len(clean) < 2:
        return {
            "total_return": 0.0,
            "cagr": 0.0,
            "annual_volatility": 0.0,
            "sharpe_ratio": 0.0,
            "sortino_ratio": 0.0,
            "max_drawdown": 0.0,
        }

    daily_returns = clean.pct_change().dropna()
    n_days = len(daily_returns)

    total_return = (clean.iloc[-1] / clean.iloc[0]) - 1.0
    cagr = (1.0 + total_return) ** (TRADING_DAYS_PER_YEAR / max(n_days, 1)) - 1.0
    annual_vol = daily_returns.std(ddof=1) * np.sqrt(TRADING_DAYS_PER_YEAR)

    # Sharpe Ratio
    excess_daily = daily_returns - (risk_free_rate / TRADING_DAYS_PER_YEAR)
    sharpe = (
        (excess_daily.mean() / daily_returns.std(ddof=1)) * np.sqrt(TRADING_DAYS_PER_YEAR)
        if daily_returns.std(ddof=1) > 0
        else 0.0
    )

    # Sortino Ratio (downside deviation only)
    downside_diff = np.minimum(excess_daily, 0.0)
    downside_std = np.sqrt(np.mean(downside_diff**2))
    sortino = (
        (excess_daily.mean() / downside_std) * np.sqrt(TRADING_DAYS_PER_YEAR)
        if downside_std > 0
        else 0.0
    )

    # Maximum Drawdown
    cumulative = (1.0 + daily_returns).cumprod()
    running_max = cumulative.cummax()
    drawdown = (cumulative / running_max) - 1.0
    max_dd = drawdown.min()

    return {
        "total_return": float(total_return),
        "cagr": float(cagr),
        "annual_volatility": float(annual_vol),
        "sharpe_ratio": float(sharpe),
        "sortino_ratio": float(sortino),
        "max_drawdown": float(max_dd),
    }


def add_technical_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute RSI (14) and MACD (12, 26, 9) for a single-ticker DataFrame sorted by date.
    """
    out = df.copy().sort_values("date").reset_index(drop=True)
    close = out["adj_close"]

    # RSI (14-day Wilder smoothing)
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    out["rsi_14"] = 100.0 - (100.0 / (1.0 + rs))

    # MACD (12, 26, 9)
    ema_12 = close.ewm(span=12, adjust=False).mean()
    ema_26 = close.ewm(span=26, adjust=False).mean()
    out["macd"] = ema_12 - ema_26
    out["macd_signal"] = out["macd"].ewm(span=9, adjust=False).mean()
    out["macd_hist"] = out["macd"] - out["macd_signal"]

    return out


def backtest_portfolio(
    prices_pivot: pd.DataFrame,
    weights: Dict[str, float],
    rebalance_quarterly: bool = True,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Simulate portfolio equity curve, underwater drawdown, and asset correlation matrix.
    prices_pivot: Wide DataFrame indexed by date with tickers as columns (Adj Close).
    """
    tickers = [t for t in weights.keys() if t in prices_pivot.columns and weights[t] > 0]
    aligned = prices_pivot[tickers].dropna()
    returns = aligned.pct_change().dropna()

    w = np.array([weights[t] for t in tickers], dtype=float)
    w = w / w.sum()

    if rebalance_quarterly:
        # Quarterly rebalanced portfolio return approximation
        port_ret = pd.Series(0.0, index=returns.index)
        current_weights = w.copy()
        prev_quarter = None
        for dt, row in returns.iterrows():
            q = (dt.year, (dt.month - 1) // 3)
            if prev_quarter is not None and q != prev_quarter:
                current_weights = w.copy()
            r_vec = row.values
            day_ret = float(np.dot(current_weights, r_vec))
            port_ret.loc[dt] = day_ret
            current_weights = current_weights * (1.0 + r_vec)
            if current_weights.sum() > 0:
                current_weights = current_weights / current_weights.sum()
            prev_quarter = q
    else:
        # Buy-and-hold drift weights
        cum_assets = (1.0 + returns).cumprod()
        weighted_growth = cum_assets.mul(w, axis=1).sum(axis=1)
        port_ret = weighted_growth.pct_change().fillna(returns.iloc[0].dot(w))

    equity_curve = (1.0 + port_ret).cumprod()
    running_peak = equity_curve.cummax()
    underwater_dd = (equity_curve / running_peak) - 1.0

    backtest_df = pd.DataFrame(
        {
            "portfolio_return": port_ret,
            "equity_curve": equity_curve,
            "drawdown": underwater_dd,
        },
        index=returns.index,
    )
    corr_matrix = returns.corr()
    return backtest_df, corr_matrix
