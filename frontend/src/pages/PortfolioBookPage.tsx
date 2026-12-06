import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Edit3, Eye, Plus, Search, Trash2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { api, extractErrorMessage } from '../services/api';
import type { Holding, PortfolioTotals } from '../types';
import { formatCurrency, formatPct } from '../utils/format';
import {
  Badge,
  Button,
  Card,
  ErrorBanner,
  Input,
  Modal,
  PageSkeleton,
  Select,
} from '../components/ui/Primitives';

export function PortfolioBookPage() {
  const { settings } = useAuth();
  const { showToast } = useToast();
  const cur = settings?.currency || 'USD';

  const [holdings, setHoldings] = useState<Holding[]>([]);
  const [totals, setTotals] = useState<PortfolioTotals | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // Search, filter, sort
  const [search, setSearch] = useState('');
  const [assetClassFilter, setAssetClassFilter] = useState('ALL');
  const [sortBy, setSortBy] = useState<'market_value' | 'profit_loss' | 'return_pct'>('market_value');
  const [sortDesc, setSortDesc] = useState(true);

  // Modals
  const [addOpen, setAddOpen] = useState(false);
  const [editTarget, setEditTarget] = useState<Holding | null>(null);
  const [detailTarget, setDetailTarget] = useState<Holding | null>(null);

  // Form states
  const [formSymbol, setFormSymbol] = useState('AAPL');
  const [formQty, setFormQty] = useState('10');
  const [formPrice, setFormPrice] = useState('190');
  const [formNotes, setFormNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const loadPortfolio = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get('/portfolio');
      setHoldings(res.data.holdings || []);
      setTotals(res.data.totals || null);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadPortfolio();
  }, [loadPortfolio]);

  const assetClasses = useMemo(
    () => ['ALL', ...Array.from(new Set(holdings.map((h) => h.asset_class)))],
    [holdings]
  );

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return holdings
      .filter((h) => {
        if (assetClassFilter !== 'ALL' && h.asset_class !== assetClassFilter) return false;
        if (!q) return true;
        return h.symbol.toLowerCase().includes(q) || h.name.toLowerCase().includes(q);
      })
      .sort((a, b) => {
        const diff = a[sortBy] - b[sortBy];
        return sortDesc ? -diff : diff;
      });
  }, [holdings, search, assetClassFilter, sortBy, sortDesc]);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await api.post('/portfolio', {
        symbol: formSymbol.trim().toUpperCase(),
        quantity: Number(formQty),
        avg_purchase_price: Number(formPrice),
        notes: formNotes.trim() || undefined,
      });
      showToast(`Added ${formSymbol.toUpperCase()} to Portfolio Book.`, 'success');
      setAddOpen(false);
      setFormNotes('');
      await loadPortfolio();
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const openEdit = (h: Holding) => {
    setEditTarget(h);
    setFormQty(String(h.quantity));
    setFormPrice(String(h.avg_purchase_price));
    setFormNotes(h.notes || '');
  };

  const handleEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editTarget) return;
    setSubmitting(true);
    try {
      await api.put(`/portfolio/${editTarget.id}`, {
        quantity: Number(formQty),
        avg_purchase_price: Number(formPrice),
        notes: formNotes.trim(),
      });
      showToast(`Updated ${editTarget.symbol} holding.`, 'success');
      setEditTarget(null);
      await loadPortfolio();
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async (h: Holding) => {
    try {
      await api.delete(`/portfolio/${h.id}`);
      showToast(`Removed ${h.symbol} from portfolio.`, 'info');
      await loadPortfolio();
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  if (loading) return <PageSkeleton />;
  if (error) return <ErrorBanner message={error} onRetry={loadPortfolio} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">Portfolio Book</h1>
          <p className="text-sm text-slate-400">
            Holdings Value:{' '}
            <span className="font-mono text-white">
              {formatCurrency(totals?.total_market_value || 0, cur)}
            </span>{' '}
            • Cash Reserve:{' '}
            <span className="font-mono text-sky-300">
              {formatCurrency(totals?.cash_balance || 0, cur)}
            </span>
          </p>
        </div>
        <Button
          onClick={() => {
            setFormSymbol('NVDA');
            setFormQty('10');
            setFormPrice('125');
            setFormNotes('');
            setAddOpen(true);
          }}
        >
          <Plus className="h-4 w-4" /> Add Asset
        </Button>
      </div>

      {/* Filters Bar */}
      <Card className="p-4">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
          <div className="md:col-span-2 relative">
            <Input
              label="Search Holdings"
              placeholder="Search by ticker or company name..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <Select
            label="Asset Class"
            value={assetClassFilter}
            onChange={(e) => setAssetClassFilter(e.target.value)}
          >
            {assetClasses.map((ac) => (
              <option key={ac} value={ac}>
                {ac === 'ALL' ? 'All Asset Classes' : ac}
              </option>
            ))}
          </Select>
          <div className="flex gap-2">
            <Select
              label="Sort By"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as typeof sortBy)}
              className="flex-1"
            >
              <option value="market_value">Market Value</option>
              <option value="profit_loss">Profit / Loss</option>
              <option value="return_pct">Return %</option>
            </Select>
            <Button
              variant="secondary"
              className="mt-auto h-[38px]"
              onClick={() => setSortDesc((v) => !v)}
              title="Toggle sort direction"
            >
              {sortDesc ? '↓' : '↑'}
            </Button>
          </div>
        </div>
      </Card>

      {/* Holdings Table */}
      <Card className="overflow-hidden">
        {filtered.length === 0 ? (
          <div className="p-10 text-center space-y-2">
            <Search className="h-8 w-8 text-slate-600 mx-auto" />
            <p className="text-sm text-slate-400">No holdings match your current filter.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-800 bg-slate-900/70 text-xs uppercase tracking-wider text-slate-400">
                <tr>
                  <th className="px-4 py-3.5">Asset</th>
                  <th className="px-4 py-3.5">Class</th>
                  <th className="px-4 py-3.5 text-right">Qty</th>
                  <th className="px-4 py-3.5 text-right">Avg Cost</th>
                  <th className="px-4 py-3.5 text-right">Current</th>
                  <th className="px-4 py-3.5 text-right">Market Value</th>
                  <th className="px-4 py-3.5 text-right">P&amp;L</th>
                  <th className="px-4 py-3.5 text-right">Weight</th>
                  <th className="px-4 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {filtered.map((h) => {
                  const pos = h.profit_loss >= 0;
                  return (
                    <tr key={h.id} className="hover:bg-slate-800/30 transition-colors">
                      <td className="px-4 py-3.5">
                        <div className="font-semibold text-white">{h.symbol}</div>
                        <div className="text-xs text-slate-400 truncate max-w-[180px]">{h.name}</div>
                      </td>
                      <td className="px-4 py-3.5">
                        <Badge tone="slate">{h.asset_class}</Badge>
                      </td>
                      <td className="px-4 py-3.5 text-right font-mono tabular-nums">{h.quantity}</td>
                      <td className="px-4 py-3.5 text-right font-mono tabular-nums">
                        {formatCurrency(h.avg_purchase_price, cur)}
                      </td>
                      <td className="px-4 py-3.5 text-right font-mono tabular-nums">
                        <div>{formatCurrency(h.current_price, cur)}</div>
                        <div
                          className={`text-[11px] ${
                            h.daily_change_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'
                          }`}
                        >
                          {formatPct(h.daily_change_pct)}
                        </div>
                      </td>
                      <td className="px-4 py-3.5 text-right font-mono font-semibold tabular-nums text-white">
                        {formatCurrency(h.market_value, cur)}
                      </td>
                      <td
                        className={`px-4 py-3.5 text-right font-mono tabular-nums ${
                          pos ? 'text-emerald-400' : 'text-rose-400'
                        }`}
                      >
                        <div>{formatCurrency(h.profit_loss, cur)}</div>
                        <div className="text-[11px]">{formatPct(h.return_pct)}</div>
                      </td>
                      <td className="px-4 py-3.5 text-right">
                        <div className="font-mono text-xs text-slate-200">{h.allocation_pct.toFixed(1)}%</div>
                        <div className="w-16 ml-auto h-1.5 rounded-full bg-slate-800 mt-1 overflow-hidden">
                          <div
                            className="h-full bg-sky-500 rounded-full"
                            style={{ width: `${Math.min(100, h.allocation_pct)}%` }}
                          />
                        </div>
                      </td>
                      <td className="px-4 py-3.5 text-right">
                        <div className="inline-flex items-center gap-1">
                          <button
                            onClick={() => setDetailTarget(h)}
                            className="p-1.5 rounded-lg text-slate-400 hover:bg-slate-800 hover:text-sky-300"
                            title="View details"
                          >
                            <Eye className="h-4 w-4" />
                          </button>
                          <button
                            onClick={() => openEdit(h)}
                            className="p-1.5 rounded-lg text-slate-400 hover:bg-slate-800 hover:text-amber-300"
                            title="Edit holding"
                          >
                            <Edit3 className="h-4 w-4" />
                          </button>
                          <button
                            onClick={() => handleDelete(h)}
                            className="p-1.5 rounded-lg text-slate-400 hover:bg-slate-800 hover:text-rose-400"
                            title="Delete holding"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Add Modal */}
      <Modal open={addOpen} onClose={() => setAddOpen(false)} title="Add Asset to Portfolio">
        <form onSubmit={handleAdd} className="space-y-4">
          <Input
            label="Ticker Symbol (e.g. AAPL, MSFT, BND, GLD, SPY)"
            value={formSymbol}
            onChange={(e) => setFormSymbol(e.target.value)}
            required
          />
          <div className="grid grid-cols-2 gap-3">
            <Input
              label="Quantity"
              type="number"
              step="0.01"
              min="0.01"
              value={formQty}
              onChange={(e) => setFormQty(e.target.value)}
              required
            />
            <Input
              label="Avg Purchase Price (USD)"
              type="number"
              step="0.01"
              min="0.01"
              value={formPrice}
              onChange={(e) => setFormPrice(e.target.value)}
              required
            />
          </div>
          <Input
            label="Notes (Optional)"
            value={formNotes}
            onChange={(e) => setFormNotes(e.target.value)}
            placeholder="Core growth sleeve"
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setAddOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={submitting}>
              {submitting ? 'Saving...' : 'Add Holding'}
            </Button>
          </div>
        </form>
      </Modal>

      {/* Edit Modal */}
      <Modal
        open={Boolean(editTarget)}
        onClose={() => setEditTarget(null)}
        title={`Edit ${editTarget?.symbol || ''} Holding`}
      >
        <form onSubmit={handleEdit} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <Input
              label="Quantity"
              type="number"
              step="0.01"
              min="0.01"
              value={formQty}
              onChange={(e) => setFormQty(e.target.value)}
              required
            />
            <Input
              label="Avg Purchase Price (USD)"
              type="number"
              step="0.01"
              min="0.01"
              value={formPrice}
              onChange={(e) => setFormPrice(e.target.value)}
              required
            />
          </div>
          <Input
            label="Notes"
            value={formNotes}
            onChange={(e) => setFormNotes(e.target.value)}
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setEditTarget(null)}>
              Cancel
            </Button>
            <Button type="submit" disabled={submitting}>
              {submitting ? 'Updating...' : 'Save Changes'}
            </Button>
          </div>
        </form>
      </Modal>

      {/* Detail Modal */}
      <Modal
        open={Boolean(detailTarget)}
        onClose={() => setDetailTarget(null)}
        title={`${detailTarget?.symbol || ''} — Asset Details`}
      >
        {detailTarget && (
          <div className="space-y-3 text-sm">
            <div className="flex items-center justify-between">
              <span className="text-slate-400">Company / ETF</span>
              <span className="font-semibold text-white">{detailTarget.name}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-400">Sector &amp; Class</span>
              <span className="text-slate-200">
                {detailTarget.sector} ({detailTarget.asset_class})
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-400">Risk Tier</span>
              <Badge tone={detailTarget.risk_tier === 'High' ? 'rose' : detailTarget.risk_tier === 'Low' ? 'emerald' : 'sky'}>
                {detailTarget.risk_tier}
              </Badge>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-400">Cost Basis</span>
              <span className="font-mono">{formatCurrency(detailTarget.cost_basis, cur)}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-400">Market Value</span>
              <span className="font-mono text-white font-semibold">
                {formatCurrency(detailTarget.market_value, cur)}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-400">Unrealized P&amp;L</span>
              <span
                className={`font-mono font-semibold ${
                  detailTarget.profit_loss >= 0 ? 'text-emerald-400' : 'text-rose-400'
                }`}
              >
                {formatCurrency(detailTarget.profit_loss, cur)} ({formatPct(detailTarget.return_pct)})
              </span>
            </div>
            {detailTarget.notes && (
              <div className="rounded-xl bg-slate-900 p-3 text-xs text-slate-300 border border-slate-800">
                Notes: {detailTarget.notes}
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
