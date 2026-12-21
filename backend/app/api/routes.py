"""Complete REST API endpoints for MarketIQ."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from backend.app.analytics.financial import compute_return_and_risk_metrics, compute_stock_comparison
from backend.app.backtesting.engine import run_strategy_backtest
from backend.app.core.config import DEFAULT_ASSETS, get_gemini_api_key, get_settings
from backend.app.data.market_data import fetch_market_history
from backend.app.database.sql_studio import SAVED_SQL_QUERIES, execute_market_sql
from backend.app.database.sqlite_store import get_conn, init_db, list_assets
from backend.app.indicators.technical import compute_all_indicators
from backend.app.ml.forecaster import run_return_forecast_research
from backend.app.optimization.optimizer import run_portfolio_optimization
from backend.app.portfolio.analytics import (
    add_transaction,
    analyze_portfolio,
    create_portfolio,
    delete_transaction,
    list_portfolios,
)
from backend.app.reporting.reports import (
    export_stock_csv,
    export_stock_excel,
    export_stock_json,
    export_stock_pdf,
    generate_stock_insights,
)
from backend.app.services.ai_assistant import answer_financial_question

router = APIRouter(prefix="/api")


class CompareRequest(BaseModel):
    symbols: list[str] = Field(..., min_length=2, max_length=8)
    period: str = "1Y"
    benchmark: str = "^GSPC"


class PortfolioCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    benchmark_symbol: str = "SPY"
    currency: str = "USD"


class TransactionRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=20)
    tx_type: str = Field(..., pattern="^(BUY|SELL)$")
    quantity: float = Field(..., gt=0)
    price: float = Field(..., gt=0)
    tx_date: str
    currency: str = "USD"


class OptimizeRequest(BaseModel):
    symbols: list[str] = Field(..., min_length=2, max_length=8)
    period: str = "3Y"
    max_weight: float = Field(default=0.60, gt=0.1, le=1.0)


class BacktestRequest(BaseModel):
    symbol: str
    strategy: str = "sma_crossover"
    period: str = "3Y"
    initial_capital: float = Field(default=10000.0, gt=0)
    commission_bps: float = Field(default=10.0, ge=0, le=200)
    slippage_bps: float = Field(default=5.0, ge=0, le=200)
    fast_window: int = Field(default=20, ge=2, le=100)
    slow_window: int = Field(default=50, ge=5, le=250)


class ForecastRequest(BaseModel):
    symbol: str
    period: str = "5Y"


class SQLRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=10000)
    limit: int = Field(default=500, ge=1, le=1000)


class WatchlistItemRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=20)
    target_high: float | None = None
    target_low: float | None = None
    max_vol_pct: float | None = None


class AIRequest(BaseModel):
    symbol: str
    period: str = "1Y"
    question: str = Field(..., min_length=2, max_length=1000)


@router.get("/health")
def health() -> dict[str, Any]:
    s = get_settings()
    return {
        "status": "healthy",
        "app": s.app_name,
        "version": s.app_version,
        "gemini_configured": bool(get_gemini_api_key()),
    }


@router.get("/universe")
def get_universe(market: str = "All") -> dict[str, Any]:
    return {"assets": list_assets(market=market)}


@router.get("/market/overview")
def market_overview(market: str = "All", period: str = "1M") -> dict[str, Any]:
    """Market overview across tracked indices and equities."""
    universe = [a for a in DEFAULT_ASSETS if market == "All" or a["market"] == market]
    indices_rows: list[dict[str, Any]] = []
    equity_rows: list[dict[str, Any]] = []
    sector_map: dict[str, list[float]] = {}

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(lambda a: (a, fetch_market_history(a["symbol"], period_key=period)), universe))

    for a, res in results:
        if len(res.df) < 2:
            continue
        cur = float(res.df["Close"].iloc[-1])
        prev = float(res.df["Close"].iloc[-2])
        start_px = float(res.df["Close"].iloc[0])
        day_chg_pct = round((cur / prev - 1.0) * 100.0, 2) if prev > 0 else 0.0
        period_chg_pct = round((cur / start_px - 1.0) * 100.0, 2) if start_px > 0 else 0.0
        vol_latest = int(res.df["Volume"].iloc[-1])
        ann_vol = round(float(res.df["Close"].pct_change().std() * (252**0.5) * 100.0), 2)

        sector = a.get("sector", "Index/Macro")
        row = {
            "symbol": a["symbol"],
            "name": a["name"],
            "market": a["market"],
            "sector": sector,
            "currency": a["currency"],
            "asset_type": a["asset_type"],
            "price": round(cur, 2),
            "day_change_pct": day_chg_pct,
            "period_return_pct": period_chg_pct,
            "ann_volatility_pct": ann_vol,
            "volume": vol_latest,
            "freshness": res.freshness,
        }
        if a["asset_type"] in ("Index", "Commodity", "FX"):
            indices_rows.append(row)
        else:
            equity_rows.append(row)
            sector_map.setdefault(sector, []).append(period_chg_pct)

    gainers = sorted(equity_rows, key=lambda x: x["day_change_pct"], reverse=True)[:5]
    losers = sorted(equity_rows, key=lambda x: x["day_change_pct"])[:5]
    advancers = sum(1 for e in equity_rows if e["day_change_pct"] > 0)
    decliners = sum(1 for e in equity_rows if e["day_change_pct"] < 0)
    sectors = [
        {"sector": k, "avg_return_pct": round(sum(v) / len(v), 2), "count": len(v)}
        for k, v in sorted(sector_map.items())
    ]

    return {
        "market_scope": market,
        "period": period,
        "universe_note": "Metrics reflect the MarketIQ tracked universe (not the entire exchange).",
        "indices": indices_rows,
        "equities": equity_rows,
        "top_gainers": gainers,
        "top_losers": losers,
        "breadth": {"advancers": advancers, "decliners": decliners, "total": len(equity_rows)},
        "sector_performance": sectors,
        "evaluated_at_utc": datetime.now(UTC).isoformat(),
    }


@router.get("/market/stock/{symbol}")
def stock_intelligence(
    symbol: str,
    period: str = "1Y",
    start_date: str | None = None,
    end_date: str | None = None,
    benchmark: str = "^GSPC",
    confidence: float = Query(default=0.95, ge=0.80, le=0.99),
) -> dict[str, Any]:
    """Detailed Stock Intelligence: OHLCV, fundamentals, risk metrics, and benchmark comparison."""
    s = get_settings()
    res = fetch_market_history(symbol, period_key=period, start_date=start_date, end_date=end_date)
    if res.df.empty:
        raise HTTPException(status_code=404, detail=f"No market data available for {symbol}")

    bench_res = fetch_market_history(benchmark, period_key=period, start_date=start_date, end_date=end_date)
    risk = compute_return_and_risk_metrics(
        res.df["Close"],
        benchmark_closes=bench_res.df["Close"] if not bench_res.df.empty else None,
        rf_annual=s.marketiq_risk_free_rate,
        confidence=confidence,
    )
    ind = compute_all_indicators(res.df)

    cur = float(res.df["Close"].iloc[-1])
    prev = float(res.df["Close"].iloc[-2]) if len(res.df) >= 2 else cur
    chg = cur - prev
    chg_pct = (chg / prev * 100.0) if prev > 0 else 0.0

    return {
        "symbol": res.symbol,
        "metadata": res.metadata,
        "freshness": res.freshness,
        "fetched_at_utc": res.fetched_at_utc,
        "quality_notes": res.quality_notes,
        "quote": {
            "price": round(cur, 2),
            "change": round(chg, 2),
            "change_pct": round(chg_pct, 2),
            "period_high": round(float(res.df["High"].max()), 2),
            "period_low": round(float(res.df["Low"].min()), 2),
            "latest_volume": int(res.df["Volume"].iloc[-1]),
        },
        "risk": risk,
        "series": ind["series"],
        "latest_indicators": ind["latest"],
    }


@router.get("/market/indicators/{symbol}")
def technical_lab(
    symbol: str,
    period: str = "1Y",
    sma_short: int = Query(default=20, ge=5, le=100),
    sma_long: int = Query(default=50, ge=10, le=250),
    rsi_window: int = Query(default=14, ge=5, le=50),
    bb_window: int = Query(default=20, ge=5, le=100),
    bb_std: float = Query(default=2.0, ge=1.0, le=3.5),
) -> dict[str, Any]:
    res = fetch_market_history(symbol, period_key=period)
    ind = compute_all_indicators(res.df, sma_short, sma_long, rsi_window, bb_window, bb_std)
    return {"symbol": res.symbol, "freshness": res.freshness, **ind}


@router.post("/market/compare")
def compare_stocks(req: CompareRequest) -> dict[str, Any]:
    s = get_settings()
    return compute_stock_comparison(req.symbols, req.period, req.benchmark, rf_annual=s.marketiq_risk_free_rate)


@router.get("/portfolios")
def get_portfolios() -> dict[str, Any]:
    return {"portfolios": list_portfolios()}


@router.post("/portfolios")
def new_portfolio(req: PortfolioCreateRequest) -> dict[str, Any]:
    try:
        pid = create_portfolio(req.name, req.benchmark_symbol, req.currency)
        return {"status": "ok", "id": pid}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/portfolios/{portfolio_id}")
def get_portfolio_analysis(portfolio_id: int) -> dict[str, Any]:
    return analyze_portfolio(portfolio_id)


@router.post("/portfolios/{portfolio_id}/transactions")
def add_portfolio_tx(portfolio_id: int, req: TransactionRequest) -> dict[str, Any]:
    tx_id = add_transaction(portfolio_id, req.symbol, req.tx_type, req.quantity, req.price, req.tx_date, req.currency)
    return {"status": "ok", "id": tx_id}


@router.delete("/portfolios/transactions/{tx_id}")
def remove_portfolio_tx(tx_id: int) -> dict[str, Any]:
    if not delete_transaction(tx_id):
        raise HTTPException(status_code=404, detail="Transaction not found.")
    return {"status": "ok"}


@router.post("/optimization/run")
def optimize_portfolio(req: OptimizeRequest) -> dict[str, Any]:
    s = get_settings()
    return run_portfolio_optimization(req.symbols, req.period, req.max_weight, rf_annual=s.marketiq_risk_free_rate)


@router.post("/backtesting/run")
def run_backtest(req: BacktestRequest) -> dict[str, Any]:
    s = get_settings()
    return run_strategy_backtest(
        symbol=req.symbol,
        strategy=req.strategy,
        period_key=req.period,
        initial_capital=req.initial_capital,
        commission_bps=req.commission_bps,
        slippage_bps=req.slippage_bps,
        fast_window=req.fast_window,
        slow_window=req.slow_window,
        rf_annual=s.marketiq_risk_free_rate,
    )


@router.post("/forecasting/run")
def run_forecast(req: ForecastRequest) -> dict[str, Any]:
    return run_return_forecast_research(req.symbol, req.period)


@router.get("/sql/examples")
def sql_examples() -> dict[str, Any]:
    return {"queries": SAVED_SQL_QUERIES}


@router.post("/sql/execute")
def sql_execute(req: SQLRequest) -> dict[str, Any]:
    try:
        return execute_market_sql(req.query, limit=req.limit)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/watchlists")
def get_watchlists() -> dict[str, Any]:
    init_db()
    with get_conn() as conn:
        items = [dict(r) for r in conn.execute("SELECT * FROM watchlists ORDER BY id ASC").fetchall()]
        alerts = [dict(r) for r in conn.execute("SELECT * FROM watchlist_alerts ORDER BY id DESC LIMIT 20").fetchall()]
    return {"items": items, "alerts": alerts}


@router.post("/watchlists")
def upsert_watchlist(req: WatchlistItemRequest) -> dict[str, Any]:
    init_db()
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
    sym = req.symbol.strip().upper()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO watchlists (symbol, target_high, target_low, max_vol_pct, created_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(symbol) DO UPDATE SET
                target_high = excluded.target_high,
                target_low = excluded.target_low,
                max_vol_pct = excluded.max_vol_pct
            """,
            (sym, req.target_high, req.target_low, req.max_vol_pct, now),
        )
    return {"status": "ok", "symbol": sym}


@router.delete("/watchlists/{symbol}")
def delete_watchlist(symbol: str) -> dict[str, Any]:
    init_db()
    with get_conn() as conn:
        conn.execute("DELETE FROM watchlists WHERE symbol = ?", (symbol.strip().upper(),))
    return {"status": "ok"}


@router.post("/watchlists/evaluate")
def evaluate_watchlist_alerts() -> dict[str, Any]:
    """On-demand evaluation of watchlist price and volatility thresholds."""
    init_db()
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
    with get_conn() as conn:
        items = [dict(r) for r in conn.execute("SELECT * FROM watchlists").fetchall()]

    live_rows: list[dict[str, Any]] = []
    triggered: list[dict[str, Any]] = []
    for item in items:
        sym = item["symbol"]
        res = fetch_market_history(sym, period_key="3M")
        if res.df.empty:
            continue
        cur = float(res.df["Close"].iloc[-1])
        prev = float(res.df["Close"].iloc[-2]) if len(res.df) >= 2 else cur
        chg_pct = round((cur / prev - 1.0) * 100.0, 2) if prev > 0 else 0.0
        ann_vol = round(float(res.df["Close"].pct_change().std() * (252**0.5) * 100.0), 2)

        live_rows.append(
            {
                **item,
                "price": round(cur, 2),
                "change_pct": chg_pct,
                "ann_volatility_pct": ann_vol,
                "freshness": res.freshness,
            }
        )
        if item["target_high"] and cur >= item["target_high"]:
            triggered.append({"symbol": sym, "alert_type": "PRICE_ABOVE", "message": f"{sym} at {cur:.2f} >= target high {item['target_high']}"})
        if item["target_low"] and cur <= item["target_low"]:
            triggered.append({"symbol": sym, "alert_type": "PRICE_BELOW", "message": f"{sym} at {cur:.2f} <= target low {item['target_low']}"})
        if item["max_vol_pct"] and ann_vol >= item["max_vol_pct"]:
            triggered.append({"symbol": sym, "alert_type": "VOLATILITY_HIGH", "message": f"{sym} vol {ann_vol:.1f}% >= threshold {item['max_vol_pct']}%"})

    if triggered:
        with get_conn() as conn:
            for al in triggered:
                conn.execute(
                    "INSERT INTO watchlist_alerts (symbol, alert_type, message, evaluated_at) VALUES (?, ?, ?, ?)",
                    (al["symbol"], al["alert_type"], al["message"], now),
                )

    return {"evaluated_at": now, "items": live_rows, "triggered_alerts": triggered}


@router.get("/reports/insights/{symbol}")
def stock_insights(symbol: str, period: str = "1Y", benchmark: str = "^GSPC") -> dict[str, Any]:
    return generate_stock_insights(symbol, period, benchmark)


@router.get("/reports/export/{symbol}")
def export_report(symbol: str, format: str = Query(default="csv", pattern="^(csv|excel|json|pdf)$"), period: str = "1Y") -> Response:
    sym = symbol.strip().upper()
    if format == "csv":
        return Response(content=export_stock_csv(sym, period), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="marketiq_{sym}.csv"'})
    if format == "excel":
        return Response(content=export_stock_excel(sym, period), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="marketiq_{sym}.xlsx"'})
    if format == "json":
        return Response(content=export_stock_json(sym, period), media_type="application/json", headers={"Content-Disposition": f'attachment; filename="marketiq_{sym}.json"'})
    return Response(content=export_stock_pdf(sym, period), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="marketiq_{sym}.pdf"'})


@router.post("/ai/ask")
def ai_ask(req: AIRequest) -> dict[str, Any]:
    return answer_financial_question(req.symbol, req.period, req.question)
