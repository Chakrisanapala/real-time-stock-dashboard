const BASE = import.meta.env.VITE_API_BASE_URL || '';

async function req<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${url}`, init);
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try { msg = (await res.json()).detail || msg; } catch { /* ignore */ }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => req<any>('/api/health'),
  universe: (market = 'All') => req<any>(`/api/universe?market=${encodeURIComponent(market)}`),
  overview: (market = 'All', period = '1M') =>
    req<any>(`/api/market/overview?market=${encodeURIComponent(market)}&period=${encodeURIComponent(period)}`),
  stock: (symbol: string, period = '1Y', benchmark = '^GSPC', confidence = 0.95) =>
    req<any>(
      `/api/market/stock/${encodeURIComponent(symbol)}?period=${encodeURIComponent(period)}&benchmark=${encodeURIComponent(benchmark)}&confidence=${confidence}`
    ),
  indicators: (symbol: string, period = '1Y', smaShort = 20, smaLong = 50, rsiWindow = 14) =>
    req<any>(
      `/api/market/indicators/${encodeURIComponent(symbol)}?period=${period}&sma_short=${smaShort}&sma_long=${smaLong}&rsi_window=${rsiWindow}`
    ),
  compare: (symbols: string[], period = '1Y', benchmark = '^GSPC') =>
    req<any>('/api/market/compare', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ symbols, period, benchmark }),
    }),
  portfolios: () => req<any>('/api/portfolios'),
  portfolioDetail: (id: number) => req<any>(`/api/portfolios/${id}`),
  addTransaction: (portfolioId: number, payload: any) =>
    req<any>(`/api/portfolios/${portfolioId}/transactions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  deleteTransaction: (txId: number) => req<any>(`/api/portfolios/transactions/${txId}`, { method: 'DELETE' }),
  optimize: (symbols: string[], period = '3Y', maxWeight = 0.6) =>
    req<any>('/api/optimization/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ symbols, period, max_weight: maxWeight }),
    }),
  backtest: (payload: any) =>
    req<any>('/api/backtesting/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  forecast: (symbol: string, period = '5Y') =>
    req<any>('/api/forecasting/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ symbol, period }),
    }),
  sqlExamples: () => req<any>('/api/sql/examples'),
  sqlExecute: (query: string) =>
    req<any>('/api/sql/execute', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, limit: 500 }),
    }),
  watchlists: () => req<any>('/api/watchlists'),
  upsertWatchlist: (payload: any) =>
    req<any>('/api/watchlists', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  deleteWatchlist: (symbol: string) => req<any>(`/api/watchlists/${encodeURIComponent(symbol)}`, { method: 'DELETE' }),
  evaluateWatchlist: () => req<any>('/api/watchlists/evaluate', { method: 'POST' }),
  insights: (symbol: string, period = '1Y') => req<any>(`/api/reports/insights/${encodeURIComponent(symbol)}?period=${period}`),
  exportUrl: (symbol: string, format: 'csv' | 'excel' | 'json' | 'pdf', period = '1Y') =>
    `${BASE}/api/reports/export/${encodeURIComponent(symbol)}?format=${format}&period=${period}`,
  askAi: (symbol: string, period: string, question: string) =>
    req<any>('/api/ai/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ symbol, period, question }),
    }),
};
