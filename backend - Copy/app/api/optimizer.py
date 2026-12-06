"""AI Portfolio Optimizer endpoints."""

from __future__ import annotations

import json
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.models import OptimizationResult, User
from app.schemas.schemas import OptimizeRequest
from app.services.portfolio_service import get_or_create_portfolio, run_optimization_for_user

router = APIRouter(prefix="/optimizer", tags=["AI Portfolio Optimizer"])


@router.post("/optimize")
def optimize(
    req: OptimizeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Optimize portfolio weights using historical covariance, ML expected returns, and constraints."""
    return run_optimization_for_user(db, current_user, req)


@router.get("/history")
def optimization_history(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Return past saved optimization runs for the authenticated user."""
    portfolio = get_or_create_portfolio(db, current_user)
    rows = (
        db.query(OptimizationResult)
        .filter(OptimizationResult.portfolio_id == portfolio.id)
        .order_by(OptimizationResult.created_at.desc(), OptimizationResult.id.desc())
        .limit(10)
        .all()
    )
    return [
        {
            "id": r.id,
            "strategy": r.strategy,
            "budget": r.budget,
            "risk_tolerance": r.risk_tolerance,
            "expected_return_pct": r.expected_return_pct,
            "expected_volatility_pct": r.expected_volatility_pct,
            "sharpe_ratio": r.sharpe_ratio,
            "weights": json.loads(r.weights_json),
            "explanation": r.explanation,
            "created_at": r.created_at,
        }
        for r in rows
    ]
