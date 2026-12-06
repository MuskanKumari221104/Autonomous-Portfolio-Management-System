"""Pydantic v2 request and response schemas for API validation."""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


# --- Auth ---
class UserRegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    full_name: str = Field(..., min_length=2, max_length=150)
    password: str = Field(..., min_length=6, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        val = v.strip().lower()
        if "@" not in val or "." not in val.split("@")[-1]:
            raise ValueError("Please enter a valid email address.")
        return val


class UserLoginRequest(BaseModel):
    email: str
    password: str = Field(..., min_length=1)


class UserResponse(BaseModel):
    id: int
    email: str
    full_name: str
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# --- Portfolio Holdings ---
class HoldingCreateRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=20)
    quantity: float = Field(..., gt=0)
    avg_purchase_price: float = Field(..., gt=0)
    notes: Optional[str] = Field(default=None, max_length=255)


class HoldingUpdateRequest(BaseModel):
    quantity: Optional[float] = Field(default=None, gt=0)
    avg_purchase_price: Optional[float] = Field(default=None, gt=0)
    notes: Optional[str] = Field(default=None, max_length=255)


class HoldingResponse(BaseModel):
    id: int
    symbol: str
    name: str
    asset_class: str
    sector: str
    risk_tier: str
    quantity: float
    avg_purchase_price: float
    current_price: float
    market_value: float
    cost_basis: float
    profit_loss: float
    return_pct: float
    daily_change_pct: float
    allocation_pct: float
    notes: Optional[str] = None
    data_source: str


# --- Transactions ---
class TransactionCreateRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=20)
    transaction_type: Literal["BUY", "SELL"]
    quantity: float = Field(..., gt=0)
    price: Optional[float] = Field(default=None, gt=0)
    notes: Optional[str] = Field(default=None, max_length=255)


class TransactionResponse(BaseModel):
    id: int
    symbol: str
    transaction_type: str
    quantity: float
    price: float
    total_amount: float
    notes: Optional[str] = None
    executed_at: datetime


# --- Optimization ---
class OptimizeRequest(BaseModel):
    symbols: List[str] = Field(..., min_length=2, max_length=15)
    budget: float = Field(default=100000.0, gt=0)
    risk_tolerance: Literal["Conservative", "Moderate", "Growth", "Aggressive"] = "Moderate"
    investment_horizon_years: int = Field(default=5, ge=1, le=40)
    strategy: Literal["max_sharpe", "min_volatility", "risk_parity", "equal_weight", "target_return"] = "max_sharpe"
    max_asset_weight: Optional[float] = Field(default=None, gt=0.05, le=1.0)
    target_return: Optional[float] = Field(default=None, ge=-0.2, le=1.0)


# --- Settings ---
class SettingsUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    risk_tolerance: Optional[Literal["Conservative", "Moderate", "Growth", "Aggressive"]] = None
    investment_horizon_years: Optional[int] = Field(default=None, ge=1, le=40)
    preferred_benchmark: Optional[str] = Field(default=None, min_length=1, max_length=20)
    currency: Optional[Literal["USD", "EUR", "GBP", "INR"]] = None
    theme: Optional[Literal["dark", "midnight"]] = None


class SettingsResponse(BaseModel):
    email: str
    full_name: str
    risk_tolerance: str
    investment_horizon_years: int
    preferred_benchmark: str
    currency: str
    theme: str
    max_single_asset_weight: float
    max_volatility_target: float


# --- Fleet Simulation ---
class FleetSimulateRequest(BaseModel):
    num_clients: int = Field(default=50, ge=5, le=50)
    horizon_days: int = Field(default=504, ge=60, le=504)
    rebalance_interval_days: int = Field(default=21, ge=5, le=63)
