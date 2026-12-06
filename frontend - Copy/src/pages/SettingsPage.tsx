import React, { useEffect, useState } from 'react';
import { Save } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { api, extractErrorMessage } from '../services/api';
import type { UserSettings } from '../types';
import { Button, Card, CardHeader, Input, Select } from '../components/ui/Primitives';

export function SettingsPage() {
  const { settings, setSettings } = useAuth();
  const { showToast } = useToast();

  const [fullName, setFullName] = useState(settings?.full_name || '');
  const [riskTolerance, setRiskTolerance] = useState<UserSettings['risk_tolerance']>(
    settings?.risk_tolerance || 'Moderate'
  );
  const [horizon, setHorizon] = useState(String(settings?.investment_horizon_years || 7));
  const [benchmark, setBenchmark] = useState(settings?.preferred_benchmark || 'SPY');
  const [currency, setCurrency] = useState<UserSettings['currency']>(settings?.currency || 'USD');
  const [theme, setTheme] = useState<UserSettings['theme']>(settings?.theme || 'dark');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (settings) {
      setFullName(settings.full_name);
      setRiskTolerance(settings.risk_tolerance);
      setHorizon(String(settings.investment_horizon_years));
      setBenchmark(settings.preferred_benchmark);
      setCurrency(settings.currency);
      setTheme(settings.theme);
    }
  }, [settings]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await api.put<UserSettings>('/settings', {
        full_name: fullName.trim(),
        risk_tolerance: riskTolerance,
        investment_horizon_years: Number(horizon),
        preferred_benchmark: benchmark,
        currency,
        theme,
      });
      setSettings(res.data);
      showToast('Settings saved and risk policy updated.', 'success');
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-2xl font-bold text-white tracking-tight">Settings &amp; Mandate Configuration</h1>
        <p className="text-sm text-slate-400">
          Customize your risk tolerance, investment horizon, benchmark index, display currency, and theme
        </p>
      </div>

      <Card>
        <CardHeader title="Investor Profile & Risk Preferences" />
        <form onSubmit={handleSave} className="p-6 space-y-5">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Input label="Account Email" value={settings?.email || ''} disabled className="opacity-60" />
            <Input
              label="Full Name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              required
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Select
              label="Risk Tolerance Policy"
              value={riskTolerance}
              onChange={(e) => setRiskTolerance(e.target.value as UserSettings['risk_tolerance'])}
            >
              <option value="Conservative">Conservative (Max 35% Equity, 11% Vol)</option>
              <option value="Moderate">Moderate (Max 65% Equity, 18% Vol)</option>
              <option value="Growth">Growth (Max 85% Equity, 24% Vol)</option>
              <option value="Aggressive">Aggressive (Max 95% Equity, 32% Vol)</option>
            </Select>
            <Input
              label="Investment Horizon (Years)"
              type="number"
              min="1"
              max="40"
              value={horizon}
              onChange={(e) => setHorizon(e.target.value)}
              required
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <Select label="Preferred Benchmark" value={benchmark} onChange={(e) => setBenchmark(e.target.value)}>
              <option value="SPY">SPY (S&amp;P 500)</option>
              <option value="QQQ">QQQ (Nasdaq-100)</option>
              <option value="BND">BND (Total Bond)</option>
            </Select>
            <Select
              label="Currency Display"
              value={currency}
              onChange={(e) => setCurrency(e.target.value as UserSettings['currency'])}
            >
              <option value="USD">USD ($)</option>
              <option value="EUR">EUR (€)</option>
              <option value="GBP">GBP (£)</option>
              <option value="INR">INR (₹)</option>
            </Select>
            <Select
              label="UI Theme"
              value={theme}
              onChange={(e) => setTheme(e.target.value as UserSettings['theme'])}
            >
              <option value="dark">Dark Navy</option>
              <option value="midnight">Midnight Charcoal</option>
            </Select>
          </div>

          {settings && (
            <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-4 text-xs text-slate-300 flex flex-wrap gap-6 font-mono">
              <span>Max Single-Asset Cap: {(settings.max_single_asset_weight * 100).toFixed(0)}%</span>
              <span>Target Volatility Ceiling: {(settings.max_volatility_target * 100).toFixed(0)}%</span>
            </div>
          )}

          <div className="flex justify-end">
            <Button type="submit" disabled={saving}>
              <Save className="h-4 w-4" /> {saving ? 'Saving...' : 'Save Preferences'}
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
}
