"""Dashboard summary and historical performance endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.models import User
from app.services.portfolio_service import build_dashboard_performance, build_dashboard_summary

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary")
def dashboard_summary(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Return dynamic portfolio KPIs, allocation, top/underperformers, transactions, and AI insights."""
    return build_dashboard_summary(db, current_user)


@router.get("/performance")
def dashboard_performance(
    days: int = Query(default=180, ge=30, le=756),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return historical portfolio value vs benchmark curve."""
    return build_dashboard_performance(db, current_user, days=days)
