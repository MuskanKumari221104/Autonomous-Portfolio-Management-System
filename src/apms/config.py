"""Configuration, risk tolerance policies, and suitability invariants."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple


TRADING_DAYS_PER_YEAR: int = 252
DEFAULT_RISK_FREE_RATE: float = 0.0425  # 4.25% annualized US T-bill benchmark
EPSILON: float = 1e-6


@dataclass(frozen=True)
class RiskPolicy:
    """Hard compliance and suitability policy for a client risk profile."""

    name: str
    max_equity_weight: float
    max_single_asset_weight: float
    min_cash_weight: float
    max_annual_volatility: float
    max_drawdown_limit: float
    min_diversification_assets: int
    allow_high_vol_growth: bool
    rebalance_drift_threshold: float


RISK_POLICIES: Dict[str, RiskPolicy] = {
    "Conservative": RiskPolicy(
        name="Conservative",
        max_equity_weight=0.35,
        max_single_asset_weight=0.20,
        min_cash_weight=0.10,
        max_annual_volatility=0.11,
        max_drawdown_limit=0.12,
        min_diversification_assets=4,
        allow_high_vol_growth=False,
        rebalance_drift_threshold=0.04,
    ),
    "Moderate": RiskPolicy(
        name="Moderate",
        max_equity_weight=0.65,
        max_single_asset_weight=0.25,
        min_cash_weight=0.05,
        max_annual_volatility=0.18,
        max_drawdown_limit=0.22,
        min_diversification_assets=4,
        allow_high_vol_growth=True,
        rebalance_drift_threshold=0.05,
    ),
    "Growth": RiskPolicy(
        name="Growth",
        max_equity_weight=0.85,
        max_single_asset_weight=0.30,
        min_cash_weight=0.03,
        max_annual_volatility=0.24,
        max_drawdown_limit=0.28,
        min_diversification_assets=4,
        allow_high_vol_growth=True,
        rebalance_drift_threshold=0.06,
    ),
    "Aggressive": RiskPolicy(
        name="Aggressive",
        max_equity_weight=0.95,
        max_single_asset_weight=0.35,
        min_cash_weight=0.02,
        max_annual_volatility=0.32,
        max_drawdown_limit=0.35,
        min_diversification_assets=3,
        allow_high_vol_growth=True,
        rebalance_drift_threshold=0.07,
    ),
}


def get_risk_policy(risk_tolerance: str) -> RiskPolicy:
    """Return the RiskPolicy matching a risk tolerance label (case-insensitive)."""
    normalized = (risk_tolerance or "Moderate").strip().capitalize()
    if normalized not in RISK_POLICIES:
        return RISK_POLICIES["Moderate"]
    return RISK_POLICIES[normalized]


# Supported optimization strategies
OPTIMIZATION_STRATEGIES: Tuple[str, ...] = (
    "max_sharpe",
    "min_volatility",
    "risk_parity",
    "equal_weight",
    "target_return",
)
