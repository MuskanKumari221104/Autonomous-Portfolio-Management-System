export interface User {
  id: number;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
}

export interface Holding {
  id: number;
  symbol: string;
  name: string;
  asset_class: string;
  sector: string;
  risk_tier: string;
  quantity: number;
  avg_purchase_price: number;
  current_price: number;
  market_value: number;
  cost_basis: number;
  profit_loss: number;
  return_pct: number;
  daily_change_pct: number;
  allocation_pct: number;
  notes?: string | null;
  data_source: string;
}

export interface PortfolioTotals {
  total_market_value: number;
  total_cost_basis: number;
  cash_balance: number;
  total_portfolio_value: number;
  total_profit_loss: number;
  total_return_pct: number;
  daily_change_value: number;
  daily_change_pct: number;
  data_source: string;
}

export interface TransactionRecord {
  id: number;
  symbol: string;
  transaction_type: 'BUY' | 'SELL';
  quantity: number;
  price: number;
  total_amount: number;
  notes?: string | null;
  executed_at: string;
}

export interface AIInsight {
  id: string;
  category: string;
  severity: 'high' | 'medium' | 'low';
  title: string;
  description: string;
  metric_name: string;
  metric_value: string;
  threshold?: string;
  suggested_action: string;
  affected_symbols: string[];
}

export interface AssetForecast {
  symbol: string;
  model_used: string;
  expected_5d_return_pct: number;
  expected_annual_return_pct: number;
  forecast_uncertainty_pct: number;
  trend_indicator: 'Bullish' | 'Neutral' | 'Bearish';
  out_of_sample_rmse_pct: number;
  baseline_ewma_rmse_pct?: number;
  directional_accuracy_pct: number;
  is_estimate: boolean;
  disclaimer: string;
}

export interface DashboardSummary {
  portfolio_name: string;
  currency: string;
  risk_tolerance: string;
  benchmark: string;
  total_market_value: number;
  total_cost_basis: number;
  cash_balance: number;
  total_portfolio_value: number;
  total_profit_loss: number;
  total_return_pct: number;
  daily_change_value: number;
  daily_change_pct: number;
  data_source: string;
  risk_score: number;
  risk_category: string;
  risk_explanation: string;
  sharpe_ratio: number;
  annualized_volatility: number;
  max_drawdown: number;
  asset_allocation: { name: string; value: number; percentage: number }[];
  holdings_count: number;
  top_performers: Holding[];
  underperformers: Holding[];
  recent_transactions: TransactionRecord[];
  ai_insights: AIInsight[];
}

export interface UserSettings {
  email: string;
  full_name: string;
  risk_tolerance: 'Conservative' | 'Moderate' | 'Growth' | 'Aggressive';
  investment_horizon_years: number;
  preferred_benchmark: string;
  currency: 'USD' | 'EUR' | 'GBP' | 'INR';
  theme: 'dark' | 'midnight';
  max_single_asset_weight: number;
  max_volatility_target: number;
}
