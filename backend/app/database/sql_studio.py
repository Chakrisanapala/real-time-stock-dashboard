"""Sandboxed DuckDB SQL Analytics Studio over MarketIQ SQLite tables."""

from __future__ import annotations

import re
import time
from typing import Any

import duckdb
import pandas as pd

from backend.app.database.sqlite_store import get_conn, init_db

FORBIDDEN_SQL = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|DETACH|"
    r"COPY|EXPORT|IMPORT|INSTALL|LOAD|PRAGMA|CALL|EXECUTE|PREPARE|"
    r"READ_CSV|READ_CSV_AUTO|READ_PARQUET|READ_JSON|GLOB|SYSTEM|SHELL)\b",
    re.IGNORECASE,
)

SAVED_SQL_QUERIES: list[dict[str, str]] = [
    {
        "id": "top_return_assets",
        "title": "1. Cached Assets Latest Price & Period Coverage (JOIN)",
        "sql": """SELECT
    a.symbol,
    a.name,
    a.market,
    a.sector,
    COUNT(p.trade_date) AS cached_days,
    MIN(p.trade_date) AS first_date,
    MAX(p.trade_date) AS last_date
FROM assets a
JOIN historical_prices p ON a.symbol = p.symbol
GROUP BY a.symbol, a.name, a.market, a.sector
ORDER BY cached_days DESC, a.symbol;""",
    },
    {
        "id": "volatility_ranking",
        "title": "2. Annualized Historical Volatility Ranking (CTE + STDDEV)",
        "sql": """WITH rets AS (
    SELECT
        symbol,
        trade_date,
        (close - LAG(close) OVER (PARTITION BY symbol ORDER BY trade_date))
            / NULLIF(LAG(close) OVER (PARTITION BY symbol ORDER BY trade_date), 0) AS daily_ret
    FROM historical_prices
)
SELECT
    symbol,
    COUNT(daily_ret) AS trading_days,
    ROUND(STDDEV_SAMP(daily_ret) * SQRT(252) * 100, 2) AS annualized_vol_pct,
    ROUND(AVG(daily_ret) * 252 * 100, 2) AS annualized_mean_ret_pct
FROM rets
WHERE daily_ret IS NOT NULL
GROUP BY symbol
HAVING COUNT(daily_ret) >= 20
ORDER BY annualized_vol_pct DESC;""",
    },
    {
        "id": "rolling_avg_volume",
        "title": "3. 20-Day Rolling Average Volume (Window Frame)",
        "sql": """SELECT
    symbol,
    trade_date,
    ROUND(close, 2) AS close_price,
    volume,
    ROUND(AVG(volume) OVER (
        PARTITION BY symbol
        ORDER BY trade_date
        ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
    ), 0) AS avg_vol_20d
FROM historical_prices
ORDER BY trade_date DESC, symbol
LIMIT 50;""",
    },
    {
        "id": "monthly_return_rank",
        "title": "4. Monthly Return Ranking Across Assets (CTE + RANK)",
        "sql": """WITH monthly AS (
    SELECT
        symbol,
        SUBSTR(trade_date, 1, 7) AS year_month,
        FIRST(close ORDER BY trade_date) AS first_close,
        LAST(close ORDER BY trade_date) AS last_close
    FROM historical_prices
    GROUP BY symbol, SUBSTR(trade_date, 1, 7)
),
m_ret AS (
    SELECT
        symbol,
        year_month,
        ROUND((last_close / NULLIF(first_close, 0) - 1) * 100, 2) AS monthly_return_pct
    FROM monthly
)
SELECT
    year_month,
    symbol,
    monthly_return_pct,
    RANK() OVER (PARTITION BY year_month ORDER BY monthly_return_pct DESC) AS monthly_rank
FROM m_ret
ORDER BY year_month DESC, monthly_rank ASC
LIMIT 40;""",
    },
    {
        "id": "sector_performance",
        "title": "5. Sector-Level Average Volume & Fundamental Summary",
        "sql": """SELECT
    a.market,
    a.sector,
    COUNT(DISTINCT a.symbol) AS assets_count,
    ROUND(AVG(a.pe_ratio), 2) AS avg_pe_ratio,
    ROUND(AVG(a.beta), 2) AS avg_beta
FROM assets a
GROUP BY a.market, a.sector
ORDER BY assets_count DESC;""",
    },
    {
        "id": "portfolio_allocation",
        "title": "6. Portfolio Holdings & Net Cost Basis Summary",
        "sql": """SELECT
    p.name AS portfolio_name,
    pt.symbol,
    SUM(CASE WHEN pt.tx_type = 'BUY' THEN pt.quantity ELSE -pt.quantity END) AS net_shares,
    ROUND(SUM(CASE WHEN pt.tx_type = 'BUY' THEN pt.quantity * pt.price ELSE -pt.quantity * pt.price END), 2) AS net_cost_basis
FROM portfolios p
JOIN portfolio_transactions pt ON p.id = pt.portfolio_id
GROUP BY p.name, pt.symbol
ORDER BY net_cost_basis DESC;""",
    },
    {
        "id": "strategy_leaderboard",
        "title": "7. Saved Strategy Backtest Leaderboard",
        "sql": """SELECT
    symbol,
    strategy_name,
    total_return_pct,
    sharpe_ratio,
    max_drawdown_pct,
    trades_count,
    created_at
FROM strategy_runs
ORDER BY created_at DESC
LIMIT 25;""",
    },
    {
        "id": "forecast_eval_log",
        "title": "8. Forecasting Model Evaluation History",
        "sql": """SELECT
    symbol,
    target_name,
    best_model,
    mae,
    rmse,
    directional_accuracy,
    created_at
FROM forecast_evaluations
ORDER BY created_at DESC
LIMIT 25;""",
    },
]


def validate_readonly_sql(query: str) -> str:
    cleaned = query.strip()
    if not cleaned:
        raise ValueError("SQL query cannot be empty.")
    no_trailing = cleaned.rstrip(";").strip()
    if ";" in no_trailing:
        raise ValueError("Multiple SQL statements are not permitted.")
    no_comments = re.sub(r"--.*?$|/\*.*?\*/", " ", no_trailing, flags=re.MULTILINE | re.DOTALL).strip()
    upper = no_comments.lstrip().upper()
    if not (upper.startswith("SELECT") or upper.startswith("WITH")):
        raise ValueError("Only read-only SELECT or WITH (CTE) queries are allowed.")
    m = FORBIDDEN_SQL.search(no_comments)
    if m:
        raise ValueError(f"Forbidden SQL keyword detected: {m.group(1).upper()}")
    return no_trailing


def execute_market_sql(query: str, limit: int = 500) -> dict[str, Any]:
    """Load SQLite tables into an isolated read-only DuckDB session and execute query."""
    safe_sql = validate_readonly_sql(query)
    safe_limit = max(1, min(int(limit), 1000))
    init_db()

    tables = ["assets", "historical_prices", "portfolios", "portfolio_transactions", "strategy_runs", "forecast_evaluations"]
    dfs: dict[str, pd.DataFrame] = {}
    with get_conn() as conn:
        for tbl in tables:
            dfs[tbl] = pd.read_sql_query(f"SELECT * FROM {tbl}", conn)

    t0 = time.perf_counter()
    con = duckdb.connect(database=":memory:")
    try:
        for tbl, df in dfs.items():
            con.register(tbl, df)
        con.execute("SET enable_external_access = false;")
        res_df = con.execute(f"SELECT * FROM ({safe_sql}) AS _q LIMIT {safe_limit}").fetchdf()
    finally:
        con.close()

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    rows = res_df.where(pd.notna(res_df), None).to_dict(orient="records")
    return {"columns": list(res_df.columns), "rows": rows, "row_count": len(rows), "execution_time_ms": elapsed_ms}
