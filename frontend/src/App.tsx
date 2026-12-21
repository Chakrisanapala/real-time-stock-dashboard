import React, { useEffect, useState } from 'react';
import {
  Activity,
  BarChart3,
  Bell,
  Briefcase,
  ChevronLeft,
  ChevronRight,
  Database,
  FileSpreadsheet,
  FlaskConical,
  GitCompare,
  Globe,
  Menu,
  Moon,
  PieChart,
  ShieldAlert,
  Sun,
  TrendingUp,
  X,
} from 'lucide-react';
import { api } from './services/api';
import {
  MarketOverviewPage,
  StockComparisonPage,
  StockIntelligencePage,
  TechnicalLabPage,
} from './pages/MarketPages';
import { OptimizationPage, PortfolioPage, RiskIntelligencePage } from './pages/PortfolioPages';
import {
  BacktestingLabPage,
  ForecastingLabPage,
  ReportsAndAiPage,
  SqlStudioPage,
  WatchlistsPage,
} from './pages/ResearchPages';

type NavId =
  | 'overview'
  | 'stock'
  | 'indicators'
  | 'compare'
  | 'portfolio'
  | 'risk'
  | 'optimize'
  | 'backtest'
  | 'forecast'
  | 'sql'
  | 'watchlist'
  | 'reports';

const NAV_ITEMS: { id: NavId; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { id: 'overview', label: 'Market Overview', icon: Globe },
  { id: 'stock', label: 'Stock Intelligence', icon: Activity },
  { id: 'indicators', label: 'Technical Lab', icon: BarChart3 },
  { id: 'compare', label: 'Stock Comparison', icon: GitCompare },
  { id: 'portfolio', label: 'Portfolio Analytics', icon: Briefcase },
  { id: 'risk', label: 'Risk Intelligence', icon: ShieldAlert },
  { id: 'optimize', label: 'Optimization', icon: PieChart },
  { id: 'backtest', label: 'Backtesting Lab', icon: FlaskConical },
  { id: 'forecast', label: 'Forecasting & ML', icon: TrendingUp },
  { id: 'sql', label: 'SQL Studio', icon: Database },
  { id: 'watchlist', label: 'Watchlists', icon: Bell },
  { id: 'reports', label: 'Reports & AI', icon: FileSpreadsheet },
];

export default function App() {
  const [nav, setNav] = useState<NavId>('overview');
  const [collapsed, setCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [dark, setDark] = useState(true);
  const [symbol, setSymbol] = useState('AAPL');
  const [symInput, setSymInput] = useState('AAPL');
  const [period, setPeriod] = useState('1Y');
  const [assets, setAssets] = useState<any[]>([]);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark);
  }, [dark]);

  useEffect(() => {
    api.universe('All').then((d) => setAssets(d.assets || []));
  }, []);

  const selectAsset = (s: string) => {
    setSymbol(s);
    setSymInput(s);
    setNav('stock');
    setMobileMenuOpen(false);
  };

  return (
    <div className="min-h-screen flex overflow-x-hidden bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      {/* Mobile Backdrop */}
      {mobileMenuOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/50 md:hidden"
          onClick={() => setMobileMenuOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`${collapsed ? 'md:w-16' : 'md:w-60'} ${
          mobileMenuOpen ? 'fixed inset-y-0 left-0 z-40 flex w-60' : 'hidden md:flex'
        } shrink-0 border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 flex-col transition-all`}
      >
        <div className="h-14 px-3 flex items-center justify-between border-b border-slate-200 dark:border-slate-800">
          {(!collapsed || mobileMenuOpen) && (
            <div className="truncate">
              <div className="text-sm font-bold tracking-tight">MarketIQ</div>
              <div className="text-[10px] text-slate-500">Financial Intelligence</div>
            </div>
          )}
          <button onClick={() => setCollapsed((c) => !c)} className="hidden md:inline-flex p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer">
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
          <button onClick={() => setMobileMenuOpen(false)} className="md:hidden p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer" aria-label="Close navigation">
            <X className="h-4 w-4" />
          </button>
        </div>
        <nav className="flex-1 overflow-y-auto py-3 px-2 space-y-0.5">
          {NAV_ITEMS.map((it) => {
            const Icon = it.icon;
            return (
              <button
                key={it.id}
                onClick={() => { setNav(it.id); setMobileMenuOpen(false); }}
                title={collapsed ? it.label : undefined}
                className={`w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-xs font-medium cursor-pointer ${
                  nav === it.id
                    ? 'bg-sky-500/15 text-sky-600 dark:text-sky-400'
                    : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-900'
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                {(!collapsed || mobileMenuOpen) && <span className="truncate">{it.label}</span>}
              </button>
            );
          })}
        </nav>
        <div className="p-3 border-t border-slate-200 dark:border-slate-800">
          <button onClick={() => setDark((d) => !d)} className="w-full flex items-center justify-center gap-2 rounded-lg border border-slate-200 dark:border-slate-800 py-1.5 text-xs cursor-pointer">
            {dark ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
            {(!collapsed || mobileMenuOpen) && <span>{dark ? 'Light Theme' : 'Dark Theme'}</span>}
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 px-3 sm:px-5 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 min-w-0 max-w-full">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className="md:hidden p-1.5 rounded-lg border border-slate-200 dark:border-slate-800 hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer shrink-0"
              aria-label="Open navigation"
            >
              <Menu className="h-4 w-4" />
            </button>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (symInput.trim()) setSymbol(symInput.trim().toUpperCase());
              }}
              className="flex flex-wrap items-center gap-2 min-w-0"
            >
              <select
                value={symbol}
                onChange={(e) => { setSymbol(e.target.value); setSymInput(e.target.value); }}
                className="max-w-[155px] sm:max-w-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 px-2.5 py-1.5 text-xs font-mono truncate"
              >
                {assets.map((a) => (
                  <option key={a.symbol} value={a.symbol}>{a.symbol} — {a.name}</option>
                ))}
              </select>
              <input
                value={symInput}
                onChange={(e) => setSymInput(e.target.value)}
                placeholder="Custom ticker..."
                className="w-24 sm:w-32 rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 px-2.5 py-1.5 text-xs font-mono"
              />
              <button type="submit" className="rounded-lg bg-sky-600 text-white px-3 py-1.5 text-xs font-medium cursor-pointer">
                Load
              </button>
            </form>
          </div>

          <div className="flex flex-wrap items-center gap-1">
            {['1M', '3M', '6M', '1Y', '3Y', '5Y', 'MAX'].map((p) => (
              <button
                key={p}
                onClick={() => setPeriod(p)}
                className={`px-2 py-1 rounded text-[11px] font-mono cursor-pointer ${
                  period === p ? 'bg-sky-600 text-white' : 'text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800'
                }`}
              >
                {p}
              </button>
            ))}
          </div>
        </header>

        <main className="flex-1 p-3 sm:p-5 lg:p-6 overflow-y-auto overflow-x-hidden">
          {nav === 'overview' && <MarketOverviewPage onSelectSymbol={selectAsset} />}
          {nav === 'stock' && <StockIntelligencePage symbol={symbol} period={period} />}
          {nav === 'indicators' && <TechnicalLabPage symbol={symbol} period={period} />}
          {nav === 'compare' && <StockComparisonPage period={period} />}
          {nav === 'portfolio' && <PortfolioPage />}
          {nav === 'risk' && <RiskIntelligencePage symbol={symbol} period={period} />}
          {nav === 'optimize' && <OptimizationPage />}
          {nav === 'backtest' && <BacktestingLabPage symbol={symbol} />}
          {nav === 'forecast' && <ForecastingLabPage symbol={symbol} />}
          {nav === 'sql' && <SqlStudioPage />}
          {nav === 'watchlist' && <WatchlistsPage onSelectSymbol={selectAsset} />}
          {nav === 'reports' && <ReportsAndAiPage symbol={symbol} period={period} />}
        </main>
      </div>
    </div>
  );
}
