"""Database models for Users, Portfolios, Holdings, Assets, Transactions, Risk, Optimization, Recommendations, Settings."""

from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    full_name = Column(String(150), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    portfolios = relationship("Portfolio", back_populates="owner", cascade="all, delete-orphan")
    risk_profile = relationship("RiskProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    settings = relationship("UserSetting", back_populates="user", uselist=False, cascade="all, delete-orphan")


class Portfolio(Base):
    __tablename__ = "portfolios"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(120), nullable=False, default="Core Autonomous Portfolio")
    cash_balance = Column(Float, nullable=False, default=15000.0)
    benchmark_symbol = Column(String(20), nullable=False, default="SPY")
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    owner = relationship("User", back_populates="portfolios")
    holdings = relationship("PortfolioHolding", back_populates="portfolio", cascade="all, delete-orphan")
    transactions = relationship("Transaction", back_populates="portfolio", cascade="all, delete-orphan")
    optimizations = relationship("OptimizationResult", back_populates="portfolio", cascade="all, delete-orphan")
    recommendations = relationship("Recommendation", back_populates="portfolio", cascade="all, delete-orphan")


class Asset(Base):
    __tablename__ = "assets"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(20), unique=True, nullable=False, index=True)
    name = Column(String(180), nullable=False)
    asset_class = Column(String(60), nullable=False, default="Equity")
    sector = Column(String(80), nullable=False, default="Broad Market")
    risk_tier = Column(String(30), nullable=False, default="Medium")
    description = Column(Text, nullable=True)

    holdings = relationship("PortfolioHolding", back_populates="asset")


class PortfolioHolding(Base):
    __tablename__ = "portfolio_holdings"
    __table_args__ = (
        UniqueConstraint("portfolio_id", "asset_id", name="uq_portfolio_asset"),
        CheckConstraint("quantity > 0", name="ck_holding_qty_pos"),
        CheckConstraint("avg_purchase_price > 0", name="ck_holding_price_pos"),
    )

    id = Column(Integer, primary_key=True, index=True)
    portfolio_id = Column(Integer, ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False, index=True)
    asset_id = Column(Integer, ForeignKey("assets.id", ondelete="CASCADE"), nullable=False, index=True)
    quantity = Column(Float, nullable=False)
    avg_purchase_price = Column(Float, nullable=False)
    notes = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    portfolio = relationship("Portfolio", back_populates="holdings")
    asset = relationship("Asset", back_populates="holdings")


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_txn_qty_pos"),
        CheckConstraint("price > 0", name="ck_txn_price_pos"),
    )

    id = Column(Integer, primary_key=True, index=True)
    portfolio_id = Column(Integer, ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    transaction_type = Column(String(10), nullable=False)  # BUY | SELL
    quantity = Column(Float, nullable=False)
    price = Column(Float, nullable=False)
    total_amount = Column(Float, nullable=False)
    notes = Column(String(255), nullable=True)
    executed_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)

    portfolio = relationship("Portfolio", back_populates="transactions")


class RiskProfile(Base):
    __tablename__ = "risk_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    risk_tolerance = Column(String(40), nullable=False, default="Moderate")
    investment_horizon_years = Column(Integer, nullable=False, default=7)
    max_single_asset_weight = Column(Float, nullable=False, default=0.25)
    max_volatility_target = Column(Float, nullable=False, default=0.18)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    user = relationship("User", back_populates="risk_profile")


class OptimizationResult(Base):
    __tablename__ = "optimization_results"

    id = Column(Integer, primary_key=True, index=True)
    portfolio_id = Column(Integer, ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False, index=True)
    strategy = Column(String(40), nullable=False)
    budget = Column(Float, nullable=False)
    risk_tolerance = Column(String(40), nullable=False)
    expected_return_pct = Column(Float, nullable=False)
    expected_volatility_pct = Column(Float, nullable=False)
    sharpe_ratio = Column(Float, nullable=False)
    weights_json = Column(Text, nullable=False)
    explanation = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    portfolio = relationship("Portfolio", back_populates="optimizations")


class Recommendation(Base):
    __tablename__ = "recommendations"

    id = Column(Integer, primary_key=True, index=True)
    portfolio_id = Column(Integer, ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False, index=True)
    category = Column(String(60), nullable=False)
    severity = Column(String(20), nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    metric_name = Column(String(80), nullable=False)
    metric_value = Column(String(60), nullable=False)
    suggested_action = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    portfolio = relationship("Portfolio", back_populates="recommendations")


class UserSetting(Base):
    __tablename__ = "user_settings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    risk_tolerance = Column(String(40), nullable=False, default="Moderate")
    investment_horizon_years = Column(Integer, nullable=False, default=7)
    preferred_benchmark = Column(String(20), nullable=False, default="SPY")
    currency = Column(String(10), nullable=False, default="USD")
    theme = Column(String(20), nullable=False, default="dark")
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    user = relationship("User", back_populates="settings")
