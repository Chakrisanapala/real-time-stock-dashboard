"""Optional AI Financial Research Assistant (Gemini SDK + Deterministic Fallback)."""

from __future__ import annotations

import json
import logging
from typing import Any

from backend.app.core.config import get_gemini_api_key, get_settings
from backend.app.reporting.reports import generate_stock_insights

logger = logging.getLogger("marketiq.ai")


def answer_financial_question(symbol: str, period_key: str, question: str) -> dict[str, Any]:
    """Answer analytical questions using verified computed metrics only (never fabricates numbers)."""
    evidence = generate_stock_insights(symbol, period_key=period_key)
    api_key = get_gemini_api_key()
    settings = get_settings()

    if not api_key:
        risk = evidence["risk"]
        lines = [
            f"### MarketIQ Research Summary for {evidence['symbol']} ({period_key})",
            f"- **Data Freshness:** `{evidence['freshness']}`",
        ]
        if risk.get("available"):
            lines.append(
                f"- **Return & Risk:** Total return **{risk['total_return_pct']}%**, "
                f"Annualized Volatility **{risk['annualized_volatility_pct']}%**, "
                f"Sharpe **{risk['sharpe_ratio']}**, Max Drawdown **{risk['max_drawdown_pct']}%**."
            )
            lines.append(
                f"- **Tail Risk (95%):** Historical VaR **{risk['historical_var_pct']}%**, CVaR **{risk['cvar_pct']}%**."
            )
        for ins in evidence["insights"]:
            lines.append(f"- {ins}")
        lines.append("\n*Disclaimer: Educational analytics only; not investment advice.*")
        return {
            "mode": "deterministic",
            "model": "deterministic-research-v1",
            "answer": "\n".join(lines),
            "evidence": evidence,
            "gemini_configured": False,
        }

    try:
        from google import genai

        client = genai.Client(api_key=api_key)
        prompt = (
            "You are MarketIQ's Financial Research Assistant. Answer ONLY using the verified JSON metrics below. "
            "Never invent prices, returns, or forecasts, and never give buy/sell advice.\n\n"
            f"Question: {question}\n\nVerified Evidence:\n{json.dumps(evidence, indent=2, default=str)}"
        )
        resp = client.models.generate_content(model=settings.gemini_model, contents=prompt)
        return {
            "mode": "gemini",
            "model": settings.gemini_model,
            "answer": (resp.text or "").strip(),
            "evidence": evidence,
            "gemini_configured": True,
        }
    except Exception as exc:
        logger.warning("Gemini fallback: %s", exc)
        return {
            "mode": "deterministic_fallback",
            "model": "deterministic-research-v1",
            "answer": "\n".join(evidence["insights"]),
            "evidence": evidence,
            "gemini_configured": True,
        }
