import React, { useEffect, useState } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Card, ErrorBox, FreshnessBadge, LoadingBox, MetricBox, fmtMoney } from '../components/Ui';
import { api } from '../services/api';

const COLORS = ['#0284c7', '#10b981', '#f59e0b', '#e11d48', '#8b5cf6'];

export function MarketOverviewPage({ onSelectSymbol }: { onSelectSymbol: (s: string) => void }) {
  const [market, setMarket] = useState('All');
  const [period, setPeriod] = useState('1M');
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    setError(null);
    api
      .overview(market, period)
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [market, period]);

  if (loading) return <LoadingBox />;
  if (error) return <ErrorBox message={error} />;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-1.5">
          {['All', 'US', 'India', 'Global'].map((m) => (
            <button
              key={m}
              onClick={() => setMarket(m)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
                market === m ? 'bg-sky-600 text-white' : 'bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800'
              }`}
            >
              {m}
            </button>
          ))}
        </div>
        <div className="flex gap-1.5">
          {['1M', '3M', '6M', '1Y'].map((p) => (
            <button
              key={p}
              onClick={() => setPeriod(p)}
              className={`px-2.5 py-1 rounded-lg text-xs font-mono cursor-pointer ${
                period === p ? 'bg-sky-600 text-white' : 'bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800'
              }`}
            >
              {p}
            </button>
          ))}
        </div>
      </div>

      {/* Indices & Macro */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {data.indices.slice(0, 8).map((idx: any) => (
          <div
            key={idx.symbol}
            onClick={() => onSelectSymbol(idx.symbol)}
            className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-4 cursor-pointer hover:border-sky-500 transition"
          >
            <div className="flex justify-between items-center text-[11px] text-slate-500">
              <span>{idx.name}</span>
              <span className="font-mono">{idx.symbol}</span>
            </div>
            <div className="text-lg font-bold font-mono mt-1">{fmtMoney(idx.price, idx.currency)}</div>
            <div className={`text-xs font-mono mt-1 ${idx.day_change_pct >= 0 ? 'text-emerald-500' : 'text-rose-500'}`}>
              {idx.day_change_pct >= 0 ? '+' : ''}
              {idx.day_change_pct}% (1D) · {idx.period_return_pct >= 0 ? '+' : ''}
              {idx.period_return_pct}% ({period})
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="Sector Performance (Tracked Universe)" subtitle={data.universe_note}>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.sector_performance}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                <XAxis dataKey="sector" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 11 }} unit="%" />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', fontSize: 12 }} />
                <Bar dataKey="avg_return_pct" name="Avg Return %" fill="#0284c7" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          title="Market Breadth & Top Movers"
          subtitle={`Advancers: ${data.breadth.advancers} · Decliners: ${data.breadth.decliners} (of ${data.breadth.total} tracked equities)`}
        >
          <div className="grid grid-cols-2 gap-4 text-xs">
            <div>
              <div className="font-semibold text-emerald-500 mb-2">Top Gainers (1D)</div>
              {data.top_gainers.map((g: any) => (
                <div key={g.symbol} onClick={() => onSelectSymbol(g.symbol)} className="flex justify-between py-1.5 border-b border-slate-100 dark:border-slate-800/60 cursor-pointer hover:text-sky-400">
                  <span className="font-mono font-medium">{g.symbol}</span>
                  <span className="text-emerald-500 font-mono">+{g.day_change_pct}%</span>
                </div>
              ))}
            </div>
            <div>
              <div className="font-semibold text-rose-500 mb-2">Top Losers (1D)</div>
              {data.top_losers.map((l: any) => (
                <div key={l.symbol} onClick={() => onSelectSymbol(l.symbol)} className="flex justify-between py-1.5 border-b border-slate-100 dark:border-slate-800/60 cursor-pointer hover:text-sky-400">
                  <span className="font-mono font-medium">{l.symbol}</span>
                  <span className="text-rose-500 font-mono">{l.day_change_pct}%</span>
                </div>
              ))}
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}

export function StockIntelligencePage({ symbol, period }: { symbol: string; period: string }) {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    setError(null);
    api
      .stock(symbol, period)
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [symbol, period]);

  if (loading) return <LoadingBox />;
  if (error) return <ErrorBox message={error} />;
  if (!data) return null;

  const cur = data.metadata?.currency || 'USD';
  const r = data.risk;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-3">
            <h2 className="text-xl font-bold font-mono">{data.symbol}</h2>
            <FreshnessBadge freshness={data.freshness} timestamp={data.fetched_at_utc} />
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            {data.metadata?.name} · {data.metadata?.exchange} · {data.metadata?.sector}
          </p>
        </div>
        <div className="text-right">
          <div className="text-2xl font-bold font-mono">{fmtMoney(data.quote.price, cur)}</div>
          <div className={`text-xs font-mono ${data.quote.change >= 0 ? 'text-emerald-500' : 'text-rose-500'}`}>
            {data.quote.change >= 0 ? '+' : ''}
            {data.quote.change} ({data.quote.change_pct}%)
          </div>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <MetricBox label="Period Return" value={r.available ? `${r.total_return_pct}%` : 'N/A'} tone={r.total_return_pct >= 0 ? 'pos' : 'neg'} />
        <MetricBox label="Annualized Volatility" value={r.available ? `${r.annualized_volatility_pct}%` : 'N/A'} sub="252 trading days" />
        <MetricBox label="Sharpe Ratio" value={r.available && r.sharpe_ratio !== null ? String(r.sharpe_ratio) : 'N/A'} sub={`Rf = ${r.assumptions?.risk_free_rate_annual_pct}%`} />
        <MetricBox label="Max Drawdown" value={r.available ? `${r.max_drawdown_pct}%` : 'N/A'} tone="neg" sub={`${r.max_drawdown_duration_days}d longest`} />
      </div>

      <Card title="Price Trajectory, Moving Averages & Bollinger Bands" subtitle={`Period High: ${fmtMoney(data.quote.period_high, cur)} · Low: ${fmtMoney(data.quote.period_low, cur)}`}>
        <div className="h-80">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data.series}>
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
              <XAxis dataKey="date" tick={{ fontSize: 10 }} minTickGap={25} />
              <YAxis tick={{ fontSize: 11 }} domain={['auto', 'auto']} />
              <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', fontSize: 12 }} />
              <Area type="monotone" dataKey="bb_upper" name="BB Upper" stroke="#64748b" strokeDasharray="3 3" fill="none" dot={false} />
              <Area type="monotone" dataKey="bb_lower" name="BB Lower" stroke="#64748b" strokeDasharray="3 3" fill="none" dot={false} />
              <Area type="monotone" dataKey="close" name="Close" stroke="#0284c7" fill="#0284c7" fillOpacity={0.12} strokeWidth={2} dot={false} />
              <Line type="monotone" dataKey="sma_short" name="SMA 20" stroke="#10b981" strokeWidth={1.5} dot={false} />
              <Line type="monotone" dataKey="sma_long" name="SMA 50" stroke="#f59e0b" strokeWidth={1.5} dot={false} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </Card>

      {r.available && (
        <Card title="Drawdown History (%)" subtitle="Peak-to-trough decline over selected period">
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={r.drawdown_series}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                <XAxis dataKey="date" tick={{ fontSize: 10 }} minTickGap={25} />
                <YAxis tick={{ fontSize: 11 }} unit="%" />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', fontSize: 12 }} />
                <Area type="monotone" dataKey="drawdown_pct" name="Drawdown %" stroke="#e11d48" fill="#e11d48" fillOpacity={0.2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>
      )}
    </div>
  );
}

export function TechnicalLabPage({ symbol, period }: { symbol: string; period: string }) {
  const [smaShort, setSmaShort] = useState(20);
  const [smaLong, setSmaLong] = useState(50);
  const [rsiWin, setRsiWin] = useState(14);
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    api.indicators(symbol, period, smaShort, smaLong, rsiWin).then(setData);
  }, [symbol, period, smaShort, smaLong, rsiWin]);

  if (!data) return <LoadingBox />;
  const lat = data.latest || {};

  return (
    <div className="space-y-6">
      <Card title={`Technical Indicator Parameters (${data.symbol})`} subtitle="Adjust lookback windows dynamically">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
          <div>
            <label className="text-slate-500">Fast SMA Window: <strong>{smaShort}</strong></label>
            <input type="range" min={5} max={50} value={smaShort} onChange={(e) => setSmaShort(Number(e.target.value))} className="w-full accent-sky-600" />
          </div>
          <div>
            <label className="text-slate-500">Slow SMA Window: <strong>{smaLong}</strong></label>
            <input type="range" min={20} max={200} value={smaLong} onChange={(e) => setSmaLong(Number(e.target.value))} className="w-full accent-sky-600" />
          </div>
          <div>
            <label className="text-slate-500">RSI Window: <strong>{rsiWin}</strong></label>
            <input type="range" min={5} max={30} value={rsiWin} onChange={(e) => setRsiWin(Number(e.target.value))} className="w-full accent-sky-600" />
          </div>
        </div>
      </Card>

      <div className="grid grid-cols-2 sm:grid-cols-5 gap-4">
        <MetricBox label={`RSI (${rsiWin})`} value={String(lat.rsi ?? 'N/A')} />
        <MetricBox label="MACD" value={String(lat.macd ?? 'N/A')} sub={`Signal ${lat.macd_signal ?? 'N/A'}`} />
        <MetricBox label="ATR (14)" value={String(lat.atr_14 ?? 'N/A')} />
        <MetricBox label="Stochastic %K" value={String(lat.stoch_k ?? 'N/A')} sub={`%D ${lat.stoch_d ?? 'N/A'}`} />
        <MetricBox label="21D Rolling Vol" value={lat.rolling_vol_21 ? `${lat.rolling_vol_21}%` : 'N/A'} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="RSI Momentum Oscillator">
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.series}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                <XAxis dataKey="date" tick={{ fontSize: 10 }} minTickGap={25} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', fontSize: 12 }} />
                <Line type="monotone" dataKey="rsi" name="RSI" stroke="#8b5cf6" dot={false} strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="MACD & Signal Line">
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.series}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                <XAxis dataKey="date" tick={{ fontSize: 10 }} minTickGap={25} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', fontSize: 12 }} />
                <Line type="monotone" dataKey="macd" name="MACD" stroke="#0284c7" dot={false} strokeWidth={2} />
                <Line type="monotone" dataKey="macd_signal" name="Signal" stroke="#f59e0b" dot={false} strokeWidth={1.5} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <Card title="Indicator Methodology & Limitations" subtitle="Educational reference — indicators describe historical price action, not guaranteed trade signals">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
          {Object.values(data.docs || {}).map((doc: any) => (
            <div key={doc.name} className="rounded-lg border border-slate-200 dark:border-slate-800 p-3">
              <div className="font-semibold">{doc.name}</div>
              <div className="text-slate-500 mt-1"><strong>Formula:</strong> <span className="font-mono">{doc.formula}</span></div>
              <div className="mt-1">{doc.interpretation}</div>
              <div className="text-slate-500 mt-1"><em>Limitation:</em> {doc.limitations}</div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}

export function StockComparisonPage({ period }: { period: string }) {
  const [input, setInput] = useState('AAPL, MSFT, NVDA, SPY');
  const [data, setData] = useState<any>(null);

  const run = () => {
    const syms = input.split(',').map((s) => s.trim()).filter(Boolean);
    api.compare(syms, period).then(setData);
  };

  useEffect(() => {
    run();
  }, [period]);

  return (
    <div className="space-y-6">
      <Card title="Multi-Asset Comparison (Aligned Trading Dates)">
        <div className="flex gap-2">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            className="flex-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 px-3 py-1.5 text-xs font-mono"
            placeholder="Comma-separated tickers e.g. AAPL, MSFT, NVDA, SPY"
          />
          <button onClick={run} className="rounded-lg bg-sky-600 text-white px-4 py-1.5 text-xs font-medium cursor-pointer">
            Compare
          </button>
        </div>
      </Card>

      {data?.available && (
        <>
          <Card title="Normalized Performance (Base = 100)" subtitle={`Aligned window: ${data.aligned_dates} (${data.trading_days} trading days)`}>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.normalized_series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                  <XAxis dataKey="date" tick={{ fontSize: 10 }} minTickGap={25} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', fontSize: 12 }} />
                  {data.metrics_table.map((m: any, idx: number) => (
                    <Line key={m.symbol} type="monotone" dataKey={m.symbol} stroke={COLORS[idx % COLORS.length]} dot={false} strokeWidth={2} />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card title="Risk-Return Comparison Table">
              <table className="w-full text-xs text-left">
                <thead className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                  <tr>
                    <th className="py-2">Symbol</th>
                    <th className="py-2 text-right">Return</th>
                    <th className="py-2 text-right">Vol</th>
                    <th className="py-2 text-right">Sharpe</th>
                    <th className="py-2 text-right">Max DD</th>
                    <th className="py-2 text-right">Beta</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                  {data.metrics_table.map((m: any) => (
                    <tr key={m.symbol}>
                      <td className="py-2 font-mono font-semibold">{m.symbol}</td>
                      <td className="py-2 text-right">{m.total_return_pct}%</td>
                      <td className="py-2 text-right">{m.annualized_volatility_pct}%</td>
                      <td className="py-2 text-right">{m.sharpe_ratio ?? 'N/A'}</td>
                      <td className="py-2 text-right text-rose-500">{m.max_drawdown_pct}%</td>
                      <td className="py-2 text-right">{m.beta ?? 'N/A'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>

            <Card title="Daily Return Correlation Matrix">
              <table className="w-full text-xs text-center">
                <thead className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                  <tr>
                    <th className="py-2 text-left">Asset</th>
                    {data.correlation_matrix.symbols.map((s: string) => (
                      <th key={s} className="py-2 font-mono">{s}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                  {data.correlation_matrix.matrix.map((row: any) => (
                    <tr key={row.symbol}>
                      <td className="py-2 text-left font-mono font-semibold">{row.symbol}</td>
                      {data.correlation_matrix.symbols.map((col: string) => {
                        const v = row.values[col];
                        return (
                          <td key={col} className="py-2 font-mono" style={{ backgroundColor: `rgba(2, 132, 199, ${Math.max(0.05, Math.abs(v) * 0.45)})` }}>
                            {v.toFixed(2)}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
