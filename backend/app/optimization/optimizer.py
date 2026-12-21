"""Educational Mean-Variance Portfolio Optimization (Equal-Weight, Min-Variance, Max-Sharpe, OOS check)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from backend.app.core.config import TRADING_DAYS_PER_YEAR
from backend.app.data.market_data import fetch_market_history


def _portfolio_stats(weights: np.ndarray, mean_ann: np.ndarray, cov_ann: np.ndarray, rf: float) -> tuple[float, float, float]:
    ret = float(np.dot(weights, mean_ann))
    vol = float(np.sqrt(np.dot(weights.T, np.dot(cov_ann, weights))))
    sharpe = (ret - rf) / vol if vol > 1e-12 else 0.0
    return ret, vol, sharpe


def run_portfolio_optimization(
    symbols: list[str],
    period_key: str = "3Y",
    max_weight: float = 0.60,
    rf_annual: float = 0.045,
) -> dict[str, Any]:
    """Compute Equal-Weight, Min-Variance, Max-Sharpe, Efficient Frontier, and OOS 70/30 test."""
    clean_syms = list(dict.fromkeys(s.strip().upper() for s in symbols if s.strip()))[:8]
    n = len(clean_syms)
    if n < 2:
        return {"available": False, "reason": "Select at least 2 assets for portfolio optimization."}
    if max_weight * n < 1.0:
        return {"available": False, "reason": f"Infeasible constraint: max_weight ({max_weight}) * {n} assets < 1.0."}

    price_cols: dict[str, pd.Series] = {}
    for sym in clean_syms:
        res = fetch_market_history(sym, period_key=period_key)
        if not res.df.empty:
            price_cols[sym] = res.df["Close"]

    aligned = pd.DataFrame(price_cols).dropna()
    if len(aligned) < 60:
        return {"available": False, "reason": "Need at least 60 overlapping trading days for optimization."}

    rets = aligned.pct_change().dropna()
    split_idx = int(len(rets) * 0.70)
    in_sample = rets.iloc[:split_idx]
    out_sample = rets.iloc[split_idx:]

    mean_ann = in_sample.mean().values * TRADING_DAYS_PER_YEAR
    cov_ann = in_sample.cov().values * TRADING_DAYS_PER_YEAR
    bounds = tuple((0.0, float(max_weight)) for _ in range(n))
    constraints = ({"type": "eq", "fun": lambda w: np.sum(w) - 1.0},)
    w0 = np.full(n, 1.0 / n)

    # 1. Min-Variance
    res_mv = minimize(
        lambda w: np.sqrt(np.dot(w.T, np.dot(cov_ann, w))),
        w0,
        method="SLSQP",
        bounds=bounds,
        constraints=constraints,
    )
    w_mv = res_mv.x if res_mv.success else w0

    # 2. Max-Sharpe (minimize negative Sharpe)
    res_ms = minimize(
        lambda w: -_portfolio_stats(w, mean_ann, cov_ann, rf_annual)[2],
        w0,
        method="SLSQP",
        bounds=bounds,
        constraints=constraints,
    )
    w_ms = res_ms.x if res_ms.success else w0

    # 3. Efficient Frontier (15 target returns)
    r_mv, v_mv, _ = _portfolio_stats(w_mv, mean_ann, cov_ann, rf_annual)
    r_max = float(np.max(mean_ann)) * 0.98
    frontier = []
    if r_max > r_mv:
        for target_r in np.linspace(r_mv, r_max, 15):
            cons = (
                {"type": "eq", "fun": lambda w: np.sum(w) - 1.0},
                {"type": "eq", "fun": lambda w, tr=target_r: np.dot(w, mean_ann) - tr},
            )
            opt = minimize(
                lambda w: np.sqrt(np.dot(w.T, np.dot(cov_ann, w))),
                w0,
                method="SLSQP",
                bounds=bounds,
                constraints=cons,
            )
            if opt.success:
                rt, vl, sh = _portfolio_stats(opt.x, mean_ann, cov_ann, rf_annual)
                frontier.append({"return_pct": round(rt * 100.0, 2), "volatility_pct": round(vl * 100.0, 2), "sharpe": round(sh, 3)})

    # Out-of-sample evaluation on final 30% of chronological history
    def _eval_oos(w: np.ndarray, label: str) -> dict[str, Any]:
        is_ret, is_vol, is_sh = _portfolio_stats(w, mean_ann, cov_ann, rf_annual)
        oos_r = (out_sample * w).sum(axis=1)
        oos_ann_ret = float(oos_r.mean()) * TRADING_DAYS_PER_YEAR
        oos_ann_vol = float(oos_r.std(ddof=1)) * np.sqrt(TRADING_DAYS_PER_YEAR)
        oos_sh = (oos_ann_ret - rf_annual) / oos_ann_vol if oos_ann_vol > 1e-12 else 0.0
        return {
            "strategy": label,
            "weights": {sym: round(float(wt) * 100.0, 2) for sym, wt in zip(aligned.columns, w)},
            "in_sample_return_pct": round(is_ret * 100.0, 2),
            "in_sample_vol_pct": round(is_vol * 100.0, 2),
            "in_sample_sharpe": round(is_sh, 3),
            "oos_return_pct": round(oos_ann_ret * 100.0, 2),
            "oos_vol_pct": round(oos_ann_vol * 100.0, 2),
            "oos_sharpe": round(oos_sh, 3),
        }

    return {
        "available": True,
        "symbols": list(aligned.columns),
        "split_info": {
            "in_sample": f"{in_sample.index[0].strftime('%Y-%m-%d')} to {in_sample.index[-1].strftime('%Y-%m-%d')} ({len(in_sample)}d)",
            "out_of_sample": f"{out_sample.index[0].strftime('%Y-%m-%d')} to {out_sample.index[-1].strftime('%Y-%m-%d')} ({len(out_sample)}d)",
        },
        "portfolios": [
            _eval_oos(w0, "Equal Weight (1/N)"),
            _eval_oos(w_mv, "Minimum Variance"),
            _eval_oos(w_ms, "Maximum Sharpe"),
        ],
        "efficient_frontier": frontier,
        "limitations": [
            "Mean-variance optimization is highly sensitive to historical mean return estimates.",
            "Out-of-sample Sharpe often differs materially from in-sample Sharpe due to regime shifts.",
            "Educational demonstration only; not personalized investment advice.",
        ],
    }
