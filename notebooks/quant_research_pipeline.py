"""Reproducible research script demonstrating Model 1, Model 2, Model 3, and 50-Client Simulation."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from apms.market_data import fetch_price_history
from apms.ml_models import forecast_asset_returns, predict_portfolio_risk
from apms.optimizer import optimize_portfolio
from apms.risk_analytics import compute_risk_metrics


def run_research():
    symbols = ["AAPL", "MSFT", "NVDA", "SPY", "BND", "GLD", "SHY"]
    prices_df, source = fetch_price_history(symbols, days=504, prefer_live=False)
    print(f"Loaded {len(prices_df)} trading days ({source})")

    for sym in ["AAPL", "NVDA", "BND"]:
        fc = forecast_asset_returns(prices_df, sym)
        print(f"Forecast {sym}: {fc['model_used']} | Ann Est={fc['expected_annual_return_pct']}% | OOS RMSE={fc['out_of_sample_rmse_pct']}%")

    opt = optimize_portfolio(prices_df, symbols, strategy="max_sharpe", risk_tolerance="Moderate")
    print("Optimized Max Sharpe Weights:", opt["weights"])
    risk_pred = predict_portfolio_risk(prices_df, opt["weights"])
    print("Predicted Risk Score:", risk_pred["risk_score"], risk_pred["risk_category"])
    metrics = compute_risk_metrics(prices_df, opt["weights"])
    print("Realized Sharpe:", metrics["sharpe_ratio"], "MaxDD:", metrics["max_drawdown"], "%")


if __name__ == "__main__":
    run_research()
