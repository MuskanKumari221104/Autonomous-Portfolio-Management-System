"""Simulated Transaction History endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.models import Transaction, User
from app.schemas.schemas import TransactionCreateRequest
from app.services.portfolio_service import execute_simulated_transaction, get_or_create_portfolio

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.get("")
def list_transactions(
    symbol: str = Query(default=""),
    transaction_type: str = Query(default=""),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List simulated buy/sell transaction history with optional filtering."""
    portfolio = get_or_create_portfolio(db, current_user)
    query = db.query(Transaction).filter(Transaction.portfolio_id == portfolio.id)
    if symbol.strip():
        query = query.filter(Transaction.symbol.ilike(f"%{symbol.strip().upper()}%"))
    if transaction_type.strip().upper() in ("BUY", "SELL"):
        query = query.filter(Transaction.transaction_type == transaction_type.strip().upper())

    rows = query.order_by(Transaction.executed_at.desc(), Transaction.id.desc()).all()
    return {
        "cash_balance": round(portfolio.cash_balance, 2),
        "transactions": [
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
            for t in rows
        ],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_transaction(
    req: TransactionCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Execute a simulated BUY/SELL order and update portfolio holdings & cash."""
    portfolio = get_or_create_portfolio(db, current_user)
    txn = execute_simulated_transaction(db, portfolio, req)
    return {
        "id": txn.id,
        "symbol": txn.symbol,
        "transaction_type": txn.transaction_type,
        "quantity": txn.quantity,
        "price": txn.price,
        "total_amount": txn.total_amount,
        "notes": txn.notes,
        "executed_at": txn.executed_at,
        "updated_cash_balance": round(portfolio.cash_balance, 2),
    }
