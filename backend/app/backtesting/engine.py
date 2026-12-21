"""Leakage-free historical strategy backtesting with next-bar execution, transaction costs, and slippage."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import numpy as np
import pandas as pd

from backend.app.analytics.financial import compute_drawdown_series
from backend.app.core.config import TRADING_DAYS_PER_YEAR
from backend.app.data.market_data import fetch_market_history
from backend.app.database.sqlite_store import get_conn, init_db
from backend.app.indicators.technical import compute_rsi_series


def run_strategy_backtest(
    symbol: str,
    strategy: str = "sma_crossover",
    period_key: str = "3Y",
    initial_capital: float = 10000.0,
    commission_bps: float = 10.0,
    slippage_bps: float = 5.0,
    fast_window: int = 20,
    slow_window: int = 50,
    rsi_oversold: float = 30.0,
    rsi_overbought: float = 70.0,
    rf_annual: float = 0.045,
) -> dict[str, Any]:
    """Backtest a trading strategy with strict t -> t+1 execution to prevent look-ahead bias."""
    res = fetch_market_history(symbol, period_key=period_key)
    df = res.df.copy()
    if len(df) < max(slow_window + 10, 60):
        return {"available": False, "reason": "Insufficient historical bars for backtesting."}

    closes = df["Close"].astype(float)
    raw_signal = pd.Series(0.0, index=df.index)

    if strategy == "buy_and_hold":
        raw_signal[:] = 1.0
    elif strategy == "sma_crossover":
        sma_f = closes.rolling(fast_window).mean()
        sma_s = closes.rolling(slow_window).mean()
        raw_signal = (sma_f > sma_s).astype(float)
    elif strategy == "rsi_mean_reversion":
        rsi = compute_rsi_series(closes, window=14)
        pos = 0.0
        sig_vals = []
        for val in rsi:
            if pd.notna(val):
                if val < rsi_oversold:
                    pos = 1.0
                elif val > rsi_overbought:
                    pos = 0.0
            sig_vals.append(pos)
        raw_signal = pd.Series(sig_vals, index=df.index)
    elif strategy == "bollinger_reversion":
        mid = closes.rolling(20).mean()
        sd = closes.rolling(20).std(ddof=0)
        lower = mid - 2.0 * sd
        pos = 0.0
        sig_vals = []
        for c, lo, md in zip(closes, lower, mid):
            if pd.notna(lo) and pd.notna(md):
                if c < lo:
                    pos = 1.0
                elif c >= md:
                    pos = 0.0
            sig_vals.append(pos)
        raw_signal = pd.Series(sig_vals, index=df.index)
    elif strategy == "momentum":
        mom = closes.pct_change(fast_window)
        raw_signal = (mom > 0).astype(float)
    else:
        return {"available": False, "reason": f"Unknown strategy: {strategy}"}

    # STRICT NEXT-BAR EXECUTION: signal observed at close t applies to return from t to t+1
    position = raw_signal.shift(1).fillna(0.0)
    asset_ret = closes.pct_change().fillna(0.0)

    turnover = position.diff().abs().fillna(position.abs())
    cost_rate = (commission_bps + slippage_bps) / 10000.0
    strat_ret = position * asset_ret - turnover * cost_rate

    strat_equity = initial_capital * (1.0 + strat_ret).cumprod()
    bench_equity = initial_capital * (1.0 + asset_ret).cumprod()

    # Extract closed/round-trip trades
    trades: list[dict[str, Any]] = []
    in_trade = False
    entry_date = ""
    entry_price = 0.0
    for idx in range(1, len(position)):
        prev_p = float(position.iloc[idx - 1])
        cur_p = float(position.iloc[idx])
        dt_str = df.index[idx].strftime("%Y-%m-%d")
        px = float(closes.iloc[idx])
        if prev_p == 0 and cur_p > 0:
            in_trade = True
            entry_date = dt_str
            entry_price = px
        elif prev_p > 0 and cur_p == 0 and in_trade:
            gross_ret = (px / entry_price - 1.0) * 100.0
            net_ret = gross_ret - (2.0 * cost_rate * 100.0)
            trades.append(
                {
                    "entry_date": entry_date,
                    "exit_date": dt_str,
                    "entry_price": round(entry_price, 2),
                    "exit_price": round(px, 2),
                    "net_return_pct": round(net_ret, 2),
                }
            )
            in_trade = False

    n_days = len(strat_ret)
    years = n_days / TRADING_DAYS_PER_YEAR
    tot_ret = (float(strat_equity.iloc[-1]) / initial_capital - 1.0) * 100.0
    bench_tot_ret = (float(bench_equity.iloc[-1]) / initial_capital - 1.0) * 100.0
    cagr = ((float(strat_equity.iloc[-1]) / initial_capital) ** (1.0 / years) - 1.0) * 100.0 if years > 0 else 0.0

    rf_daily = (1.0 + rf_annual) ** (1.0 / TRADING_DAYS_PER_YEAR) - 1.0
    s_std = float(strat_ret.std(ddof=1))
    sharpe = (
        round((float(strat_ret.mean() - rf_daily) * TRADING_DAYS_PER_YEAR) / (s_std * np.sqrt(TRADING_DAYS_PER_YEAR)), 3)
        if s_std > 1e-12
        else None
    )

    dd_series, max_dd_pct, _ = compute_drawdown_series(strat_equity)
    _, bench_max_dd, _ = compute_drawdown_series(bench_equity)

    wins = [t["net_return_pct"] for t in trades if t["net_return_pct"] > 0]
    losses = [abs(t["net_return_pct"]) for t in trades if t["net_return_pct"] < 0]
    win_rate = round(len(wins) / len(trades) * 100.0, 1) if trades else None
    profit_factor = round(sum(wins) / sum(losses), 2) if losses and sum(losses) > 0 else None

    # Persist run summary in SQLite
    init_db()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO strategy_runs (symbol, strategy_name, total_return_pct, sharpe_ratio, max_drawdown_pct, trades_count, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (res.symbol, strategy, round(tot_ret, 2), sharpe, max_dd_pct, len(trades), datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")),
        )

    equity_curve = [
        {
            "date": idx.strftime("%Y-%m-%d"),
            "strategy": round(float(s_v), 2),
            "benchmark": round(float(b_v), 2),
            "drawdown_pct": round(float(d_v), 2),
        }
        for idx, s_v, b_v, d_v in zip(df.index, strat_equity, bench_equity, dd_series)
    ]

    return {
        "available": True,
        "symbol": res.symbol,
        "freshness": res.freshness,
        "strategy": strategy,
        "date_range": f"{df.index[0].strftime('%Y-%m-%d')} to {df.index[-1].strftime('%Y-%m-%d')}",
        "metrics": {
            "initial_capital": initial_capital,
            "final_equity": round(float(strat_equity.iloc[-1]), 2),
            "total_return_pct": round(tot_ret, 2),
            "benchmark_return_pct": round(bench_tot_ret, 2),
            "annualized_return_pct": round(cagr, 2),
            "sharpe_ratio": sharpe,
            "max_drawdown_pct": max_dd_pct,
            "benchmark_max_drawdown_pct": bench_max_dd,
            "trades_count": len(trades),
            "win_rate_pct": win_rate,
            "profit_factor": profit_factor,
            "avg_trade_return_pct": round(float(np.mean([t["net_return_pct"] for t in trades])), 2) if trades else None,
        },
        "equity_curve": equity_curve,
        "trades": trades[-25:],
        "methodology_notes": [
            "Next-bar execution enforced: signals generated at close t execute at t+1 (no look-ahead bias).",
            f"Deducted {commission_bps} bps commission + {slippage_bps} bps slippage per side on position changes.",
            "Subject to survivorship bias and historical regime limits; past backtest performance does not guarantee future returns.",
        ],
    }
