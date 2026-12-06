import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Activity,
  ArrowDownRight,
  ArrowUpRight,
  DollarSign,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import { api, extractErrorMessage } from '../services/api';
import type { DashboardSummary } from '../types';
import { formatCurrency, formatDateShort, formatPct } from '../utils/format';
import { Badge, Button, Card, CardHeader, ErrorBanner, PageSkeleton } from '../components/ui/Primitives';

const ALLOC_COLORS = ['#38bdf8', '#818cf8', '#10b981', '#f59e0b', '#ec4899', '#64748b'];

export function DashboardPage() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [perf, setPerf] = useState<{ date: string; portfolio_value: number; benchmark_value: number }[]>([]);
  const [rangeDays, setRangeDays] = useState(180);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadData = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [sumRes, perfRes] = await Promise.all([
        api.get<DashboardSummary>('/dashboard/summary'),
        api.get(`/dashboard/performance?days=${rangeDays}`),
      ]);
      setSummary(sumRes.data);
      setPerf(perfRes.data.series || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [rangeDays]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  if (loading) return <PageSkeleton />;
  if (error || !summary) return <ErrorBanner message={error || 'Unable to load dashboard.'} onRetry={loadData} />;

  const cur = summary.currency || 'USD';
  const pnlPositive = summary.total_profit_loss >= 0;
  const dayPositive = summary.daily_change_value >= 0;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">{summary.portfolio_name}</h1>
          <p className="text-sm text-slate-400 mt-0.5">
            Real-time portfolio telemetry • Profile: <span className="text-sky-300 font-medium">{summary.risk_tolerance}</span> • Data:{' '}
            <span className="font-mono text-xs text-slate-300">{summary.data_source}</span>
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <Button variant="secondary" size="sm" onClick={loadData}>
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </Button>
          <Link to="/optimizer">
            <Button size="sm">
              <Sparkles className="h-3.5 w-3.5" /> Run AI Optimizer
            </Button>
          </Link>
        </div>
      </div>

      {/* KPI Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4">
        <Card className="p-5">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Total Portfolio Value</span>
            <DollarSign className="h-4 w-4 text-sky-400" />
          </div>
          <div className="mt-2 text-2xl font-bold font-mono tabular-nums text-white">
            {formatCurrency(summary.total_portfolio_value, cur)}
          </div>
          <div className="mt-1 text-xs text-slate-400">
            Cash: <span className="font-mono text-slate-200">{formatCurrency(summary.cash_balance, cur)}</span>
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Total Invested Basis</span>
            <Activity className="h-4 w-4 text-indigo-400" />
          </div>
          <div className="mt-2 text-2xl font-bold font-mono tabular-nums text-white">
            {formatCurrency(summary.total_cost_basis, cur)}
          </div>
          <div className="mt-1 text-xs text-slate-400">
            Market Value: <span className="font-mono text-slate-200">{formatCurrency(summary.total_market_value, cur)}</span>
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Total Profit / Loss</span>
            {pnlPositive ? (
              <ArrowUpRight className="h-4 w-4 text-emerald-400" />
            ) : (
              <ArrowDownRight className="h-4 w-4 text-rose-400" />
            )}
          </div>
          <div
            className={`mt-2 text-2xl font-bold font-mono tabular-nums ${
              pnlPositive ? 'text-emerald-400' : 'text-rose-400'
            }`}
          >
            {formatCurrency(summary.total_profit_loss, cur)}
          </div>
          <div className={`mt-1 text-xs font-mono ${pnlPositive ? 'text-emerald-300' : 'text-rose-300'}`}>
            {formatPct(summary.total_return_pct)} total return
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Daily Portfolio Change</span>
            <TrendingUp className="h-4 w-4 text-sky-400" />
          </div>
          <div
            className={`mt-2 text-2xl font-bold font-mono tabular-nums ${
              dayPositive ? 'text-emerald-400' : 'text-rose-400'
            }`}
          >
            {formatCurrency(summary.daily_change_value, cur)}
          </div>
          <div className={`mt-1 text-xs font-mono ${dayPositive ? 'text-emerald-300' : 'text-rose-300'}`}>
            {formatPct(summary.daily_change_pct)} today
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>ML Risk Score / Sharpe</span>
            <ShieldCheck className="h-4 w-4 text-violet-400" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-bold font-mono tabular-nums text-white">{summary.risk_score}</span>
            <Badge
              tone={
                summary.risk_category === 'Low'
                  ? 'emerald'
                  : summary.risk_category === 'Moderate'
                  ? 'sky'
                  : 'amber'
              }
            >
              {summary.risk_category}
            </Badge>
          </div>
          <div className="mt-1 text-xs text-slate-400">
            Sharpe: <span className="font-mono text-slate-200">{summary.sharpe_ratio}</span> • Vol:{' '}
            <span className="font-mono text-slate-200">{summary.annualized_volatility}%</span>
          </div>
        </Card>
      </div>

      {/* Main Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <Card className="lg:col-span-2">
          <CardHeader
            title={`Portfolio Performance vs ${summary.benchmark}`}
            subtitle="Simulated historical equity curve weighted by current holdings"
            action={
              <div className="flex gap-1.5">
                {[90, 180, 360].map((d) => (
                  <button
                    key={d}
                    onClick={() => setRangeDays(d)}
                    className={`px-2.5 py-1 text-xs rounded-lg font-mono transition-colors ${
                      rangeDays === d
                        ? 'bg-sky-500/20 text-sky-300 border border-sky-500/40'
                        : 'text-slate-400 hover:text-white bg-slate-900'
                    }`}
                  >
                    {d}D
                  </button>
                ))}
              </div>
            }
          />
          <div className="p-5 h-80">
            {perf.length === 0 ? (
              <div className="h-full flex items-center justify-center text-sm text-slate-500">
                Add holdings to visualize historical performance.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={perf}>
                  <defs>
                    <linearGradient id="portGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#38bdf8" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#38bdf8" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="date" stroke="#64748b" tick={{ fontSize: 11 }} minTickGap={28} />
                  <YAxis
                    stroke="#64748b"
                    tick={{ fontSize: 11 }}
                    tickFormatter={(v) => `$${Math.round(v / 1000)}k`}
                    domain={['auto', 'auto']}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0b1324',
                      border: '1px solid #334155',
                      borderRadius: '12px',
                      fontSize: '12px',
                    }}
                    formatter={(value: number) => formatCurrency(value, cur)}
                  />
                  <Area
                    type="monotone"
                    dataKey="portfolio_value"
                    name="Portfolio"
                    stroke="#38bdf8"
                    strokeWidth={2.2}
                    fill="url(#portGrad)"
                  />
                  <Area
                    type="monotone"
                    dataKey="benchmark_value"
                    name={summary.benchmark}
                    stroke="#818cf8"
                    strokeWidth={1.6}
                    strokeDasharray="4 4"
                    fill="none"
                  />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </div>
        </Card>

        <Card>
          <CardHeader title="Asset Allocation" subtitle="Distribution across asset classes" />
          <div className="p-5">
            <div className="h-52">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={summary.asset_allocation}
                    dataKey="value"
                    nameKey="name"
                    innerRadius={52}
                    outerRadius={80}
                    paddingAngle={3}
                  >
                    {summary.asset_allocation.map((_, idx) => (
                      <Cell key={idx} fill={ALLOC_COLORS[idx % ALLOC_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0b1324',
                      border: '1px solid #334155',
                      borderRadius: '12px',
                      fontSize: '12px',
                    }}
                    formatter={(value: number) => formatCurrency(value, cur)}
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>
            <div className="space-y-2 mt-2">
              {summary.asset_allocation.map((item, idx) => (
                <div key={item.name} className="flex items-center justify-between text-xs">
                  <div className="flex items-center gap-2">
                    <span
                      className="h-2.5 w-2.5 rounded-full"
                      style={{ backgroundColor: ALLOC_COLORS[idx % ALLOC_COLORS.length] }}
                    />
                    <span className="text-slate-300">{item.name}</span>
                  </div>
                  <span className="font-mono text-slate-200">{item.percentage.toFixed(1)}%</span>
                </div>
              ))}
            </div>
          </div>
        </Card>
      </div>

      {/* Bottom Row: Top/Underperformers, Recent Transactions, AI Insights */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <Card>
          <CardHeader title="Performance Leaders & Laggards" subtitle="Based on unrealized return %" />
          <div className="p-5 space-y-4">
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400 mb-2">
                Top Performing
              </div>
              <div className="space-y-2">
                {summary.top_performers.map((h) => (
                  <div key={h.id} className="flex items-center justify-between rounded-xl bg-slate-900/70 px-3 py-2">
                    <div>
                      <div className="text-sm font-semibold text-white">{h.symbol}</div>
                      <div className="text-[11px] text-slate-400 truncate max-w-[140px]">{h.name}</div>
                    </div>
                    <div className="text-right font-mono">
                      <div className="text-xs font-semibold text-emerald-400">{formatPct(h.return_pct)}</div>
                      <div className="text-[11px] text-slate-400">{formatCurrency(h.market_value, cur)}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wider text-amber-400 mb-2">
                Lowest Return / Watchlist
              </div>
              <div className="space-y-2">
                {summary.underperformers.map((h) => (
                  <div key={h.id} className="flex items-center justify-between rounded-xl bg-slate-900/70 px-3 py-2">
                    <div>
                      <div className="text-sm font-semibold text-white">{h.symbol}</div>
                      <div className="text-[11px] text-slate-400">{h.asset_class}</div>
                    </div>
                    <div className="text-right font-mono">
                      <div
                        className={`text-xs font-semibold ${
                          h.return_pct >= 0 ? 'text-slate-200' : 'text-rose-400'
                        }`}
                      >
                        {formatPct(h.return_pct)}
                      </div>
                      <div className="text-[11px] text-slate-400">{formatCurrency(h.market_value, cur)}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </Card>

        <Card>
          <CardHeader
            title="Recent Transactions"
            subtitle="Simulated order ledger"
            action={
              <Link to="/transactions" className="text-xs text-sky-400 hover:text-sky-300 font-medium">
                View all
              </Link>
            }
          />
          <div className="p-5 space-y-2.5">
            {summary.recent_transactions.length === 0 ? (
              <p className="text-sm text-slate-500">No simulated transactions yet.</p>
            ) : (
              summary.recent_transactions.map((t) => (
                <div
                  key={t.id}
                  className="flex items-center justify-between rounded-xl border border-slate-800/80 bg-slate-900/60 px-3.5 py-2.5"
                >
                  <div className="flex items-center gap-3">
                    <Badge tone={t.transaction_type === 'BUY' ? 'emerald' : 'rose'}>
                      {t.transaction_type}
                    </Badge>
                    <div>
                      <div className="text-sm font-semibold text-white">{t.symbol}</div>
                      <div className="text-[11px] text-slate-400">{formatDateShort(t.executed_at)}</div>
                    </div>
                  </div>
                  <div className="text-right font-mono">
                    <div className="text-xs text-white">{formatCurrency(t.total_amount, cur)}</div>
                    <div className="text-[11px] text-slate-400">
                      {t.quantity} @ {formatCurrency(t.price, cur)}
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        </Card>

        <Card>
          <CardHeader
            title="AI Portfolio Insights"
            subtitle="Metric-traceable recommendations"
            action={
              <Link to="/recommendations" className="text-xs text-sky-400 hover:text-sky-300 font-medium">
                Explore
              </Link>
            }
          />
          <div className="p-5 space-y-3">
            {summary.ai_insights.map((ins) => (
              <div
                key={ins.id}
                className="rounded-xl border border-slate-800/90 bg-slate-900/70 p-3.5 space-y-1.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-white">{ins.title}</span>
                  <Badge
                    tone={
                      ins.severity === 'high' ? 'rose' : ins.severity === 'medium' ? 'amber' : 'emerald'
                    }
                  >
                    {ins.severity}
                  </Badge>
                </div>
                <p className="text-xs text-slate-400 leading-relaxed">{ins.description}</p>
                <div className="text-[11px] font-mono text-sky-300">
                  {ins.metric_name}: {ins.metric_value}
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
