"""Reliable financial data ingestion via yfinance with TTL caching, SQLite persistence, and validation."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
import pandas as pd
import yfinance as yf

from backend.app.core.config import DEFAULT_ASSETS, get_settings
from backend.app.database.sqlite_store import (
    get_asset_metadata,
    load_cached_prices,
    save_prices_df,
    upsert_asset_metadata,
)

logger = logging.getLogger("marketiq.data")

_MEMORY_CACHE: dict[str, tuple[float, pd.DataFrame, dict[str, Any]]] = {}

RANGE_DAYS_MAP = {
    "1M": 35,
    "3M": 95,
    "6M": 185,
    "1Y": 370,
    "3Y": 1100,
    "5Y": 1830,
    "MAX": 3650,
}


@dataclass
class MarketSeriesResult:
    symbol: str
    df: pd.DataFrame
    metadata: dict[str, Any]
    freshness: str  # "delayed_yfinance" | "cached_sqlite" | "demo_fallback"
    fetched_at_utc: str
    quality_notes: list[str]


def validate_and_clean_ohlcv(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Validate OHLCV integrity: deduplicate dates, drop invalid prices, enforce High >= Low."""
    notes: list[str] = []
    if df.empty:
        return df, ["Empty price series."]

    work = df.copy()
    if isinstance(work.columns, pd.MultiIndex):
        work.columns = work.columns.get_level_values(0)

    work.index = pd.to_datetime(work.index).tz_localize(None).normalize()
    dup_count = int(work.index.duplicated().sum())
    if dup_count > 0:
        work = work[~work.index.duplicated(keep="last")]
        notes.append(f"Removed {dup_count} duplicate trading-date rows.")

    work = work.sort_index()
    for col in ("Open", "High", "Low", "Close"):
        if col in work.columns:
            work[col] = pd.to_numeric(work[col], errors="coerce")

    if "Adj Close" not in work.columns:
        work["Adj Close"] = work["Close"]
    if "Volume" not in work.columns:
        work["Volume"] = 0
    work["Volume"] = pd.to_numeric(work["Volume"], errors="coerce").fillna(0).astype(int)

    before_len = len(work)
    work = work.dropna(subset=["Open", "High", "Low", "Close"])
    work = work[work["Close"] > 0]
    dropped = before_len - len(work)
    if dropped > 0:
        notes.append(f"Excluded {dropped} rows with missing or non-positive prices.")

    # Enforce High >= max(Open, Close, Low) and Low <= min(Open, Close, High)
    work["High"] = work[["High", "Open", "Close", "Low"]].max(axis=1)
    work["Low"] = work[["Low", "Open", "Close", "High"]].min(axis=1)
    return work[["Open", "High", "Low", "Close", "Adj Close", "Volume"]], notes


def generate_demo_ohlcv(symbol: str, days: int = 750, seed: int = 42) -> pd.DataFrame:
    """Deterministic GBM synthetic fallback ONLY for offline/unit tests (never labeled as real)."""
    sym_seed = sum(ord(c) for c in symbol) + seed
    rng = np.random.default_rng(sym_seed)
    dates = pd.bdate_range(end=datetime.now(UTC).date(), periods=days)
    base_price = 150.0 if not symbol.endswith(".NS") else 1800.0
    mu, sigma = 0.00035, 0.016
    rets = rng.normal(mu, sigma, size=len(dates))
    close = base_price * np.exp(np.cumsum(rets))
    open_p = close * (1.0 + rng.normal(0, 0.004, size=len(dates)))
    high_p = np.maximum(open_p, close) * (1.0 + np.abs(rng.normal(0, 0.006, size=len(dates))))
    low_p = np.minimum(open_p, close) * (1.0 - np.abs(rng.normal(0, 0.006, size=len(dates))))
    vol = rng.integers(500_000, 12_000_000, size=len(dates))
    return pd.DataFrame(
        {"Open": open_p, "High": high_p, "Low": low_p, "Close": close, "Adj Close": close, "Volume": vol},
        index=dates,
    )


def _infer_asset_meta(symbol: str) -> dict[str, Any]:
    for a in DEFAULT_ASSETS:
        if a["symbol"].upper() == symbol.upper():
            return dict(a)
    if symbol.endswith(".NS"):
        return {"symbol": symbol, "name": symbol, "market": "India", "exchange": "NSE", "sector": "Unknown", "currency": "INR", "asset_type": "Equity"}
    if symbol.endswith(".BO"):
        return {"symbol": symbol, "name": symbol, "market": "India", "exchange": "BSE", "sector": "Unknown", "currency": "INR", "asset_type": "Equity"}
    return {"symbol": symbol, "name": symbol, "market": "US", "exchange": "US", "sector": "Unknown", "currency": "USD", "asset_type": "Equity"}


def fetch_market_history(
    symbol: str,
    period_key: str = "1Y",
    start_date: str | None = None,
    end_date: str | None = None,
    allow_demo_fallback: bool = True,
) -> MarketSeriesResult:
    """Fetch cleaned OHLCV with in-memory TTL cache, yfinance retry, and SQLite persistence."""
    sym = symbol.strip().upper()
    settings = get_settings()
    cache_key = f"{sym}:{period_key}:{start_date}:{end_date}"
    now_ts = time.time()

    # 1. Check in-memory TTL cache
    if cache_key in _MEMORY_CACHE:
        ts, cached_df, cached_meta = _MEMORY_CACHE[cache_key]
        if now_ts - ts < settings.marketiq_cache_ttl_seconds and not cached_df.empty:
            return MarketSeriesResult(
                symbol=sym,
                df=cached_df.copy(),
                metadata=cached_meta,
                freshness="cached_memory (yfinance delayed)",
                fetched_at_utc=cached_meta.get("fetched_at_utc", datetime.now(UTC).isoformat()),
                quality_notes=cached_meta.get("quality_notes", []),
            )

    # Determine date window
    if not start_date:
        lookback_days = RANGE_DAYS_MAP.get(period_key.upper(), 370)
        start_dt = (datetime.now(UTC) - timedelta(days=lookback_days)).strftime("%Y-%m-%d")
    else:
        start_dt = start_date
    end_dt = end_date or (datetime.now(UTC) + timedelta(days=1)).strftime("%Y-%m-%d")

    meta = get_asset_metadata(sym) or _infer_asset_meta(sym)
    fetched_at = datetime.now(UTC).isoformat()

    # 2. Fetch from yfinance with retry
    raw_df = pd.DataFrame()
    for attempt in range(2):
        try:
            ticker = yf.Ticker(sym)
            # Fetch up to 5y so SQLite cache stays rich for backtesting/ML
            fetch_start = min(start_dt, (datetime.now(UTC) - timedelta(days=1830)).strftime("%Y-%m-%d"))
            raw_df = ticker.history(start=fetch_start, end=end_dt, auto_adjust=False)
            if not raw_df.empty:
                try:
                    info = ticker.fast_info
                    meta["currency"] = getattr(info, "currency", None) or meta.get("currency", "USD")
                    meta["market_cap"] = getattr(info, "market_cap", None)
                except Exception:
                    pass
                try:
                    full_info = ticker.info
                    if isinstance(full_info, dict) and full_info:
                        meta["name"] = full_info.get("longName") or full_info.get("shortName") or meta["name"]
                        meta["sector"] = full_info.get("sector") or meta.get("sector", "N/A")
                        meta["pe_ratio"] = full_info.get("trailingPE")
                        meta["beta"] = full_info.get("beta")
                        meta["dividend_yield"] = full_info.get("dividendYield")
                except Exception:
                    pass
                break
        except Exception as exc:
            logger.warning("yfinance fetch attempt %d failed for %s: %s", attempt + 1, sym, exc)
            time.sleep(0.5)

    if not raw_df.empty:
        clean_df, notes = validate_and_clean_ohlcv(raw_df)
        meta["data_source"] = "yfinance (delayed/EOD)"
        meta["fetched_at_utc"] = fetched_at
        meta["quality_notes"] = notes
        upsert_asset_metadata(meta)
        save_prices_df(sym, clean_df)
        sliced = clean_df.loc[(clean_df.index >= pd.to_datetime(start_dt)) & (clean_df.index <= pd.to_datetime(end_dt))].copy()
        _MEMORY_CACHE[cache_key] = (now_ts, sliced, meta)
        return MarketSeriesResult(
            symbol=sym,
            df=sliced,
            metadata=meta,
            freshness="delayed_yfinance",
            fetched_at_utc=fetched_at,
            quality_notes=notes,
        )

    # 3. Fallback to cached SQLite historical data
    sqlite_df = load_cached_prices(sym, start_date=start_dt, end_date=end_date)
    if not sqlite_df.empty:
        notes = ["Served from local SQLite historical cache (live provider unavailable)."]
        meta["fetched_at_utc"] = fetched_at
        meta["quality_notes"] = notes
        return MarketSeriesResult(
            symbol=sym,
            df=sqlite_df,
            metadata=meta,
            freshness="cached_sqlite",
            fetched_at_utc=fetched_at,
            quality_notes=notes,
        )

    # 4. Explicit demo fallback if offline
    if allow_demo_fallback:
        demo_raw = generate_demo_ohlcv(sym, days=750)
        clean_demo, notes = validate_and_clean_ohlcv(demo_raw)
        notes.insert(0, "OFFLINE DEMO DATA: Yahoo Finance unreachable; using deterministic synthetic series for demonstration only.")
        sliced = clean_demo.loc[clean_demo.index >= pd.to_datetime(start_dt)].copy()
        meta["data_source"] = "demo_fallback"
        return MarketSeriesResult(
            symbol=sym,
            df=sliced,
            metadata=meta,
            freshness="demo_fallback",
            fetched_at_utc=fetched_at,
            quality_notes=notes,
        )

    raise RuntimeError(f"Unable to fetch market data for {sym} from yfinance or local cache.")
