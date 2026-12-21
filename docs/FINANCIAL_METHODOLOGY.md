# MarketIQ — Financial Methodology & Formulas

- **Trading Days Assumption:** `252` trading days/year; default risk-free rate `4.5%` annual (`MARKETIQ_RISK_FREE_RATE`).
- **Simple Return:** `R_t = P_t / P_{t-1} - 1`; **Log Return:** `r_t = ln(P_t / P_{t-1})`.
- **Annualized Volatility:** `sigma_ann = std(R_t, ddof=1) * sqrt(252)`.
- **Sharpe Ratio:** `(mean(R_t - rf_daily) * 252) / sigma_ann` (`None` when `sigma_ann == 0`).
- **Sortino Ratio:** Uses downside deviation `sqrt(mean(min(0, R_t - rf_daily)^2)) * sqrt(252)`.
- **Maximum Drawdown:** `min((P_t / cummax(P)_t) - 1)`.
- **VaR & CVaR (95%):** Historical 5th percentile of daily returns and mean return below that threshold.
- **Backtesting:** Strict next-bar execution (`position[t] = signal[t-1]`) with round-trip commission + slippage bps deducted.
