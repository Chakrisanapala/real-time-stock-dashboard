"""Configuration and supported multi-market asset universe for MarketIQ."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "marketiq.db"
SAMPLES_DIR = DATA_DIR / "samples"
METADATA_DIR = DATA_DIR / "metadata"

TRADING_DAYS_PER_YEAR = 252

DEFAULT_ASSETS: list[dict[str, str]] = [
    # US Equities
    {"symbol": "AAPL", "name": "Apple Inc.", "market": "US", "exchange": "NASDAQ", "sector": "Technology", "currency": "USD", "asset_type": "Equity"},
    {"symbol": "MSFT", "name": "Microsoft Corp.", "market": "US", "exchange": "NASDAQ", "sector": "Technology", "currency": "USD", "asset_type": "Equity"},
    {"symbol": "GOOGL", "name": "Alphabet Inc.", "market": "US", "exchange": "NASDAQ", "sector": "Communication Services", "currency": "USD", "asset_type": "Equity"},
    {"symbol": "AMZN", "name": "Amazon.com Inc.", "market": "US", "exchange": "NASDAQ", "sector": "Consumer Cyclical", "currency": "USD", "asset_type": "Equity"},
    {"symbol": "NVDA", "name": "NVIDIA Corp.", "market": "US", "exchange": "NASDAQ", "sector": "Technology", "currency": "USD", "asset_type": "Equity"},
    {"symbol": "TSLA", "name": "Tesla Inc.", "market": "US", "exchange": "NASDAQ", "sector": "Consumer Cyclical", "currency": "USD", "asset_type": "Equity"},
    {"symbol": "META", "name": "Meta Platforms Inc.", "market": "US", "exchange": "NASDAQ", "sector": "Communication Services", "currency": "USD", "asset_type": "Equity"},
    {"symbol": "JPM", "name": "JPMorgan Chase & Co.", "market": "US", "exchange": "NYSE", "sector": "Financials", "currency": "USD", "asset_type": "Equity"},
    # Indian Equities (NSE / BSE)
    {"symbol": "RELIANCE.NS", "name": "Reliance Industries Ltd", "market": "India", "exchange": "NSE", "sector": "Energy", "currency": "INR", "asset_type": "Equity"},
    {"symbol": "TCS.NS", "name": "Tata Consultancy Services", "market": "India", "exchange": "NSE", "sector": "Technology", "currency": "INR", "asset_type": "Equity"},
    {"symbol": "INFY.NS", "name": "Infosys Ltd", "market": "India", "exchange": "NSE", "sector": "Technology", "currency": "INR", "asset_type": "Equity"},
    {"symbol": "HDFCBANK.NS", "name": "HDFC Bank Ltd", "market": "India", "exchange": "NSE", "sector": "Financials", "currency": "INR", "asset_type": "Equity"},
    {"symbol": "ICICIBANK.NS", "name": "ICICI Bank Ltd", "market": "India", "exchange": "NSE", "currency": "INR", "asset_type": "Equity"},
    {"symbol": "TCS.BO", "name": "Tata Consultancy Services (BSE)", "market": "India", "exchange": "BSE", "sector": "Technology", "currency": "INR", "asset_type": "Equity"},
    # Major Indices & ETFs
    {"symbol": "^GSPC", "name": "S&P 500", "market": "US", "exchange": "INDEX", "sector": "Index", "currency": "USD", "asset_type": "Index"},
    {"symbol": "^IXIC", "name": "NASDAQ Composite", "market": "US", "exchange": "INDEX", "sector": "Index", "currency": "USD", "asset_type": "Index"},
    {"symbol": "^DJI", "name": "Dow Jones Industrial Average", "market": "US", "exchange": "INDEX", "sector": "Index", "currency": "USD", "asset_type": "Index"},
    {"symbol": "SPY", "name": "SPDR S&P 500 ETF", "market": "US", "exchange": "NYSEArca", "sector": "ETF", "currency": "USD", "asset_type": "ETF"},
    {"symbol": "^NSEI", "name": "NIFTY 50", "market": "India", "exchange": "NSE", "sector": "Index", "currency": "INR", "asset_type": "Index"},
    {"symbol": "^BSESN", "name": "S&P BSE SENSEX", "market": "India", "exchange": "BSE", "sector": "Index", "currency": "INR", "asset_type": "Index"},
    # Commodities & FX
    {"symbol": "GC=F", "name": "Gold Futures", "market": "Global", "exchange": "COMEX", "sector": "Commodities", "currency": "USD", "asset_type": "Commodity"},
    {"symbol": "CL=F", "name": "Crude Oil WTI Futures", "market": "Global", "exchange": "NYMEX", "sector": "Commodities", "currency": "USD", "asset_type": "Commodity"},
    {"symbol": "USDINR=X", "name": "USD / INR Exchange Rate", "market": "Global", "exchange": "FX", "sector": "Currency", "currency": "INR", "asset_type": "FX"},
]


class Settings(BaseSettings):
    """Runtime settings loaded from .env or environment."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "MarketIQ — Financial Market Intelligence & Portfolio Analytics Platform"
    app_version: str = "2.0.0"
    marketiq_host: str = "127.0.0.1"
    marketiq_port: int = 8000
    marketiq_cache_ttl_seconds: int = 300
    marketiq_risk_free_rate: float = 0.045
    marketiq_log_level: str = "INFO"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    METADATA_DIR.mkdir(parents=True, exist_ok=True)
    return Settings()


def get_gemini_api_key() -> str:
    return os.environ.get("GEMINI_API_KEY", "") or get_settings().gemini_api_key
