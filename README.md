# MarketIQ — Financial Market Intelligence & Portfolio Analytics Platform

**MarketIQ** is a full-stack financial data analytics, portfolio risk, strategy backtesting, chronological ML research, and DuckDB SQL platform built with **FastAPI, SQLite, DuckDB, SciPy, Scikit-learn, React, TypeScript, and Recharts**.

> **Important Disclaimer:** MarketIQ is built for **educational, analytical, and portfolio research purposes only**. Free market data from Yahoo Finance (`yfinance`) is delayed/historical and is **not** exchange-grade real-time data. Nothing in this application constitutes financial or investment advice.

---

## Key Capabilities (12 Modules)

1. **Market Overview** — Multi-market indices (`^GSPC`, `^IXIC`, `^DJI`, `^NSEI`, `^BSESN`), commodities (`GC=F`, `CL=F`), FX (`USDINR=X`), tracked sector performance, and gainers/losers with explicit universe & freshness labels.
2. **Stock Intelligence** — Interactive price & volume charts, currency-aware quotes (`USD` vs `INR`), risk metrics (CAGR, Volatility, Sharpe, Sortino, Max Drawdown, VaR, CVaR, Beta), and benchmark comparison.
3. **Technical Analysis Lab** — Configurable SMA, EMA, RSI (safe `loss == 0 -> 100.0`), MACD, Bollinger Bands, ATR, OBV, ROC, Stochastic Oscillator, and rolling volatility with formula documentation.
4. **Stock Comparison** — Date-aligned normalized returns, risk-return metrics, and correlation matrix across multiple tickers.
5. **Portfolio Analytics** — Persistent SQLite virtual portfolio ledger, cost-basis P&L, sector allocation, HHI concentration, and explicit currency-mixing safeguards.
6. **Risk Intelligence** — Rolling drawdown, Historical & Parametric VaR, Conditional VaR (CVaR), downside deviation, and asset risk contribution.
7. **Portfolio Optimization** — Equal-Weight (`1/N`), Minimum-Variance, and Maximum-Sharpe portfolios via SciPy SLSQP with **70/30 out-of-sample evaluation** to expose estimation error.
8. **Backtesting Lab** — Next-bar execution (`signal.shift(1)` to prevent look-ahead bias) with configurable commission and slippage (bps) across 5 strategies.
9. **Forecasting & ML Lab** — Chronological 60/20/20 train/validation/test split comparing Zero-Return & Historical Mean baselines against Ridge Regression and Random Forest.
10. **SQL Analytics Studio** — Sandboxed, read-only DuckDB query engine over SQLite tables with 8 saved analytical queries (CTEs, window functions, rolling volatility).
11. **Watchlists & Alerts** — Custom price and volatility thresholds persisted in SQLite with on-demand evaluation.
12. **Insights, Reports & Optional AI Analyst** — Evidence-backed insights, CSV/Excel/JSON/PDF exports, and an optional Gemini AI analyst that falls back cleanly to a deterministic engine when no API key is set.

---

## Dashboard Screenshots

| Market Overview | Backtesting Lab |
| :---: | :---: |
| ![Market Overview](assets/screenshots/market_overview.png) | ![Backtesting Lab](assets/screenshots/backtesting_lab.png) |

| Portfolio Analytics | Portfolio Optimization |
| :---: | :---: |
| ![Portfolio Analytics](assets/screenshots/portfolio_analytics.png) | ![Portfolio Optimization](assets/screenshots/portfolio_optimization.png) |

| Forecasting & ML Lab | SQL Analytics Studio |
| :---: | :---: |
| ![Forecasting Lab](assets/screenshots/forecasting_lab.png) | ![SQL Studio](assets/screenshots/sql_studio.png) |

---

## Architecture

```mermaid
flowchart LR
    UI["React + TypeScript + Recharts UI"] -->|REST API| API["FastAPI Backend (/api/*)"]
    API --> MD["Market Data Pipeline (yfinance + TTL Cache + Validation)"]
    MD --> SQLite["SQLite Store (OHLCV, Portfolios, Watchlists)"]
    API --> Quant["Quant Engine (Indicators, Risk, Optimization, Backtesting, ML)"]
    API --> Duck["DuckDB Read-Only SQL Studio"]
    SQLite --> Duck
    API --> Rep["Reporting (CSV / XLSX / JSON / PDF)"]
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md), [docs/FINANCIAL_METHODOLOGY.md](docs/FINANCIAL_METHODOLOGY.md), and [docs/INTERVIEW_GUIDE.md](docs/INTERVIEW_GUIDE.md) for full details.

---

## Observed Analytical & ML Results (Verified Locally)

- **Strategy Backtesting (`AAPL`, SMA 20/50 Crossover, 3Y, $10,000, 10 bps commission + 5 bps slippage):**
  - Strategy Return: `+29.56%` vs Buy & Hold `+72.42%` (CAGR `9.04%`, Sharpe `0.318`, Max Drawdown `-25.42%` vs `-33.43%`, `10` trades, `40.0%` win rate, Profit Factor `2.38`).
- **Out-of-Sample Portfolio Optimization (`AAPL, MSFT, NVDA, JPM`, 3Y, max weight 50%, 70/30 split):**
  - Minimum Variance achieved higher out-of-sample Sharpe (`0.113`, return `+6.96%`) than Equal Weight (`0.024`, return `+5.06%`) and Maximum Sharpe (`-0.327`, return `-6.39%`), demonstrating mean-variance estimation sensitivity.
- **Chronological Return Forecasting (`AAPL`, 5Y, 60/20/20 split):**
  - Random Forest Test RMSE: `1.6024%` (Directional Accuracy `53.04%`) vs Historical Mean Baseline `1.6075%`, Ridge Regression `1.6089%`, and Zero-Return Baseline `1.6102%`.

---

## Quick Start (Windows PowerShell)

```powershell
# 1. Setup virtual environment, backend deps, and frontend build
.\scripts\setup.ps1

# 2. Launch MarketIQ (FastAPI + built React UI on http://127.0.0.1:8000)
.\scripts\run_app.ps1
```

### Running Tests & Linting
```powershell
.\.venv\Scripts\ruff.exe check backend tests
.\.venv\Scripts\pytest.exe -v
cd frontend; npm test; npm run build
```

---

## Known Limitations
- `yfinance` data is delayed/historical and subject to Yahoo Finance rate limits; offline mode falls back to cached SQLite data or clearly labeled `demo_fallback` synthetic data.
- Backtesting uses historical daily bars and is subject to survivorship bias.
