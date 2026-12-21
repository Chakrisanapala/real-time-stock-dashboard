"""Integration tests for FastAPI endpoints, persistence, and reports."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app.data.market_data import MarketSeriesResult, generate_demo_ohlcv
from backend.app.main import app


def test_api_endpoints(monkeypatch):
    def demo_fn(sym, period_key="1Y", start_date=None, end_date=None, allow_demo_fallback=True):
        return MarketSeriesResult(
            sym,
            generate_demo_ohlcv(sym, days=220),
            {"name": sym, "currency": "USD", "sector": "Technology", "exchange": "NASDAQ"},
            "demo_fallback",
            "2026-12-21T00:00:00Z",
            [],
        )
    for mod in (
        "backend.app.api.routes.fetch_market_history",
        "backend.app.analytics.financial.fetch_market_history",
        "backend.app.portfolio.analytics.fetch_market_history",
        "backend.app.backtesting.engine.fetch_market_history",
        "backend.app.ml.forecaster.fetch_market_history",
        "backend.app.reporting.reports.fetch_market_history",
    ):
        monkeypatch.setattr(mod, demo_fn)

    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/market/overview").status_code == 200
        assert client.get("/api/market/stock/AAPL").status_code == 200
        assert client.get("/api/market/indicators/AAPL").status_code == 200
        assert client.post("/api/market/compare", json={"symbols": ["AAPL", "MSFT"]}).status_code == 200
        assert client.get("/api/portfolios/1").status_code == 200
        assert client.post("/api/backtesting/run", json={"symbol": "AAPL", "strategy": "sma_crossover"}).status_code == 200
        assert client.post("/api/forecasting/run", json={"symbol": "AAPL"}).status_code == 200
        assert client.post("/api/sql/execute", json={"query": "SELECT COUNT(*) AS n FROM assets"}).status_code == 200
        assert client.post("/api/sql/execute", json={"query": "DROP TABLE assets"}).status_code == 400
        assert client.post("/api/watchlists/evaluate").status_code == 200
        assert client.post("/api/ai/ask", json={"symbol": "AAPL", "period": "1Y", "question": "Summarize risk"}).status_code == 200
        for fmt in ("csv", "excel", "json", "pdf"):
            r = client.get(f"/api/reports/export/AAPL?format={fmt}")
            assert r.status_code == 200
            assert len(r.content) > 50
