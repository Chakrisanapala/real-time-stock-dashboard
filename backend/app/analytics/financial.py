"""Financial risk, return, drawdown, VaR/CVaR, and multi-asset comparison calculations."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from backend.app.core.config import TRADING_DAYS_PER_YEAR
from backend.app.data.market_data import fetch_market_history


def compute_drawdown_series(closes: pd.Series) -> tuple[pd.Series, float, int]:
    """Compute percentage drawdown series, max drawdown (%), and max drawdown duration (days)."""
    if closes.empty:
        return pd.Series(dtype=float), 0.0, 0
    running_max = closes.cummax()
    dd = (closes / running_max - 1.0) * 100.0
    max_dd = float(dd.min())

    # Drawdown duration in trading days
    underwater = dd < 0
    max_dur = 0
    cur_dur = 0
    for flag in underwater:
        if flag:
            cur_dur += 1
            max_dur = max(max_dur, cur_dur)
        else:
            cur_dur = 0
    return dd, round(max_dd, 2), int(max_dur)


def compute_return_and_risk_metrics(
    closes: pd.Series,
    benchmark_closes: pd.Series | None = None,
    rf_annual: float = 0.045,
    confidence: float = 0.95,
) -> dict[str, Any]:
    """Compute rigorous return, volatility, Sharpe, Sortino, VaR, CVaR, Drawdown, and Beta."""
    clean = closes.dropna()
    if len(clean) < 5:
        return {"available": False, "reason": "Insufficient price observations (<5 trading days)."}

    simple_ret = clean.pct_change().dropna()
    log_ret = np.log(clean / clean.shift(1)).dropna()
    n_days = len(simple_ret)

    total_return_pct = (float(clean.iloc[-1]) / float(clean.iloc[0]) - 1.0) * 100.0
    years = n_days / TRADING_DAYS_PER_YEAR
    cagr_pct = (
        ((float(clean.iloc[-1]) / float(clean.iloc[0])) ** (1.0 / years) - 1.0) * 100.0
        if years > 0 and clean.iloc[0] > 0
        else None
    )

    daily_std = float(simple_ret.std(ddof=1)) if n_days > 1 else 0.0
    ann_vol_pct = daily_std * np.sqrt(TRADING_DAYS_PER_YEAR) * 100.0

    rf_daily = (1.0 + rf_annual) ** (1.0 / TRADING_DAYS_PER_YEAR) - 1.0
    excess_daily = simple_ret - rf_daily
    mean_excess_ann = float(excess_daily.mean()) * TRADING_DAYS_PER_YEAR

    sharpe = (
        round(mean_excess_ann / (daily_std * np.sqrt(TRADING_DAYS_PER_YEAR)), 3)
        if daily_std > 1e-12
        else None
    )

    # Sortino using downside deviation below rf_daily
    downside = np.minimum(0.0, excess_daily.values)
    downside_dev_daily = float(np.sqrt(np.mean(downside**2)))
    sortino = (
        round(mean_excess_ann / (downside_dev_daily * np.sqrt(TRADING_DAYS_PER_YEAR)), 3)
        if downside_dev_daily > 1e-12
        else None
    )

    dd_series, max_dd_pct, max_dd_dur = compute_drawdown_series(clean)

    # Historical VaR and CVaR (Expected Shortfall) at given confidence (e.g. 0.95 -> 5th percentile)
    alpha = 1.0 - confidence
    hist_var_pct = float(np.percentile(simple_ret, alpha * 100.0)) * 100.0
    tail = simple_ret[simple_ret <= np.percentile(simple_ret, alpha * 100.0)]
    cvar_pct = float(tail.mean()) * 100.0 if not tail.empty else hist_var_pct

    # Parametric (Gaussian) VaR
    z_score = float(stats.norm.ppf(alpha))
    param_var_pct = (float(simple_ret.mean()) + z_score * daily_std) * 100.0

    # Beta vs benchmark on aligned dates
    beta = None
    bench_corr = None
    if benchmark_closes is not None and not benchmark_closes.empty:
        b_ret = benchmark_closes.dropna().pct_change().dropna()
        aligned = pd.concat([simple_ret.rename("asset"), b_ret.rename("bench")], axis=1).dropna()
        if len(aligned) >= 10:
            b_var = float(aligned["bench"].var(ddof=1))
            if b_var > 1e-12:
                cov = float(aligned["asset"].cov(aligned["bench"]))
                beta = round(cov / b_var, 3)
                bench_corr = round(float(aligned["asset"].corr(aligned["bench"])), 3)

    return {
        "available": True,
        "observations": int(n_days),
        "total_return_pct": round(total_return_pct, 2),
        "annualized_return_pct": round(cagr_pct, 2) if cagr_pct is not None else None,
        "annualized_volatility_pct": round(ann_vol_pct, 2),
        "sharpe_ratio": sharpe,
        "sortino_ratio": sortino,
        "max_drawdown_pct": max_dd_pct,
        "max_drawdown_duration_days": max_dd_dur,
        "historical_var_pct": round(hist_var_pct, 2),
        "parametric_var_pct": round(param_var_pct, 2),
        "cvar_pct": round(cvar_pct, 2),
        "mean_daily_log_return_pct": round(float(log_ret.mean()) * 100.0, 4),
        "beta": beta,
        "benchmark_correlation": bench_corr,
        "assumptions": {
            "trading_days_per_year": TRADING_DAYS_PER_YEAR,
            "risk_free_rate_annual_pct": round(rf_annual * 100.0, 2),
            "confidence_level_pct": round(confidence * 100.0, 1),
        },
        "drawdown_series": [
            {"date": idx.strftime("%Y-%m-%d"), "drawdown_pct": round(float(v), 2)}
            for idx, v in dd_series.items()
        ],
    }


def compute_stock_comparison(
    symbols: list[str],
    period_key: str = "1Y",
    benchmark_symbol: str = "^GSPC",
    rf_annual: float = 0.045,
) -> dict[str, Any]:
    """Compare multiple assets on strictly aligned trading dates."""
    clean_syms = list(dict.fromkeys(s.strip().upper() for s in symbols if s.strip()))[:8]
    if len(clean_syms) < 2:
        return {"available": False, "reason": "Provide at least 2 symbols to compare."}

    bench_res = fetch_market_history(benchmark_symbol, period_key=period_key)
    bench_closes = bench_res.df["Close"] if not bench_res.df.empty else None

    price_cols: dict[str, pd.Series] = {}
    freshness_map: dict[str, str] = {}
    for sym in clean_syms:
        res = fetch_market_history(sym, period_key=period_key)
        if not res.df.empty:
            price_cols[sym] = res.df["Close"]
            freshness_map[sym] = res.freshness

    if len(price_cols) < 2:
        return {"available": False, "reason": "Insufficient market data for selected symbols."}

    aligned_prices = pd.DataFrame(price_cols).dropna()
    if len(aligned_prices) < 10:
        return {"available": False, "reason": "Insufficient overlapping trading dates (<10) across symbols."}

    # Normalized index (Base = 100 at start of aligned window)
    norm_df = (aligned_prices / aligned_prices.iloc[0]) * 100.0
    normalized_series = []
    for idx, row in norm_df.iterrows():
        pt: dict[str, Any] = {"date": idx.strftime("%Y-%m-%d")}
        for sym in aligned_prices.columns:
            pt[sym] = round(float(row[sym]), 2)
        normalized_series.append(pt)

    daily_rets = aligned_prices.pct_change().dropna()
    corr_mat = daily_rets.corr().round(3)
    correlation_matrix = {
        "symbols": list(corr_mat.columns),
        "matrix": [
            {
                "symbol": str(sym),
                "values": {str(col): float(corr_mat.loc[sym, col]) for col in corr_mat.columns},
            }
            for sym in corr_mat.index
        ],
    }

    metrics_table = []
    for sym in aligned_prices.columns:
        m = compute_return_and_risk_metrics(aligned_prices[sym], benchmark_closes=bench_closes, rf_annual=rf_annual)
        if m.get("available"):
            metrics_table.append(
                {
                    "symbol": sym,
                    "freshness": freshness_map[sym],
                    "total_return_pct": m["total_return_pct"],
                    "annualized_return_pct": m["annualized_return_pct"],
                    "annualized_volatility_pct": m["annualized_volatility_pct"],
                    "sharpe_ratio": m["sharpe_ratio"],
                    "sortino_ratio": m["sortino_ratio"],
                    "max_drawdown_pct": m["max_drawdown_pct"],
                    "beta": m["beta"],
                }
            )

    return {
        "available": True,
        "aligned_dates": f"{aligned_prices.index[0].strftime('%Y-%m-%d')} to {aligned_prices.index[-1].strftime('%Y-%m-%d')}",
        "trading_days": int(len(aligned_prices)),
        "benchmark": benchmark_symbol,
        "normalized_series": normalized_series,
        "metrics_table": metrics_table,
        "correlation_matrix": correlation_matrix,
    }
