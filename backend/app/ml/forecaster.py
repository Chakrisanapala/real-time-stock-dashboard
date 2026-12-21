"""Chronological Financial Return & Direction Forecasting Research Lab (strictly leakage-free)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import balanced_accuracy_score, mean_absolute_error, root_mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from backend.app.data.market_data import fetch_market_history
from backend.app.database.sqlite_store import get_conn, init_db
from backend.app.indicators.technical import compute_rsi_series


def run_return_forecast_research(symbol: str, period_key: str = "5Y") -> dict[str, Any]:
    """Evaluate baseline vs Ridge vs Random Forest on chronological 60/20/20 train/val/test split."""
    res = fetch_market_history(symbol, period_key=period_key)
    df = res.df.copy()
    if len(df) < 120:
        return {"available": False, "reason": "Need at least 120 trading days for chronological 60/20/20 split."}

    closes = df["Close"].astype(float)
    ret = closes.pct_change()
    rsi = compute_rsi_series(closes, 14)
    sma20 = closes.rolling(20).mean()

    feat_df = pd.DataFrame(
        {
            "ret_lag1": ret,
            "ret_lag2": ret.shift(1),
            "ret_lag5": closes.pct_change(5),
            "vol_10": ret.rolling(10).std(),
            "vol_21": ret.rolling(21).std(),
            "rsi_14": rsi,
            "sma_ratio_20": closes / sma20 - 1.0,
            "target_next_ret": ret.shift(-1),
        },
        index=df.index,
    ).dropna()

    if len(feat_df) < 90:
        return {"available": False, "reason": "Insufficient non-null feature rows (<90)."}

    feature_cols = ["ret_lag1", "ret_lag2", "ret_lag5", "vol_10", "vol_21", "rsi_14", "sma_ratio_20"]
    n = len(feat_df)
    tr_end = int(n * 0.60)
    val_end = int(n * 0.80)

    train_df = feat_df.iloc[:tr_end]
    val_df = feat_df.iloc[tr_end:val_end]
    test_df = feat_df.iloc[val_end:]

    X_train, y_train = train_df[feature_cols], train_df["target_next_ret"].values * 100.0
    X_val, y_val = val_df[feature_cols], val_df["target_next_ret"].values * 100.0
    X_test, y_test = test_df[feature_cols], test_df["target_next_ret"].values * 100.0

    # Baselines
    val_preds: dict[str, np.ndarray] = {
        "Zero-Return Baseline": np.zeros_like(y_val),
        "Historical Mean Baseline": np.repeat(float(np.mean(y_train)), len(y_val)),
    }
    test_preds: dict[str, np.ndarray] = {
        "Zero-Return Baseline": np.zeros_like(y_test),
        "Historical Mean Baseline": np.repeat(float(np.mean(np.concatenate([y_train, y_val]))), len(y_test)),
    }

    ridge = Pipeline([("scaler", StandardScaler()), ("reg", Ridge(alpha=10.0))])
    rf = RandomForestRegressor(n_estimators=120, max_depth=5, min_samples_leaf=10, random_state=42, n_jobs=-1)

    ridge.fit(X_train, y_train)
    rf.fit(X_train, y_train)
    val_preds["Ridge Regression"] = ridge.predict(X_val)
    val_preds["Random Forest"] = rf.predict(X_val)

    # Select best on validation RMSE, then refit on train+val for unbiased test evaluation
    best_model_name = min(val_preds, key=lambda k: float(root_mean_squared_error(y_val, val_preds[k])))

    X_tv = pd.concat([X_train, X_val])
    y_tv = np.concatenate([y_train, y_val])
    ridge.fit(X_tv, y_tv)
    rf.fit(X_tv, y_tv)
    test_preds["Ridge Regression"] = ridge.predict(X_test)
    test_preds["Random Forest"] = rf.predict(X_test)

    y_test_dir = (y_test > 0).astype(int)
    leaderboard = []
    for name, preds in test_preds.items():
        p_dir = (preds > 0).astype(int)
        dir_acc = float(np.mean(p_dir == y_test_dir)) * 100.0
        bal_acc = float(balanced_accuracy_score(y_test_dir, p_dir)) * 100.0
        leaderboard.append(
            {
                "model": name,
                "val_rmse_pct": round(float(root_mean_squared_error(y_val, val_preds[name])), 4),
                "test_mae_pct": round(float(mean_absolute_error(y_test, preds)), 4),
                "test_rmse_pct": round(float(root_mean_squared_error(y_test, preds)), 4),
                "directional_accuracy_pct": round(dir_acc, 2),
                "balanced_accuracy_pct": round(bal_acc, 2),
            }
        )
    leaderboard.sort(key=lambda x: x["test_rmse_pct"])

    # Feature importance from RF
    importances = sorted(
        [{"feature": col, "importance": round(float(imp), 4)} for col, imp in zip(feature_cols, rf.feature_importances_)],
        key=lambda x: x["importance"],
        reverse=True,
    )

    best_test_row = next(r for r in leaderboard if r["model"] == best_model_name)
    baseline_rmse = next(r["test_rmse_pct"] for r in leaderboard if r["model"] == "Zero-Return Baseline")
    beats_baseline = best_test_row["test_rmse_pct"] < baseline_rmse

    # Log to SQLite
    init_db()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO forecast_evaluations (symbol, target_name, best_model, mae, rmse, directional_accuracy, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                res.symbol,
                "next_day_return_pct",
                best_model_name,
                best_test_row["test_mae_pct"],
                best_test_row["test_rmse_pct"],
                best_test_row["directional_accuracy_pct"],
                datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )

    # Last 40 test points for chart
    best_p = test_preds[best_model_name]
    series = [
        {"date": idx.strftime("%Y-%m-%d"), "actual_ret_pct": round(float(a), 3), "predicted_ret_pct": round(float(p), 3)}
        for idx, a, p in zip(test_df.index[-40:], y_test[-40:], best_p[-40:])
    ]

    honest_note = (
        f"{best_model_name} achieved lower test RMSE ({best_test_row['test_rmse_pct']}%) than Zero-Return Baseline ({baseline_rmse}%)."
        if beats_baseline
        else f"Honest finding: {best_model_name} ({best_test_row['test_rmse_pct']}% RMSE) did NOT outperform the Zero-Return Baseline ({baseline_rmse}%), reflecting weak daily return predictability (near-random-walk behavior)."
    )

    return {
        "available": True,
        "symbol": res.symbol,
        "freshness": res.freshness,
        "split_info": {
            "train": f"{train_df.index[0].strftime('%Y-%m-%d')} to {train_df.index[-1].strftime('%Y-%m-%d')} ({len(train_df)}d)",
            "validation": f"{val_df.index[0].strftime('%Y-%m-%d')} to {val_df.index[-1].strftime('%Y-%m-%d')} ({len(val_df)}d)",
            "test": f"{test_df.index[0].strftime('%Y-%m-%d')} to {test_df.index[-1].strftime('%Y-%m-%d')} ({len(test_df)}d)",
        },
        "best_val_model": best_model_name,
        "beats_zero_baseline": beats_baseline,
        "honest_interpretation": honest_note,
        "leaderboard": leaderboard,
        "feature_importance": importances,
        "test_series": series,
        "limitations": [
            "Daily equity returns exhibit low signal-to-noise ratio; technical lag features rarely beat random-walk baselines out-of-sample.",
            "Macroeconomic announcements, earnings surprises, and order-book microstructure are unobserved.",
        ],
    }
