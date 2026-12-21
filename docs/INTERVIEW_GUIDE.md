# MarketIQ — Interview Preparation Guide

## 1. 30-Second Pitch
> "I built **MarketIQ**, a financial market intelligence and portfolio analytics platform covering US and Indian equities, indices, and commodities. It combines `yfinance` ingestion with SQLite caching, vectorized risk metrics (Sharpe, Sortino, VaR/CVaR, Max Drawdown), Mean-Variance optimization, leakage-free next-bar strategy backtesting, chronological ML return research, and a sandboxed DuckDB SQL studio."

## 2. Key Technical Talking Points
- **No Look-Ahead Bias in Backtesting:** Signals computed at bar `t` close are shifted (`signal.shift(1)`) to execute at bar `t+1`, with configurable commission and slippage bps.
- **Honest Financial ML:** Uses a chronological `60/20/20` train/val/test split with strictly lagged features and compares Ridge/Random Forest against a **Zero-Return Baseline**—reporting honestly when daily returns resemble a random walk.
- **Data Freshness & Rate-Limit Resilience:** Clearly distinguishes `delayed_yfinance`, `cached_sqlite`, and `demo_fallback` rather than falsely claiming exchange-grade real-time ticks.
