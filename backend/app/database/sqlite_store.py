"""Normalized SQLite database for MarketIQ (assets, prices, portfolios, watchlists, runs)."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from backend.app.core.config import DB_PATH, DEFAULT_ASSETS, get_settings


@contextmanager
def get_conn(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    get_settings()
    path = db_path or DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    """Create normalized schema with PKs, FKs, unique constraints, and indexes."""
    with get_conn(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS assets (
                symbol TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                market TEXT NOT NULL,
                exchange TEXT NOT NULL,
                sector TEXT NOT NULL,
                currency TEXT NOT NULL,
                asset_type TEXT NOT NULL,
                pe_ratio REAL,
                market_cap REAL,
                beta REAL,
                dividend_yield REAL,
                data_source TEXT DEFAULT 'yfinance',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS historical_prices (
                symbol TEXT NOT NULL,
                trade_date TEXT NOT NULL,
                open REAL NOT NULL,
                high REAL NOT NULL,
                low REAL NOT NULL,
                close REAL NOT NULL,
                adj_close REAL NOT NULL,
                volume INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (symbol, trade_date),
                FOREIGN KEY (symbol) REFERENCES assets(symbol) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_prices_date ON historical_prices(trade_date);
            CREATE INDEX IF NOT EXISTS idx_prices_symbol_date ON historical_prices(symbol, trade_date);

            CREATE TABLE IF NOT EXISTS portfolios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                benchmark_symbol TEXT NOT NULL DEFAULT '^GSPC',
                currency TEXT NOT NULL DEFAULT 'USD',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS portfolio_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                portfolio_id INTEGER NOT NULL,
                symbol TEXT NOT NULL,
                tx_type TEXT NOT NULL CHECK(tx_type IN ('BUY', 'SELL')),
                quantity REAL NOT NULL CHECK(quantity > 0),
                price REAL NOT NULL CHECK(price > 0),
                tx_date TEXT NOT NULL,
                currency TEXT NOT NULL DEFAULT 'USD',
                FOREIGN KEY (portfolio_id) REFERENCES portfolios(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_ptx_portfolio ON portfolio_transactions(portfolio_id);

            CREATE TABLE IF NOT EXISTS watchlists (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL UNIQUE,
                target_high REAL,
                target_low REAL,
                max_vol_pct REAL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS watchlist_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                alert_type TEXT NOT NULL,
                message TEXT NOT NULL,
                evaluated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS strategy_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                strategy_name TEXT NOT NULL,
                total_return_pct REAL NOT NULL,
                sharpe_ratio REAL,
                max_drawdown_pct REAL NOT NULL,
                trades_count INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS forecast_evaluations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                target_name TEXT NOT NULL,
                best_model TEXT NOT NULL,
                mae REAL NOT NULL,
                rmse REAL NOT NULL,
                directional_accuracy REAL,
                created_at TEXT NOT NULL
            );
            """
        )

        now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
        for a in DEFAULT_ASSETS:
            conn.execute(
                """
                INSERT OR IGNORE INTO assets (symbol, name, market, exchange, sector, currency, asset_type, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    a["symbol"],
                    a["name"],
                    a.get("market", "US"),
                    a.get("exchange", "UNKNOWN"),
                    a.get("sector", "Index/Macro"),
                    a.get("currency", "USD"),
                    a.get("asset_type", "EQUITY"),
                    now,
                ),
            )

        # Seed default virtual analytical portfolio if none exists
        p_count = conn.execute("SELECT COUNT(*) FROM portfolios").fetchone()[0]
        if p_count == 0:
            cur = conn.execute(
                "INSERT INTO portfolios (name, benchmark_symbol, currency, created_at) VALUES (?, ?, ?, ?)",
                ("US Core Tech & Index (Demo)", "SPY", "USD", now),
            )
            pid = int(cur.lastrowid)
            demo_txs = [
                (pid, "AAPL", "BUY", 15, 175.0, "2024-01-15", "USD"),
                (pid, "MSFT", "BUY", 10, 385.0, "2024-01-15", "USD"),
                (pid, "NVDA", "BUY", 20, 62.0, "2024-01-15", "USD"),
                (pid, "JPM", "BUY", 12, 170.0, "2024-02-01", "USD"),
            ]
            conn.executemany(
                """
                INSERT INTO portfolio_transactions (portfolio_id, symbol, tx_type, quantity, price, tx_date, currency)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                demo_txs,
            )

        # Seed default watchlist if empty
        w_count = conn.execute("SELECT COUNT(*) FROM watchlists").fetchone()[0]
        if w_count == 0:
            for sym in ("AAPL", "MSFT", "NVDA", "RELIANCE.NS", "TCS.NS", "^NSEI", "^GSPC"):
                conn.execute(
                    "INSERT OR IGNORE INTO watchlists (symbol, created_at) VALUES (?, ?)",
                    (sym, now),
                )


def upsert_asset_metadata(meta: dict[str, Any], db_path: Path | None = None) -> None:
    init_db(db_path)
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO assets (symbol, name, market, exchange, sector, currency, asset_type,
                                pe_ratio, market_cap, beta, dividend_yield, data_source, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(symbol) DO UPDATE SET
                name = excluded.name,
                exchange = excluded.exchange,
                sector = excluded.sector,
                currency = excluded.currency,
                pe_ratio = COALESCE(excluded.pe_ratio, assets.pe_ratio),
                market_cap = COALESCE(excluded.market_cap, assets.market_cap),
                beta = COALESCE(excluded.beta, assets.beta),
                dividend_yield = COALESCE(excluded.dividend_yield, assets.dividend_yield),
                data_source = excluded.data_source,
                updated_at = excluded.updated_at
            """,
            (
                meta["symbol"],
                meta.get("name", meta["symbol"]),
                meta.get("market", "Global"),
                meta.get("exchange", "N/A"),
                meta.get("sector", "N/A"),
                meta.get("currency", "USD"),
                meta.get("asset_type", "Equity"),
                meta.get("pe_ratio"),
                meta.get("market_cap"),
                meta.get("beta"),
                meta.get("dividend_yield"),
                meta.get("data_source", "yfinance"),
                now,
            ),
        )


def save_prices_df(symbol: str, df: pd.DataFrame, db_path: Path | None = None) -> int:
    """Persist validated OHLCV rows incrementally into historical_prices."""
    if df.empty:
        return 0
    init_db(db_path)
    rows = [
        (
            symbol,
            str(idx.strftime("%Y-%m-%d")) if hasattr(idx, "strftime") else str(idx)[:10],
            float(r["Open"]),
            float(r["High"]),
            float(r["Low"]),
            float(r["Close"]),
            float(r.get("Adj Close", r["Close"])),
            int(r.get("Volume", 0) or 0),
        )
        for idx, r in df.iterrows()
    ]
    with get_conn(db_path) as conn:
        conn.executemany(
            """
            INSERT OR REPLACE INTO historical_prices
            (symbol, trade_date, open, high, low, close, adj_close, volume)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
    return len(rows)


def load_cached_prices(symbol: str, start_date: str | None = None, end_date: str | None = None, db_path: Path | None = None) -> pd.DataFrame:
    """Load cached OHLCV rows from SQLite."""
    init_db(db_path)
    clauses = ["symbol = ?"]
    params: list[Any] = [symbol]
    if start_date:
        clauses.append("trade_date >= ?")
        params.append(start_date)
    if end_date:
        clauses.append("trade_date <= ?")
        params.append(end_date)

    sql = f"SELECT * FROM historical_prices WHERE {' AND '.join(clauses)} ORDER BY trade_date ASC"
    with get_conn(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()

    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame([dict(r) for r in rows])
    df["trade_date"] = pd.to_datetime(df["trade_date"])
    df = df.set_index("trade_date").rename(
        columns={"open": "Open", "high": "High", "low": "Low", "close": "Close", "adj_close": "Adj Close", "volume": "Volume"}
    )
    return df[["Open", "High", "Low", "Close", "Adj Close", "Volume"]]


def get_asset_metadata(symbol: str, db_path: Path | None = None) -> dict[str, Any] | None:
    init_db(db_path)
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM assets WHERE symbol = ?", (symbol,)).fetchone()
    return dict(row) if row else None


def list_assets(market: str | None = None, db_path: Path | None = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with get_conn(db_path) as conn:
        if market and market != "All":
            rows = conn.execute("SELECT * FROM assets WHERE market = ? ORDER BY asset_type, symbol", (market,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM assets ORDER BY market, asset_type, symbol").fetchall()
    return [dict(r) for r in rows]
