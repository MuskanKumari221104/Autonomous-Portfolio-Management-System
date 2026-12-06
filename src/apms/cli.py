"""One-command CLI entrypoint for the 50-Client 2-Year Multi-Agent Portfolio Simulation."""

from __future__ import annotations

import json
import sys

from apms.agents import FleetSimulationEngine
from apms.market_data import fetch_price_history
from apms.ml_models import forecast_asset_returns


def main() -> int:
    print("=" * 72)
    print("Autonomous Portfolio Management System (APMS) — Multi-Agent Engine")
    print("=" * 72)

    engine = FleetSimulationEngine(tx_cost_bps=5.0)
    result = engine.run_simulation(num_clients=50, horizon_days=504, rebalance_interval_days=21, prefer_live=False)
    summary = result["summary"]

    print(f"Clients Simulated       : {summary['num_clients']}")
    print(f"Horizon (Trading Days)  : {summary['trading_days_simulated']} ({summary['total_client_days']} client-days)")
    print(f"Market Data Source      : {summary['data_source']}")
    print(f"Initial Fleet AUM       : ${summary['total_initial_aum']:,.2f}")
    print(f"Ending Fleet AUM        : ${summary['total_ending_aum']:,.2f}")
    print(f"Avg Annualized Return   : {summary['avg_annualized_return_pct']:.2f}%")
    print(f"Avg Sharpe Ratio        : {summary['avg_sharpe_ratio']:.3f}")
    print(f"Avg Max Drawdown        : {summary['avg_max_drawdown_pct']:.2f}%")
    print(f"Total Trades Executed   : {summary['total_trades_executed']}")
    print(f"Compliance Checks Run   : {summary['total_compliance_checks']}")
    print(f"Guardrail Repairs       : {summary['guardrail_adjustments']}")
    print(f"Compliance Breaches     : {summary['compliance_breaches']}")
    print(f"Unsuitable Trades       : {summary['unsuitable_trades']}")
    print(f"Runtime                 : {summary['execution_time_seconds']:.3f}s")
    print(
        f"Rebalance Latency (ms)  : p50={summary['rebalance_latency_p50_ms']} | "
        f"p95={summary['rebalance_latency_p95_ms']} | p99={summary['rebalance_latency_p99_ms']}"
    )

    prices_df, _ = fetch_price_history(["SPY", "AAPL", "BND"], days=350, prefer_live=False)
    fc = forecast_asset_returns(prices_df, "AAPL")
    print("-" * 72)
    print(
        f"Sample Chronological ML Forecast (AAPL): model={fc['model_used']}, "
        f"expected_ann={fc['expected_annual_return_pct']}%, "
        f"oos_rmse={fc['out_of_sample_rmse_pct']}%, trend={fc['trend_indicator']}"
    )
    print("=" * 72)

    if summary["compliance_breaches"] != 0 or summary["unsuitable_trades"] != 0:
        print("ERROR: Compliance invariant violated!", file=sys.stderr)
        return 1

    if "--json" in sys.argv:
        print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
