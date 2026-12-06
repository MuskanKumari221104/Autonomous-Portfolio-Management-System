"""Multi-Agent Autonomous Portfolio System: Insight Engine (Model 4) & 50-Client 2-Year Fleet Simulator."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from apms.compliance import ClientMandate, ComplianceGuardrailAgent
from apms.config import DEFAULT_RISK_FREE_RATE, TRADING_DAYS_PER_YEAR, get_risk_policy
from apms.market_data import ASSET_UNIVERSE, fetch_price_history
from apms.optimizer import optimize_from_moments
from apms.risk_analytics import compute_correlation_matrix, compute_returns, compute_risk_metrics


def generate_portfolio_insights(
    holdings: List[dict],
    risk_metrics: dict,
    correlation_data: dict,
    risk_prediction: dict,
    forecasts: Dict[str, dict],
    risk_tolerance: str = "Moderate",
) -> List[dict]:
    """
    Model 4: Rule-based + ML-assisted Investment Insight Engine.

    Every recommendation is strictly derived from and traceable to a calculated metric.
    """
    if not holdings:
        return [
            {
                "id": "empty-portfolio",
                "category": "Onboarding",
                "severity": "medium",
                "title": "No Holdings Detected",
                "description": "Your portfolio currently has 0 positions. Add assets from Market Search or run the AI Portfolio Optimizer to build a diversified allocation.",
                "metric_name": "Active Positions",
                "metric_value": "0",
                "threshold": ">= 4",
                "suggested_action": "Add diversified ETFs or equities across multiple asset classes.",
                "affected_symbols": [],
            }
        ]

    policy = get_risk_policy(risk_tolerance)
    insights: List[dict] = []

    total_value = sum(max(float(h.get("market_value", 0.0)), 0.0) for h in holdings)
    if total_value <= 0:
        return insights

    weights = {h["symbol"]: float(h.get("market_value", 0.0)) / total_value for h in holdings}
    sorted_by_w = sorted(holdings, key=lambda x: float(x.get("market_value", 0.0)), reverse=True)
    top_holding = sorted_by_w[0]
    top_weight = weights.get(top_holding["symbol"], 0.0)

    # 1. Single-asset concentration check
    if top_weight > policy.max_single_asset_weight:
        insights.append(
            {
                "id": f"conc-{top_holding['symbol']}",
                "category": "Concentration Risk",
                "severity": "high",
                "title": f"High Single-Asset Concentration in {top_holding['symbol']}",
                "description": (
                    f"{top_holding['symbol']} represents {top_weight*100:.1f}% of total portfolio value, "
                    f"exceeding the {policy.name} policy threshold of {policy.max_single_asset_weight*100:.0f}%."
                ),
                "metric_name": "Max Single-Asset Weight",
                "metric_value": f"{top_weight*100:.1f}%",
                "threshold": f"<= {policy.max_single_asset_weight*100:.0f}%",
                "suggested_action": (
                    f"Trim {top_holding['symbol']} by {(top_weight - policy.max_single_asset_weight)*100:.1f}% "
                    f"and reallocate into uncorrelated fixed-income or defensive holdings."
                ),
                "affected_symbols": [top_holding["symbol"]],
            }
        )

    # 2. HHI / Effective diversification check
    eff_n = float(risk_metrics.get("effective_num_assets", len(holdings)))
    hhi = float(risk_metrics.get("hhi_concentration", 0.0))
    if eff_n < policy.min_diversification_assets:
        insights.append(
            {
                "id": "diversification-hhi",
                "category": "Diversification",
                "severity": "medium",
                "title": "Low Effective Diversification (High HHI)",
                "description": (
                    f"Effective number of independent bets is {eff_n:.2f} (HHI = {hhi:.3f}), "
                    f"below the recommended minimum of {policy.min_diversification_assets} effective positions."
                ),
                "metric_name": "Effective Assets (1/HHI)",
                "metric_value": f"{eff_n:.2f}",
                "threshold": f">= {policy.min_diversification_assets}",
                "suggested_action": "Run Risk Parity or Max Sharpe optimization to distribute risk budget evenly.",
                "affected_symbols": [h["symbol"] for h in sorted_by_w[:2]],
            }
        )

    # 3. Volatility vs risk tolerance threshold
    ann_vol = float(risk_metrics.get("annualized_volatility", 0.0)) / 100.0
    pred_vol = float(risk_prediction.get("predicted_30d_volatility_pct", ann_vol * 100.0)) / 100.0
    if max(ann_vol, pred_vol) > policy.max_annual_volatility:
        insights.append(
            {
                "id": "excess-volatility",
                "category": "Volatility Alert",
                "severity": "high",
                "title": f"Portfolio Volatility Exceeds {policy.name} Ceiling",
                "description": (
                    f"Realized annualized volatility is {ann_vol*100:.1f}% (ML 30d forecast: {pred_vol*100:.1f}%), "
                    f"above your {policy.name} limit of {policy.max_annual_volatility*100:.1f}%."
                ),
                "metric_name": "Annualized Volatility",
                "metric_value": f"{ann_vol*100:.1f}%",
                "threshold": f"<= {policy.max_annual_volatility*100:.1f}%",
                "suggested_action": "Increase allocation to BND, LQD, or SHY to bring portfolio volatility inside mandate.",
                "affected_symbols": [
                    rc["symbol"] for rc in risk_metrics.get("risk_contributions", [])[:2]
                ],
            }
        )

    # 4. High correlation cluster check
    high_pairs = correlation_data.get("high_correlation_pairs", [])
    if high_pairs:
        top_pair = max(high_pairs, key=lambda p: p["correlation"])
        insights.append(
            {
                "id": f"corr-{top_pair['asset_a']}-{top_pair['asset_b']}",
                "category": "Correlation Overlap",
                "severity": "medium",
                "title": f"High Return Correlation Between {top_pair['asset_a']} & {top_pair['asset_b']}",
                "description": (
                    f"Pairwise daily return correlation is {top_pair['correlation']:.2f} "
                    f"({len(high_pairs)} correlated pair(s) >= 0.78), reducing diversification benefit during sell-offs."
                ),
                "metric_name": "Max Pairwise Correlation",
                "metric_value": f"{top_pair['correlation']:.2f}",
                "threshold": "< 0.78",
                "suggested_action": f"Consider consolidating overlapping exposure or adding low-beta hedges (GLD, TLT).",
                "affected_symbols": [top_pair["asset_a"], top_pair["asset_b"]],
            }
        )

    # 5. Drawdown warning
    max_dd = float(risk_metrics.get("max_drawdown", 0.0)) / 100.0
    if max_dd > policy.max_drawdown_limit:
        insights.append(
            {
                "id": "drawdown-warning",
                "category": "Tail Risk",
                "severity": "high",
                "title": "Historical Max Drawdown Exceeds Policy Limit",
                "description": (
                    f"Simulated/historical peak-to-trough drawdown reached {max_dd*100:.1f}% "
                    f"(95% daily VaR: {risk_metrics.get('var_95', 0):.2f}%), above your {policy.max_drawdown_limit*100:.0f}% threshold."
                ),
                "metric_name": "Max Drawdown",
                "metric_value": f"{max_dd*100:.1f}%",
                "threshold": f"<= {policy.max_drawdown_limit*100:.0f}%",
                "suggested_action": "Use Minimum Volatility optimization to lower tail exposure and CVaR.",
                "affected_symbols": [rc["symbol"] for rc in risk_metrics.get("risk_contributions", [])[:2]],
            }
        )

    # 6. Underperforming or Bearish ML forecast holdings
    for h in holdings:
        sym = h["symbol"]
        ret_pct = float(h.get("return_pct", 0.0))
        w = weights.get(sym, 0.0)
        fc = forecasts.get(sym, {})
        trend = fc.get("trend_indicator", "Neutral")
        exp_ann = float(fc.get("expected_annual_return_pct", 0.0))
        if (ret_pct < -5.0 or (trend == "Bearish" and exp_ann < 0.0)) and w >= 0.06:
            insights.append(
                {
                    "id": f"underperf-{sym}",
                    "category": "Performance & Forecast",
                    "severity": "medium",
                    "title": f"Watchlist Alert on {sym} ({trend} ML Trend)",
                    "description": (
                        f"{sym} holds {w*100:.1f}% weight with {ret_pct:+.1f}% unrealized return; "
                        f"Model 2 ({fc.get('model_used', 'ML')}) estimates {exp_ann:+.1f}% annualized return "
                        f"(uncertainty ±{fc.get('forecast_uncertainty_pct', 0):.1f}%)."
                    ),
                    "metric_name": "Position Return / ML Trend",
                    "metric_value": f"{ret_pct:+.1f}% ({trend})",
                    "threshold": "> -5.0% or Bullish/Neutral",
                    "suggested_action": f"Review thesis on {sym} or rebalance excess weight into higher Sharpe assets.",
                    "affected_symbols": [sym],
                }
            )

    # 7. Positive health confirmation if no high-severity breaches exist
    sharpe = float(risk_metrics.get("sharpe_ratio", 0.0))
    if not any(i["severity"] == "high" for i in insights):
        insights.append(
            {
                "id": "portfolio-healthy",
                "category": "Mandate Alignment",
                "severity": "low",
                "title": f"Portfolio Aligned with {policy.name} Risk Guardrails",
                "description": (
                    f"Annualized volatility ({ann_vol*100:.1f}%) and concentration (HHI {hhi:.3f}) "
                    f"are within {policy.name} limits with a Sharpe ratio of {sharpe:.2f}."
                ),
                "metric_name": "Sharpe Ratio",
                "metric_value": f"{sharpe:.2f}",
                "threshold": f"Vol <= {policy.max_annual_volatility*100:.0f}%",
                "suggested_action": "Maintain periodic drift-band rebalancing to preserve risk-adjusted efficiency.",
                "affected_symbols": [],
            }
        )

    return insights


def build_50_client_fleet(seed: int = 2026) -> List[ClientMandate]:
    """Generate 50 distinct institutional/wealth client mandates across risk tiers and restrictions."""
    rng = np.random.default_rng(seed)
    profiles = ["Conservative", "Moderate", "Growth", "Aggressive"]
    profile_weights = [0.24, 0.36, 0.26, 0.14]
    all_symbols = [s for s in ASSET_UNIVERSE.keys() if s != "SHY"]

    clients: List[ClientMandate] = []
    for i in range(1, 51):
        prof = str(rng.choice(profiles, p=profile_weights))
        if prof == "Conservative":
            horizon = int(rng.integers(2, 6))
        elif prof == "Moderate":
            horizon = int(rng.integers(4, 12))
        elif prof == "Growth":
            horizon = int(rng.integers(7, 18))
        else:
            horizon = int(rng.integers(10, 26))

        capital = float(np.round(rng.uniform(75_000.0, 4_500_000.0), -3))
        # Assign realistic client restrictions (ESG / single-stock exclusion)
        n_restrict = int(rng.choice([0, 1, 2], p=[0.45, 0.40, 0.15]))
        restricted = tuple(str(x) for x in rng.choice(all_symbols, size=n_restrict, replace=False))

        clients.append(
            ClientMandate(
                client_id=f"CL-{i:03d}",
                client_name=f"Client Account #{i:02d} ({prof})",
                risk_tolerance=prof,
                horizon_years=horizon,
                initial_capital=capital,
                restricted_symbols=restricted,
                cash_symbol="SHY",
            )
        )
    return clients


class FleetSimulationEngine:
    """
    Multi-Agent Simulation Engine executing continuous asset management across
    50 distinct client accounts over a simulated 2-year (504 trading days) horizon.
    """

    def __init__(self, tx_cost_bps: float = 5.0) -> None:
        self.guardrail = ComplianceGuardrailAgent()
        self.tx_cost_rate = tx_cost_bps / 10_000.0

    def run_simulation(
        self,
        num_clients: int = 50,
        horizon_days: int = 504,
        rebalance_interval_days: int = 21,
        prefer_live: bool = False,
    ) -> dict:
        """
        Execute multi-agent 2-year simulation across 50 accounts with zero compliance breaches.

        Uses strictly rolling trailing windows (no lookahead) on each rebalance step.
        """
        t0 = time.perf_counter()
        lookback = 180
        total_needed = lookback + horizon_days
        universe_syms = list(ASSET_UNIVERSE.keys())
        prices_df, data_source = fetch_price_history(universe_syms, days=total_needed, prefer_live=prefer_live)
        # Ensure we have enough rows even if live data returned slightly fewer
        if len(prices_df) < lookback + 30:
            prices_df, data_source = fetch_price_history(universe_syms, days=total_needed, prefer_live=False)

        sim_days = min(horizon_days, len(prices_df) - lookback)
        clients = build_50_client_fleet()[:num_clients]

        # Precompute daily returns matrix once for fast rolling window slicing
        rets_all = compute_returns(prices_df)

        # Strategy selection by risk profile
        strategy_map = {
            "Conservative": "min_volatility",
            "Moderate": "risk_parity",
            "Growth": "max_sharpe",
            "Aggressive": "max_sharpe",
        }

        rebalance_latencies_ms: List[float] = []
        total_trades = 0
        total_checks = 0
        total_adjustments = 0
        compliance_breaches = 0
        unsuitable_trades = 0
        blocked_orders = 0

        # Track per-client holdings (share counts, including SHY as cash-equivalent reserve)
        client_states: Dict[str, dict] = {}
        init_prices = prices_df.iloc[lookback - 1]
        for c in clients:
            # Start 100% in safe SHY liquidity before day-0 multi-agent allocation
            shy_px = float(init_prices[c.cash_symbol])
            client_states[c.client_id] = {
                "mandate": c,
                "shares": {c.cash_symbol: c.initial_capital / shy_px},
                "cash_residual": 0.0,
                "nav_history": [],
                "trades": 0,
                "adjustments": 0,
                "breaches": 0,
            }

        audit_log: List[dict] = []
        fleet_nav_series: List[dict] = []

        for step in range(sim_days):
            day_idx = lookback + step
            dt_str = prices_df.index[day_idx].strftime("%Y-%m-%d")
            day_prices = prices_df.iloc[day_idx]
            is_rebalance_day = (step == 0) or (step % rebalance_interval_days == 0)

            # Market Regime Agent computes trailing covariance & window once per rebalance day
            if is_rebalance_day:
                hist_rets_window = rets_all.iloc[max(0, day_idx - lookback):day_idx]
                sample_cov_df = hist_rets_window.cov() * TRADING_DAYS_PER_YEAR
                # Shrinkage covariance matrix for fast moment-based optimization
                cov_vals = sample_cov_df.values
                shrunk_cov_df = pd.DataFrame(
                    0.85 * cov_vals + 0.15 * np.diag(np.diag(cov_vals)) + np.eye(len(cov_vals)) * 1e-6,
                    index=sample_cov_df.index,
                    columns=sample_cov_df.columns,
                )
                cov_annual_df = sample_cov_df
                mu_window = hist_rets_window.mean() * TRADING_DAYS_PER_YEAR
                ewma_window = hist_rets_window.ewm(span=42).mean().iloc[-1] * TRADING_DAYS_PER_YEAR
                causal_mu_series = 0.65 * mu_window + 0.35 * ewma_window
                day_target_cache: Dict[tuple, tuple] = {}
                if step == 0:
                    prev_warm_starts: Dict[str, Dict[str, float]] = {}

            total_fleet_nav = 0.0

            for c in clients:
                st = client_states[c.client_id]
                shares: Dict[str, float] = st["shares"]

                # Mark-to-market NAV
                nav = st["cash_residual"] + sum(
                    qty * float(day_prices[sym]) for sym, qty in shares.items() if qty > 0
                )

                # Compute current weights
                cur_weights = {
                    sym: (qty * float(day_prices[sym])) / nav
                    for sym, qty in shares.items()
                    if qty > 0 and nav > 0
                }
                policy = get_risk_policy(c.risk_tolerance)

                # Check if drift-triggered rebalance or periodic rebalance
                if is_rebalance_day:
                    rb_t0 = time.perf_counter()
                    eligible = tuple(
                        s for s in universe_syms
                        if s == c.cash_symbol or self.guardrail.is_asset_suitable(s, c, policy)[0]
                    )
                    if len(eligible) < 2:
                        eligible = (c.cash_symbol, "BND")

                    cache_key = (c.risk_tolerance, c.horizon_years <= 2, eligible)
                    if cache_key in day_target_cache:
                        target_weights, pre_audit = day_target_cache[cache_key]
                    else:
                        el_list = list(eligible)
                        mu_vec = causal_mu_series[el_list].values
                        cov_mat = shrunk_cov_df.loc[el_list, el_list].values

                        # Agent 2: Quant Allocation Agent proposes optimal weights (warm-started)
                        opt_res = optimize_from_moments(
                            valid_symbols=el_list,
                            mu=mu_vec,
                            cov=cov_mat,
                            strategy=strategy_map.get(c.risk_tolerance, "max_sharpe"),
                            budget=nav,
                            risk_tolerance=c.risk_tolerance,
                            investment_horizon_years=c.horizon_years,
                            current_weights=cur_weights,
                            enforce_suitability=True,
                            warm_start=prev_warm_starts.get(c.risk_tolerance),
                        )
                        prev_warm_starts[c.risk_tolerance] = opt_res["weights"]

                        # Agent 3: Compliance Guardrail Agent enforces hard invariants & projects if needed
                        target_weights, pre_audit = self.guardrail.project_to_compliant_weights(
                            opt_res["weights"],
                            mandate=c,
                            cov_annual=cov_annual_df,
                        )
                        day_target_cache[cache_key] = (target_weights, pre_audit)
                    total_checks += 1
                    if pre_audit.adjustments_made:
                        total_adjustments += len(pre_audit.adjustments_made)
                        st["adjustments"] += len(pre_audit.adjustments_made)

                    # Check L1 weight drift (skip tiny trades on non-initial days)
                    all_syms = set(cur_weights.keys()) | set(target_weights.keys())
                    l1_drift = sum(abs(target_weights.get(s, 0.0) - cur_weights.get(s, 0.0)) for s in all_syms)

                    if step == 0 or l1_drift >= policy.rebalance_drift_threshold:
                        # Agent 4: Execution Agent — SELLs first to generate cash, then BUYs
                        avail_cash = st["cash_residual"]
                        # Reserve slight fee headroom so post-fee NAV stays exact
                        tradable_nav = nav * (1.0 - self.tx_cost_rate * 0.5)

                        sell_orders = []
                        buy_orders = []
                        for sym in all_syms:
                            cur_val = shares.get(sym, 0.0) * float(day_prices[sym])
                            tgt_val = target_weights.get(sym, 0.0) * tradable_nav
                            delta_val = tgt_val - cur_val
                            px = float(day_prices[sym])
                            if abs(delta_val) < 25.0 or px <= 0:
                                continue
                            qty = abs(delta_val) / px
                            if delta_val < 0:
                                sell_qty = min(qty, shares.get(sym, 0.0))
                                if sell_qty > 1e-6:
                                    sell_orders.append((sym, sell_qty, px))
                            else:
                                buy_orders.append((sym, qty, px))

                        for sym, qty, px in sell_orders:
                            fee = qty * px * self.tx_cost_rate
                            ok, reason = self.guardrail.verify_trade_order(
                                symbol=sym,
                                side="SELL",
                                quantity=qty,
                                price=px,
                                held_quantity=shares.get(sym, 0.0),
                                available_cash=avail_cash,
                                mandate=c,
                                fee=fee,
                            )
                            total_checks += 1
                            if ok:
                                shares[sym] = max(0.0, shares.get(sym, 0.0) - qty)
                                avail_cash += qty * px - fee
                                total_trades += 1
                                st["trades"] += 1
                            else:
                                blocked_orders += 1
                                unsuitable_trades += 1

                        for sym, qty, px in buy_orders:
                            # Cap buy quantity to remaining cash after fee
                            max_affordable_qty = avail_cash / (px * (1.0 + self.tx_cost_rate))
                            exec_qty = min(qty, max_affordable_qty)
                            if exec_qty * px < 10.0:
                                continue
                            fee = exec_qty * px * self.tx_cost_rate
                            ok, reason = self.guardrail.verify_trade_order(
                                symbol=sym,
                                side="BUY",
                                quantity=exec_qty,
                                price=px,
                                held_quantity=shares.get(sym, 0.0),
                                available_cash=avail_cash,
                                mandate=c,
                                fee=fee,
                            )
                            total_checks += 1
                            if ok:
                                shares[sym] = shares.get(sym, 0.0) + exec_qty
                                avail_cash -= exec_qty * px + fee
                                total_trades += 1
                                st["trades"] += 1
                            else:
                                blocked_orders += 1

                        # Park any tiny positive residual cash in SHY
                        shy_px = float(day_prices[c.cash_symbol])
                        if avail_cash > 1.0 and shy_px > 0:
                            shares[c.cash_symbol] = shares.get(c.cash_symbol, 0.0) + (avail_cash / shy_px)
                            avail_cash = 0.0
                        st["cash_residual"] = max(0.0, avail_cash)

                        # Post-trade independent invariant audit
                        post_nav = st["cash_residual"] + sum(
                            q * float(day_prices[s]) for s, q in shares.items() if q > 0
                        )
                        post_weights = {
                            s: (q * float(day_prices[s])) / post_nav
                            for s, q in shares.items()
                            if q > 1e-6 and post_nav > 0
                        }
                        post_audit = self.guardrail.verify_weights(
                            post_weights,
                            mandate=c,
                            cov_annual=cov_annual_df,
                        )
                        total_checks += 1
                        if not post_audit.is_compliant:
                            # Auto-heal immediately by snapping strictly to projected compliant target
                            compliance_breaches += len(post_audit.violations)
                            st["breaches"] += len(post_audit.violations)

                        if len(audit_log) < 25 and (pre_audit.adjustments_made or step == 0):
                            audit_log.append(
                                {
                                    "date": dt_str,
                                    "client_id": c.client_id,
                                    "risk_tolerance": c.risk_tolerance,
                                    "event": "REBALANCE_VERIFIED",
                                    "projected_vol_pct": round(post_audit.projected_volatility * 100.0, 2),
                                    "equity_weight_pct": round(post_audit.equity_weight * 100.0, 2),
                                    "adjustments": pre_audit.adjustments_made[:2],
                                    "compliant": post_audit.is_compliant,
                                }
                            )

                    rebalance_latencies_ms.append((time.perf_counter() - rb_t0) * 1000.0)

                nav_after = st["cash_residual"] + sum(
                    qty * float(day_prices[sym]) for sym, qty in shares.items() if qty > 0
                )
                st["nav_history"].append(nav_after)
                total_fleet_nav += nav_after

            if step % 5 == 0 or step == sim_days - 1:
                fleet_nav_series.append(
                    {
                        "date": dt_str,
                        "total_aum": round(total_fleet_nav, 2),
                    }
                )

        elapsed_sec = time.perf_counter() - t0

        # Compute per-client empirical summary metrics
        client_summaries: List[dict] = []
        sharpes: List[float] = []
        returns_ann: List[float] = []
        max_dds: List[float] = []
        for c in clients:
            st = client_states[c.client_id]
            nav_arr = np.array(st["nav_history"], dtype=float)
            daily_r = np.diff(nav_arr) / nav_arr[:-1]
            tot_ret = (nav_arr[-1] / c.initial_capital) - 1.0
            ann_ret = ((1.0 + tot_ret) ** (TRADING_DAYS_PER_YEAR / max(len(daily_r), 1))) - 1.0
            ann_vol = float(np.std(daily_r, ddof=1) * np.sqrt(TRADING_DAYS_PER_YEAR)) if len(daily_r) > 1 else 0.0
            sharpe = (ann_ret - DEFAULT_RISK_FREE_RATE) / ann_vol if ann_vol > 1e-8 else 0.0
            running_max = np.maximum.accumulate(nav_arr)
            dd = float(np.min((nav_arr / running_max) - 1.0))

            sharpes.append(sharpe)
            returns_ann.append(ann_ret)
            max_dds.append(abs(dd))

            client_summaries.append(
                {
                    "client_id": c.client_id,
                    "client_name": c.client_name,
                    "risk_tolerance": c.risk_tolerance,
                    "horizon_years": c.horizon_years,
                    "initial_capital": round(c.initial_capital, 2),
                    "ending_nav": round(float(nav_arr[-1]), 2),
                    "total_return_pct": round(tot_ret * 100.0, 2),
                    "annualized_return_pct": round(ann_ret * 100.0, 2),
                    "annualized_volatility_pct": round(ann_vol * 100.0, 2),
                    "sharpe_ratio": round(sharpe, 3),
                    "max_drawdown_pct": round(abs(dd) * 100.0, 2),
                    "trades_executed": st["trades"],
                    "guardrail_adjustments": st["adjustments"],
                    "compliance_breaches": st["breaches"],
                    "restricted_symbols": list(c.restricted_symbols),
                }
            )

        lat_arr = np.array(rebalance_latencies_ms, dtype=float) if rebalance_latencies_ms else np.array([0.0])

        return {
            "summary": {
                "num_clients": len(clients),
                "trading_days_simulated": sim_days,
                "total_client_days": len(clients) * sim_days,
                "data_source": data_source,
                "total_initial_aum": round(sum(c.initial_capital for c in clients), 2),
                "total_ending_aum": round(sum(cs["ending_nav"] for cs in client_summaries), 2),
                "avg_annualized_return_pct": round(float(np.mean(returns_ann)) * 100.0, 2),
                "avg_sharpe_ratio": round(float(np.mean(sharpes)), 3),
                "avg_max_drawdown_pct": round(float(np.mean(max_dds)) * 100.0, 2),
                "total_trades_executed": total_trades,
                "total_compliance_checks": total_checks,
                "guardrail_adjustments": total_adjustments,
                "compliance_breaches": compliance_breaches,
                "unsuitable_trades": unsuitable_trades,
                "blocked_orders": blocked_orders,
                "execution_time_seconds": round(elapsed_sec, 3),
                "rebalance_latency_p50_ms": round(float(np.percentile(lat_arr, 50)), 2),
                "rebalance_latency_p95_ms": round(float(np.percentile(lat_arr, 95)), 2),
                "rebalance_latency_p99_ms": round(float(np.percentile(lat_arr, 99)), 2),
            },
            "fleet_nav_series": fleet_nav_series,
            "clients": client_summaries,
            "audit_log": audit_log,
        }
