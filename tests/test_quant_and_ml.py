"""Tests for Quantitative Risk Analytics, Chronological ML Models, and Portfolio Optimization."""

from __future__ import annotations

import math

from apms.market_data import fetch_price_history
from apms.ml_models import forecast_asset_returns, predict_portfolio_risk
from apms.optimizer import optimize_portfolio
from apms.risk_analytics import compute_correlation_matrix, compute_risk_metrics


def test_risk_analytics_metrics_and_attribution():
    """Verify Sharpe, Sortino, VaR <= CVaR, MaxDD, and 100% Euler risk contribution sum."""
    symbols = ["AAPL", "MSFT", "BND", "GLD", "SPY"]
    prices_df, _ = fetch_price_history(symbols, days=300, prefer_live=False)
    weights = {"AAPL": 0.25, "MSFT": 0.25, "BND": 0.25, "GLD": 0.15, "SPY": 0.10}

    metrics = compute_risk_metrics(prices_df, weights, benchmark_symbol="SPY")
    assert metrics["annualized_volatility"] > 0
    assert metrics["max_drawdown"] >= 0
    assert metrics["var_95"] <= metrics["cvar_95"] + 1e-4
    assert metrics["var_99"] <= metrics["cvar_99"] + 1e-4
    assert metrics["var_95"] <= metrics["var_99"] + 1e-4

    rc_sum = sum(item["risk_contribution_pct"] for item in metrics["risk_contributions"])
    assert math.isclose(rc_sum, 100.0, abs_tol=0.3)

    corr = compute_correlation_matrix(prices_df, symbols)
    assert corr["symbols"] == symbols
    for row in corr["matrix"]:
        sym = row["symbol"]
        assert math.isclose(row["correlations"][sym], 1.0, abs_tol=1e-3)


def test_ml_risk_prediction_and_chronological_forecasting():
    """Verify Model 1 risk ordering and Model 2 chronological forecasting outputs."""
    prices_df, _ = fetch_price_history(["NVDA", "QQQ", "BND", "SHY", "SPY"], days=360, prefer_live=False)

    aggressive_risk = predict_portfolio_risk(prices_df, {"NVDA": 0.6, "QQQ": 0.4})
    conservative_risk = predict_portfolio_risk(prices_df, {"BND": 0.5, "SHY": 0.5})

    assert 0 <= aggressive_risk["risk_score"] <= 100
    assert 0 <= conservative_risk["risk_score"] <= 100
    assert aggressive_risk["risk_score"] > conservative_risk["risk_score"]

    fc = forecast_asset_returns(prices_df, "NVDA", benchmark_symbol="SPY")
    assert fc["symbol"] == "NVDA"
    assert fc["is_estimate"] is True
    assert fc["forecast_uncertainty_pct"] > 0
    assert fc["trend_indicator"] in ("Bullish", "Neutral", "Bearish")
    assert fc["out_of_sample_rmse_pct"] > 0


def test_all_five_optimization_strategies_constraints():
    """All 5 optimization strategies must produce normalized, non-negative, bounded weights."""
    symbols = ["AAPL", "MSFT", "JNJ", "BND", "GLD", "SHY"]
    prices_df, _ = fetch_price_history(symbols, days=300, prefer_live=False)

    strategies = ["max_sharpe", "min_volatility", "risk_parity", "equal_weight", "target_return"]
    results = {}
    for strat in strategies:
        res = optimize_portfolio(
            prices_df=prices_df,
            symbols=symbols,
            strategy=strat,
            budget=150000.0,
            risk_tolerance="Moderate",
            investment_horizon_years=7,
            max_asset_weight=0.35,
            target_return=0.08,
        )
        results[strat] = res
        w = res["weights"]
        assert math.isclose(sum(w.values()), 1.0, abs_tol=1e-4)
        assert all(-1e-6 <= val <= 0.35 + 1e-3 for val in w.values())
        assert res["constraints_applied"]["weights_sum_to_one"] is True

    # Minimum volatility strategy must have <= volatility than equal weight
    assert results["min_volatility"]["expected_annual_volatility_pct"] <= (
        results["equal_weight"]["expected_annual_volatility_pct"] + 0.05
    )
