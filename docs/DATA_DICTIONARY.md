# MarketIQ Data Dictionary & Database Schema

## 1. SQLite Relational Schema (`data/marketiq.db`)

```mermaid
erDiagram
    assets ||--o{ historical_prices : "has"
    portfolios ||--o{ portfolio_transactions : "contains"
    assets ||--o{ portfolio_transactions : "referenced_by"

    assets {
        TEXT symbol PK
        TEXT name
        TEXT market
        TEXT exchange
        TEXT sector
        TEXT currency
        TEXT asset_type
        TEXT updated_at
    }
    historical_prices {
        TEXT symbol PK,FK
        TEXT trade_date PK
        REAL open
        REAL high
        REAL low
        REAL close
        REAL adj_close
        INTEGER volume
    }
    portfolios {
        INTEGER id PK
        TEXT name UNIQUE
        TEXT benchmark_symbol
        TEXT currency
        TEXT created_at
    }
    portfolio_transactions {
        INTEGER id PK
        INTEGER portfolio_id FK
        TEXT symbol
        TEXT tx_type
        REAL quantity
        REAL price
        TEXT tx_date
        TEXT currency
    }
    watchlists {
        INTEGER id PK
        TEXT symbol UNIQUE
        REAL target_high
        REAL target_low
        REAL max_vol_pct
        TEXT created_at
    }
    watchlist_alerts {
        INTEGER id PK
        TEXT symbol
        TEXT alert_type
        TEXT message
        TEXT evaluated_at
    }
    strategy_runs {
        INTEGER id PK
        TEXT symbol
        TEXT strategy_name
        REAL total_return_pct
        REAL sharpe_ratio
        REAL max_drawdown_pct
        INTEGER trades_count
        TEXT created_at
    }
    forecast_evaluations {
        INTEGER id PK
        TEXT symbol
        TEXT target_name
        TEXT best_model
        REAL mae
        REAL rmse
        REAL directional_accuracy
        TEXT created_at
    }
```

## 2. Data Freshness Labels
Every analytical response explicitly reports its data provenance:
- `delayed_yfinance`: Freshly fetched from Yahoo Finance (`yfinance`) — subject to provider delays and rate limits, not exchange-grade real-time ticks.
- `cached_memory (yfinance delayed)`: Served from the in-memory TTL cache.
- `cached_sqlite`: Served from local SQLite historical cache when upstream is rate-limited or offline.
- `demo_fallback`: Deterministic synthetic OHLCV series used only when network/cache is unavailable and fallback is permitted.
