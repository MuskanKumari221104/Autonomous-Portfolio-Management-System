import React, { useCallback, useEffect, useState } from 'react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Plus, Search, Sparkles } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { api, extractErrorMessage } from '../services/api';
import type { AssetForecast } from '../types';
import { formatCurrency, formatPct } from '../utils/format';
import { Badge, Button, Card, CardHeader, Input, Modal } from '../components/ui/Primitives';

interface MarketAsset {
  symbol: string;
  name: string;
  asset_class: string;
  sector: string;
  risk_tier: string;
  current_price: number;
  daily_change_pct: number;
  monthly_change_pct: number;
  dividend_yield: number;
  market_cap_b: number;
  description: string;
  data_source: string;
}

const COMPARE_COLORS = ['#38bdf8', '#10b981', '#f59e0b', '#ec4899'];

export function MarketSearchPage() {
  const { settings } = useAuth();
  const { showToast } = useToast();
  const cur = settings?.currency || 'USD';

  const [query, setQuery] = useState('');
  const [results, setResults] = useState<MarketAsset[]>([]);
  const [isDemoData, setIsDemoData] = useState(true);
  const [selectedSymbol, setSelectedSymbol] = useState('AAPL');
  const [compareSymbols, setCompareSymbols] = useState<string[]>(['SPY']);
  const [historyData, setHistoryData] = useState<any>(null);
  const [forecast, setForecast] = useState<AssetForecast | null>(null);
  const [loadingSearch, setLoadingSearch] = useState(false);

  // Add to portfolio modal
  const [addTarget, setAddTarget] = useState<MarketAsset | null>(null);
  const [addQty, setAddQty] = useState('10');

  const runSearch = useCallback(async (q: string) => {
    setLoadingSearch(true);
    try {
      const res = await api.get(`/market/search?q=${encodeURIComponent(q)}`);
      setResults(res.data.results || []);
      setIsDemoData(Boolean(res.data.is_demo_data));
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setLoadingSearch(false);
    }
  }, [showToast]);

  const loadSymbolDetail = useCallback(async (sym: string, compare: string[]) => {
    try {
      const cmp = compare.filter((c) => c !== sym).join(',');
      const [hRes, fRes] = await Promise.all([
        api.get(`/market/${sym}/history?days=180&compare=${encodeURIComponent(cmp)}`),
        api.get<AssetForecast>(`/market/${sym}/forecast`),
      ]);
      setHistoryData(hRes.data);
      setForecast(fRes.data);
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  }, [showToast]);

  useEffect(() => {
    runSearch('');
  }, [runSearch]);

  useEffect(() => {
    loadSymbolDetail(selectedSymbol, compareSymbols);
  }, [selectedSymbol, compareSymbols, loadSymbolDetail]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    runSearch(query);
  };

  const toggleCompare = (sym: string) => {
    if (sym === selectedSymbol) return;
    setCompareSymbols((prev) =>
      prev.includes(sym) ? prev.filter((s) => s !== sym) : prev.length < 3 ? [...prev, sym] : prev
    );
  };

  const handleAddToPortfolio = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!addTarget) return;
    try {
      await api.post('/portfolio', {
        symbol: addTarget.symbol,
        quantity: Number(addQty),
        avg_purchase_price: addTarget.current_price,
        notes: 'Added from Market Search',
      });
      showToast(`Added ${addQty} shares of ${addTarget.symbol} to Portfolio Book.`, 'success');
      setAddTarget(null);
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  const chartSeriesKeys = [selectedSymbol, ...compareSymbols.filter((c) => c !== selectedSymbol)];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">Market Search &amp; Asset Comparison</h1>
          <p className="text-sm text-slate-400">
            Explore equities, fixed income, commodities, compare normalized trajectories, and inspect ML forecasts
          </p>
        </div>
        {isDemoData && (
          <Badge tone="amber">Simulated / Demo Market Feed Active (Offline Fallback)</Badge>
        )}
      </div>

      {/* Search Bar */}
      <Card className="p-4">
        <form onSubmit={handleSearchSubmit} className="flex flex-wrap gap-3">
          <div className="flex-1 min-w-[220px]">
            <Input
              placeholder="Search ticker, company, sector, or asset class (e.g. NVDA, Bond, Gold)..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <Button type="submit" disabled={loadingSearch}>
            <Search className="h-4 w-4" /> Search
          </Button>
          {query && (
            <Button
              type="button"
              variant="secondary"
              onClick={() => {
                setQuery('');
                runSearch('');
              }}
            >
              Reset
            </Button>
          )}
        </form>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Search Results List */}
        <Card className="lg:col-span-1 max-h-[680px] overflow-y-auto divide-y divide-slate-800/80">
          {results.length === 0 ? (
            <div className="p-8 text-center text-sm text-slate-400">No matching securities found.</div>
          ) : (
            results.map((item) => {
              const active = item.symbol === selectedSymbol;
              const compared = compareSymbols.includes(item.symbol);
              return (
                <div
                  key={item.symbol}
                  onClick={() => setSelectedSymbol(item.symbol)}
                  className={`p-4 cursor-pointer transition-colors ${
                    active ? 'bg-sky-500/10 border-l-2 border-l-sky-400' : 'hover:bg-slate-800/40'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-white">{item.symbol}</span>
                        <Badge tone="slate">{item.asset_class}</Badge>
                      </div>
                      <div className="text-xs text-slate-400 mt-0.5">{item.name}</div>
                    </div>
                    <div className="text-right font-mono">
                      <div className="text-sm font-semibold text-white">
                        {formatCurrency(item.current_price, cur)}
                      </div>
                      <div
                        className={`text-xs ${
                          item.daily_change_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'
                        }`}
                      >
                        {formatPct(item.daily_change_pct)}
                      </div>
                    </div>
                  </div>
                  <div className="mt-3 flex items-center justify-between gap-2">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        toggleCompare(item.symbol);
                      }}
                      className={`text-[11px] px-2 py-1 rounded-md border ${
                        compared
                          ? 'bg-indigo-500/20 border-indigo-400/40 text-indigo-200'
                          : 'bg-slate-900 border-slate-700 text-slate-400 hover:text-white'
                      }`}
                    >
                      {compared ? 'Comparing' : '+ Compare'}
                    </button>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={(e) => {
                        e.stopPropagation();
                        setAddTarget(item);
                        setAddQty('10');
                      }}
                    >
                      <Plus className="h-3 w-3" /> Add to Portfolio
                    </Button>
                  </div>
                </div>
              );
            })
          )}
        </Card>

        {/* Detail & Comparison Chart */}
        <div className="lg:col-span-2 space-y-5">
          {historyData && (
            <Card>
              <CardHeader
                title={`${historyData.symbol} — ${historyData.name}`}
                subtitle={`${historyData.sector} • ${historyData.asset_class} • Normalized Base 100 Comparison`}
                action={
                  <div className="text-right font-mono">
                    <div className="text-lg font-bold text-white">
                      {formatCurrency(historyData.current_price, cur)}
                    </div>
                    <div
                      className={`text-xs ${
                        historyData.period_change_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'
                      }`}
                    >
                      180D: {formatPct(historyData.period_change_pct)}
                    </div>
                  </div>
                }
              />
              <div className="p-5 space-y-4">
                <p className="text-xs text-slate-300">{historyData.description}</p>
                <div className="h-72">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={historyData.history}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="date" stroke="#64748b" tick={{ fontSize: 11 }} minTickGap={30} />
                      <YAxis stroke="#64748b" tick={{ fontSize: 11 }} domain={['auto', 'auto']} />
                      <Tooltip
                        contentStyle={{ backgroundColor: '#0b1324', border: '1px solid #334155', borderRadius: '12px' }}
                      />
                      <Legend />
                      {chartSeriesKeys.map((sym, idx) => (
                        <Line
                          key={sym}
                          type="monotone"
                          dataKey={sym}
                          stroke={COMPARE_COLORS[idx % COMPARE_COLORS.length]}
                          strokeWidth={idx === 0 ? 2.4 : 1.6}
                          dot={false}
                        />
                      ))}
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </Card>
          )}

          {forecast && (
            <Card className="p-5 space-y-3 border-violet-500/25">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-violet-400" />
                  <h3 className="text-sm font-semibold text-white">
                    ML Forecast for {forecast.symbol} ({forecast.model_used})
                  </h3>
                </div>
                <Badge
                  tone={
                    forecast.trend_indicator === 'Bullish'
                      ? 'emerald'
                      : forecast.trend_indicator === 'Bearish'
                      ? 'rose'
                      : 'slate'
                  }
                >
                  {forecast.trend_indicator}
                </Badge>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 font-mono text-xs">
                <div className="rounded-xl bg-slate-900/70 p-3">
                  <div className="text-slate-400">5D Est. Return</div>
                  <div className="text-base font-semibold text-white mt-0.5">
                    {formatPct(forecast.expected_5d_return_pct)}
                  </div>
                </div>
                <div className="rounded-xl bg-slate-900/70 p-3">
                  <div className="text-slate-400">Annualized Est.</div>
                  <div className="text-base font-semibold text-sky-300 mt-0.5">
                    {formatPct(forecast.expected_annual_return_pct)}
                  </div>
                </div>
                <div className="rounded-xl bg-slate-900/70 p-3">
                  <div className="text-slate-400">Uncertainty (±)</div>
                  <div className="text-base font-semibold text-amber-300 mt-0.5">
                    ±{forecast.forecast_uncertainty_pct}%
                  </div>
                </div>
                <div className="rounded-xl bg-slate-900/70 p-3">
                  <div className="text-slate-400">OOS Dir. Accuracy</div>
                  <div className="text-base font-semibold text-emerald-300 mt-0.5">
                    {forecast.directional_accuracy_pct}%
                  </div>
                </div>
              </div>
              <p className="text-[11px] text-slate-400">{forecast.disclaimer}</p>
            </Card>
          )}
        </div>
      </div>

      {/* Add Modal */}
      <Modal
        open={Boolean(addTarget)}
        onClose={() => setAddTarget(null)}
        title={`Add ${addTarget?.symbol || ''} to Portfolio Book`}
      >
        <form onSubmit={handleAddToPortfolio} className="space-y-4">
          <p className="text-xs text-slate-300">
            Current simulated price: <strong className="font-mono">${addTarget?.current_price}</strong>
          </p>
          <Input
            label="Quantity"
            type="number"
            min="0.01"
            step="0.01"
            value={addQty}
            onChange={(e) => setAddQty(e.target.value)}
            required
          />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setAddTarget(null)}>
              Cancel
            </Button>
            <Button type="submit">Confirm Add</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
