import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd

COLOR_PALETTE = [
    "#00D4AA",  # Emerald Teal
    "#3B82F6",  # Electric Blue
    "#F59E0B",  # Amber Gold
    "#EC4899",  # Magenta Pink
    "#8B5CF6",  # Violet
    "#10B981",  # Mint Green
    "#EF4444",  # Coral Red
    "#06B6D4",  # Cyan
]


def apply_pro_layout(fig: go.Figure, title: str = "", height: int = 450) -> go.Figure:
    """Apply consistent dark-mode institutional styling to all Plotly figures."""
    fig.update_layout(
        title=dict(text=title, font=dict(size=16, color="#F3F4F6")),
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(26,31,44,0.45)",
        height=height,
        margin=dict(l=20, r=20, t=50, b=20),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            bgcolor="rgba(0,0,0,0)",
        ),
        hovermode="x unified",
        font=dict(family="Inter, sans-serif", color="#D1D5DB"),
    )
    fig.update_xaxes(showgrid=True, gridcolor="rgba(255,255,255,0.06)", zeroline=False)
    fig.update_yaxes(showgrid=True, gridcolor="rgba(255,255,255,0.06)", zeroline=False)
    return fig


def plot_normalized_performance(df: pd.DataFrame) -> go.Figure:
    """Plot cumulative normalized return (%) anchored at 0% on the start date."""
    fig = go.Figure()
    tickers = sorted(df["ticker"].unique())
    for idx, ticker in enumerate(tickers):
        sub = df[df["ticker"] == ticker].sort_values("date")
        if sub.empty:
            continue
        base_price = sub["adj_close"].iloc[0]
        norm_ret = ((sub["adj_close"] / base_price) - 1.0) * 100.0
        fig.add_trace(
            go.Scatter(
                x=sub["date"],
                y=norm_ret,
                mode="lines",
                name=ticker,
                line=dict(
                    width=2.6 if ticker == "SPY" else 2.0,
                    dash="dash" if ticker == "SPY" else "solid",
                    color=COLOR_PALETTE[idx % len(COLOR_PALETTE)],
                ),
                hovertemplate=f"<b>{ticker}</b>: %{{y:.2f}}%<extra></extra>",
            )
        )
    fig.add_hline(y=0, line_dash="dot", line_color="rgba(255,255,255,0.3)")
    fig.update_yaxes(title_text="Cumulative Return (%)")
    return apply_pro_layout(fig, title="Relative Strength vs. Benchmark (Normalized Return %)", height=430)


def plot_volume_anomaly_bubble(latest_df: pd.DataFrame) -> go.Figure:
    """Scatter bubble chart highlighting abnormal volume spikes vs. daily return."""
    fig = px.scatter(
        latest_df,
        x="daily_return_pct",
        y="volume_ratio",
        size="dollar_volume",
        color="sector",
        text="ticker",
        color_discrete_sequence=COLOR_PALETTE,
        hover_data={
            "name": True,
            "adj_close": ":.2f",
            "daily_return_pct": ":.2f",
            "volume_ratio": ":.2f",
            "dollar_volume": False,
        },
        labels={
            "daily_return_pct": "Latest Daily Return (%)",
            "volume_ratio": "Volume Ratio (vs. 20D Avg)",
            "sector": "Sector",
        },
    )
    fig.update_traces(textposition="top center", textfont=dict(size=11, color="#FFFFFF"))
    fig.add_hline(y=1.0, line_dash="dash", line_color="#F59E0B", annotation_text="20D Avg Volume (1.0x)")
    fig.add_vline(x=0.0, line_dash="dot", line_color="rgba(255,255,255,0.3)")
    fig.update_layout(hovermode="closest")
    return apply_pro_layout(fig, title="Volume Anomaly & Price Momentum Radar (Latest Session)", height=430)


def plot_technical_subplots(
    df: pd.DataFrame,
    ticker: str,
    show_ma: bool = True,
    show_bb: bool = True,
) -> go.Figure:
    """Three-tier linked chart: Candlestick + Overlays, Volume, and RSI(14)."""
    fig = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.04,
        row_heights=[0.58, 0.20, 0.22],
    )

    # Row 1: Candlestick
    fig.add_trace(
        go.Candlestick(
            x=df["date"],
            open=df["open"],
            high=df["high"],
            low=df["low"],
            close=df["close"],
            name="OHLC",
            increasing_line_color="#00D4AA",
            decreasing_line_color="#EF4444",
        ),
        row=1,
        col=1,
    )

    if show_ma:
        fig.add_trace(
            go.Scatter(x=df["date"], y=df["ma_20"], name="MA 20", line=dict(color="#3B82F6", width=1.6)),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Scatter(x=df["date"], y=df["ma_60"], name="MA 60", line=dict(color="#F59E0B", width=1.6)),
            row=1,
            col=1,
        )

    if show_bb:
        fig.add_trace(
            go.Scatter(
                x=df["date"],
                y=df["bb_upper"],
                name="BB Upper",
                line=dict(color="rgba(139,92,246,0.5)", width=1, dash="dot"),
            ),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=df["date"],
                y=df["bb_lower"],
                name="BB Lower",
                line=dict(color="rgba(139,92,246,0.5)", width=1, dash="dot"),
                fill="tonexty",
                fillcolor="rgba(139,92,246,0.08)",
            ),
            row=1,
            col=1,
        )

    # Row 2: Volume
    colors = ["#00D4AA" if c >= o else "#EF4444" for c, o in zip(df["close"], df["open"])]
    fig.add_trace(
        go.Bar(x=df["date"], y=df["volume"], name="Volume", marker_color=colors, opacity=0.75),
        row=2,
        col=1,
    )

    # Row 3: RSI (14)
    fig.add_trace(
        go.Scatter(x=df["date"], y=df["rsi_14"], name="RSI (14)", line=dict(color="#06B6D4", width=1.8)),
        row=3,
        col=1,
    )
    fig.add_hline(y=70, line_dash="dash", line_color="#EF4444", row=3, col=1)
    fig.add_hline(y=30, line_dash="dash", line_color="#00D4AA", row=3, col=1)

    fig.update_layout(xaxis_rangeslider_visible=False)
    fig.update_yaxes(title_text="Price ($)", row=1, col=1)
    fig.update_yaxes(title_text="Volume", row=2, col=1)
    fig.update_yaxes(title_text="RSI", range=[0, 100], row=3, col=1)
    return apply_pro_layout(fig, title=f"{ticker} — Multi-Indicator Technical Breakdown", height=680)
