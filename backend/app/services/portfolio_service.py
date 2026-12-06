"""Portfolio, Risk, Optimization, ML Recommendations, and Simulated Transaction services."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from apms.agents import generate_portfolio_insights
from apms.config import get_risk_policy
from apms.market_data import ASSET_UNIVERSE, fetch_price_history, get_current_prices
from apms.ml_models import forecast_universe_expected_returns, predict_portfolio_risk
from apms.optimizer import optimize_portfolio
from apms.risk_analytics import compute_correlation_matrix, compute_risk_metrics
from app.models.models import (
    Asset,
    OptimizationResult,
    Portfolio,
    PortfolioHolding,
    Recommendation,
    RiskProfile,
    Transaction,
    User,
    UserSetting,
)
from app.schemas.schemas import (
    HoldingCreateRequest,
    HoldingUpdateRequest,
    OptimizeRequest,
    TransactionCreateRequest,
)


def get_or_create_portfolio(db: Session, user: User) -> Portfolio:
    """Fetch user's primary portfolio or initialize a clean one."""
    portfolio = db.query(Portfolio).filter(Portfolio.user_id == user.id).first()
    if portfolio is None:
        portfolio = Portfolio(
            user_id=user.id,
            name="Primary Investment Portfolio",
            cash_balance=50000.0,
            benchmark_symbol="SPY",
        )
        db.add(portfolio)
        db.commit()
        db.refresh(portfolio)
    return portfolio


def get_user_settings_record(db: Session, user: User) -> Tuple[UserSetting, RiskProfile]:
    """Ensure UserSetting and RiskProfile exist for a user."""
    setting = db.query(UserSetting).filter(UserSetting.user_id == user.id).first()
    if setting is None:
        setting = UserSetting(user_id=user.id)
        db.add(setting)
    profile = db.query(RiskProfile).filter(RiskProfile.user_id == user.id).first()
    if profile is None:
        profile = RiskProfile(user_id=user.id)
        db.add(profile)
    db.commit()
    db.refresh(setting)
    db.refresh(profile)
    return setting, profile


def _get_or_create_asset(db: Session, symbol: str) -> Asset:
    sym = symbol.upper().strip()
    asset = db.query(Asset).filter(Asset.symbol == sym).first()
    if asset is not None:
        return asset
    meta = ASSET_UNIVERSE.get(sym)
    asset = Asset(
        symbol=sym,
        name=meta.name if meta else f"{sym} Corp.",
        asset_class=meta.asset_class if meta else "Equity",
        sector=meta.sector if meta else "Custom",
        risk_tier=meta.risk_tier if meta else "Medium",
        description=meta.description if meta else "Custom user-added security.",
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return asset


def get_enriched_holdings(db: Session, portfolio: Portfolio) -> Tuple[List[dict], dict]:
    """Return enriched holdings list and portfolio valuation totals."""
    rows = (
        db.query(PortfolioHolding)
        .filter(PortfolioHolding.portfolio_id == portfolio.id)
        .all()
    )
    if not rows:
        return [], {
            "total_market_value": 0.0,
            "total_cost_basis": 0.0,
            "cash_balance": round(portfolio.cash_balance, 2),
            "total_portfolio_value": round(portfolio.cash_balance, 2),
            "total_profit_loss": 0.0,
            "total_return_pct": 0.0,
            "daily_change_value": 0.0,
            "daily_change_pct": 0.0,
            "data_source": "synthetic_fallback",
        }

    symbols = [r.asset.symbol for r in rows]
    latest_px, prev_px, data_source = get_current_prices(symbols, prefer_live=False)

    total_mv = 0.0
    total_cost = 0.0
    total_prev_mv = 0.0
    items = []

    for r in rows:
        sym = r.asset.symbol
        cur = float(latest_px.get(sym, r.avg_purchase_price))
        prv = float(prev_px.get(sym, cur))
        mv = r.quantity * cur
        prev_mv = r.quantity * prv
        cost = r.quantity * r.avg_purchase_price
        pnl = mv - cost
        ret_pct = ((mv / cost) - 1.0) * 100.0 if cost > 0 else 0.0
        day_pct = ((cur / prv) - 1.0) * 100.0 if prv > 0 else 0.0

        total_mv += mv
        total_prev_mv += prev_mv
        total_cost += cost

        items.append(
            {
                "id": r.id,
                "symbol": sym,
                "name": r.asset.name,
                "asset_class": r.asset.asset_class,
                "sector": r.asset.sector,
                "risk_tier": r.asset.risk_tier,
                "quantity": round(r.quantity, 4),
                "avg_purchase_price": round(r.avg_purchase_price, 2),
                "current_price": round(cur, 2),
                "market_value": round(mv, 2),
                "cost_basis": round(cost, 2),
                "profit_loss": round(pnl, 2),
                "return_pct": round(ret_pct, 2),
                "daily_change_pct": round(day_pct, 2),
                "allocation_pct": 0.0,
                "notes": r.notes,
                "data_source": data_source,
            }
        )

    total_port_val = total_mv + portfolio.cash_balance
    for item in items:
        item["allocation_pct"] = round((item["market_value"] / total_mv) * 100.0, 2) if total_mv > 0 else 0.0

    items.sort(key=lambda x: x["market_value"], reverse=True)
    total_pnl = total_mv - total_cost
    total_ret_pct = ((total_mv / total_cost) - 1.0) * 100.0 if total_cost > 0 else 0.0
    day_val = total_mv - total_prev_mv
    day_pct = ((total_mv / total_prev_mv) - 1.0) * 100.0 if total_prev_mv > 0 else 0.0

    totals = {
        "total_market_value": round(total_mv, 2),
        "total_cost_basis": round(total_cost, 2),
        "cash_balance": round(portfolio.cash_balance, 2),
        "total_portfolio_value": round(total_port_val, 2),
        "total_profit_loss": round(total_pnl, 2),
        "total_return_pct": round(total_ret_pct, 2),
        "daily_change_value": round(day_val, 2),
        "daily_change_pct": round(day_pct, 2),
        "data_source": data_source,
    }
    return items, totals


def add_holding(db: Session, portfolio: Portfolio, req: HoldingCreateRequest) -> dict:
    """Create or merge a holding in the user's portfolio book."""
    asset = _get_or_create_asset(db, req.symbol)
    existing = (
        db.query(PortfolioHolding)
        .filter(PortfolioHolding.portfolio_id == portfolio.id, PortfolioHolding.asset_id == asset.id)
        .first()
    )
    if existing is not None:
        new_qty = existing.quantity + req.quantity
        new_avg = (
            (existing.quantity * existing.avg_purchase_price) + (req.quantity * req.avg_purchase_price)
        ) / new_qty
        existing.quantity = new_qty
        existing.avg_purchase_price = round(new_avg, 4)
        if req.notes:
            existing.notes = req.notes
    else:
        holding = PortfolioHolding(
            portfolio_id=portfolio.id,
            asset_id=asset.id,
            quantity=req.quantity,
            avg_purchase_price=req.avg_purchase_price,
            notes=req.notes,
        )
        db.add(holding)

    db.add(
        Transaction(
            portfolio_id=portfolio.id,
            symbol=asset.symbol,
            transaction_type="BUY",
            quantity=req.quantity,
            price=req.avg_purchase_price,
            total_amount=round(req.quantity * req.avg_purchase_price, 2),
            notes=req.notes or "Added via Portfolio Book",
        )
    )
    db.commit()

    items, _ = get_enriched_holdings(db, portfolio)
    for item in items:
        if item["symbol"] == asset.symbol:
            return item
    raise HTTPException(status_code=500, detail="Failed to retrieve created holding.")


def update_holding(db: Session, portfolio: Portfolio, holding_id: int, req: HoldingUpdateRequest) -> dict:
    """Edit quantity, cost basis, or notes on an existing holding."""
    holding = (
        db.query(PortfolioHolding)
        .filter(PortfolioHolding.id == holding_id, PortfolioHolding.portfolio_id == portfolio.id)
        .first()
    )
    if holding is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Holding not found.")

    if req.quantity is not None:
        holding.quantity = req.quantity
    if req.avg_purchase_price is not None:
        holding.avg_purchase_price = req.avg_purchase_price
    if req.notes is not None:
        holding.notes = req.notes

    db.commit()
    items, _ = get_enriched_holdings(db, portfolio)
    for item in items:
        if item["id"] == holding_id:
            return item
    raise HTTPException(status_code=404, detail="Holding not found after update.")


def delete_holding(db: Session, portfolio: Portfolio, holding_id: int) -> None:
    """Remove a holding from the portfolio book."""
    holding = (
        db.query(PortfolioHolding)
        .filter(PortfolioHolding.id == holding_id, PortfolioHolding.portfolio_id == portfolio.id)
        .first()
    )
    if holding is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Holding not found.")
    db.delete(holding)
    db.commit()


def execute_simulated_transaction(db: Session, portfolio: Portfolio, req: TransactionCreateRequest) -> Transaction:
    """Execute a simulated BUY/SELL order and update portfolio holdings & cash balance."""
    sym = req.symbol.upper().strip()
    asset = _get_or_create_asset(db, sym)
    latest_px, _, _ = get_current_prices([sym], prefer_live=False)
    exec_price = float(req.price if req.price is not None else latest_px.get(sym, 100.0))
    total_amount = round(req.quantity * exec_price, 2)

    holding = (
        db.query(PortfolioHolding)
        .filter(PortfolioHolding.portfolio_id == portfolio.id, PortfolioHolding.asset_id == asset.id)
        .first()
    )

    if req.transaction_type == "BUY":
        if total_amount > portfolio.cash_balance + 1e-4:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient simulated cash balance (${portfolio.cash_balance:,.2f}) for ${total_amount:,.2f} order.",
            )
        portfolio.cash_balance = round(portfolio.cash_balance - total_amount, 2)
        if holding is None:
            holding = PortfolioHolding(
                portfolio_id=portfolio.id,
                asset_id=asset.id,
                quantity=req.quantity,
                avg_purchase_price=exec_price,
                notes=req.notes,
            )
            db.add(holding)
        else:
            new_qty = holding.quantity + req.quantity
            new_avg = ((holding.quantity * holding.avg_purchase_price) + total_amount) / new_qty
            holding.quantity = round(new_qty, 6)
            holding.avg_purchase_price = round(new_avg, 4)
    else:  # SELL
        if holding is None or req.quantity > holding.quantity + 1e-6:
            held_qty = holding.quantity if holding else 0.0
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot sell {req.quantity} shares of {sym}; only {held_qty:.4f} held.",
            )
        portfolio.cash_balance = round(portfolio.cash_balance + total_amount, 2)
        remaining = holding.quantity - req.quantity
        if remaining <= 1e-6:
            db.delete(holding)
        else:
            holding.quantity = round(remaining, 6)

    txn = Transaction(
        portfolio_id=portfolio.id,
        symbol=sym,
        transaction_type=req.transaction_type,
        quantity=req.quantity,
        price=round(exec_price, 4),
        total_amount=total_amount,
        notes=req.notes or f"Simulated {req.transaction_type} order",
        executed_at=datetime.now(timezone.utc),
    )
    db.add(txn)
    db.commit()
    db.refresh(txn)
    return txn


def _portfolio_weights_and_prices(holdings: List[dict], benchmark: str, days: int = 260):
    symbols = [h["symbol"] for h in holdings]
    fetch_syms = list(dict.fromkeys(symbols + [benchmark]))
    prices_df, data_source = fetch_price_history(fetch_syms, days=days, prefer_live=False)
    total_mv = sum(h["market_value"] for h in holdings)
    weights = {h["symbol"]: (h["market_value"] / total_mv) for h in holdings} if total_mv > 0 else {}
    return weights, prices_df, data_source


def build_dashboard_summary(db: Session, user: User) -> dict:
    """Compute complete dynamic dashboard metrics, allocation, top/bottom performers, and AI insights."""
    portfolio = get_or_create_portfolio(db, user)
    setting, _ = get_user_settings_record(db, user)
    holdings, totals = get_enriched_holdings(db, portfolio)
    benchmark = setting.preferred_benchmark or portfolio.benchmark_symbol or "SPY"

    # Asset class allocation
    class_totals: Dict[str, float] = defaultdict(float)
    for h in holdings:
        class_totals[h["asset_class"]] += h["market_value"]
    if portfolio.cash_balance > 0:
        class_totals["Liquid Cash"] += portfolio.cash_balance

    total_with_cash = totals["total_portfolio_value"] or 1.0
    asset_allocation = [
        {
            "name": k,
            "value": round(v, 2),
            "percentage": round((v / total_with_cash) * 100.0, 2),
        }
        for k, v in sorted(class_totals.items(), key=lambda kv: kv[1], reverse=True)
    ]

    # Risk & ML calculations
    if holdings:
        weights, prices_df, _ = _portfolio_weights_and_prices(holdings, benchmark=benchmark, days=260)
        risk_metrics = compute_risk_metrics(prices_df, weights, benchmark_symbol=benchmark)
        risk_pred = predict_portfolio_risk(prices_df, weights, benchmark_symbol=benchmark)
        corr_data = compute_correlation_matrix(prices_df, [h["symbol"] for h in holdings])
        forecasts = forecast_universe_expected_returns(
            prices_df, [h["symbol"] for h in holdings[:6]], benchmark_symbol=benchmark
        )
        insights = generate_portfolio_insights(
            holdings=holdings,
            risk_metrics=risk_metrics,
            correlation_data=corr_data,
            risk_prediction=risk_pred,
            forecasts=forecasts,
            risk_tolerance=setting.risk_tolerance,
        )
    else:
        risk_metrics = {
            "sharpe_ratio": 0.0,
            "annualized_volatility": 0.0,
            "max_drawdown": 0.0,
        }
        risk_pred = {
            "risk_score": 0.0,
            "risk_category": "Low",
            "risk_explanation": "Add assets to compute portfolio risk score.",
        }
        insights = generate_portfolio_insights([], {}, {}, risk_pred, {}, setting.risk_tolerance)

    by_return = sorted(holdings, key=lambda h: h["return_pct"], reverse=True)
    top_performers = by_return[:3]
    underperformers = sorted(holdings, key=lambda h: h["return_pct"])[:3]

    recent_txns = (
        db.query(Transaction)
        .filter(Transaction.portfolio_id == portfolio.id)
        .order_by(Transaction.executed_at.desc(), Transaction.id.desc())
        .limit(6)
        .all()
    )

    return {
        "portfolio_name": portfolio.name,
        "currency": setting.currency,
        "risk_tolerance": setting.risk_tolerance,
        "benchmark": benchmark,
        **totals,
        "risk_score": risk_pred["risk_score"],
        "risk_category": risk_pred["risk_category"],
        "risk_explanation": risk_pred["risk_explanation"],
        "sharpe_ratio": risk_metrics["sharpe_ratio"],
        "annualized_volatility": risk_metrics["annualized_volatility"],
        "max_drawdown": risk_metrics["max_drawdown"],
        "asset_allocation": asset_allocation,
        "holdings_count": len(holdings),
        "top_performers": top_performers,
        "underperformers": underperformers,
        "recent_transactions": [
            {
                "id": t.id,
                "symbol": t.symbol,
                "transaction_type": t.transaction_type,
                "quantity": t.quantity,
                "price": t.price,
                "total_amount": t.total_amount,
                "notes": t.notes,
                "executed_at": t.executed_at,
            }
            for t in recent_txns
        ],
        "ai_insights": insights[:4],
    }


def build_dashboard_performance(db: Session, user: User, days: int = 180) -> dict:
    """Return historical portfolio value vs benchmark series."""
    portfolio = get_or_create_portfolio(db, user)
    setting, _ = get_user_settings_record(db, user)
    holdings, totals = get_enriched_holdings(db, portfolio)
    benchmark = setting.preferred_benchmark or "SPY"

    if not holdings:
        return {"benchmark": benchmark, "series": [], "data_source": "synthetic_fallback"}

    weights, prices_df, data_source = _portfolio_weights_and_prices(holdings, benchmark=benchmark, days=days)
    metrics = compute_risk_metrics(prices_df, weights, benchmark_symbol=benchmark)
    base_val = totals["total_market_value"] or 100000.0
    last_idx = metrics["performance_series"][-1]["portfolio_index"] if metrics["performance_series"] else 100.0
    scale = base_val / last_idx if last_idx > 0 else 1.0

    series = [
        {
            "date": pt["date"],
            "portfolio_value": round(pt["portfolio_index"] * scale, 2),
            "benchmark_value": round(pt["benchmark_index"] * scale, 2),
        }
        for pt in metrics["performance_series"]
    ]
    return {"benchmark": benchmark, "series": series, "data_source": data_source}


def build_risk_analytics(db: Session, user: User) -> dict:
    """Compute complete Risk Analytics & Correlation payload."""
    portfolio = get_or_create_portfolio(db, user)
    setting, _ = get_user_settings_record(db, user)
    holdings, _ = get_enriched_holdings(db, portfolio)
    benchmark = setting.preferred_benchmark or "SPY"

    if not holdings:
        return {
            "metrics": compute_risk_metrics(fetch_price_history(["SPY"], days=60, prefer_live=False)[0], {}, benchmark),
            "risk_prediction": {"risk_score": 0, "risk_category": "Low", "risk_explanation": "No holdings."},
            "correlation": {"symbols": [], "matrix": [], "high_correlation_pairs": []},
            "data_source": "synthetic_fallback",
        }

    weights, prices_df, data_source = _portfolio_weights_and_prices(holdings, benchmark=benchmark, days=360)
    metrics = compute_risk_metrics(prices_df, weights, benchmark_symbol=benchmark)
    risk_pred = predict_portfolio_risk(prices_df, weights, benchmark_symbol=benchmark)
    corr = compute_correlation_matrix(prices_df, [h["symbol"] for h in holdings])
    return {
        "benchmark": benchmark,
        "metrics": metrics,
        "risk_prediction": risk_pred,
        "correlation": corr,
        "data_source": data_source,
    }


def run_optimization_for_user(db: Session, user: User, req: OptimizeRequest) -> dict:
    """Run mathematical optimization enriched with chronological ML forecasts and persist result."""
    portfolio = get_or_create_portfolio(db, user)
    holdings, _ = get_enriched_holdings(db, portfolio)
    total_mv = sum(h["market_value"] for h in holdings)
    current_weights = {h["symbol"]: h["market_value"] / total_mv for h in holdings} if total_mv > 0 else {}

    symbols = [s.upper().strip() for s in req.symbols]
    prices_df, data_source = fetch_price_history(list(dict.fromkeys(symbols + ["SPY"])), days=360, prefer_live=False)
    forecasts = forecast_universe_expected_returns(prices_df, symbols, benchmark_symbol="SPY")
    ml_mu = {sym: fc["expected_annual_return_pct"] / 100.0 for sym, fc in forecasts.items()}

    result = optimize_portfolio(
        prices_df=prices_df,
        symbols=symbols,
        strategy=req.strategy,
        budget=req.budget,
        risk_tolerance=req.risk_tolerance,
        investment_horizon_years=req.investment_horizon_years,
        max_asset_weight=req.max_asset_weight,
        target_return=req.target_return,
        current_weights=current_weights,
        expected_returns_override=ml_mu,
    )
    result["data_source"] = data_source
    result["ml_forecasts"] = list(forecasts.values())

    record = OptimizationResult(
        portfolio_id=portfolio.id,
        strategy=result["strategy"],
        budget=result["budget"],
        risk_tolerance=result["risk_tolerance"],
        expected_return_pct=result["expected_annual_return_pct"],
        expected_volatility_pct=result["expected_annual_volatility_pct"],
        sharpe_ratio=result["sharpe_ratio"],
        weights_json=json.dumps(result["weights"]),
        explanation=result["explanation"],
    )
    db.add(record)
    db.commit()
    return result


def build_recommendations_for_user(db: Session, user: User) -> dict:
    """Generate and persist real metric-backed AI recommendations and asset forecasts."""
    portfolio = get_or_create_portfolio(db, user)
    setting, _ = get_user_settings_record(db, user)
    holdings, _ = get_enriched_holdings(db, portfolio)
    benchmark = setting.preferred_benchmark or "SPY"

    if not holdings:
        insights = generate_portfolio_insights([], {}, {}, {}, {}, setting.risk_tolerance)
        return {
            "risk_tolerance": setting.risk_tolerance,
            "policy": get_risk_policy(setting.risk_tolerance).__dict__,
            "recommendations": insights,
            "forecasts": [],
            "data_source": "synthetic_fallback",
        }

    weights, prices_df, data_source = _portfolio_weights_and_prices(holdings, benchmark=benchmark, days=360)
    risk_metrics = compute_risk_metrics(prices_df, weights, benchmark_symbol=benchmark)
    risk_pred = predict_portfolio_risk(prices_df, weights, benchmark_symbol=benchmark)
    corr = compute_correlation_matrix(prices_df, [h["symbol"] for h in holdings])
    forecasts = forecast_universe_expected_returns(
        prices_df, [h["symbol"] for h in holdings], benchmark_symbol=benchmark
    )
    insights = generate_portfolio_insights(
        holdings=holdings,
        risk_metrics=risk_metrics,
        correlation_data=corr,
        risk_prediction=risk_pred,
        forecasts=forecasts,
        risk_tolerance=setting.risk_tolerance,
    )

    # Refresh persisted recommendations for auditability
    db.query(Recommendation).filter(Recommendation.portfolio_id == portfolio.id).delete()
    for item in insights:
        db.add(
            Recommendation(
                portfolio_id=portfolio.id,
                category=item["category"],
                severity=item["severity"],
                title=item["title"],
                description=item["description"],
                metric_name=item["metric_name"],
                metric_value=item["metric_value"],
                suggested_action=item["suggested_action"],
            )
        )
    db.commit()

    return {
        "risk_tolerance": setting.risk_tolerance,
        "policy": get_risk_policy(setting.risk_tolerance).__dict__,
        "risk_prediction": risk_pred,
        "recommendations": insights,
        "forecasts": list(forecasts.values()),
        "data_source": data_source,
    }
