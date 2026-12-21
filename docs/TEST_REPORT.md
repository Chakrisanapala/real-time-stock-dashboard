# MarketIQ Verification & Test Report

## 1. Automated Backend Checks
- **Linter (`ruff check backend tests`):** `All checks passed!` (0 errors).
- **Unit & Integration Tests (`pytest -v`):** **9 passed, 0 failed** (`33.53s`):
  - `tests/test_indicators_and_risk.py::test_rsi_handles_zero_loss_without_nan` — PASSED
  - `tests/test_indicators_and_risk.py::test_zero_volatility_returns_none_sharpe` — PASSED
  - `tests/test_indicators_and_risk.py::test_drawdown_exact_fixture` — PASSED
  - `tests/test_indicators_and_risk.py::test_indicators_and_ohlcv_cleaning` — PASSED
  - `tests/test_backtest_opt_ml_sql.py::test_backtest_transaction_costs_and_no_lookahead` — PASSED
  - `tests/test_backtest_opt_ml_sql.py::test_optimization_constraints` — PASSED
  - `tests/test_backtest_opt_ml_sql.py::test_forecasting_chronological_split` — PASSED
  - `tests/test_backtest_opt_ml_sql.py::test_sql_safety_and_queries` — PASSED
  - `tests/test_api_and_persistence.py::test_api_endpoints` — PASSED

## 2. Frontend Checks
- **Vitest (`npm test`):** `1 passed (1)` (`src/components/Ui.test.ts`).
- **TypeScript + Vite Production Build (`npm run build`):** `tsc -b && vite build` succeeded (`dist/` generated).

## 3. Live API Smoke Tests (`http://127.0.0.1:8005` with real `yfinance` data)
- `GET /api/health` → `200 OK`
- `GET /api/market/overview?market=US&period=1M` → `200 OK` (3 indices, 9 equities)
- `GET /api/market/stock/AAPL?period=1Y` → `200 OK` (254 rows, Sharpe `0.767`, Max DD `-12.71%`)
- `GET /api/market/stock/RELIANCE.NS?period=1Y` → `200 OK` (250 rows, currency `INR`, Sharpe `-0.965`, Max DD `-27.28%`)
- `POST /api/backtesting/run` (`AAPL`, SMA 20/50, 3Y, 10 bps comm + 5 bps slip) → `200 OK` (Strategy Return `29.56%` vs Buy & Hold `72.42%`, Sharpe `0.318`, Max DD `-25.42%`, 10 trades, 40.0% win rate)
- `POST /api/forecasting/run` (`AAPL`, 5Y) → `200 OK` (Random Forest Test RMSE `1.6024%`, Directional Accuracy `53.04%` vs Historical Mean `1.6075%`, Ridge `1.6089%`, Zero-Return `1.6102%`)
- `POST /api/optimization/run` (`AAPL, MSFT, NVDA, JPM`, 3Y, max weight `0.5`) → `200 OK` (OOS Sharpe: Min-Variance `0.113` > Equal-Weight `0.024` > Max-Sharpe `-0.327`)
- `POST /api/sql/execute` → `200 OK` (DuckDB read-only query over 1,256 cached AAPL/NVDA/AMZN/META rows)
- `POST /api/ai/ask` → `200 OK` (`deterministic` mode without API key)
- `GET /api/reports/export/AAPL?format=pdf&period=1Y` → `200 OK` (`2726` bytes, `%PDF-1.4`)

## 4. Playwright Headless Chrome Verification
- **Pages Verified:** All 12/12 navigation modules loaded cleanly.
- **Console / Page / HTTP Errors:** `0` console errors, `0` page errors, `0` HTTP 4xx/5xx responses.
- **Screenshots Captured:** 8 PNG screenshots saved in `assets/screenshots/`.
- **Responsive & Theme Verification:** Desktop (`1440x900`) and mobile (`390x844`) viewports both passed with `0px` horizontal overflow; light/dark theme toggle verified.
