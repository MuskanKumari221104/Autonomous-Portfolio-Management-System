import React, { useCallback, useEffect, useState } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AlertTriangle, RefreshCw, ShieldAlert } from 'lucide-react';
import { api, extractErrorMessage } from '../services/api';
import { Badge, Button, Card, CardHeader, ErrorBanner, PageSkeleton } from '../components/ui/Primitives';

interface RiskPayload {
  benchmark: string;
  data_source: string;
  risk_prediction: {
    risk_score: number;
    risk_category: string;
    predicted_30d_volatility_pct: number;
    risk_explanation: string;
  };
  metrics: {
    annualized_return: number;
    annualized_volatility: number;
    sharpe_ratio: number;
    sortino_ratio: number;
    max_drawdown: number;
    var_95: number;
    cvar_95: number;
    var_99: number;
    cvar_99: number;
    beta: number;
    hhi_concentration: number;
    effective_num_assets: number;
    risk_contributions: {
      symbol: string;
      weight_pct: number;
      asset_volatility_pct: number;
      risk_contribution_pct: number;
    }[];
    drawdown_series: { date: string; drawdown_pct: number }[];
  };
}

interface CorrPayload {
  symbols: string[];
  matrix: { symbol: string; correlations: Record<string, number> }[];
  high_correlation_pairs: { asset_a: string; asset_b: string; correlation: number }[];
}

export function RiskAnalyticsPage() {
  const [riskData, setRiskData] = useState<RiskPayload | null>(null);
  const [corrData, setCorrData] = useState<CorrPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadRisk = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [rRes, cRes] = await Promise.all([
        api.get<RiskPayload>('/risk/metrics'),
        api.get<CorrPayload>('/risk/correlation'),
      ]);
      setRiskData(rRes.data);
      setCorrData(cRes.data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadRisk();
  }, [loadRisk]);

  if (loading) return <PageSkeleton />;
  if (error || !riskData) return <ErrorBanner message={error || 'Failed to compute risk metrics.'} onRetry={loadRisk} />;

  const m = riskData.metrics;
  const pred = riskData.risk_prediction;

  const metricCards = [
    {
      label: 'Annualized Volatility',
      value: `${m.annualized_volatility}%`,
      help: 'Standard deviation of daily portfolio returns scaled by sqrt(252).',
    },
    {
      label: 'Sharpe Ratio',
      value: String(m.sharpe_ratio),
      help: 'Excess return over risk-free rate (4.25%) per unit of total volatility.',
    },
    {
      label: 'Sortino Ratio',
      value: String(m.sortino_ratio),
      help: 'Excess return per unit of downside deviation (penalizes only negative returns).',
    },
    {
      label: 'Maximum Drawdown',
      value: `-${m.max_drawdown}%`,
      help: 'Worst peak-to-trough percentage drop over the historical window.',
    },
    {
      label: 'Daily VaR (95%)',
      value: `${m.var_95}%`,
      help: 'Maximum 1-day loss expected with 95% statistical confidence.',
    },
    {
      label: 'Daily CVaR / ES (95%)',
      value: `${m.cvar_95}%`,
      help: 'Expected Shortfall: average daily loss in the worst 5% tail events.',
    },
    {
      label: `Portfolio Beta (${riskData.benchmark})`,
      value: String(m.beta),
      help: 'Sensitivity of portfolio returns to benchmark market movements.',
    },
    {
      label: 'Effective Bets (1/HHI)',
      value: String(m.effective_num_assets),
      help: `Herfindahl concentration index ${m.hhi_concentration}; higher effective bets means stronger diversification.`,
    },
  ];

  const corrColor = (val: number) => {
    if (val >= 0.78) return 'bg-rose-500/35 text-rose-200 border-rose-500/40';
    if (val >= 0.45) return 'bg-amber-500/20 text-amber-200 border-amber-500/30';
    if (val <= -0.1) return 'bg-emerald-500/25 text-emerald-200 border-emerald-500/30';
    return 'bg-sky-500/15 text-sky-200 border-sky-500/20';
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">Quantitative Risk Analytics</h1>
          <p className="text-sm text-slate-400">
            Tail risk, Euler risk attribution, drawdown dynamics, and Model 1 forward risk prediction
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={loadRisk}>
          <RefreshCw className="h-3.5 w-3.5" /> Recalculate
        </Button>
      </div>

      {/* ML Risk Prediction Banner */}
      <Card className="p-5 border-sky-500/25 bg-gradient-to-r from-[#0b1324] to-[#111d38]">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="p-2.5 rounded-xl bg-sky-500/15 border border-sky-500/30">
              <ShieldAlert className="h-5 w-5 text-sky-400" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-base font-semibold text-white">Model 1 — ML Portfolio Risk Score: {pred.risk_score}/100</h3>
                <Badge tone={pred.risk_category === 'Low' ? 'emerald' : pred.risk_category === 'Moderate' ? 'sky' : 'amber'}>
                  {pred.risk_category} Risk
                </Badge>
              </div>
              <p className="text-xs text-slate-300 mt-1 max-w-3xl">{pred.risk_explanation}</p>
            </div>
          </div>
          <div className="text-right font-mono">
            <div className="text-xs text-slate-400">Predicted 30d Vol</div>
            <div className="text-xl font-bold text-sky-300">{pred.predicted_30d_volatility_pct}%</div>
          </div>
        </div>
      </Card>

      {/* Metrics Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {metricCards.map((mc) => (
          <Card key={mc.label} className="p-4 space-y-1.5">
            <div className="text-xs font-medium text-slate-400">{mc.label}</div>
            <div className="text-2xl font-bold font-mono text-white tabular-nums">{mc.value}</div>
            <p className="text-[11px] text-slate-400 leading-snug">{mc.help}</p>
          </Card>
        ))}
      </div>

      {/* Drawdown + Risk Attribution */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card>
          <CardHeader title="Historical Drawdown Curve" subtitle="Underwater equity percentage from rolling peak" />
          <div className="p-5 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={m.drawdown_series}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="date" stroke="#64748b" tick={{ fontSize: 11 }} minTickGap={30} />
                <YAxis stroke="#64748b" tick={{ fontSize: 11 }} tickFormatter={(v) => `${v}%`} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0b1324', border: '1px solid #334155', borderRadius: '12px' }}
                  formatter={(v: number) => [`${v}%`, 'Drawdown']}
                />
                <Area type="monotone" dataKey="drawdown_pct" stroke="#f43f5e" fill="#f43f5e" fillOpacity={0.22} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader
            title="Euler Risk Contribution by Asset"
            subtitle="Percentage of total portfolio variance contributed by each holding"
          />
          <div className="p-5 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={m.risk_contributions}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="symbol" stroke="#94a3b8" tick={{ fontSize: 11 }} />
                <YAxis stroke="#64748b" tick={{ fontSize: 11 }} tickFormatter={(v) => `${v}%`} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0b1324', border: '1px solid #334155', borderRadius: '12px' }}
                />
                <Bar dataKey="weight_pct" name="Capital Weight %" fill="#6366f1" radius={[4, 4, 0, 0]} />
                <Bar dataKey="risk_contribution_pct" name="Risk Share %" fill="#38bdf8" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Correlation Matrix */}
      {corrData && corrData.symbols.length > 0 && (
        <Card>
          <CardHeader
            title="Asset Return Correlation Matrix"
            subtitle="Pairwise Pearson correlation of daily returns (negative values act as crisis hedges)"
            action={
              corrData.high_correlation_pairs.length > 0 && (
                <Badge tone="amber">
                  <AlertTriangle className="h-3 w-3" /> {corrData.high_correlation_pairs.length} high-corr pair(s)
                </Badge>
              )
            }
          />
          <div className="p-5 overflow-x-auto">
            <table className="w-full text-xs font-mono border-separate border-spacing-1">
              <thead>
                <tr>
                  <th className="p-2 text-left text-slate-400">Asset</th>
                  {corrData.symbols.map((s) => (
                    <th key={s} className="p-2 text-center text-slate-300">
                      {s}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {corrData.matrix.map((row) => (
                  <tr key={row.symbol}>
                    <td className="p-2 font-semibold text-white">{row.symbol}</td>
                    {corrData.symbols.map((col) => {
                      const val = row.correlations[col] ?? 0;
                      return (
                        <td key={col} className={`p-2 text-center rounded-lg border ${corrColor(val)}`}>
                          {val.toFixed(2)}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
