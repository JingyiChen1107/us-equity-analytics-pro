from pathlib import Path

# Auto-detect Google Drive path on Colab vs. local macOS environment
COLAB_DRIVE_DIR = Path("/content/drive/MyDrive/us-equity-analytics-pro")
PROJECT_ROOT = COLAB_DRIVE_DIR if COLAB_DRIVE_DIR.exists() else Path(__file__).resolve().parent.parent

DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "warehouse.duckdb"

# Default US Equity Watchlists
DEFAULT_WATCHLISTS = {
    "Magnificent 7": ["AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "TSLA"],
    "Core Index ETFs": ["SPY", "QQQ", "VOO", "IWM", "DIA"],
    "AI & Semiconductors": ["NVDA", "AMD", "AVGO", "TSM", "ARM", "SMCI"],
    "Mega-Cap Tech & Cloud": ["MSFT", "ORCL", "CRM", "ADBE", "NOW", "PLTR"],
}

ALL_DEFAULT_TICKERS = sorted(
    list({ticker for tickers in DEFAULT_WATCHLISTS.values() for ticker in tickers})
)

BENCHMARK_TICKER = "SPY"
TRADING_DAYS_PER_YEAR = 252
RISK_FREE_RATE = 0.042  # Approximate 10Y US Treasury yield baseline