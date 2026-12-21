# MarketIQ System Architecture

## 1. High-Level Architecture

MarketIQ is structured as a modular monolith with a **FastAPI** analytical backend, a **SQLite** persistence & OHLCV cache layer, an embedded **DuckDB** read-only SQL analytics engine, and a **React + TypeScript + Vite + Recharts** frontend served either via Vite dev server or directly from FastAPI (`frontend/dist`).

```mermaid
flowchart LR
    UI["React + TypeScript + Recharts UI (12 Modules)"] -->|REST JSON / Exports| API["FastAPI Router (/api/*)"]
    API --> MD["Market Data Pipeline (yfinance + TTL Cache + Validation)"]
    MD --> SQLite["SQLite Store (Assets, OHLCV, Portfolios, Watchlists)"]
    API --> Quant["Quant Engine (Indicators, Risk, Optimization, Backtesting, ML)"]
    Quant --> MD
    API --> Duck["DuckDB Read-Only SQL Studio (SQLite Scanner)"]
    SQLite --> Duck
    API --> Rep["Reporting Engine (CSV / XLSX / JSON / PDF)"]
    API --> AI["Optional Gemini / Deterministic AI Analyst"]
```

## 2. Backend Module Boundaries (`backend/app/`)
- `core/config.py`: Environment settings (`Pydantic`), tracked US/India/Global asset universe, risk-free rate defaults.
- `data/market_data.py`: `fetch_market_history` with in-memory TTL cache, `yfinance` retries, OHLCV sanity validation, SQLite incremental caching, and deterministic offline `demo_fallback` generator.
- `database/sqlite_store.py`: Normalized schema with foreign keys, indexes, and seeded demo portfolio (`US Core Tech & Index (Demo)`).
- `database/sql_studio.py`: Read-only DuckDB query runner (`enable_external_access = false`, `SELECT`/`WITH` validation, row limit enforcement, 8 saved analytical queries).
- `indicators/technical.py`: Vectorized SMA, EMA, RSI (safe `loss == 0` handling), MACD, Bollinger Bands, ATR, OBV, ROC, Stochastic Oscillator, Rolling Volatility, Rolling Returns.
- `analytics/financial.py`: CAGR, Annualized Volatility, Sharpe, Sortino, Maximum Drawdown, Historical/Parametric VaR, CVaR, Benchmark Beta, and aligned multi-asset correlation matrix.
- `portfolio/analytics.py`: Virtual portfolio CRUD, transaction ledger, unrealized/realized cost basis, sector breakdown, HHI concentration, and explicit currency mismatch checks.
- `optimization/optimizer.py`: Equal-Weight (`1/N`), Minimum-Variance, and Maximum-Sharpe optimization via SciPy SLSQP with 70/30 out-of-sample evaluation.
- `backtesting/engine.py`: Strict `signal.shift(1)` next-bar execution engine with configurable commission and slippage in basis points.
- `ml/forecaster.py`: Chronological 60/20/20 train/validation/test split comparing Zero-Return and Historical Mean baselines against Ridge Regression and Random Forest.
- `reporting/reports.py` & `services/ai_assistant.py`: Evidence-backed insights, CSV/Excel/JSON/PDF export, and optional Gemini / deterministic analytical assistant.
