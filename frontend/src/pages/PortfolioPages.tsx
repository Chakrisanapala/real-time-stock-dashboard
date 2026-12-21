import React, { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Trash2 } from 'lucide-react';
import { Card, ErrorBox, LoadingBox, MetricBox, fmtMoney } from '../components/Ui';
import { api } from '../services/api';

export function PortfolioPage() {
  const [portfolios, setPortfolios] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState<number>(1);
  const [data, setData] = useState<any>(null);

  const [sym, setSym] = useState('AAPL');
  const [txType, setTxType] = useState<'BUY' | 'SELL'>('BUY');
  const [qty, setQty] = useState(5);
  const [price, setPrice] = useState(190);
  const [txDate, setTxDate] = useState('2024-06-01');

  const load = async (pid = selectedId) => {
    const [pList, detail] = await Promise.all([api.portfolios(), api.portfolioDetail(pid)]);
    setPortfolios(pList.portfolios || []);
    setData(detail);
  };

  useEffect(() => {
    load(selectedId);
  }, [selectedId]);

  const addTx = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.addTransaction(selectedId, { symbol: sym, tx_type: txType, quantity: qty, price, tx_date: txDate, currency: 'USD' });
    await load(selectedId);
  };

  if (!data) return <LoadingBox />;
  const s = data.summary || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <select value={selectedId} onChange={(e) => setSelectedId(Number(e.target.value))} className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5 text-xs font-medium">
          {portfolios.map((p) => <option key={p.id} value={p.id}>{p.name} (Bench: {p.benchmark_symbol})</option>)}
        </select>
        <span className="text-[11px] text-slate-500">Virtual analytical portfolio · Persisted in local SQLite</span>
      </div>

      {data.currency_warning && <ErrorBox message={data.currency_warning} />}

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <MetricBox label="Invested Capital" value={fmtMoney(s.invested_capital)} />
        <MetricBox label="Current Value" value={fmtMoney(s.current_value)} />
        <MetricBox label="Unrealized P&L" value={`${fmtMoney(s.unrealized_pnl)} (${s.unrealized_pnl_pct ?? 0}%)`} tone={(s.unrealized_pnl || 0) >= 0 ? 'pos' : 'neg'} />
        <MetricBox label="HHI Concentration" value={String(s.hhi_concentration ?? 0)} sub={`Top holding: ${s.top_holding_pct ?? 0}%`} />
      </div>

      {data.performance_vs_benchmark?.length > 0 && (
        <Card title="Portfolio Historical Performance vs Benchmark (Base = 100)" subtitle={`Sharpe: ${data.risk?.sharpe_ratio ?? 'N/A'} · Vol: ${data.risk?.annualized_volatility_pct ?? 'N/A'}% · Max DD: ${data.risk?.max_drawdown_pct ?? 'N/A'}%`}>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.performance_vs_benchmark}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                <XAxis dataKey="date" tick={{ fontSize: 10 }} minTickGap={25} />
                <YAxis tick={{ fontSize: 11 }} domain={['auto', 'auto']} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', fontSize: 12 }} />
                <Line type="monotone" dataKey="portfolio" name="Portfolio" stroke="#10b981" dot={false} strokeWidth={2} />
                <Line type="monotone" dataKey="benchmark" name="Benchmark" stroke="#64748b" dot={false} strokeWidth={1.5} strokeDasharray="4 4" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card title="Holdings Breakdown" className="lg:col-span-2">
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                <tr><th className="py-2">Symbol</th><th className="py-2 text-right">Qty</th><th className="py-2 text-right">Avg Cost</th><th className="py-2 text-right">Price</th><th className="py-2 text-right">Value</th><th className="py-2 text-right">Weight</th><th className="py-2 text-right">P&L</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {data.holdings?.map((h: any) => (
                  <tr key={h.symbol}>
                    <td className="py-2 font-mono font-semibold">{h.symbol}</td>
                    <td className="py-2 text-right">{h.quantity}</td>
                    <td className="py-2 text-right">{fmtMoney(h.avg_cost, h.currency)}</td>
                    <td className="py-2 text-right">{fmtMoney(h.latest_price, h.currency)}</td>
                    <td className="py-2 text-right">{fmtMoney(h.market_value, h.currency)}</td>
                    <td className="py-2 text-right">{h.weight_pct}%</td>
                    <td className={`py-2 text-right font-semibold ${h.unrealized_pnl >= 0 ? 'text-emerald-500' : 'text-rose-500'}`}>{h.unrealized_pnl_pct}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card title="Record Transaction">
          <form onSubmit={addTx} className="space-y-3 text-xs">
            <input value={sym} onChange={(e) => setSym(e.target.value)} placeholder="Symbol (e.g. AAPL)" className="w-full rounded border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 px-2.5 py-1.5 font-mono" />
            <div className="grid grid-cols-2 gap-2">
              <select value={txType} onChange={(e) => setTxType(e.target.value as any)} className="rounded border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 px-2 py-1.5">
                <option value="BUY">BUY</option>
                <option value="SELL">SELL</option>
              </select>
              <input type="date" value={txDate} onChange={(e) => setTxDate(e.target.value)} className="rounded border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 px-2 py-1.5" />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <input type="number" step="0.01" min="0.01" value={qty} onChange={(e) => setQty(Number(e.target.value))} placeholder="Qty" className="rounded border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 px-2 py-1.5" />
              <input type="number" step="0.01" min="0.01" value={price} onChange={(e) => setPrice(Number(e.target.value))} placeholder="Price" className="rounded border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 px-2 py-1.5" />
            </div>
            <button type="submit" className="w-full rounded-lg bg-sky-600 text-white py-2 font-medium cursor-pointer">Add Transaction</button>
          </form>

          <div className="mt-4 max-h-40 overflow-y-auto space-y-1 text-[11px]">
            {data.transactions?.map((t: any) => (
              <div key={t.id} className="flex justify-between items-center py-1 border-b border-slate-100 dark:border-slate-800">
                <span>{t.tx_date} · <strong>{t.tx_type}</strong> {t.quantity} {t.symbol} @ {t.price}</span>
                <button onClick={async () => { await api.deleteTransaction(t.id); await load(selectedId); }} className="text-rose-500 cursor-pointer"><Trash2 className="h-3.5 w-3.5" /></button>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}

export function RiskIntelligencePage({ symbol, period }: { symbol: string; period: string }) {
  const [conf, setConf] = useState(0.95);
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    api.stock(symbol, period, '^GSPC', conf).then(setData);
  }, [symbol, period, conf]);

  if (!data?.risk?.available) return <LoadingBox />;
  const r = data.risk;

  return (
    <div className="space-y-6">
      <Card
        title={`Risk Intelligence & Tail-Risk Profile (${data.symbol})`}
        subtitle="Historical & Parametric Value at Risk, Conditional VaR (Expected Shortfall), and Beta"
        action={
          <select value={conf} onChange={(e) => setConf(Number(e.target.value))} className="rounded border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 px-2.5 py-1 text-xs">
            <option value={0.9}>90% Confidence</option>
            <option value={0.95}>95% Confidence</option>
            <option value={0.99}>99% Confidence</option>
          </select>
        }
      >
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          <MetricBox label={`Historical VaR (${(conf * 100).toFixed(0)}%)`} value={`${r.historical_var_pct}%`} tone="neg" sub="Daily tail percentile" />
          <MetricBox label={`Conditional VaR (CVaR)`} value={`${r.cvar_pct}%`} tone="neg" sub="Mean loss beyond VaR" />
          <MetricBox label="Parametric VaR (Gaussian)" value={`${r.parametric_var_pct}%`} tone="neg" />
          <MetricBox label="Sortino Ratio" value={String(r.sortino_ratio ?? 'N/A')} sub={`Beta vs S&P 500: ${r.beta ?? 'N/A'}`} />
        </div>
      </Card>
    </div>
  );
}

export function OptimizationPage() {
  const [symbolsText, setSymbolsText] = useState('AAPL, MSFT, NVDA, JPM, GC=F');
  const [maxW, setMaxW] = useState(0.5);
  const [data, setData] = useState<any>(null);

  const run = () => {
    const syms = symbolsText.split(',').map((s) => s.trim()).filter(Boolean);
    api.optimize(syms, '3Y', maxW).then(setData);
  };

  useEffect(() => {
    run();
  }, []);

  return (
    <div className="space-y-6">
      <Card title="Educational Mean-Variance Portfolio Optimization" subtitle="In-sample (70%) estimation vs Out-of-Sample (30%) evaluation">
        <div className="flex flex-wrap gap-3 items-center">
          <input value={symbolsText} onChange={(e) => setSymbolsText(e.target.value)} className="flex-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 px-3 py-1.5 text-xs font-mono" />
          <label className="text-xs">Max Weight: <strong>{(maxW * 100).toFixed(0)}%</strong></label>
          <input type="range" min={0.25} max={1.0} step={0.05} value={maxW} onChange={(e) => setMaxW(Number(e.target.value))} className="accent-sky-600" />
          <button onClick={run} className="rounded-lg bg-sky-600 text-white px-4 py-1.5 text-xs font-medium cursor-pointer">Optimize</button>
        </div>
      </Card>

      {data?.available && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <Card title="Efficient Frontier (In-Sample 70%)" subtitle={data.split_info.in_sample}>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <ScatterChart>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                  <XAxis type="number" dataKey="volatility_pct" name="Volatility %" unit="%" tick={{ fontSize: 11 }} />
                  <YAxis type="number" dataKey="return_pct" name="Return %" unit="%" tick={{ fontSize: 11 }} />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', fontSize: 12 }} />
                  <Scatter name="Efficient Frontier" data={data.efficient_frontier} fill="#0284c7" />
                </ScatterChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card title="In-Sample vs Out-of-Sample Strategy Comparison" subtitle={`OOS: ${data.split_info.out_of_sample}`}>
            <table className="w-full text-xs text-left mb-3">
              <thead className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                <tr><th className="py-2">Strategy</th><th className="py-2 text-right">IS Sharpe</th><th className="py-2 text-right">OOS Ret</th><th className="py-2 text-right">OOS Vol</th><th className="py-2 text-right">OOS Sharpe</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {data.portfolios.map((p: any) => (
                  <tr key={p.strategy}>
                    <td className="py-2 font-medium">{p.strategy}</td>
                    <td className="py-2 text-right">{p.in_sample_sharpe}</td>
                    <td className="py-2 text-right">{p.oos_return_pct}%</td>
                    <td className="py-2 text-right">{p.oos_vol_pct}%</td>
                    <td className="py-2 text-right font-semibold text-sky-500">{p.oos_sharpe}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="text-[11px] text-slate-500">{data.limitations.join(' ')}</div>
          </Card>
        </div>
      )}
    </div>
  );
}
