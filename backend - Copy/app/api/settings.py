"""User profile, risk tolerance, benchmark, currency, and theme settings endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from apms.config import get_risk_policy
from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.models import User
from app.schemas.schemas import SettingsResponse, SettingsUpdateRequest
from app.services.portfolio_service import get_or_create_portfolio, get_user_settings_record

router = APIRouter(prefix="/settings", tags=["Settings"])


@router.get("", response_model=SettingsResponse)
def get_settings(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Fetch user profile and investment configuration settings."""
    setting, profile = get_user_settings_record(db, current_user)
    return SettingsResponse(
        email=current_user.email,
        full_name=current_user.full_name,
        risk_tolerance=setting.risk_tolerance,
        investment_horizon_years=setting.investment_horizon_years,
        preferred_benchmark=setting.preferred_benchmark,
        currency=setting.currency,
        theme=setting.theme,
        max_single_asset_weight=profile.max_single_asset_weight,
        max_volatility_target=profile.max_volatility_target,
    )


@router.put("", response_model=SettingsResponse)
def update_settings(
    req: SettingsUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update user profile, risk tolerance, investment horizon, benchmark, currency, and theme."""
    setting, profile = get_user_settings_record(db, current_user)
    portfolio = get_or_create_portfolio(db, current_user)

    if req.full_name is not None:
        current_user.full_name = req.full_name.strip()
    if req.risk_tolerance is not None:
        setting.risk_tolerance = req.risk_tolerance
        profile.risk_tolerance = req.risk_tolerance
        policy = get_risk_policy(req.risk_tolerance)
        profile.max_single_asset_weight = policy.max_single_asset_weight
        profile.max_volatility_target = policy.max_annual_volatility
    if req.investment_horizon_years is not None:
        setting.investment_horizon_years = req.investment_horizon_years
        profile.investment_horizon_years = req.investment_horizon_years
    if req.preferred_benchmark is not None:
        bench = req.preferred_benchmark.upper().strip()
        setting.preferred_benchmark = bench
        portfolio.benchmark_symbol = bench
    if req.currency is not None:
        setting.currency = req.currency
    if req.theme is not None:
        setting.theme = req.theme

    db.commit()
    db.refresh(current_user)
    db.refresh(setting)
    db.refresh(profile)

    return SettingsResponse(
        email=current_user.email,
        full_name=current_user.full_name,
        risk_tolerance=setting.risk_tolerance,
        investment_horizon_years=setting.investment_horizon_years,
        preferred_benchmark=setting.preferred_benchmark,
        currency=setting.currency,
        theme=setting.theme,
        max_single_asset_weight=profile.max_single_asset_weight,
        max_volatility_target=profile.max_volatility_target,
    )
