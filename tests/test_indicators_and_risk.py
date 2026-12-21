"""Mathematical verification tests for technical indicators and financial risk metrics."""

from __future__ import annotations

import numpy as np
import pandas as pd

from backend.app.analytics.financial import compute_drawdown_series, compute_return_and_risk_metrics
from backend.app.data.market_data import generate_demo_ohlcv, validate_and_clean_ohlcv
from backend.app.indicators.technical import compute_all_indicators, compute_rsi_series


def test_rsi_handles_zero_loss_without_nan():
    # Monotonically increasing closes -> loss == 0 -> RSI should be 100.0, not NaN or inf
    s = pd.Series(np.linspace(100.0, 130.0, 30))
    rsi = compute_rsi_series(s, window=14)
    assert rsi.iloc[-1] == 100.0


def test_zero_volatility_returns_none_sharpe():
    dates = pd.bdate_range("2024-01-01", periods=30)
    flat = pd.Series(100.0, index=dates)
    m = compute_return_and_risk_metrics(flat, rf_annual=0.045)
    assert m["available"] is True
    assert m["annualized_volatility_pct"] == 0.0
    assert m["sharpe_ratio"] is None
    assert m["max_drawdown_pct"] == 0.0


def test_drawdown_exact_fixture():
    dates = pd.bdate_range("2024-01-01", periods=5)
    px = pd.Series([100.0, 120.0, 90.0, 96.0, 120.0], index=dates)
    _, max_dd, dur = compute_drawdown_series(px)
    # Peak 120 -> Trough 90 = -25.0%, underwater for 2 days (90, 96)
    assert max_dd == -25.0
    assert dur == 2


def test_indicators_and_ohlcv_cleaning():
    raw = generate_demo_ohlcv("AAPL", days=120, seed=42)
    clean, _ = validate_and_clean_ohlcv(raw)
    assert (clean["High"] >= clean["Low"]).all()
    ind = compute_all_indicators(clean)
    assert len(ind["series"]) == len(clean)
    assert "bb_upper" in ind["latest"]
    assert "atr_14" in ind["latest"]
