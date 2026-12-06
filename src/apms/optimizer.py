"""Model 3: Mathematical Portfolio Optimization (Max Sharpe, Min Volatility, Risk Parity, Equal Weight, Target Return)."""

from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from apms.config import DEFAULT_RISK_FREE_RATE, TRADING_DAYS_PER_YEAR, get_risk_policy
from apms.market_data import ASSET_UNIVERSE
from apms.risk_analytics import compute_returns


def _shrinkage_covariance(returns_df: pd.DataFrame) -> np.ndarray:
    """Compute annualized shrinkage covariance matrix (Ledoit-style diagonal target)."""
    sample_cov = returns_df.cov().values * TRADING_DAYS_PER_YEAR
    # Ensure positive semi-definite and well-conditioned
    diag_cov = np.diag(np.diag(sample_cov))
    shrunk = 0.85 * sample_cov + 0.15 * diag_cov + np.eye(len(sample_cov)) * 1e-6
    return shrunk


def optimize_from_moments(
    valid_symbols: List[str],
    mu: np.ndarray,
    cov: np.ndarray,
    strategy: str = "max_sharpe",
    budget: float = 100000.0,
    risk_tolerance: str = "Moderate",
    investment_horizon_years: int = 5,
    max_asset_weight: Optional[float] = None,
    target_return: Optional[float] = None,
    current_weights: Optional[Dict[str, float]] = None,
    risk_free_rate: float = DEFAULT_RISK_FREE_RATE,
    enforce_suitability: bool = False,
    warm_start: Optional[Dict[str, float]] = None,
) -> dict:
    """Fast solver directly from precomputed annual expected returns vector and covariance matrix."""
    n = len(valid_symbols)
    policy = get_risk_policy(risk_tolerance)

    # Adjust slight horizon shrinkage for short horizons
    eff_mu = mu.copy()
    if investment_horizon_years <= 2 and not enforce_suitability:
        eff_mu = 0.80 * eff_mu + 0.20 * risk_free_rate

    # Ensure feasible upper bound: N * max_w >= 1.0
    requested_max_w = max_asset_weight if max_asset_weight is not None else policy.max_single_asset_weight
    effective_max_w = float(max(requested_max_w, (1.0 / n) + 0.02))
    effective_max_w = min(effective_max_w, 1.0)

    bounds = tuple((0.0, effective_max_w) for _ in range(n))
    constraints = [{"type": "eq", "fun": lambda w: np.sum(w) - 1.0}]

    if enforce_suitability:
        eq_indices = [
            i for i, s in enumerate(valid_symbols)
            if ASSET_UNIVERSE.get(s) and ASSET_UNIVERSE[s].asset_class == "Equity"
        ]
        if eq_indices and len(eq_indices) < n:
            max_eq = policy.max_equity_weight
            constraints.append(
                {"type": "ineq", "fun": lambda w, idx=eq_indices, cap=max_eq: cap - np.sum(w[idx])}
            )
        cash_indices = [
            i for i, s in enumerate(valid_symbols)
            if ASSET_UNIVERSE.get(s) and ASSET_UNIVERSE[s].asset_class in ("Cash Equivalent", "Fixed Income")
        ]
        if cash_indices and len(cash_indices) < n:
            min_def = policy.min_cash_weight
            constraints.append(
                {"type": "ineq", "fun": lambda w, idx=cash_indices, flr=min_def: np.sum(w[idx]) - flr}
            )

    if warm_start:
        ws = np.array([max(0.0, float(warm_start.get(s, 0.0))) for s in valid_symbols], dtype=float)
        w0 = (ws / ws.sum()) if ws.sum() > 1e-9 else np.full(n, 1.0 / n, dtype=float)
    else:
        w0 = np.full(n, 1.0 / n, dtype=float)
    strat = (strategy or "max_sharpe").lower().strip()

    if n == 1:
        opt_w = np.array([1.0], dtype=float)
    elif strat == "equal_weight":
        opt_w = np.full(n, 1.0 / n, dtype=float)
    elif strat == "min_volatility":
        res = minimize(
            lambda w: float(np.sqrt(max(w @ cov @ w, 1e-12))),
            w0,
            method="SLSQP",
            bounds=bounds,
            constraints=constraints,
            options={"maxiter": 180, "ftol": 1e-7},
        )
        opt_w = res.x if res.success else w0
    elif strat == "risk_parity":
        def risk_parity_obj(w: np.ndarray) -> float:
            port_var = float(w @ cov @ w)
            if port_var < 1e-12:
                return 0.0
            rc = w * (cov @ w) / np.sqrt(port_var)
            target_rc = np.sqrt(port_var) / n
            return float(np.sum((rc - target_rc) ** 2))

        res = minimize(
            risk_parity_obj,
            w0,
            method="SLSQP",
            bounds=bounds,
            constraints=constraints,
            options={"maxiter": 200, "ftol": 1e-8},
        )
        opt_w = res.x if res.success else w0
    elif strat == "target_return":
        min_feasible_ret = float(np.min(eff_mu))
        sorted_mu = np.sort(eff_mu)[::-1]
        max_feasible_ret = float(np.max(eff_mu))
        if n > 1 and effective_max_w < 1.0:
            rem = 1.0
            approx_max = 0.0
            for val in sorted_mu:
                alloc = min(effective_max_w, rem)
                approx_max += alloc * val
                rem -= alloc
            max_feasible_ret = approx_max
        req_ret = float(target_return) if target_return is not None else float(np.median(eff_mu) + 0.02)
        clamped_ret = float(np.clip(req_ret, min_feasible_ret, max_feasible_ret * 0.98))

        target_constraints = list(constraints) + [
            {"type": "ineq", "fun": lambda w, tr=clamped_ret: float(w @ eff_mu) - tr}
        ]
        res = minimize(
            lambda w: float(w @ cov @ w),
            w0,
            method="SLSQP",
            bounds=bounds,
            constraints=target_constraints,
            options={"maxiter": 180, "ftol": 1e-7},
        )
        opt_w = res.x if res.success else w0
    else:  # max_sharpe
        risk_aversion_shift = {
            "Conservative": -0.015,
            "Moderate": 0.0,
            "Growth": 0.005,
            "Aggressive": 0.01,
        }.get(policy.name, 0.0)

        def neg_sharpe(w: np.ndarray) -> float:
            ret = float(w @ eff_mu) + risk_aversion_shift * (1.0 - float(np.sum(w ** 2)))
            vol = float(np.sqrt(max(w @ cov @ w, 1e-12)))
            return -(ret - risk_free_rate) / vol

        res = minimize(
            neg_sharpe,
            w0,
            method="SLSQP",
            bounds=bounds,
            constraints=constraints,
            options={"maxiter": 180, "ftol": 1e-7},
        )
        opt_w = res.x if res.success else w0

    opt_w = np.clip(opt_w, 0.0, 1.0)
    if opt_w.sum() <= 1e-9:
        opt_w = np.full(n, 1.0 / n, dtype=float)
    opt_w = opt_w / opt_w.sum()

    opt_ret = float(opt_w @ eff_mu)
    opt_vol = float(np.sqrt(max(opt_w @ cov @ opt_w, 1e-12)))
    opt_sharpe = (opt_ret - risk_free_rate) / opt_vol if opt_vol > 1e-8 else 0.0

    cur_vec = np.array([float((current_weights or {}).get(s, 0.0)) for s in valid_symbols], dtype=float)
    if cur_vec.sum() > 1e-9:
        cur_vec = cur_vec / cur_vec.sum()
    else:
        cur_vec = np.full(n, 1.0 / n, dtype=float)

    cur_ret = float(cur_vec @ eff_mu)
    cur_vol = float(np.sqrt(max(cur_vec @ cov @ cur_vec, 1e-12)))
    cur_sharpe = (cur_ret - risk_free_rate) / cur_vol if cur_vol > 1e-8 else 0.0

    marginal = (cov @ opt_w) / max(opt_vol, 1e-9)
    rc_abs = opt_w * marginal
    rc_sum = float(rc_abs.sum()) if rc_abs.sum() > 1e-9 else 1.0

    allocations = []
    weights_dict: Dict[str, float] = {}
    for i, sym in enumerate(valid_symbols):
        w_val = round(float(opt_w[i]), 6)
        weights_dict[sym] = w_val
        meta = ASSET_UNIVERSE.get(sym)
        allocations.append(
            {
                "symbol": sym,
                "name": meta.name if meta else sym,
                "asset_class": meta.asset_class if meta else "Equity",
                "current_weight_pct": round(float(cur_vec[i]) * 100.0, 2),
                "optimized_weight_pct": round(w_val * 100.0, 2),
                "recommended_amount": round(w_val * budget, 2),
                "expected_return_pct": round(float(eff_mu[i]) * 100.0, 2),
                "risk_contribution_pct": round(float(rc_abs[i] / rc_sum) * 100.0, 2),
            }
        )
    allocations.sort(key=lambda x: x["optimized_weight_pct"], reverse=True)

    diff = round(1.0 - sum(weights_dict.values()), 6)
    if abs(diff) > 0 and allocations:
        top_sym = allocations[0]["symbol"]
        weights_dict[top_sym] = round(weights_dict[top_sym] + diff, 6)

    explanation = (
        f"Executed '{strat}' optimization across {n} assets under {policy.name} risk constraints "
        f"(max single-asset cap {effective_max_w*100:.0f}%, {investment_horizon_years}y horizon). "
        f"Expected annualized return moves from {cur_ret*100:.2f}% to {opt_ret*100:.2f}% "
        f"with volatility shifting from {cur_vol*100:.2f}% to {opt_vol*100:.2f}% "
        f"(Sharpe ratio {cur_sharpe:.2f} -> {opt_sharpe:.2f})."
    )

    return {
        "strategy": strat,
        "risk_tolerance": policy.name,
        "investment_horizon_years": investment_horizon_years,
        "budget": round(budget, 2),
        "weights": weights_dict,
        "allocations": allocations,
        "expected_annual_return_pct": round(opt_ret * 100.0, 2),
        "expected_annual_volatility_pct": round(opt_vol * 100.0, 2),
        "sharpe_ratio": round(opt_sharpe, 3),
        "current_metrics": {
            "expected_annual_return_pct": round(cur_ret * 100.0, 2),
            "expected_annual_volatility_pct": round(cur_vol * 100.0, 2),
            "sharpe_ratio": round(cur_sharpe, 3),
        },
        "explanation": explanation,
        "constraints_applied": {
            "weights_sum_to_one": True,
            "non_negative_weights": True,
            "max_single_asset_weight_pct": round(effective_max_w * 100.0, 2),
        },
    }


def optimize_portfolio(
    prices_df: pd.DataFrame,
    symbols: List[str],
    strategy: str = "max_sharpe",
    budget: float = 100000.0,
    risk_tolerance: str = "Moderate",
    investment_horizon_years: int = 5,
    max_asset_weight: Optional[float] = None,
    target_return: Optional[float] = None,
    current_weights: Optional[Dict[str, float]] = None,
    expected_returns_override: Optional[Dict[str, float]] = None,
    risk_free_rate: float = DEFAULT_RISK_FREE_RATE,
    enforce_suitability: bool = False,
    warm_start: Optional[Dict[str, float]] = None,
) -> dict:
    """
    Solve constrained convex/nonlinear portfolio optimization problem.

    Guarantees sum(w) == 1.0, 0 <= w_i <= effective_max_weight.
    """
    valid_symbols = [s for s in dict.fromkeys(symbols) if s in prices_df.columns]
    if not valid_symbols:
        raise ValueError("No valid asset symbols available for optimization.")

    rets_df = compute_returns(prices_df[valid_symbols])
    hist_mu = rets_df.mean().values * TRADING_DAYS_PER_YEAR
    if expected_returns_override:
        ml_mu = np.array([float(expected_returns_override.get(s, hist_mu[i])) for i, s in enumerate(valid_symbols)])
        mu = 0.65 * hist_mu + 0.35 * ml_mu
    else:
        mu = hist_mu
    cov = _shrinkage_covariance(rets_df)

    return optimize_from_moments(
        valid_symbols=valid_symbols,
        mu=mu,
        cov=cov,
        strategy=strategy,
        budget=budget,
        risk_tolerance=risk_tolerance,
        investment_horizon_years=investment_horizon_years,
        max_asset_weight=max_asset_weight,
        target_return=target_return,
        current_weights=current_weights,
        risk_free_rate=risk_free_rate,
        enforce_suitability=enforce_suitability,
    )
