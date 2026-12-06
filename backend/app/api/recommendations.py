"""AI Investment Recommendations endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.models import User
from app.services.portfolio_service import build_recommendations_for_user

router = APIRouter(prefix="/recommendations", tags=["AI Recommendations"])


@router.get("")
def list_recommendations(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Analyze current holdings and return metric-traceable AI recommendations and forecasts."""
    return build_recommendations_for_user(db, current_user)
