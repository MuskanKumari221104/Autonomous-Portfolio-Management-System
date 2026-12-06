"""Risk analytics and correlation matrix endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.models import User
from app.services.portfolio_service import build_risk_analytics

router = APIRouter(prefix="/risk", tags=["Risk Analytics"])


@router.get("/metrics")
def risk_metrics(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Return portfolio volatility, Sharpe, Sortino, MaxDD, VaR, CVaR, Beta, ML risk score, and risk contributions."""
    data = build_risk_analytics(db, current_user)
    return {
        "benchmark": data.get("benchmark", "SPY"),
        "metrics": data["metrics"],
        "risk_prediction": data["risk_prediction"],
        "data_source": data["data_source"],
    }


@router.get("/correlation")
def risk_correlation(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Return pairwise return correlation matrix and high-correlation pairs."""
    data = build_risk_analytics(db, current_user)
    return {
        **data["correlation"],
        "data_source": data["data_source"],
    }
