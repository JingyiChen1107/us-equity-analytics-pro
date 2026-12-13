import duckdb
import pandas as pd
from src.config import DB_PATH


def get_connection() -> duckdb.DuckDBPyConnection:
    """Return a connection to the local DuckDB analytical warehouse."""
    return duckdb.connect(str(DB_PATH))


def build_warehouse(prices_df: pd.DataFrame, fundamentals_df: pd.DataFrame) -> None:
    """
    Ingest raw DataFrames into ODS tables and build DWD/DWS analytical layers via SQL.
    """
    if prices_df.empty:
        return

    con = get_connection()
    try:
        # 1. ODS Layer (Raw Ingestion)
        con.register("tmp_prices", prices_df)
        con.execute("CREATE OR REPLACE TABLE ods_raw_prices AS SELECT * FROM tmp_prices;")

        if not fundamentals_df.empty:
            con.register("tmp_fundamentals", fundamentals_df)
            con.execute("CREATE OR REPLACE TABLE ods_ticker_dim AS SELECT * FROM tmp_fundamentals;")
        else:
            con.execute(
                """
                CREATE OR REPLACE TABLE ods_ticker_dim AS
                SELECT DISTINCT ticker, ticker AS name, 'Unknown' AS sector
                FROM ods_raw_prices;
                """
            )

        # 2. DWD Layer (Cleaned & Enriched Daily Fact Table)
        con.execute(
            """
            CREATE OR REPLACE TABLE dwd_stock_daily AS
            SELECT
                p.date,
                p.ticker,
                COALESCE(d.name, p.ticker) AS name,
                COALESCE(d.sector, 'ETF / Other') AS sector,
                p.open,
                p.high,
                p.low,
                p.close,
                p.adj_close,
                p.volume
            FROM ods_raw_prices p
            LEFT JOIN ods_ticker_dim d ON p.ticker = d.ticker
            WHERE p.volume > 0 AND p.adj_close IS NOT NULL;
            """
        )

        # 3. DWS Layer (Window-Function Technical & Rolling Risk Mart)
        con.execute(
            """
            CREATE OR REPLACE TABLE dws_stock_metrics AS
            WITH base AS (
                SELECT
                    *,
                    LAG(adj_close) OVER (PARTITION BY ticker ORDER BY date) AS prev_adj_close,
                    AVG(adj_close) OVER (
                        PARTITION BY ticker ORDER BY date ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
                    ) AS ma_5,
                    AVG(adj_close) OVER (
                        PARTITION BY ticker ORDER BY date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
                    ) AS ma_20,
                    AVG(adj_close) OVER (
                        PARTITION BY ticker ORDER BY date ROWS BETWEEN 59 PRECEDING AND CURRENT ROW
                    ) AS ma_60,
                    STDDEV_SAMP(adj_close) OVER (
                        PARTITION BY ticker ORDER BY date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
                    ) AS std_20,
                    AVG(volume) OVER (
                        PARTITION BY ticker ORDER BY date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
                    ) AS avg_vol_20
                FROM dwd_stock_daily
            )
            SELECT
                date,
                ticker,
                name,
                sector,
                open,
                high,
                low,
                close,
                adj_close,
                volume,
                CASE
                    WHEN prev_adj_close IS NULL OR prev_adj_close = 0 THEN 0.0
                    ELSE (adj_close - prev_adj_close) / prev_adj_close
                END AS daily_return,
                ma_5,
                ma_20,
                ma_60,
                ma_20 + 2 * COALESCE(std_20, 0) AS bb_upper,
                ma_20 - 2 * COALESCE(std_20, 0) AS bb_lower,
                CASE
                    WHEN avg_vol_20 IS NULL OR avg_vol_20 = 0 THEN 1.0
                    ELSE volume / avg_vol_20
                END AS volume_ratio
            FROM base
            ORDER BY ticker, date;
            """
        )
    finally:
        con.close()


def query_dws_metrics(tickers: list[str] | None = None) -> pd.DataFrame:
    """Query precomputed DWS metrics from DuckDB."""
    if not DB_PATH.exists():
        return pd.DataFrame()
    con = get_connection()
    try:
        if tickers:
            placeholders = ", ".join([f"'{t}'" for t in tickers])
            query = f"SELECT * FROM dws_stock_metrics WHERE ticker IN ({placeholders}) ORDER BY ticker, date;"
        else:
            query = "SELECT * FROM dws_stock_metrics ORDER BY ticker, date;"
        return con.execute(query).df()
    finally:
        con.close()
