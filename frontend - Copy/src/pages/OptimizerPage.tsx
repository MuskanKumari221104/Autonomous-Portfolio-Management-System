import React, { useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Cpu, Play } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { api, extractErrorMessage } from '../services/api';
import type { AssetForecast } from '../types';
import { formatCurrency } from '../utils/format';
import { Badge, Button, Card, CardHeader, Input, Select } from '../components/ui/Primitives';

const UNIVERSE_TICKERS = [
  'AAPL', 'MSFT', 'NVDA', 'GOOGL', 'AMZN', 'JPM', 'JNJ', 'SPY', 'QQQ', 'BND', 'TLT', 'LQD', 'GLD', 'VNQ', 'SHY',
];

const STRATEGIES = [
  { value: 'max_sharpe', label: 'Maximum Sharpe Ratio', desc: 'Maximizes excess return per unit of risk' },
  { value: 'min_volatility', label: 'Minimum Volatility', desc: 'Minimizes overall portfolio variance' },
  { value: 'risk_parity', label: 'Risk Parity (ERC)', desc: 'Equalizes risk contribution across assets' },
  { value: 'equal_weight', label: 'Equal Weight (1/N)', desc: 'Uniform benchmark baseline allocation' },
  { value: 'target_return', label: 'Target Return', desc: 'Minimizes risk for a chosen return floor' },
];

interface OptimizationResultPayload {
  strategy: string;
  risk_tolerance: string;
  investment_horizon_years: number;
  budget: number;
  expected_annual_return_pct: number;
  expected_annual_volatility_pct: number;
  sharpe_ratio: number;
  current_metrics: {
    expected_annual_return_pct: number;
    expected_annual_volatility_pct: number;
    sharpe_ratio: number;
  };
  allocations: {
    symbol: string;
    name: string;
    asset_class: string;
    current_weight_pct: number;
    optimized_weight_pct: number;
    recommended_amount: number;
    expected_return_pct: number;
    risk_contribution_pct: number;
  }[];
  explanation: string;
  ml_forecasts: AssetForecast[];
  data_source: string;
}

export function OptimizerPage() {
  const { settings } = useAuth();
  const { showToast } = useToast();
  const cur = settings?.currency || 'USD';

  const [selected, setSelected] = useState<string[]>(['AAPL', 'MSFT', 'NVDA', 'SPY', 'BND', 'GLD', 'SHY']);
  const [budget, setBudget] = useState('100000');
  const [riskTolerance, setRiskTolerance] = useState<'Conservative' | 'Moderate' | 'Growth' | 'Aggressive'>(
    settings?.risk_tolerance || 'Moderate'
  );
  const [horizon, setHorizon] = useState(String(settings?.investment_horizon_years || 7));
  const [strategy, setStrategy] = useState('max_sharpe');
  const [maxWeight, setMaxWeight] = useState('0.30');
  const [targetReturn, setTargetReturn] = useState('0.09');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<OptimizationResultPayload | null>(null);

  const toggleAsset = (sym: string) => {
    setSelected((prev) =>
      prev.includes(sym) ? (prev.length > 2 ? prev.filter((s) => s !== sym) : prev) : [...prev, sym]
    );
  };

  const handleOptimize = async (e: React.FormEvent) => {
    e.preventDefault();
    if (selected.length < 2) {
      showToast('Select at least 2 assets to optimize.', 'error');
      return;
    }
    setLoading(true);
    try {
      const res = await api.post<OptimizationResultPayload>('/optimizer/optimize', {
        symbols: selected,
        budget: Number(budget),
        risk_tolerance: riskTolerance,
        investment_horizon_years: Number(horizon),
        strategy,
        max_asset_weight: Number(maxWeight),
        target_return: strategy === 'target_return' ? Number(targetReturn) : undefined,
      });
      setResult(res.data);
      showToast('Portfolio optimization completed!', 'success');
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white tracking-tight">AI Portfolio Optimizer</h1>
        <p className="text-sm text-slate-400">
          Constrained SLSQP convex/nonlinear optimization paired with chronological ML return forecasts
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Controls Panel */}
        <Card className="p-5 lg:col-span-1">
          <form onSubmit={handleOptimize} className="space-y-4">
            <div>
              <div className="text-xs font-medium text-slate-300 mb-2">
                Select Investment Universe ({selected.length} selected)
              </div>
              <div className="flex flex-wrap gap-1.5">
                {UNIVERSE_TICKERS.map((sym) => {
                  const active = selected.includes(sym);
                  return (
                    <button
                      type="button"
                      key={sym}
                      onClick={() => toggleAsset(sym)}
                      className={`px-2.5 py-1 rounded-lg text-xs font-mono font-medium border transition-all ${
                        active
                          ? 'bg-sky-500/20 border-sky-400/50 text-sky-200'
                          : 'bg-slate-900 border-slate-800 text-slate-400 hover:text-white'
                      }`}
                    >
                      {sym}
                    </button>
                  );
                })}
              </div>
            </div>

            <Input
              label="Investment Budget (USD)"
              type="number"
              min="1000"
              step="500"
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
              required
            />

            <div className="grid grid-cols-2 gap-3">
              <Select
                label="Risk Tolerance"
                value={riskTolerance}
                onChange={(e) => setRiskTolerance(e.target.value as typeof riskTolerance)}
              >
                <option value="Conservative">Conservative</option>
                <option value="Moderate">Moderate</option>
                <option value="Growth">Growth</option>
                <option value="Aggressive">Aggressive</option>
              </Select>
              <Input
                label="Horizon (Years)"
                type="number"
                min="1"
                max="40"
                value={horizon}
                onChange={(e) => setHorizon(e.target.value)}
                required
              />
            </div>

            <Select label="Optimization Strategy" value={strategy} onChange={(e) => setStrategy(e.target.value)}>
              {STRATEGIES.map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </Select>

            <div className="grid grid-cols-2 gap-3">
              <Input
                label="Max Asset Weight (0.1 - 1.0)"
                type="number"
                min="0.1"
                max="1.0"
                step="0.05"
                value={maxWeight}
                onChange={(e) => setMaxWeight(e.target.value)}
                required
              />
              {strategy === 'target_return' && (
                <Input
                  label="Target Return (e.g. 0.09)"
                  type="number"
                  step="0.01"
                  value={targetReturn}
                  onChange={(e) => setTargetReturn(e.target.value)}
                />
              )}
            </div>

            <Button type="submit" className="w-full" size="lg" disabled={loading}>
              <Play className="h-4 w-4" />
              {loading ? 'Running Solver...' : 'Optimize Portfolio'}
            </Button>
          </form>
        </Card>

        {/* Results Panel */}
        <div className="lg:col-span-2 space-y-5">
          {!result ? (
            <Card className="p-12 text-center space-y-3">
              <Cpu className="h-10 w-10 text-sky-400 mx-auto" />
              <h3 className="text-base font-semibold text-white">Ready to Optimize</h3>
              <p className="text-sm text-slate-400 max-w-md mx-auto">
                Configure your asset universe, budget, risk tolerance, and quantitative objective on the left, then click{' '}
                <strong>Optimize Portfolio</strong> to compute optimal weights and compare against your current book.
              </p>
            </Card>
          ) : (
            <>
              {/* Metrics Comparison */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <Card className="p-4">
                  <div className="text-xs text-slate-400">Expected Annual Return</div>
                  <div className="mt-1 text-2xl font-bold font-mono text-emerald-400">
                    {result.expected_annual_return_pct}%
                  </div>
                  <div className="text-xs text-slate-400 font-mono">
                    Current: {result.current_metrics.expected_annual_return_pct}%
                  </div>
                </Card>
                <Card className="p-4">
                  <div className="text-xs text-slate-400">Expected Volatility</div>
                  <div className="mt-1 text-2xl font-bold font-mono text-sky-300">
                    {result.expected_annual_volatility_pct}%
                  </div>
                  <div className="text-xs text-slate-400 font-mono">
                    Current: {result.current_metrics.expected_annual_volatility_pct}%
                  </div>
                </Card>
                <Card className="p-4">
                  <div className="text-xs text-slate-400">Optimized Sharpe Ratio</div>
                  <div className="mt-1 text-2xl font-bold font-mono text-white">{result.sharpe_ratio}</div>
                  <div className="text-xs text-slate-400 font-mono">
                    Current: {result.current_metrics.sharpe_ratio}
                  </div>
                </Card>
              </div>

              <Card className="p-4 border-sky-500/25 bg-sky-950/20">
                <p className="text-xs text-slate-200 leading-relaxed">{result.explanation}</p>
              </Card>

              {/* Before vs After Chart */}
              <Card>
                <CardHeader
                  title="Current vs. Optimized Allocation (%)"
                  subtitle="Side-by-side comparison across selected assets"
                />
                <div className="p-5 h-72">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={result.allocations}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="symbol" stroke="#94a3b8" tick={{ fontSize: 11 }} />
                      <YAxis stroke="#64748b" tick={{ fontSize: 11 }} tickFormatter={(v) => `${v}%`} />
                      <Tooltip
                        contentStyle={{ backgroundColor: '#0b1324', border: '1px solid #334155', borderRadius: '12px' }}
                      />
                      <Legend />
                      <Bar dataKey="current_weight_pct" name="Current %" fill="#64748b" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="optimized_weight_pct" name="Optimized %" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </Card>

              {/* Recommended Allocation Table */}
              <Card className="overflow-hidden">
                <CardHeader title="Recommended Dollar Allocation" subtitle="Subject to sum(w) = 1.0 and non-negativity constraints" />
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-800 bg-slate-900/70 text-slate-400 uppercase">
                      <tr>
                        <th className="px-4 py-3">Asset</th>
                        <th className="px-4 py-3">Class</th>
                        <th className="px-4 py-3 text-right">Current %</th>
                        <th className="px-4 py-3 text-right">Optimized %</th>
                        <th className="px-4 py-3 text-right">Budget Allocation</th>
                        <th className="px-4 py-3 text-right">Risk Share</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70 font-mono">
                      {result.allocations.map((a) => (
                        <tr key={a.symbol} className="hover:bg-slate-800/30">
                          <td className="px-4 py-3 font-sans">
                            <div className="font-semibold text-white">{a.symbol}</div>
                            <div className="text-[11px] text-slate-400">{a.name}</div>
                          </td>
                          <td className="px-4 py-3 font-sans">
                            <Badge tone="slate">{a.asset_class}</Badge>
                          </td>
                          <td className="px-4 py-3 text-right text-slate-400">{a.current_weight_pct}%</td>
                          <td className="px-4 py-3 text-right text-sky-300 font-semibold">{a.optimized_weight_pct}%</td>
                          <td className="px-4 py-3 text-right text-white">{formatCurrency(a.recommended_amount, cur)}</td>
                          <td className="px-4 py-3 text-right text-slate-300">{a.risk_contribution_pct}%</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
