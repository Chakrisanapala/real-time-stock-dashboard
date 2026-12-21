"""Mathematically validated technical indicators with educational documentation."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

INDICATOR_DOCS: dict[str, dict[str, str]] = {
    "SMA": {
        "name": "Simple Moving Average (SMA)",
        "measures": "Average closing price over a rolling N-day window.",
        "formula": "SMA_N = (P_t + P_{t-1} + ... + P_{t-N+1}) / N",
        "interpretation": "Price above SMA indicates an upward trend relative to the lookback window; lagging indicator.",
        "limitations": "Equal weighting causes older prices to drop off abruptly; whipsaws in sideways markets.",
    },
    "EMA": {
        "name": "Exponential Moving Average (EMA)",
        "measures": "Exponentially weighted moving average giving higher weight to recent prices.",
        "formula": "EMA_t = alpha * P_t + (1 - alpha) * EMA_{t-1}, alpha = 2 / (N + 1)",
        "interpretation": "Reacts faster to recent price shifts than SMA.",
        "limitations": "More sensitive to short-term noise and false breakouts.",
    },
    "RSI": {
        "name": "Relative Strength Index (RSI)",
        "measures": "Momentum oscillator comparing average gains vs average losses over N periods.",
        "formula": "RSI = 100 - 100 / (1 + AvgGain / AvgLoss)",
        "interpretation": "Historically >70 is considered overbought and <30 oversold; not a standalone trade signal.",
        "limitations": "Can remain overbought/oversold for extended periods during strong trends.",
    },
    "MACD": {
        "name": "Moving Average Convergence Divergence (MACD)",
        "measures": "Trend-following momentum difference between 12-day and 26-day EMAs.",
        "formula": "MACD = EMA(12) - EMA(26); Signal = EMA(9, MACD)",
        "interpretation": "MACD above Signal indicates positive short-term momentum.",
        "limitations": "Lagging indicator; generates false crossovers in range-bound regimes.",
    },
    "BB": {
        "name": "Bollinger Bands (20, 2σ)",
        "measures": "Volatility envelope placed k standard deviations above and below a 20-day SMA.",
        "formula": "Upper = SMA(20) + k * STD(20); Lower = SMA(20) - k * STD(20)",
        "interpretation": "Band expansion signals rising volatility; contraction (squeeze) signals low volatility.",
        "limitations": "Assumes roughly normal short-term return dispersion; prices can 'walk the band'.",
    },
    "ATR": {
        "name": "Average True Range (ATR 14)",
        "measures": "Average daily price range including overnight gaps.",
        "formula": "TR = max(H-L, |H-PrevC|, |L-PrevC|); ATR = RollingMean(TR, 14)",
        "interpretation": "Higher ATR indicates larger daily price swings (absolute volatility in price units).",
        "limitations": "Price-scale dependent; use ATR/Close (%) when comparing across different stocks.",
    },
    "OBV": {
        "name": "On-Balance Volume (OBV)",
        "measures": "Cumulative volume flow adding volume on up-days and subtracting on down-days.",
        "formula": "OBV_t = OBV_{t-1} + sign(Close_t - Close_{t-1}) * Volume_t",
        "interpretation": "Rising OBV alongside rising price confirms volume participation.",
        "limitations": "Distorted by single large-volume gap days; absolute level is arbitrary.",
    },
    "STOCH": {
        "name": "Stochastic Oscillator (%K 14, %D 3)",
        "measures": "Current close relative to the 14-day High-Low range.",
        "formula": "%K = 100 * (Close - Low_14) / (High_14 - Low_14); %D = SMA(%K, 3)",
        "interpretation": "Values >80 near range highs, <20 near range lows.",
        "limitations": "Prone to false signals in strong directional trends.",
    },
}


def compute_rsi_series(closes: pd.Series, window: int = 14) -> pd.Series:
    """Compute RSI(window) handling zero-loss and zero-gain edge cases safely."""
    delta = closes.diff()
    gain = delta.clip(lower=0.0).rolling(window=window, min_periods=window).mean()
    loss = (-delta.clip(upper=0.0)).rolling(window=window, min_periods=window).mean()

    rsi = pd.Series(np.nan, index=closes.index, dtype=float)
    valid = gain.notna() & loss.notna()
    zero_loss = valid & (loss == 0) & (gain > 0)
    both_zero = valid & (loss == 0) & (gain == 0)
    normal = valid & (loss > 0)

    rsi.loc[zero_loss] = 100.0
    rsi.loc[both_zero] = 50.0
    rs = gain.loc[normal] / loss.loc[normal]
    rsi.loc[normal] = 100.0 - (100.0 / (1.0 + rs))
    return rsi


def compute_all_indicators(
    df: pd.DataFrame,
    sma_short: int = 20,
    sma_long: int = 50,
    rsi_window: int = 14,
    bb_window: int = 20,
    bb_std: float = 2.0,
) -> dict[str, Any]:
    """Compute full technical indicator suite from cleaned OHLCV DataFrame."""
    if df.empty:
        return {"series": [], "latest": {}, "docs": INDICATOR_DOCS}

    work = df.copy()
    closes = work["Close"].astype(float)
    highs = work["High"].astype(float)
    lows = work["Low"].astype(float)
    vols = work["Volume"].astype(float)

    work["SMA_Short"] = closes.rolling(sma_short, min_periods=sma_short).mean()
    work["SMA_Long"] = closes.rolling(sma_long, min_periods=sma_long).mean()
    work["EMA_12"] = closes.ewm(span=12, adjust=False).mean()
    work["EMA_26"] = closes.ewm(span=26, adjust=False).mean()
    work["MACD"] = work["EMA_12"] - work["EMA_26"]
    work["MACD_Signal"] = work["MACD"].ewm(span=9, adjust=False).mean()
    work["MACD_Hist"] = work["MACD"] - work["MACD_Signal"]

    work["RSI"] = compute_rsi_series(closes, window=rsi_window)

    bb_mid = closes.rolling(bb_window, min_periods=bb_window).mean()
    bb_sd = closes.rolling(bb_window, min_periods=bb_window).std(ddof=0)
    work["BB_Mid"] = bb_mid
    work["BB_Upper"] = bb_mid + bb_std * bb_sd
    work["BB_Lower"] = bb_mid - bb_std * bb_sd

    prev_close = closes.shift(1)
    tr = pd.concat(
        [highs - lows, (highs - prev_close).abs(), (lows - prev_close).abs()],
        axis=1,
    ).max(axis=1)
    work["ATR_14"] = tr.rolling(14, min_periods=14).mean()

    direction = np.sign(closes.diff().fillna(0.0))
    work["OBV"] = (direction * vols).cumsum()
    work["ROC_10"] = closes.pct_change(10) * 100.0

    low_14 = lows.rolling(14, min_periods=14).min()
    high_14 = highs.rolling(14, min_periods=14).max()
    denom = (high_14 - low_14).replace(0, np.nan)
    work["Stoch_K"] = (closes - low_14) / denom * 100.0
    work["Stoch_D"] = work["Stoch_K"].rolling(3, min_periods=3).mean()

    daily_ret = closes.pct_change()
    work["Rolling_Vol_21"] = daily_ret.rolling(21, min_periods=21).std() * np.sqrt(252) * 100.0
    work["Rolling_Ret_21"] = (closes / closes.shift(21) - 1.0) * 100.0

    def _r(v: Any, d: int = 2) -> float | None:
        return round(float(v), d) if pd.notna(v) and np.isfinite(v) else None

    series = []
    for idx, row in work.iterrows():
        series.append(
            {
                "date": idx.strftime("%Y-%m-%d"),
                "open": _r(row["Open"]),
                "high": _r(row["High"]),
                "low": _r(row["Low"]),
                "close": _r(row["Close"]),
                "volume": int(row["Volume"]),
                "sma_short": _r(row["SMA_Short"]),
                "sma_long": _r(row["SMA_Long"]),
                "ema_12": _r(row["EMA_12"]),
                "macd": _r(row["MACD"], 3),
                "macd_signal": _r(row["MACD_Signal"], 3),
                "macd_hist": _r(row["MACD_Hist"], 3),
                "rsi": _r(row["RSI"]),
                "bb_upper": _r(row["BB_Upper"]),
                "bb_mid": _r(row["BB_Mid"]),
                "bb_lower": _r(row["BB_Lower"]),
                "atr_14": _r(row["ATR_14"]),
                "obv": int(row["OBV"]) if pd.notna(row["OBV"]) else 0,
                "roc_10": _r(row["ROC_10"]),
                "stoch_k": _r(row["Stoch_K"]),
                "stoch_d": _r(row["Stoch_D"]),
                "rolling_vol_21": _r(row["Rolling_Vol_21"]),
                "rolling_ret_21": _r(row["Rolling_Ret_21"]),
            }
        )

    latest = series[-1] if series else {}
    return {
        "series": series,
        "latest": latest,
        "params": {
            "sma_short": sma_short,
            "sma_long": sma_long,
            "rsi_window": rsi_window,
            "bb_window": bb_window,
            "bb_std": bb_std,
        },
        "docs": INDICATOR_DOCS,
    }
