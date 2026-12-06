"""Quantitative risk analytics, drawdown, VaR/CVaR, correlation, and Euler risk attribution."""

from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from apms.config import DEFAULT_RISK_FREE_RATE, TRADING_DAYS_PER_YEAR


def compute_returns(prices_df: pd.DataFrame) -> pd.DataFrame:
    """Compute clean daily simple returns from price DataFrame."""
    rets = prices_df.pct_change().dropna(how="all").fillna(0.0)
    return rets


def compute_portfolio_series(
    prices_df: pd.DataFrame,
    weights: Dict[str, float],
) -> pd.Series:
    """Compute daily portfolio simple returns from asset weights."""
    if prices_df.empty or not weights:
        return pd.Series(dtype=float)

    rets = compute_returns(prices_df)
    aligned_weights = np.array([float(weights.get(col, 0.0)) for col in rets.columns], dtype=float)
    total_w = aligned_weights.sum()
    if total_w > 0:
        aligned_weights = aligned_weights / total_w
    port_rets = pd.Series(rets.values @ aligned_weights, index=rets.index, name="portfolio")
    return port_rets


def compute_drawdown_series(returns: pd.Series) -> pd.Series:
    """Compute cumulative drawdown series (non-positive values, e.g. -0.15 for -15%)."""
    if returns.empty:
        return pd.Series(dtype=float)
    wealth = (1.0 + returns).cumprod()
    running_max = wealth.cummax()
    dd = (wealth / running_max) - 1.0
    return dd


def compute_risk_metrics(
    prices_df: pd.DataFrame,
    weights: Dict[str, float],
    benchmark_symbol: str = "SPY",
    risk_free_rate: float = DEFAULT_RISK_FREE_RATE,
) -> dict:
    """
    Compute comprehensive risk and performance metrics for a weighted portfolio.

    All annualized metrics assume 252 trading days/year.
    """
    symbols = [s for s in prices_df.columns if weights.get(s, 0.0) > 0]
    if not symbols or prices_df.empty:
        return {
            "annualized_return": 0.0,
            "annualized_volatility": 0.0,
            "sharpe_ratio": 0.0,
            "sortino_ratio": 0.0,
            "max_drawdown": 0.0,
            "var_95": 0.0,
            "cvar_95": 0.0,
            "var_99": 0.0,
            "cvar_99": 0.0,
            "beta": 0.0,
            "hhi_concentration": 0.0,
            "effective_num_assets": 0.0,
            "risk_contributions": [],
            "drawdown_series": [],
            "performance_series": [],
        }

    sub_prices = prices_df[symbols]
    sub_weights = {s: float(weights[s]) for s in symbols}
    w_sum = sum(sub_weights.values())
    norm_weights = {s: v / w_sum for s, v in sub_weights.items()} if w_sum > 0 else sub_weights

    port_rets = compute_portfolio_series(sub_prices, norm_weights)
    n_days = max(len(port_rets), 1)

    # Annualized arithmetic & geometric return
    mean_daily = float(port_rets.mean())
    annualized_return = mean_daily * TRADING_DAYS_PER_YEAR
    daily_std = float(port_rets.std(ddof=1)) if n_days > 1 else 0.0
    annualized_vol = daily_std * np.sqrt(TRADING_DAYS_PER_YEAR)

    # Sharpe ratio
    sharpe = (annualized_return - risk_free_rate) / annualized_vol if annualized_vol > 1e-8 else 0.0

    # Sortino ratio (downside deviation below daily risk-free rate)
    rf_daily = risk_free_rate / TRADING_DAYS_PER_YEAR
    downside_diff = np.minimum(port_rets.values - rf_daily, 0.0)
    downside_dev_daily = float(np.sqrt(np.mean(downside_diff ** 2)))
    downside_dev_annual = downside_dev_daily * np.sqrt(TRADING_DAYS_PER_YEAR)
    sortino = (
        (annualized_return - risk_free_rate) / downside_dev_annual
        if downside_dev_annual > 1e-8
        else 0.0
    )

    # Max drawdown
    dd_series = compute_drawdown_series(port_rets)
    max_dd = float(dd_series.min()) if not dd_series.empty else 0.0

    # Historical Value at Risk (positive magnitude representing loss at confidence level)
    q05 = float(np.percentile(port_rets.values, 5))
    q01 = float(np.percentile(port_rets.values, 1))
    var_95 = max(0.0, -q05)
    var_99 = max(0.0, -q01)

    tail_95 = port_rets.values[port_rets.values <= q05]
    tail_99 = port_rets.values[port_rets.values <= q01]
    cvar_95 = max(0.0, -float(tail_95.mean())) if len(tail_95) > 0 else var_95
    cvar_99 = max(0.0, -float(tail_99.mean())) if len(tail_99) > 0 else var_99

    # Beta vs benchmark
    beta = 1.0
    if benchmark_symbol in prices_df.columns:
        bench_rets = prices_df[benchmark_symbol].pct_change().dropna().reindex(port_rets.index).fillna(0.0)
        bench_var = float(np.var(bench_rets.values, ddof=1)) if len(bench_rets) > 1 else 0.0
        if bench_var > 1e-10:
            cov_pb = float(np.cov(port_rets.values, bench_rets.values, ddof=1)[0, 1])
            beta = cov_pb / bench_var
    else:
        bench_rets = pd.Series(0.0, index=port_rets.index)

    # Concentration metrics
    w_vec = np.array([norm_weights[s] for s in symbols], dtype=float)
    hhi = float(np.sum(w_vec ** 2))
    eff_n = (1.0 / hhi) if hhi > 1e-8 else 0.0

    # Euler Risk Contribution by asset
    asset_rets = compute_returns(sub_prices)
    cov_annual = asset_rets.cov().values * TRADING_DAYS_PER_YEAR
    port_var = float(w_vec.T @ cov_annual @ w_vec)
    port_sigma = np.sqrt(max(port_var, 1e-12))
    marginal_contrib = (cov_annual @ w_vec) / port_sigma
    abs_contrib = w_vec * marginal_contrib
    total_abs = float(abs_contrib.sum()) if abs_contrib.sum() > 1e-12 else 1.0

    risk_contributions = []
    for idx, sym in enumerate(symbols):
        asset_vol = float(np.sqrt(max(cov_annual[idx, idx], 0.0)))
        risk_contributions.append(
            {
                "symbol": sym,
                "weight_pct": round(float(w_vec[idx]) * 100.0, 2),
                "asset_volatility_pct": round(asset_vol * 100.0, 2),
                "marginal_risk_pct": round(float(marginal_contrib[idx]) * 100.0, 2),
                "risk_contribution_pct": round(float(abs_contrib[idx] / total_abs) * 100.0, 2),
            }
        )
    risk_contributions.sort(key=lambda x: x["risk_contribution_pct"], reverse=True)

    # Sample down time series to ~120 points for crisp charting
    port_wealth = (1.0 + port_rets).cumprod() * 100.0
    bench_wealth = (1.0 + bench_rets).cumprod() * 100.0
    step = max(1, len(port_wealth) // 120)
    sampled_idx = list(range(0, len(port_wealth), step))
    if (len(port_wealth) - 1) not in sampled_idx:
        sampled_idx.append(len(port_wealth) - 1)

    drawdown_points = []
    perf_points = []
    for i in sampled_idx:
        dt_str = port_wealth.index[i].strftime("%Y-%m-%d")
        drawdown_points.append(
            {
                "date": dt_str,
                "drawdown_pct": round(float(dd_series.iloc[i]) * 100.0, 2),
            }
        )
        perf_points.append(
            {
                "date": dt_str,
                "portfolio_index": round(float(port_wealth.iloc[i]), 2),
                "benchmark_index": round(float(bench_wealth.iloc[i]), 2),
            }
        )

    return {
        "annualized_return": round(annualized_return * 100.0, 2),
        "annualized_volatility": round(annualized_vol * 100.0, 2),
        "sharpe_ratio": round(sharpe, 3),
        "sortino_ratio": round(sortino, 3),
        "max_drawdown": round(abs(max_dd) * 100.0, 2),
        "var_95": round(var_95 * 100.0, 2),
        "cvar_95": round(cvar_95 * 100.0, 2),
        "var_99": round(var_99 * 100.0, 2),
        "cvar_99": round(cvar_99 * 100.0, 2),
        "beta": round(beta, 3),
        "hhi_concentration": round(hhi, 4),
        "effective_num_assets": round(eff_n, 2),
        "risk_contributions": risk_contributions,
        "drawdown_series": drawdown_points,
        "performance_series": perf_points,
    }


def compute_correlation_matrix(prices_df: pd.DataFrame, symbols: Optional[List[str]] = None) -> dict:
    """Compute pairwise Pearson correlation matrix of daily returns."""
    cols = [s for s in (symbols or list(prices_df.columns)) if s in prices_df.columns]
    if not cols:
        return {"symbols": [], "matrix": [], "high_correlation_pairs": []}

    rets = compute_returns(prices_df[cols])
    corr = rets.corr().fillna(0.0)
    matrix = []
    high_pairs = []
    for i, sym_a in enumerate(cols):
        row_vals = {}
        for j, sym_b in enumerate(cols):
            val = round(float(corr.loc[sym_a, sym_b]), 3)
            row_vals[sym_b] = val
            if i < j and val >= 0.78:
                high_pairs.append({"asset_a": sym_a, "asset_b": sym_b, "correlation": val})
        matrix.append({"symbol": sym_a, "correlations": row_vals})

    return {
        "symbols": cols,
        "matrix": matrix,
        "high_correlation_pairs": high_pairs,
    }
