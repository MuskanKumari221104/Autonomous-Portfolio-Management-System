import React, { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, Info, RefreshCw, Sparkles } from 'lucide-react';
import { api, extractErrorMessage } from '../services/api';
import type { AIInsight, AssetForecast } from '../types';
import { Badge, Button, Card, CardHeader, ErrorBanner, PageSkeleton } from '../components/ui/Primitives';

interface RecPayload {
  risk_tolerance: string;
  policy: {
    name: string;
    max_single_asset_weight: number;
    max_annual_volatility: number;
    max_drawdown_limit: number;
    min_diversification_assets: number;
  };
  recommendations: AIInsight[];
  forecasts: AssetForecast[];
  data_source: string;
}

export function RecommendationsPage() {
  const [data, setData] = useState<RecPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadRecs = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get<RecPayload>('/recommendations');
      setData(res.data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadRecs();
  }, [loadRecs]);

  if (loading) return <PageSkeleton />;
  if (error || !data) return <ErrorBanner message={error || 'Unable to generate recommendations.'} onRetry={loadRecs} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">AI Investment Recommendations</h1>
          <p className="text-sm text-slate-400">
            Every recommendation is traced directly to calculated portfolio metrics under your{' '}
            <span className="text-sky-300 font-medium">{data.risk_tolerance}</span> policy
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={loadRecs}>
          <RefreshCw className="h-3.5 w-3.5" /> Re-Analyze Portfolio
        </Button>
      </div>

      {/* Recommendations List */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {data.recommendations.map((rec) => (
          <Card key={rec.id} className="p-5 flex flex-col justify-between space-y-4">
            <div className="space-y-2.5">
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2">
                  {rec.severity === 'high' ? (
                    <AlertTriangle className="h-4 w-4 text-rose-400 shrink-0" />
                  ) : rec.severity === 'medium' ? (
                    <Info className="h-4 w-4 text-amber-400 shrink-0" />
                  ) : (
                    <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0" />
                  )}
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    {rec.category}
                  </span>
                </div>
                <Badge
                  tone={rec.severity === 'high' ? 'rose' : rec.severity === 'medium' ? 'amber' : 'emerald'}
                >
                  {rec.severity.toUpperCase()}
                </Badge>
              </div>
              <h3 className="text-base font-semibold text-white">{rec.title}</h3>
              <p className="text-xs text-slate-300 leading-relaxed">{rec.description}</p>
            </div>

            <div className="space-y-2.5 pt-2 border-t border-slate-800/80">
              <div className="flex items-center justify-between text-xs font-mono">
                <span className="text-slate-400">{rec.metric_name}</span>
                <span className="text-sky-300 font-semibold">
                  {rec.metric_value} {rec.threshold ? `(Policy: ${rec.threshold})` : ''}
                </span>
              </div>
              <div className="rounded-xl bg-slate-900/80 border border-slate-800 px-3 py-2 text-xs text-slate-200">
                <span className="font-semibold text-sky-300">Action:</span> {rec.suggested_action}
              </div>
              {rec.affected_symbols.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {rec.affected_symbols.map((s) => (
                    <Badge key={s} tone="violet">
                      {s}
                    </Badge>
                  ))}
                </div>
              )}
            </div>
          </Card>
        ))}
      </div>

      {/* Model 2 Chronological Return Forecasts */}
      {data.forecasts.length > 0 && (
        <Card className="overflow-hidden">
          <CardHeader
            title="Model 2 — Chronological Asset Return Forecasts (Estimates Only)"
            subtitle="Trained strictly chronologically (75/25 split, no data leakage). Forecasts represent statistical estimates, never guaranteed returns."
            action={
              <Badge tone="violet">
                <Sparkles className="h-3 w-3" /> ML Time-Series Engine
              </Badge>
            }
          />
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 bg-slate-900/70 text-slate-400 uppercase">
                <tr>
                  <th className="px-4 py-3">Symbol</th>
                  <th className="px-4 py-3">Model</th>
                  <th className="px-4 py-3">Trend</th>
                  <th className="px-4 py-3 text-right">5D Est. Return</th>
                  <th className="px-4 py-3 text-right">Annualized Est.</th>
                  <th className="px-4 py-3 text-right">Uncertainty (±)</th>
                  <th className="px-4 py-3 text-right">OOS RMSE</th>
                  <th className="px-4 py-3 text-right">Dir. Accuracy</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70 font-mono">
                {data.forecasts.map((fc) => (
                  <tr key={fc.symbol} className="hover:bg-slate-800/30">
                    <td className="px-4 py-3 font-sans font-semibold text-white">{fc.symbol}</td>
                    <td className="px-4 py-3 text-slate-300">{fc.model_used}</td>
                    <td className="px-4 py-3 font-sans">
                      <Badge
                        tone={
                          fc.trend_indicator === 'Bullish'
                            ? 'emerald'
                            : fc.trend_indicator === 'Bearish'
                            ? 'rose'
                            : 'slate'
                        }
                      >
                        {fc.trend_indicator}
                      </Badge>
                    </td>
                    <td
                      className={`px-4 py-3 text-right ${
                        fc.expected_5d_return_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'
                      }`}
                    >
                      {fc.expected_5d_return_pct >= 0 ? '+' : ''}
                      {fc.expected_5d_return_pct}%
                    </td>
                    <td
                      className={`px-4 py-3 text-right ${
                        fc.expected_annual_return_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'
                      }`}
                    >
                      {fc.expected_annual_return_pct >= 0 ? '+' : ''}
                      {fc.expected_annual_return_pct}%
                    </td>
                    <td className="px-4 py-3 text-right text-amber-300">±{fc.forecast_uncertainty_pct}%</td>
                    <td className="px-4 py-3 text-right text-slate-300">{fc.out_of_sample_rmse_pct}%</td>
                    <td className="px-4 py-3 text-right text-sky-300">{fc.directional_accuracy_pct}%</td>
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
