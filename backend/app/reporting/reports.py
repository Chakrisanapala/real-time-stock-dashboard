"""Automated financial insights generator and CSV / Excel / JSON / PDF report exports."""

from __future__ import annotations

import io
import json
from datetime import UTC, datetime
from typing import Any

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from backend.app.analytics.financial import compute_return_and_risk_metrics
from backend.app.core.config import get_settings
from backend.app.data.market_data import fetch_market_history
from backend.app.indicators.technical import compute_all_indicators


def generate_stock_insights(symbol: str, period_key: str = "1Y", benchmark: str = "^GSPC") -> dict[str, Any]:
    """Generate factual, data-backed analytical insights for a stock vs benchmark."""
    settings = get_settings()
    res = fetch_market_history(symbol, period_key=period_key)
    bench = fetch_market_history(benchmark, period_key=period_key)

    risk = compute_return_and_risk_metrics(
        res.df["Close"],
        benchmark_closes=bench.df["Close"] if not bench.df.empty else None,
        rf_annual=settings.marketiq_risk_free_rate,
    )
    bench_risk = compute_return_and_risk_metrics(bench.df["Close"], rf_annual=settings.marketiq_risk_free_rate)
    ind = compute_all_indicators(res.df)
    latest = ind.get("latest", {})

    insights: list[str] = []
    if risk.get("available"):
        insights.append(
            f"{res.symbol} recorded a {risk['total_return_pct']}% total return "
            f"({risk['annualized_volatility_pct']}% annualized volatility, max drawdown {risk['max_drawdown_pct']}%) over {period_key}."
        )
        if bench_risk.get("available"):
            rel = risk["total_return_pct"] - bench_risk["total_return_pct"]
            insights.append(
                f"Relative to {benchmark} ({bench_risk['total_return_pct']}% return, {bench_risk['annualized_volatility_pct']}% vol), "
                f"{res.symbol} {'outperformed' if rel >= 0 else 'underperformed'} by {abs(rel):.2f} percentage points"
                + (f" with Beta = {risk['beta']}." if risk.get("beta") is not None else ".")
            )
    if latest.get("rsi") is not None:
        insights.append(f"Latest RSI(14) stands at {latest['rsi']} (educational momentum context, not a trade signal).")

    return {
        "symbol": res.symbol,
        "name": res.metadata.get("name", res.symbol),
        "currency": res.metadata.get("currency", "USD"),
        "freshness": res.freshness,
        "fetched_at_utc": res.fetched_at_utc,
        "risk": risk,
        "latest_indicators": latest,
        "insights": insights,
    }


def export_stock_csv(symbol: str, period_key: str = "1Y") -> bytes:
    res = fetch_market_history(symbol, period_key=period_key)
    out = res.df.copy()
    out.index.name = "Date"
    return out.to_csv().encode("utf-8")


def export_stock_excel(symbol: str, period_key: str = "1Y") -> bytes:
    report = generate_stock_insights(symbol, period_key=period_key)
    res = fetch_market_history(symbol, period_key=period_key)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        summary_rows = [{"Metric": k, "Value": str(v)} for k, v in report["risk"].items() if k != "drawdown_series"]
        pd.DataFrame(summary_rows).to_excel(writer, sheet_name="Risk_Summary", index=False)
        df_out = res.df.copy()
        df_out.index = df_out.index.strftime("%Y-%m-%d")
        df_out.to_excel(writer, sheet_name="OHLCV_History")
    buf.seek(0)
    return buf.read()


def export_stock_pdf(symbol: str, period_key: str = "1Y") -> bytes:
    report = generate_stock_insights(symbol, period_key=period_key)
    risk = report["risk"]
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()
    story: list[Any] = [
        Paragraph(f"MarketIQ — Analytical Research Brief: {report['symbol']}", styles["Title"]),
        Paragraph(
            f"{report['name']} | Freshness: {report['freshness']} | Generated: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')}",
            styles["Normal"],
        ),
        Spacer(1, 14),
    ]
    if risk.get("available"):
        tbl = Table(
            [
                ["Metric", "Value"],
                ["Total Return (%)", f"{risk['total_return_pct']}%"],
                ["Annualized Return (CAGR)", f"{risk['annualized_return_pct']}%"],
                ["Annualized Volatility", f"{risk['annualized_volatility_pct']}%"],
                ["Sharpe Ratio", str(risk["sharpe_ratio"])],
                ["Sortino Ratio", str(risk["sortino_ratio"])],
                ["Max Drawdown", f"{risk['max_drawdown_pct']}%"],
                ["Historical VaR (95%)", f"{risk['historical_var_pct']}%"],
                ["Conditional VaR (95%)", f"{risk['cvar_pct']}%"],
            ],
            colWidths=[220, 220],
        )
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(tbl)
        story.append(Spacer(1, 14))
    story.append(Paragraph("Key Data-Backed Insights", styles["Heading2"]))
    for ins in report["insights"]:
        story.append(Paragraph(f"• {ins}", styles["Normal"]))
    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "Disclaimer: Educational & analytical research only. Not personalized investment advice.",
            styles["Italic"],
        )
    )
    doc.build(story)
    buf.seek(0)
    return buf.read()


def export_stock_json(symbol: str, period_key: str = "1Y") -> bytes:
    report = generate_stock_insights(symbol, period_key=period_key)
    return json.dumps(report, indent=2, default=str).encode("utf-8")
