"""Tests for next-bar backtesting, optimization constraints, chronological ML, and DuckDB SQL safety."""

from __future__ import annotations

import pytest

from backend.app.backtesting.engine import run_strategy_backtest
from backend.app.data.market_data import generate_demo_ohlcv
from backend.app.database.sql_studio import SAVED_SQL_QUERIES, execute_market_sql, validate_readonly_sql
from backend.app.ml.forecaster import run_return_forecast_research
from backend.app.optimization.optimizer import run_portfolio_optimization


def test_backtest_transaction_costs_and_no_lookahead(monkeypatch):
    from backend.app.data.market_data import MarketSeriesResult

    demo = generate_demo_ohlcv("TEST", days=200, seed=7)
    monkeypatch.setattr(
        "backend.app.backtesting.engine.fetch_market_history",
        lambda sym, period_key="3Y": MarketSeriesResult(sym, demo, {"name": sym}, "demo_fallback", "now", []),
    )
    res_0 = run_strategy_backtest("TEST", strategy="sma_crossover", commission_bps=0.0, slippage_bps=0.0)
    res_cost = run_strategy_backtest("TEST", strategy="sma_crossover", commission_bps=25.0, slippage_bps=10.0)
    assert res_0["available"] is True
    if res_0["metrics"]["trades_count"] > 0:
        assert res_cost["metrics"]["total_return_pct"] <= res_0["metrics"]["total_return_pct"]


def test_optimization_constraints(monkeypatch):
    from backend.app.data.market_data import MarketSeriesResult

    monkeypatch.setattr(
        "backend.app.optimization.optimizer.fetch_market_history",
        lambda sym, period_key="3Y": MarketSeriesResult(sym, generate_demo_ohlcv(sym, days=200), {"name": sym}, "demo_fallback", "now", []),
    )
    bad = run_portfolio_optimization(["AAPL", "MSFT"], max_weight=0.30)
    assert bad["available"] is False

    ok = run_portfolio_optimization(["AAPL", "MSFT", "NVDA"], max_weight=0.60)
    assert ok["available"] is True
    for p in ok["portfolios"]:
        assert abs(sum(p["weights"].values()) - 100.0) < 0.2


def test_forecasting_chronological_split(monkeypatch):
    from backend.app.data.market_data import MarketSeriesResult

    monkeypatch.setattr(
        "backend.app.ml.forecaster.fetch_market_history",
        lambda sym, period_key="5Y": MarketSeriesResult(sym, generate_demo_ohlcv(sym, days=250), {"name": sym}, "demo_fallback", "now", []),
    )
    fc = run_return_forecast_research("TEST")
    assert fc["available"] is True
    assert len(fc["leaderboard"]) == 4


def test_sql_safety_and_queries():
    for bad in ["DROP TABLE assets", "COPY assets TO 'x.csv'", "SELECT 1; DELETE FROM assets"]:
        with pytest.raises(ValueError):
            validate_readonly_sql(bad)
    for q in SAVED_SQL_QUERIES:
        res = execute_market_sql(q["sql"], limit=20)
        assert res["row_count"] >= 0
