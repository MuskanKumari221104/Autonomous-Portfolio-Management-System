"""Compliance & Suitability Guardrail Agent: hard invariants and polytope projection."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from apms.config import EPSILON, TRADING_DAYS_PER_YEAR, RiskPolicy, get_risk_policy
from apms.market_data import ASSET_UNIVERSE


@dataclass(frozen=True)
class ClientMandate:
    """Client KYC, suitability, and investment mandate profile."""

    client_id: str
    client_name: str
    risk_tolerance: str  # Conservative | Moderate | Growth | Aggressive
    horizon_years: int
    initial_capital: float
    restricted_symbols: Tuple[str, ...] = ()
    cash_symbol: str = "SHY"


@dataclass
class ComplianceResult:
    """Audit result of pre-trade or post-trade compliance verification."""

    is_compliant: bool
    violations: List[str] = field(default_factory=list)
    adjustments_made: List[str] = field(default_factory=list)
    projected_volatility: float = 0.0
    equity_weight: float = 0.0
    cash_weight: float = 0.0
    max_single_weight: float = 0.0


class ComplianceGuardrailAgent:
    """
    Deterministic hard-constraint compliance engine.

    Never allows an unsuitable trade or policy breach to reach execution.
    """

    def is_asset_suitable(self, symbol: str, mandate: ClientMandate, policy: RiskPolicy) -> Tuple[bool, str]:
        """Check whether an asset is permissible under the client's mandate & risk policy."""
        if symbol in mandate.restricted_symbols:
            return False, f"{symbol} is explicitly restricted by client mandate"
        meta = ASSET_UNIVERSE.get(symbol)
        if meta is None:
            return False, f"{symbol} is outside approved institutional universe"
        if not policy.allow_high_vol_growth and meta.risk_tier == "High":
            return False, f"{symbol} (risk_tier=High) is unsuitable for {policy.name} profile"
        if mandate.horizon_years <= 2 and meta.asset_class == "Equity" and meta.risk_tier == "High":
            return False, f"{symbol} is unsuitable for short horizon ({mandate.horizon_years}y)"
        return True, "OK"

    def project_to_compliant_weights(
        self,
        proposed_weights: Dict[str, float],
        mandate: ClientMandate,
        cov_annual: Optional[pd.DataFrame] = None,
    ) -> Tuple[Dict[str, float], ComplianceResult]:
        """
        Project any proposed weight dictionary onto the strictly compliant polytope.

        Guarantees:
        - Zero unsuitable / restricted holdings
        - Non-negative weights summing to 1.0
        - Minimum cash buffer >= policy.min_cash_weight
        - Equity exposure <= policy.max_equity_weight
        - Single non-cash asset weight <= policy.max_single_asset_weight
        - Projected volatility <= policy.max_annual_volatility (when cov_annual provided)
        """
        policy = get_risk_policy(mandate.risk_tolerance)
        adjustments: List[str] = []

        # Sanitize negative / NaN weights
        clean: Dict[str, float] = {}
        for sym, val in proposed_weights.items():
            if val is None or not np.isfinite(val) or val < 0:
                adjustments.append(f"Clamped invalid/negative weight for {sym}")
                continue
            if val > 0:
                clean[sym] = float(val)

        # Ensure safe liquidity & fixed income anchors exist in universe
        cash_sym = mandate.cash_symbol
        defensive_pool = [s for s in (cash_sym, "BND", "LQD") if s in ASSET_UNIVERSE and s not in mandate.restricted_symbols]
        if cash_sym not in clean:
            clean[cash_sym] = 0.0
        for d_sym in defensive_pool:
            clean.setdefault(d_sym, 0.0)

        # 1. Remove unsuitable / restricted assets
        for sym in list(clean.keys()):
            if sym == cash_sym:
                continue
            ok, reason = self.is_asset_suitable(sym, mandate, policy)
            if not ok and clean[sym] > EPSILON:
                adjustments.append(f"Blocked unsuitable allocation: {reason} ({clean[sym]*100:.1f}%)")
                clean[cash_sym] += clean[sym]
                clean[sym] = 0.0

        # Normalize
        total = sum(clean.values())
        if total <= EPSILON:
            clean = {cash_sym: 1.0}
        else:
            clean = {k: v / total for k, v in clean.items()}

        # 2. Enforce equity ceiling
        equity_syms = [
            s for s in clean
            if ASSET_UNIVERSE.get(s) and ASSET_UNIVERSE[s].asset_class == "Equity" and clean[s] > 0
        ]
        eq_sum = sum(clean[s] for s in equity_syms)
        if eq_sum > policy.max_equity_weight + EPSILON:
            scale = policy.max_equity_weight / eq_sum
            excess = eq_sum - policy.max_equity_weight
            for s in equity_syms:
                clean[s] *= scale
            # Route excess into defensive fixed income / cash
            bonds = [s for s in ("BND", "LQD") if s in defensive_pool]
            if bonds:
                for b in bonds:
                    clean[b] += excess / len(bonds)
            else:
                clean[cash_sym] += excess
            adjustments.append(
                f"Scaled equity exposure from {eq_sum*100:.1f}% down to {policy.max_equity_weight*100:.1f}%"
            )

        # 3. Enforce single-asset concentration cap (non-cash assets)
        for _ in range(10):
            capped_excess = 0.0
            uncapped_defensive = []
            for s, w in list(clean.items()):
                if s == cash_sym:
                    continue
                if w > policy.max_single_asset_weight + EPSILON:
                    capped_excess += w - policy.max_single_asset_weight
                    clean[s] = policy.max_single_asset_weight
                    adjustments.append(
                        f"Capped {s} from {w*100:.1f}% to {policy.max_single_asset_weight*100:.1f}%"
                    )
                elif s in defensive_pool and w < policy.max_single_asset_weight - EPSILON:
                    uncapped_defensive.append(s)

            if capped_excess <= EPSILON:
                break
            if uncapped_defensive:
                for ds in uncapped_defensive:
                    room = policy.max_single_asset_weight - clean[ds]
                    add = min(room, capped_excess / len(uncapped_defensive))
                    clean[ds] += add
                    capped_excess -= add
            if capped_excess > EPSILON:
                clean[cash_sym] += capped_excess

        # 4. Enforce minimum cash reserve
        if clean.get(cash_sym, 0.0) < policy.min_cash_weight - EPSILON:
            deficit = policy.min_cash_weight - clean.get(cash_sym, 0.0)
            non_cash_sum = sum(w for s, w in clean.items() if s != cash_sym)
            if non_cash_sum > deficit + EPSILON:
                scale = (non_cash_sum - deficit) / non_cash_sum
                for s in list(clean.keys()):
                    if s != cash_sym:
                        clean[s] *= scale
                clean[cash_sym] = policy.min_cash_weight
                adjustments.append(f"Enforced min cash reserve of {policy.min_cash_weight*100:.1f}%")

        # 5. Enforce portfolio volatility ceiling via de-risking towards cash_sym
        if cov_annual is not None and not cov_annual.empty:
            for _ in range(25):
                syms = [s for s in clean if clean[s] > EPSILON and s in cov_annual.index]
                if not syms:
                    break
                w_vec = np.array([clean[s] for s in syms], dtype=float)
                sub_cov = cov_annual.loc[syms, syms].values
                port_vol = float(np.sqrt(max(w_vec @ sub_cov @ w_vec, 0.0)))
                if port_vol <= policy.max_annual_volatility + 1e-4:
                    break
                # Shift 10% of non-cash risky assets into cash_sym per iteration
                risky = [s for s in clean if s != cash_sym and clean[s] > EPSILON]
                if not risky:
                    break
                shift_amt = 0.0
                for s in risky:
                    delta = clean[s] * 0.12
                    clean[s] -= delta
                    shift_amt += delta
                clean[cash_sym] += shift_amt
                adjustments.append(
                    f"De-risked portfolio toward {cash_sym} to keep projected vol <= {policy.max_annual_volatility*100:.1f}%"
                )

        # Clean zeros and normalize to exact 1.0
        final_w = {s: round(float(w), 6) for s, w in clean.items() if w > 1e-5}
        tot = sum(final_w.values())
        if tot <= EPSILON:
            final_w = {cash_sym: 1.0}
        else:
            final_w = {s: round(w / tot, 6) for s, w in final_w.items()}
            diff = round(1.0 - sum(final_w.values()), 6)
            if abs(diff) > 0:
                anchor = cash_sym if cash_sym in final_w else max(final_w, key=final_w.get)
                final_w[anchor] = round(final_w[anchor] + diff, 6)

        audit = self.verify_weights(final_w, mandate, cov_annual=cov_annual)
        audit.adjustments_made = list(dict.fromkeys(adjustments))
        return final_w, audit

    def verify_weights(
        self,
        weights: Dict[str, float],
        mandate: ClientMandate,
        cov_annual: Optional[pd.DataFrame] = None,
    ) -> ComplianceResult:
        """Verify all portfolio suitability and math invariants on a weight map."""
        policy = get_risk_policy(mandate.risk_tolerance)
        violations: List[str] = []

        w_sum = sum(weights.values())
        if abs(w_sum - 1.0) > 1e-4:
            violations.append(f"Weight conservation failed: sum={w_sum:.6f} != 1.0")

        for sym, w in weights.items():
            if not np.isfinite(w) or w < -1e-6:
                violations.append(f"Negative or invalid weight for {sym}: {w}")
            if w > EPSILON and sym != mandate.cash_symbol:
                ok, reason = self.is_asset_suitable(sym, mandate, policy)
                if not ok:
                    violations.append(reason)
                if w > policy.max_single_asset_weight + 1e-3:
                    violations.append(
                        f"Concentration breach on {sym}: {w*100:.2f}% > {policy.max_single_asset_weight*100:.2f}%"
                    )

        eq_w = sum(
            w for s, w in weights.items()
            if ASSET_UNIVERSE.get(s) and ASSET_UNIVERSE[s].asset_class == "Equity"
        )
        if eq_w > policy.max_equity_weight + 1e-3:
            violations.append(
                f"Equity cap breach: {eq_w*100:.2f}% > {policy.max_equity_weight*100:.2f}%"
            )

        cash_w = weights.get(mandate.cash_symbol, 0.0)
        if cash_w < policy.min_cash_weight - 1e-3:
            violations.append(
                f"Min cash buffer breach: {cash_w*100:.2f}% < {policy.min_cash_weight*100:.2f}%"
            )

        non_cash_max = max(
            (w for s, w in weights.items() if s != mandate.cash_symbol),
            default=0.0,
        )

        proj_vol = 0.0
        if cov_annual is not None and not cov_annual.empty:
            syms = [s for s in weights if weights[s] > EPSILON and s in cov_annual.index]
            if syms:
                w_vec = np.array([weights[s] for s in syms], dtype=float)
                sub_cov = cov_annual.loc[syms, syms].values
                proj_vol = float(np.sqrt(max(w_vec @ sub_cov @ w_vec, 0.0)))
                if proj_vol > policy.max_annual_volatility + 2e-3:
                    violations.append(
                        f"Volatility ceiling breach: {proj_vol*100:.2f}% > {policy.max_annual_volatility*100:.2f}%"
                    )

        return ComplianceResult(
            is_compliant=(len(violations) == 0),
            violations=violations,
            projected_volatility=round(proj_vol, 4),
            equity_weight=round(eq_w, 4),
            cash_weight=round(cash_w, 4),
            max_single_weight=round(non_cash_max, 4),
        )

    def verify_trade_order(
        self,
        symbol: str,
        side: str,
        quantity: float,
        price: float,
        held_quantity: float,
        available_cash: float,
        mandate: ClientMandate,
        fee: float = 0.0,
    ) -> Tuple[bool, str]:
        """Pre-execution order-level invariant check."""
        if not np.isfinite(quantity) or quantity <= 0:
            return False, f"Invalid order quantity {quantity}"
        if not np.isfinite(price) or price <= 0:
            return False, f"Invalid order price {price}"
        side_u = side.upper()
        if side_u not in ("BUY", "SELL"):
            return False, f"Unsupported order side {side}"

        policy = get_risk_policy(mandate.risk_tolerance)
        if side_u == "BUY" and symbol != mandate.cash_symbol:
            ok, reason = self.is_asset_suitable(symbol, mandate, policy)
            if not ok:
                return False, f"Unsuitable BUY blocked: {reason}"

        if side_u == "BUY":
            needed = quantity * price + fee
            if needed > available_cash + 1e-4:
                return False, f"Insufficient cash: need {needed:.2f}, have {available_cash:.2f}"
        elif side_u == "SELL":
            if quantity > held_quantity + 1e-6:
                return False, f"Oversell blocked on {symbol}: sell {quantity:.4f} > held {held_quantity:.4f}"

        return True, "APPROVED"
