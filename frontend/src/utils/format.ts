const CURRENCY_FX: Record<string, { symbol: string; rate: number }> = {
  USD: { symbol: '$', rate: 1 },
  EUR: { symbol: '€', rate: 0.92 },
  GBP: { symbol: '£', rate: 0.79 },
  INR: { symbol: '₹', rate: 84.5 },
};

export function formatCurrency(value: number, currency = 'USD'): string {
  const cfg = CURRENCY_FX[currency] ?? CURRENCY_FX.USD;
  const converted = (value || 0) * cfg.rate;
  const sign = converted < 0 ? '-' : '';
  const abs = Math.abs(converted);
  return `${sign}${cfg.symbol}${abs.toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export function formatPct(value: number, withSign = true): string {
  const val = Number.isFinite(value) ? value : 0;
  const sign = withSign && val > 0 ? '+' : '';
  return `${sign}${val.toFixed(2)}%`;
}

export function formatDateShort(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
}

export function cn(...classes: Array<string | false | null | undefined>): string {
  return classes.filter(Boolean).join(' ');
}
