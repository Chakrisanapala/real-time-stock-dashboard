"""Virtual analytical portfolio management, P&L, allocation, and benchmark comparison."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import numpy as np
import pandas as pd

from backend.app.analytics.financial import compute_return_and_risk_metrics
from backend.app.core.config import get_settings
from backend.app.data.market_data import fetch_market_history
from backend.app.database.sqlite_store import get_asset_metadata, get_conn, init_db


def list_portfolios() -> list[dict[str, Any]]:
    init_db()
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM portfolios ORDER BY id ASC").fetchall()
    return [dict(r) for r in rows]


def create_portfolio(name: str, benchmark_symbol: str = "SPY", currency: str = "USD") -> int:
    init_db()
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO portfolios (name, benchmark_symbol, currency, created_at) VALUES (?, ?, ?, ?)",
            (name.strip(), benchmark_symbol.strip().upper(), currency.strip().upper(), now),
        )
        return int(cur.lastrowid)


def add_transaction(
    portfolio_id: int,
    symbol: str,
    tx_type: str,
    quantity: float,
    price: float,
    tx_date: str,
    currency: str = "USD",
) -> int:
    init_db()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO portfolio_transactions (portfolio_id, symbol, tx_type, quantity, price, tx_date, currency)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (portfolio_id, symbol.strip().upper(), tx_type.upper(), float(quantity), float(price), tx_date, currency.upper()),
        )
        return int(cur.lastrowid)


def delete_transaction(tx_id: int) -> bool:
    init_db()
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM portfolio_transactions WHERE id = ?", (tx_id,))
        return cur.rowcount > 0


def analyze_portfolio(portfolio_id: int) -> dict[str, Any]:
    """Compute holdings, P&L, sector/asset allocation, concentration, and risk vs benchmark."""
    init_db()
    settings = get_settings()
    with get_conn() as conn:
        p_row = conn.execute("SELECT * FROM portfolios WHERE id = ?", (portfolio_id,)).fetchone()
        if p_row is None:
            return {"available": False, "reason": "Portfolio not found."}
        portfolio = dict(p_row)
        tx_rows = conn.execute(
            "SELECT * FROM portfolio_transactions WHERE portfolio_id = ? ORDER BY tx_date ASC, id ASC",
            (portfolio_id,),
        ).fetchall()
    transactions = [dict(r) for r in tx_rows]

    if not transactions:
        return {
            "available": True,
            "portfolio": portfolio,
            "empty": True,
            "holdings": [],
            "transactions": [],
            "summary": {"invested_capital": 0.0, "current_value": 0.0, "unrealized_pnl": 0.0},
        }

    # Compute net shares, average cost basis, and realized P&L per symbol
    holdings_acc: dict[str, dict[str, Any]] = {}
    currencies_seen: set[str] = set()
    for tx in transactions:
        sym = tx["symbol"]
        currencies_seen.add(tx["currency"])
        st = holdings_acc.setdefault(
            sym, {"qty": 0.0, "cost_basis": 0.0, "realized_pnl": 0.0, "currency": tx["currency"]}
        )
        if tx["tx_type"] == "BUY":
            st["qty"] += tx["quantity"]
            st["cost_basis"] += tx["quantity"] * tx["price"]
        elif tx["tx_type"] == "SELL" and st["qty"] > 0:
            sell_qty = min(tx["quantity"], st["qty"])
            avg_cost = st["cost_basis"] / st["qty"]
            st["realized_pnl"] += sell_qty * (tx["price"] - avg_cost)
            st["cost_basis"] -= sell_qty * avg_cost
            st["qty"] -= sell_qty

    active_syms = [s for s, st in holdings_acc.items() if st["qty"] > 1e-6]
    if not active_syms:
        return {
            "available": True,
            "portfolio": portfolio,
            "empty": True,
            "holdings": [],
            "transactions": transactions,
            "summary": {"invested_capital": 0.0, "current_value": 0.0, "unrealized_pnl": 0.0},
        }

    currency_warning = None
    if len(currencies_seen) > 1:
        currency_warning = (
            f"Multiple currencies detected ({sorted(currencies_seen)}). Avoid mixing USD and INR without FX conversion."
        )

    # Fetch 1Y history for active holdings + benchmark
    price_map: dict[str, pd.Series] = {}
    holdings_rows: list[dict[str, Any]] = []
    sector_totals: dict[str, float] = {}
    total_invested = 0.0
    total_value = 0.0
    total_realized = sum(st["realized_pnl"] for st in holdings_acc.values())

    for sym in active_syms:
        st = holdings_acc[sym]
        res = fetch_market_history(sym, period_key="1Y")
        meta = get_asset_metadata(sym) or res.metadata
        latest_price = float(res.df["Close"].iloc[-1]) if not res.df.empty else (st["cost_basis"] / st["qty"])
        if not res.df.empty:
            price_map[sym] = res.df["Close"]

        mkt_val = st["qty"] * latest_price
        unrealized = mkt_val - st["cost_basis"]
        unrealized_pct = (unrealized / st["cost_basis"] * 100.0) if st["cost_basis"] > 0 else 0.0

        total_invested += st["cost_basis"]
        total_value += mkt_val
        sec = meta.get("sector", "Other")
        sector_totals[sec] = sector_totals.get(sec, 0.0) + mkt_val

        holdings_rows.append(
            {
                "symbol": sym,
                "name": meta.get("name", sym),
                "sector": sec,
                "currency": st["currency"],
                "quantity": round(st["qty"], 4),
                "avg_cost": round(st["cost_basis"] / st["qty"], 2),
                "latest_price": round(latest_price, 2),
                "cost_basis": round(st["cost_basis"], 2),
                "market_value": round(mkt_val, 2),
                "unrealized_pnl": round(unrealized, 2),
                "unrealized_pnl_pct": round(unrealized_pct, 2),
                "freshness": res.freshness,
            }
        )

    for h in holdings_rows:
        h["weight_pct"] = round(h["market_value"] / total_value * 100.0, 2) if total_value > 0 else 0.0
    holdings_rows.sort(key=lambda x: x["market_value"], reverse=True)

    sector_allocation = [
        {"sector": k, "value": round(v, 2), "weight_pct": round(v / total_value * 100.0, 2) if total_value > 0 else 0.0}
        for k, v in sorted(sector_totals.items(), key=lambda kv: kv[1], reverse=True)
    ]

    # Concentration (HHI)
    weights = np.array([h["weight_pct"] / 100.0 for h in holdings_rows])
    hhi = round(float(np.sum(weights**2) * 10000.0), 1) if len(weights) else 0.0

    # Portfolio historical performance & risk vs benchmark
    bench_sym = portfolio.get("benchmark_symbol", "SPY")
    bench_res = fetch_market_history(bench_sym, period_key="1Y")
    bench_closes = bench_res.df["Close"] if not bench_res.df.empty else None

    aligned = pd.DataFrame(price_map).dropna()
    port_risk: dict[str, Any] = {"available": False}
    perf_series: list[dict[str, Any]] = []
    if len(aligned) >= 10:
        w_vec = np.array([next(h["weight_pct"] / 100.0 for h in holdings_rows if h["symbol"] == c) for c in aligned.columns])
        port_rets = (aligned.pct_change().dropna() * w_vec).sum(axis=1)
        port_index = (1.0 + port_rets).cumprod() * 100.0
        port_risk = compute_return_and_risk_metrics(
            port_index, benchmark_closes=bench_closes, rf_annual=settings.marketiq_risk_free_rate
        )
        if bench_closes is not None and not bench_closes.empty:
            b_aligned = bench_closes.reindex(port_index.index).ffill().dropna()
            if not b_aligned.empty:
                b_norm = (b_aligned / b_aligned.iloc[0]) * 100.0
                for idx in port_index.index.intersection(b_norm.index):
                    perf_series.append(
                        {
                            "date": idx.strftime("%Y-%m-%d"),
                            "portfolio": round(float(port_index.loc[idx]), 2),
                            "benchmark": round(float(b_norm.loc[idx]), 2),
                        }
                    )

    total_unrealized = total_value - total_invested
    return {
        "available": True,
        "empty": False,
        "portfolio": portfolio,
        "currency_warning": currency_warning,
        "summary": {
            "invested_capital": round(total_invested, 2),
            "current_value": round(total_value, 2),
            "unrealized_pnl": round(total_unrealized, 2),
            "unrealized_pnl_pct": round(total_unrealized / total_invested * 100.0, 2) if total_invested > 0 else 0.0,
            "realized_pnl": round(total_realized, 2),
            "hhi_concentration": hhi,
            "top_holding_pct": holdings_rows[0]["weight_pct"] if holdings_rows else 0.0,
        },
        "risk": port_risk,
        "holdings": holdings_rows,
        "sector_allocation": sector_allocation,
        "performance_vs_benchmark": perf_series,
        "transactions": transactions,
    }
