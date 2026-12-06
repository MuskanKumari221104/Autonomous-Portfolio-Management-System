"""Tests for Multi-Agent 50-Client 2-Year Simulation and Compliance Guardrail Invariants."""

from __future__ import annotations

import math

import numpy as np

from apms.agents import FleetSimulationEngine
from apms.compliance import ClientMandate, ComplianceGuardrailAgent
from apms.config import TRADING_DAYS_PER_YEAR, get_risk_policy
from apms.market_data import ASSET_UNIVERSE, fetch_price_history
from apms.risk_analytics import compute_returns


def test_adversarial_guardrail_blocks_unsuitable_and_repairs_weights():
    """Adversarial 100% high-vol NVDA + negative/NaN weights for Conservative mandate must project cleanly."""
    guardrail = ComplianceGuardrailAgent()
    mandate = ClientMandate(
        client_id="ADV-001",
        client_name="Adversarial Conservative",
        risk_tolerance="Conservative",
        horizon_years=2,
        initial_capital=500_000.0,
        restricted_symbols=("AAPL", "MSFT"),
    )

    prices_df, _ = fetch_price_history(list(ASSET_UNIVERSE.keys()), days=200, prefer_live=False)
    cov_annual = compute_returns(prices_df).cov() * TRADING_DAYS_PER_YEAR

    adversarial_weights = {
        "NVDA": 1.0,       # High-vol equity prohibited for Conservative
        "AAPL": 0.40,      # Explicitly restricted
        "TSLA": -0.25,     # Negative short + outside universe
        "SPY": float("nan"),
    }

    repaired, audit = guardrail.project_to_compliant_weights(
        adversarial_weights,
        mandate=mandate,
        cov_annual=cov_annual,
    )

    assert audit.is_compliant is True
    assert audit.violations == []
    assert len(audit.adjustments_made) >= 2
    assert math.isclose(sum(repaired.values()), 1.0, abs_tol=1e-4)
    assert all(v >= 0.0 for v in repaired.values())
    assert repaired.get("NVDA", 0.0) == 0.0
    assert repaired.get("AAPL", 0.0) == 0.0
    assert repaired.get("TSLA", 0.0) == 0.0

    policy = get_risk_policy("Conservative")
    assert audit.cash_weight >= policy.min_cash_weight - 1e-3
    assert audit.equity_weight <= policy.max_equity_weight + 1e-3
    assert audit.projected_volatility <= policy.max_annual_volatility + 2e-3


def test_order_level_invariants_prevent_oversell_and_negative_cash():
    """Pre-trade checks must strictly block overselling, negative cash, and restricted BUYs."""
    guardrail = ComplianceGuardrailAgent()
    mandate = ClientMandate(
        client_id="CL-TEST",
        client_name="Test Moderate",
        risk_tolerance="Moderate",
        horizon_years=5,
        initial_capital=100_000.0,
        restricted_symbols=("NVDA",),
    )

    # Oversell blocked
    ok_sell, msg_sell = guardrail.verify_trade_order(
        symbol="AAPL", side="SELL", quantity=15.0, price=190.0, held_quantity=10.0, available_cash=5000.0, mandate=mandate
    )
    assert ok_sell is False
    assert "Oversell" in msg_sell

    # Insufficient cash blocked
    ok_cash, msg_cash = guardrail.verify_trade_order(
        symbol="AAPL", side="BUY", quantity=50.0, price=190.0, held_quantity=0.0, available_cash=1000.0, mandate=mandate
    )
    assert ok_cash is False
    assert "Insufficient cash" in msg_cash

    # Restricted asset BUY blocked
    ok_rest, msg_rest = guardrail.verify_trade_order(
        symbol="NVDA", side="BUY", quantity=1.0, price=120.0, held_quantity=0.0, available_cash=5000.0, mandate=mandate
    )
    assert ok_rest is False
    assert "Unsuitable BUY" in msg_rest

    # Valid BUY approved
    ok_valid, _ = guardrail.verify_trade_order(
        symbol="AAPL", side="BUY", quantity=5.0, price=190.0, held_quantity=0.0, available_cash=5000.0, mandate=mandate
    )
    assert ok_valid is True


def test_50_client_2_year_simulation_zero_compliance_breaches():
    """Full 50-client 504-day multi-agent simulation must achieve zero compliance breaches or unsuitable trades."""
    engine = FleetSimulationEngine(tx_cost_bps=5.0)
    result = engine.run_simulation(num_clients=50, horizon_days=504, rebalance_interval_days=21, prefer_live=False)
    summary = result["summary"]

    assert summary["num_clients"] == 50
    assert summary["trading_days_simulated"] == 504
    assert summary["total_client_days"] == 25200
    assert summary["compliance_breaches"] == 0
    assert summary["unsuitable_trades"] == 0
    assert summary["total_trades_executed"] > 500
    assert summary["total_compliance_checks"] >= 50 * 24
    assert len(result["clients"]) == 50
    assert all(c["compliance_breaches"] == 0 for c in result["clients"])
    assert all(c["ending_nav"] > 0 for c in result["clients"])
