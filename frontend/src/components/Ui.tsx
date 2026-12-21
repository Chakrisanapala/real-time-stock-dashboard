import React from 'react';
import { AlertCircle, Info } from 'lucide-react';

export function Card({
  title,
  subtitle,
  action,
  children,
  className = '',
}: {
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section className={`rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-5 ${className}`}>
      <div className="flex flex-wrap items-start justify-between gap-3 mb-4">
        <div>
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">{title}</h2>
          {subtitle && <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">{subtitle}</p>}
        </div>
        {action && <div>{action}</div>}
      </div>
      {children}
    </section>
  );
}

export function MetricBox({
  label,
  value,
  sub,
  tone = 'default',
}: {
  label: string;
  value: string;
  sub?: string;
  tone?: 'default' | 'pos' | 'neg';
}) {
  const clr =
    tone === 'pos'
      ? 'text-emerald-500'
      : tone === 'neg'
      ? 'text-rose-500'
      : 'text-slate-900 dark:text-slate-50';
  return (
    <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-4">
      <div className="text-[11px] font-medium text-slate-500 dark:text-slate-400">{label}</div>
      <div className={`text-xl font-bold mt-1 font-mono ${clr}`}>{value}</div>
      {sub && <div className="text-[11px] text-slate-500 mt-1 truncate">{sub}</div>}
    </div>
  );
}

export function FreshnessBadge({ freshness, timestamp }: { freshness?: string; timestamp?: string }) {
  if (!freshness) return null;
  const isDemo = freshness.includes('demo');
  return (
    <span
      title={timestamp ? `Fetched: ${timestamp}` : undefined}
      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-medium border ${
        isDemo
          ? 'border-amber-500/30 bg-amber-500/10 text-amber-500'
          : 'border-sky-500/30 bg-sky-500/10 text-sky-500'
      }`}
    >
      <Info className="h-3 w-3" />
      {freshness}
    </span>
  );
}

export function ErrorBox({ message }: { message: string }) {
  return (
    <div role="alert" className="flex items-center gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-xs text-rose-500">
      <AlertCircle className="h-4 w-4 shrink-0" />
      <span>{message}</span>
    </div>
  );
}

export function LoadingBox() {
  return (
    <div className="space-y-4 animate-pulse">
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        {[1, 2, 3, 4].map((i) => (
          <div key={i} className="h-24 rounded-xl bg-slate-200 dark:bg-slate-800/60" />
        ))}
      </div>
      <div className="h-72 rounded-xl bg-slate-200 dark:bg-slate-800/60" />
    </div>
  );
}

export function fmtMoney(val: number | null | undefined, currency = 'USD'): string {
  if (val === null || val === undefined || Number.isNaN(val)) return 'N/A';
  const sym = currency === 'INR' ? '₹' : '$';
  return `${val < 0 ? '-' : ''}${sym}${Math.abs(val).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}
