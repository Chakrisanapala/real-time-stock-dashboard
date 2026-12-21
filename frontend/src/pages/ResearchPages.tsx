import React, { useEffect, useState } from 'react';
import {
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
import { Bell, Bot, Download, Play, Send, Trash2 } from 'lucide-react';
import { Card, ErrorBox, LoadingBox, MetricBox } from '../components/Ui';
import { api } from '../services/api';

export function BacktestingLabPage({ symbol }: { symbol: string }) {
  const [strategy, setStrategy] = useState('sma_crossover');
  const [commBps, setCommBps] = useState(10);
  const [slipBps, setSlipBps] = useState(5);
  const [data, setData] = useState<any>(null);

  const run = () => {
    api.backtest({ symbol, strategy, period: '3Y', initial_capital: 10000, commission_bps: commBps, slippage_bps: slipBps }).then(setData);
  };

  useEffect(() => {
    run();
  }, [symbol, strategy, commBps, slipBps]);

  if (!data) return <LoadingBox />;
  if (!data.available) return <ErrorBox message={data.reason} />;
  const m = data.metrics;

  return (
    <div className="space-y-6">
      <Card title={`Strategy Backtesting Lab (${data.symbol})`} subtitle={`Next-bar execution (t -> t+1) · ${data.date_range}`}>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
          <div>
            <label className="block text-slate-500 mb-1">Strategy</label>
            <select value={strategy} onChange={(e) => setStrategy(e.target.value)} className="w-full rounded border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 px-2.5 py-1.5">
              <option value="sma_crossover">SMA Crossover (20 / 50)</option>
              <option value="rsi_mean_reversion">RSI Mean Reversion (30 / 70)</option>
              <option value="bollinger_reversion">Bollinger Band Reversion</option>
              <option value="momentum">20-Day Momentum</option>
              <option value="buy_and_hold">Buy & Hold</option>
            </select>
          </div>
          <div>
            <label className="block text-slate-500 mb-1">Commission: <strong>{commBps} bps</strong></label>
            <input type="range" min={0} max={50} value={commBps} onChange={(e) => setCommBps(Number(e.target.value))} className="w-full accent-sky-600" />
          </div>
          <div>
            <label className="block text-slate-500 mb-1">Slippage: <strong>{slipBps} bps</strong></label>
            <input type="range" min={0} max={30} value={slipBps} onChange={(e) => setSlipBps(Number(e.target.value))} className="w-full accent-sky-600" />
          </div>
        </div>
      </Card>

      <div className="grid grid-cols-2 sm:grid-cols-5 gap-4">
        <MetricBox label="Strategy Return" value={`${m.total_return_pct}%`} tone={m.total_return_pct >= 0 ? 'pos' : 'neg'} sub={`Buy&Hold: ${m.benchmark_return_pct}%`} />
        <MetricBox label="CAGR" value={`${m.annualized_return_pct}%`} />
        <MetricBox label="Sharpe Ratio" value={String(m.sharpe_ratio ?? 'N/A')} />
        <MetricBox label="Max Drawdown" value={`${m.max_drawdown_pct}%`} tone="neg" />
        <MetricBox label="Trades / Win Rate" value={`${m.trades_count} / ${m.win_rate_pct ?? 'N/A'}%`} sub={`PF: ${m.profit_factor ?? 'N/A'}`} />
      </div>

      <Card title="Strategy vs Buy-and-Hold Equity Curve ($10,000 Initial)">
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data.equity_curve}>
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
              <XAxis dataKey="date" tick={{ fontSize: 10 }} minTickGap={25} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', fontSize: 12 }} />
              <Line type="monotone" dataKey="strategy" name="Strategy ($)" stroke="#0284c7" dot={false} strokeWidth={2} />
              <Line type="monotone" dataKey="benchmark" name="Buy & Hold ($)" stroke="#64748b" dot={false} strokeWidth={1.5} strokeDasharray="4 4" />
            </LineChart>
          </ResponsiveContainer>
        </div>
        <p className="text-[11px] text-slate-500 mt-3">{data.methodology_notes.join(' ')}</p>
      </Card>
    </div>
  );
}

export function ForecastingLabPage({ symbol }: { symbol: string }) {
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    api.forecast(symbol, '5Y').then(setData);
  }, [symbol]);

  if (!data) return <LoadingBox />;
  if (!data.available) return <ErrorBox message={data.reason} />;

  return (
    <div className="space-y-6">
      <div className={`rounded-xl border p-4 text-xs ${data.beats_zero_baseline ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-400' : 'border-amber-500/30 bg-amber-500/10 text-amber-400'}`}>
        <strong>Research Finding:</strong> {data.honest_interpretation}
      </div>

      <Card title={`Next-Day Return Forecasting Leaderboard (${data.symbol})`} subtitle={`Train: ${data.split_info.train} · Val: ${data.split_info.validation} · Test: ${data.split_info.test}`}>
        <table className="w-full text-xs text-left">
          <thead className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
            <tr><th className="py-2">Model</th><th className="py-2 text-right">Val RMSE %</th><th className="py-2 text-right">Test MAE %</th><th className="py-2 text-right">Test RMSE %</th><th className="py-2 text-right">Dir Acc %</th><th className="py-2 text-right">Bal Acc %</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
            {data.leaderboard.map((r: any) => (
              <tr key={r.model}>
                <td className="py-2 font-medium">{r.model}</td>
                <td className="py-2 text-right">{r.val_rmse_pct}%</td>
                <td className="py-2 text-right">{r.test_mae_pct}%</td>
                <td className="py-2 text-right font-semibold">{r.test_rmse_pct}%</td>
                <td className="py-2 text-right">{r.directional_accuracy_pct}%</td>
                <td className="py-2 text-right">{r.balanced_accuracy_pct}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="Random Forest Lagged Feature Importance">
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.feature_importance} layout="vertical" margin={{ left: 25 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="feature" tick={{ fontSize: 11 }} width={95} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', fontSize: 12 }} />
                <Bar dataKey="importance" fill="#0284c7" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card title="Test Window: Actual vs Predicted Daily Returns (%)">
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.test_series}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                <XAxis dataKey="date" tick={{ fontSize: 10 }} minTickGap={15} />
                <YAxis tick={{ fontSize: 11 }} unit="%" />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', fontSize: 12 }} />
                <Line type="monotone" dataKey="actual_ret_pct" name="Actual %" stroke="#94a3b8" dot={false} />
                <Line type="monotone" dataKey="predicted_ret_pct" name="Predicted %" stroke="#0284c7" dot={false} strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>
    </div>
  );
}

export function SqlStudioPage() {
  const [examples, setExamples] = useState<any[]>([]);
  const [query, setQuery] = useState('');
  const [res, setRes] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    api.sqlExamples().then((d) => {
      setExamples(d.queries || []);
      if (d.queries?.length) setQuery(d.queries[0].sql);
    });
  }, []);

  const run = async (sql = query) => {
    setErr(null);
    try {
      setRes(await api.sqlExecute(sql));
    } catch (e: any) {
      setErr(e.message);
    }
  };

  return (
    <Card
      title="DuckDB SQL Analytics Studio"
      subtitle="Sandboxed read-only SQL over assets, historical_prices, portfolios, portfolio_transactions, strategy_runs, forecast_evaluations"
      action={
        <button onClick={() => run()} className="inline-flex items-center gap-1.5 rounded-lg bg-sky-600 text-white px-3 py-1.5 text-xs font-medium cursor-pointer">
          <Play className="h-3.5 w-3.5" /> Run Query
        </button>
      }
    >
      <div className="space-y-4">
        <select onChange={(e) => { const f = examples.find((x) => x.id === e.target.value); if (f) { setQuery(f.sql); run(f.sql); } }} className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 px-3 py-1.5 text-xs">
          {examples.map((q) => <option key={q.id} value={q.id}>{q.title}</option>)}
        </select>
        <textarea rows={7} value={query} onChange={(e) => setQuery(e.target.value)} className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-950 text-slate-100 font-mono text-xs p-3" />
        {err && <ErrorBox message={err} />}
        {res && (
          <div className="overflow-x-auto max-h-80 border border-slate-200 dark:border-slate-800 rounded-lg">
            <div className="px-3 py-1.5 text-[11px] text-slate-500 border-b border-slate-200 dark:border-slate-800">
              {res.row_count} rows in {res.execution_time_ms} ms
            </div>
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-100 dark:bg-slate-800"><tr>{res.columns.map((c: string) => <th key={c} className="py-2 px-3 font-mono">{c}</th>)}</tr></thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {res.rows.map((r: any, i: number) => <tr key={i}>{res.columns.map((c: string) => <td key={c} className="py-1.5 px-3">{String(r[c] ?? '')}</td>)}</tr>)}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </Card>
  );
}

export function WatchlistsPage({ onSelectSymbol }: { onSelectSymbol: (s: string) => void }) {
  const [data, setData] = useState<any>(null);
  const [newSym, setNewSym] = useState('');
  const [high, setHigh] = useState('');
  const [low, setLow] = useState('');

  const evalAll = () => api.evaluateWatchlist().then(setData);
  useEffect(() => { evalAll(); }, []);

  const add = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newSym.trim()) return;
    await api.upsertWatchlist({
      symbol: newSym.trim(),
      target_high: high ? Number(high) : null,
      target_low: low ? Number(low) : null,
    });
    setNewSym(''); setHigh(''); setLow('');
    evalAll();
  };

  return (
    <div className="space-y-6">
      <Card
        title="Watchlist & Threshold Monitoring"
        subtitle={data ? `On-demand evaluation at ${data.evaluated_at} UTC` : 'Evaluating...'}
        action={<button onClick={evalAll} className="inline-flex items-center gap-1 rounded-lg bg-sky-600 text-white px-3 py-1.5 text-xs cursor-pointer"><Bell className="h-3.5 w-3.5" /> Evaluate Now</button>}
      >
        <form onSubmit={add} className="flex flex-wrap gap-2 mb-4 text-xs">
          <input value={newSym} onChange={(e) => setNewSym(e.target.value)} placeholder="Ticker (e.g. TSLA)" className="rounded border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 px-2.5 py-1.5 font-mono" />
          <input type="number" step="0.01" value={high} onChange={(e) => setHigh(e.target.value)} placeholder="Target High" className="w-28 rounded border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 px-2.5 py-1.5" />
          <input type="number" step="0.01" value={low} onChange={(e) => setLow(e.target.value)} placeholder="Target Low" className="w-28 rounded border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 px-2.5 py-1.5" />
          <button type="submit" className="rounded bg-emerald-600 text-white px-3 py-1.5 font-medium cursor-pointer">Save</button>
        </form>

        {data?.triggered_alerts?.length > 0 && (
          <div className="mb-4 space-y-1">
            {data.triggered_alerts.map((a: any, i: number) => (
              <div key={i} className="rounded bg-amber-500/15 border border-amber-500/30 px-3 py-2 text-xs text-amber-400">{a.message}</div>
            ))}
          </div>
        )}

        <table className="w-full text-xs text-left">
          <thead className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
            <tr><th className="py-2">Symbol</th><th className="py-2 text-right">Price</th><th className="py-2 text-right">1D %</th><th className="py-2 text-right">Ann Vol</th><th className="py-2 text-right">Action</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
            {data?.items?.map((it: any) => (
              <tr key={it.symbol}>
                <td className="py-2 font-mono font-semibold text-sky-500 cursor-pointer" onClick={() => onSelectSymbol(it.symbol)}>{it.symbol}</td>
                <td className="py-2 text-right font-mono">{it.price}</td>
                <td className={`py-2 text-right font-mono ${it.change_pct >= 0 ? 'text-emerald-500' : 'text-rose-500'}`}>{it.change_pct}%</td>
                <td className="py-2 text-right">{it.ann_volatility_pct}%</td>
                <td className="py-2 text-right"><button onClick={async () => { await api.deleteWatchlist(it.symbol); evalAll(); }} className="text-rose-500 cursor-pointer"><Trash2 className="h-3.5 w-3.5 inline" /></button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
}

export function ReportsAndAiPage({ symbol, period }: { symbol: string; period: string }) {
  const [insights, setInsights] = useState<any>(null);
  const [q, setQ] = useState('Summarize the risk-return profile and volatility compared to the benchmark.');
  const [aiRes, setAiRes] = useState<any>(null);

  useEffect(() => {
    api.insights(symbol, period).then(setInsights);
  }, [symbol, period]);

  const ask = async (e: React.FormEvent) => {
    e.preventDefault();
    setAiRes(await api.askAi(symbol, period, q));
  };

  return (
    <div className="space-y-6">
      <Card title={`Automated Financial Insights & Report Exports (${symbol})`}>
        {insights?.insights?.map((ins: string, i: number) => (
          <p key={i} className="text-xs text-slate-600 dark:text-slate-300 mb-1.5">• {ins}</p>
        ))}
        <div className="flex flex-wrap gap-2 mt-4">
          {(['csv', 'excel', 'json', 'pdf'] as const).map((fmt) => (
            <a key={fmt} href={api.exportUrl(symbol, fmt, period)} className="inline-flex items-center gap-1.5 rounded-lg bg-sky-600 text-white px-3 py-1.5 text-xs font-medium uppercase">
              <Download className="h-3.5 w-3.5" /> {fmt}
            </a>
          ))}
        </div>
      </Card>

      <Card title="Financial Research Assistant (Optional Gemini / Deterministic Fallback)" subtitle="Uses verified computed metrics only; never fabricates numbers or gives buy/sell advice">
        <form onSubmit={ask} className="flex gap-2 mb-4">
          <input value={q} onChange={(e) => setQ(e.target.value)} className="flex-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 px-3 py-2 text-xs" />
          <button type="submit" className="inline-flex items-center gap-1.5 rounded-lg bg-sky-600 text-white px-4 py-2 text-xs font-medium cursor-pointer">
            <Send className="h-3.5 w-3.5" /> Ask
          </button>
        </form>
        {aiRes && (
          <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-4 text-xs">
            <div className="flex items-center gap-1.5 text-sky-500 font-semibold mb-2">
              <Bot className="h-4 w-4" /> Mode: {aiRes.mode} ({aiRes.model})
            </div>
            <pre className="whitespace-pre-wrap font-sans leading-relaxed">{aiRes.answer}</pre>
          </div>
        )}
      </Card>
    </div>
  );
}
