"""Database initialization and deterministic demo user/portfolio seeding."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from apms.market_data import ASSET_UNIVERSE
from app.core.security import hash_password
from app.database.session import Base, engine
from app.models.models import (
    Asset,
    Portfolio,
    PortfolioHolding,
    RiskProfile,
    Transaction,
    User,
    UserSetting,
)


def init_db_and_seed(db: Session) -> None:
    """Create tables if absent, populate asset catalog, and ensure demo user exists."""
    Base.metadata.create_all(bind=db.get_bind())

    # 1. Seed Asset catalog idempotently
    existing_assets = {a.symbol: a for a in db.query(Asset).all()}
    for sym, meta in ASSET_UNIVERSE.items():
        if sym not in existing_assets:
            asset = Asset(
                symbol=sym,
                name=meta.name,
                asset_class=meta.asset_class,
                sector=meta.sector,
                risk_tier=meta.risk_tier,
                description=meta.description,
            )
            db.add(asset)
            existing_assets[sym] = asset
    db.commit()
    existing_assets = {a.symbol: a for a in db.query(Asset).all()}

    # 2. Seed Demo User (admin@portfolio.demo / demo123)
    demo_email = "admin@portfolio.demo"
    demo_user = db.query(User).filter(User.email == demo_email).first()
    if demo_user is not None:
        return

    demo_user = User(
        email=demo_email,
        full_name="Alex Mercer (Demo PM)",
        hashed_password=hash_password("demo123"),
        is_active=True,
    )
    db.add(demo_user)
    db.flush()

    db.add(
        RiskProfile(
            user_id=demo_user.id,
            risk_tolerance="Moderate",
            investment_horizon_years=7,
            max_single_asset_weight=0.25,
            max_volatility_target=0.18,
        )
    )
    db.add(
        UserSetting(
            user_id=demo_user.id,
            risk_tolerance="Moderate",
            investment_horizon_years=7,
            preferred_benchmark="SPY",
            currency="USD",
            theme="dark",
        )
    )

    portfolio = Portfolio(
        user_id=demo_user.id,
        name="Alpha Core Multi-Asset Portfolio",
        cash_balance=14500.0,
        benchmark_symbol="SPY",
    )
    db.add(portfolio)
    db.flush()

    # Realistic multi-asset demo holdings
    demo_positions = [
        ("AAPL", 110.0, 168.50, "Core tech compounder"),
        ("MSFT", 68.0, 372.20, "Enterprise cloud & AI"),
        ("NVDA", 145.0, 96.40, "AI semiconductor growth"),
        ("JPM", 72.0, 189.10, "Financials & net interest income"),
        ("SPY", 45.0, 498.00, "Broad US equity core"),
        ("BND", 260.0, 71.20, "Investment-grade bond ballast"),
        ("GLD", 55.0, 208.40, "Inflation & tail-risk hedge"),
        ("SHY", 120.0, 81.90, "Short-duration Treasury liquidity"),
    ]

    now = datetime.now(timezone.utc)
    for idx, (sym, qty, avg_px, note) in enumerate(demo_positions):
        asset = existing_assets[sym]
        db.add(
            PortfolioHolding(
                portfolio_id=portfolio.id,
                asset_id=asset.id,
                quantity=qty,
                avg_purchase_price=avg_px,
                notes=note,
            )
        )
        db.add(
            Transaction(
                portfolio_id=portfolio.id,
                symbol=sym,
                transaction_type="BUY",
                quantity=qty,
                price=avg_px,
                total_amount=round(qty * avg_px, 2),
                notes=f"Initial allocation: {note}",
                executed_at=now - timedelta(days=45 - idx * 4),
            )
        )

    # Add a partial rebalance trim for realistic transaction history
    db.add(
        Transaction(
            portfolio_id=portfolio.id,
            symbol="NVDA",
            transaction_type="SELL",
            quantity=15.0,
            price=124.20,
            total_amount=1863.0,
            notes="Autonomous concentration trim",
            executed_at=now - timedelta(days=6),
        )
    )
    db.add(
        Transaction(
            portfolio_id=portfolio.id,
            symbol="BND",
            transaction_type="BUY",
            quantity=25.0,
            price=72.40,
            total_amount=1810.0,
            notes="Reinvest trim into investment-grade fixed income",
            executed_at=now - timedelta(days=5),
        )
    )

    db.commit()
