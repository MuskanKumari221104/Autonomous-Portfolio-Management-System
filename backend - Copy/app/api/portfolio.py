"""Portfolio Book CRUD endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.models import User
from app.schemas.schemas import HoldingCreateRequest, HoldingUpdateRequest
from app.services.portfolio_service import (
    add_holding,
    delete_holding,
    get_enriched_holdings,
    get_or_create_portfolio,
    update_holding,
)

router = APIRouter(prefix="/portfolio", tags=["Portfolio Book"])


@router.get("")
def list_portfolio(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """List all holdings, current valuations, P&L, and allocation percentages."""
    portfolio = get_or_create_portfolio(db, current_user)
    items, totals = get_enriched_holdings(db, portfolio)
    return {
        "portfolio_id": portfolio.id,
        "portfolio_name": portfolio.name,
        "holdings": items,
        "totals": totals,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_holding(
    req: HoldingCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Add a new asset holding to the portfolio book."""
    portfolio = get_or_create_portfolio(db, current_user)
    return add_holding(db, portfolio, req)


@router.put("/{holding_id}")
def edit_holding(
    holding_id: int,
    req: HoldingUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update quantity, average purchase price, or notes on an existing holding."""
    portfolio = get_or_create_portfolio(db, current_user)
    return update_holding(db, portfolio, holding_id, req)


@router.delete("/{holding_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_holding(
    holding_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a holding from the portfolio book."""
    portfolio = get_or_create_portfolio(db, current_user)
    delete_holding(db, portfolio, holding_id)
    return None
