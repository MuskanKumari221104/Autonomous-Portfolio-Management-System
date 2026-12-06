import React, { useCallback, useEffect, useState } from 'react';
import { ArrowLeftRight, Plus } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { api, extractErrorMessage } from '../services/api';
import type { TransactionRecord } from '../types';
import { formatCurrency, formatDateShort } from '../utils/format';
import {
  Badge,
  Button,
  Card,
  CardHeader,
  ErrorBanner,
  Input,
  PageSkeleton,
  Select,
} from '../components/ui/Primitives';

export function TransactionsPage() {
  const { settings } = useAuth();
  const { showToast } = useToast();
  const cur = settings?.currency || 'USD';

  const [transactions, setTransactions] = useState<TransactionRecord[]>([]);
  const [cashBalance, setCashBalance] = useState(0);
  const [filterSymbol, setFilterSymbol] = useState('');
  const [filterType, setFilterType] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // Simulated Order Form
  const [orderSymbol, setOrderSymbol] = useState('AAPL');
  const [orderType, setOrderType] = useState<'BUY' | 'SELL'>('BUY');
  const [orderQty, setOrderQty] = useState('5');
  const [orderPrice, setOrderPrice] = useState('');
  const [orderNotes, setOrderNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const loadTransactions = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const params = new URLSearchParams();
      if (filterSymbol.trim()) params.set('symbol', filterSymbol.trim());
      if (filterType) params.set('transaction_type', filterType);
      const res = await api.get(`/transactions?${params.toString()}`);
      setTransactions(res.data.transactions || []);
      setCashBalance(res.data.cash_balance || 0);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [filterSymbol, filterType]);

  useEffect(() => {
    loadTransactions();
  }, [loadTransactions]);

  const handleSimulatedOrder = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await api.post('/transactions', {
        symbol: orderSymbol.trim().toUpperCase(),
        transaction_type: orderType,
        quantity: Number(orderQty),
        price: orderPrice ? Number(orderPrice) : undefined,
        notes: orderNotes.trim() || undefined,
      });
      showToast(`Executed simulated ${orderType} for ${orderQty} ${orderSymbol.toUpperCase()}.`, 'success');
      setOrderPrice('');
      setOrderNotes('');
      await loadTransactions();
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <PageSkeleton />;
  if (error) return <ErrorBanner message={error} onRetry={loadTransactions} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">Simulated Transaction Ledger</h1>
          <p className="text-sm text-slate-400">
            Simulated paper orders automatically update Portfolio Book holdings &amp; cash balance (no real brokerage connected)
          </p>
        </div>
        <div className="rounded-xl border border-sky-500/30 bg-sky-950/30 px-4 py-2 font-mono text-sm">
          Available Cash: <strong className="text-sky-300">{formatCurrency(cashBalance, cur)}</strong>
        </div>
      </div>

      {/* Simulated Order Execution Ticket */}
      <Card>
        <CardHeader
          title="Execute Simulated Order"
          subtitle="Leave price blank to fill at latest simulated market close"
        />
        <form onSubmit={handleSimulatedOrder} className="p-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 items-end">
          <Input
            label="Symbol"
            value={orderSymbol}
            onChange={(e) => setOrderSymbol(e.target.value)}
            placeholder="AAPL"
            required
          />
          <Select
            label="Side"
            value={orderType}
            onChange={(e) => setOrderType(e.target.value as 'BUY' | 'SELL')}
          >
            <option value="BUY">BUY</option>
            <option value="SELL">SELL</option>
          </Select>
          <Input
            label="Quantity"
            type="number"
            min="0.01"
            step="0.01"
            value={orderQty}
            onChange={(e) => setOrderQty(e.target.value)}
            required
          />
          <Input
            label="Price (Optional)"
            type="number"
            min="0.01"
            step="0.01"
            placeholder="Market"
            value={orderPrice}
            onChange={(e) => setOrderPrice(e.target.value)}
          />
          <Input
            label="Order Notes"
            placeholder="Rebalance"
            value={orderNotes}
            onChange={(e) => setOrderNotes(e.target.value)}
          />
          <Button type="submit" className="h-[38px]" disabled={submitting}>
            <Plus className="h-4 w-4" /> {submitting ? 'Executing...' : 'Submit Order'}
          </Button>
        </form>
      </Card>

      {/* Filter + Table */}
      <Card className="overflow-hidden">
        <CardHeader
          title="Order History"
          subtitle={`${transactions.length} recorded simulated executions`}
          action={
            <div className="flex flex-wrap gap-2">
              <input
                placeholder="Filter symbol..."
                value={filterSymbol}
                onChange={(e) => setFilterSymbol(e.target.value)}
                className="rounded-xl border border-slate-700 bg-[#070d1a] px-3 py-1.5 text-xs text-slate-100"
              />
              <select
                value={filterType}
                onChange={(e) => setFilterType(e.target.value)}
                className="rounded-xl border border-slate-700 bg-[#070d1a] px-3 py-1.5 text-xs text-slate-100"
              >
                <option value="">All Types</option>
                <option value="BUY">BUY</option>
                <option value="SELL">SELL</option>
              </select>
            </div>
          }
        />
        {transactions.length === 0 ? (
          <div className="p-10 text-center text-sm text-slate-400">
            <ArrowLeftRight className="h-8 w-8 text-slate-600 mx-auto mb-2" />
            No transactions match your filter.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 bg-slate-900/70 text-slate-400 uppercase">
                <tr>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Symbol</th>
                  <th className="px-4 py-3 text-right">Quantity</th>
                  <th className="px-4 py-3 text-right">Fill Price</th>
                  <th className="px-4 py-3 text-right">Total Notional</th>
                  <th className="px-4 py-3">Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70 font-mono">
                {transactions.map((t) => (
                  <tr key={t.id} className="hover:bg-slate-800/30">
                    <td className="px-4 py-3 font-sans text-slate-300">{formatDateShort(t.executed_at)}</td>
                    <td className="px-4 py-3 font-sans">
                      <Badge tone={t.transaction_type === 'BUY' ? 'emerald' : 'rose'}>
                        {t.transaction_type}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 font-sans font-semibold text-white">{t.symbol}</td>
                    <td className="px-4 py-3 text-right text-slate-200">{t.quantity}</td>
                    <td className="px-4 py-3 text-right text-slate-200">{formatCurrency(t.price, cur)}</td>
                    <td className="px-4 py-3 text-right font-semibold text-white">
                      {formatCurrency(t.total_amount, cur)}
                    </td>
                    <td className="px-4 py-3 font-sans text-slate-400">{t.notes || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
