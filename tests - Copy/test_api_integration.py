"""FastAPI integration tests covering Auth, Portfolio CRUD, Risk, Optimizer, Recommendations, Market, Transactions, Settings, and Fleet."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.seed import init_db_and_seed
from app.database.session import Base, get_db
from app.main import app


@pytest.fixture()
def client(tmp_path):
    """Create isolated SQLite DB per test module run and override FastAPI DB dependency."""
    db_file = tmp_path / "test_apms.db"
    test_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)

    import app.main as main_mod
    orig_session_local = main_mod.SessionLocal
    main_mod.SessionLocal = TestingSessionLocal
    Base.metadata.create_all(bind=test_engine)

    db = TestingSessionLocal()
    try:
        init_db_and_seed(db)
    finally:
        db.close()

    def _override_get_db():
        s = TestingSessionLocal()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()
    main_mod.SessionLocal = orig_session_local


def _demo_headers(client: TestClient) -> dict:
    resp = client.post("/api/auth/login", json={"email": "admin@portfolio.demo", "password": "demo123"})
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_auth_flow(client: TestClient):
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["status"] == "healthy"

    # Unauthenticated request rejected
    unauth = client.get("/api/portfolio")
    assert unauth.status_code == 401

    # Register a new user
    reg = client.post(
        "/api/auth/register",
        json={"email": "quant.tester@example.com", "full_name": "Quant Tester", "password": "Password123!"},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]

    # Duplicate email returns 409
    dup = client.post(
        "/api/auth/register",
        json={"email": "quant.tester@example.com", "full_name": "Quant Tester", "password": "Password123!"},
    )
    assert dup.status_code == 409

    # /me returns authenticated profile
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "quant.tester@example.com"

    # Wrong password returns 401
    bad_login = client.post("/api/auth/login", json={"email": "admin@portfolio.demo", "password": "wrong"})
    assert bad_login.status_code == 401


def test_portfolio_crud_and_transactions_update_holdings(client: TestClient):
    headers = _demo_headers(client)

    # Initial seeded holdings
    book = client.get("/api/portfolio", headers=headers)
    assert book.status_code == 200
    holdings = book.json()["holdings"]
    assert len(holdings) >= 6

    # Add a new holding (VNQ)
    add_res = client.post(
        "/api/portfolio",
        headers=headers,
        json={"symbol": "VNQ", "quantity": 20.0, "avg_purchase_price": 85.0, "notes": "REIT diversification"},
    )
    assert add_res.status_code == 201
    vnq_id = add_res.json()["id"]
    assert add_res.json()["symbol"] == "VNQ"

    # Update holding quantity
    upd_res = client.put(f"/api/portfolio/{vnq_id}", headers=headers, json={"quantity": 30.0})
    assert upd_res.status_code == 200
    assert upd_res.json()["quantity"] == 30.0

    # Simulated BUY transaction updates holding & reduces cash
    txn_buy = client.post(
        "/api/transactions",
        headers=headers,
        json={"symbol": "VNQ", "transaction_type": "BUY", "quantity": 10.0, "price": 90.0},
    )
    assert txn_buy.status_code == 201

    book_after_buy = client.get("/api/portfolio", headers=headers).json()["holdings"]
    vnq_row = [h for h in book_after_buy if h["symbol"] == "VNQ"][0]
    assert vnq_row["quantity"] == 40.0

    # Oversell returns 400
    oversell = client.post(
        "/api/transactions",
        headers=headers,
        json={"symbol": "VNQ", "transaction_type": "SELL", "quantity": 999.0, "price": 90.0},
    )
    assert oversell.status_code == 400

    # Valid SELL updates holding
    txn_sell = client.post(
        "/api/transactions",
        headers=headers,
        json={"symbol": "VNQ", "transaction_type": "SELL", "quantity": 15.0, "price": 90.0},
    )
    assert txn_sell.status_code == 201

    # Delete holding
    del_res = client.delete(f"/api/portfolio/{vnq_id}", headers=headers)
    assert del_res.status_code == 204


def test_dashboard_risk_optimizer_recommendations_market_settings_fleet(client: TestClient):
    headers = _demo_headers(client)

    dash = client.get("/api/dashboard/summary", headers=headers)
    assert dash.status_code == 200
    assert dash.json()["total_portfolio_value"] > 0
    assert len(dash.json()["ai_insights"]) >= 1

    perf = client.get("/api/dashboard/performance?days=120", headers=headers)
    assert perf.status_code == 200
    assert len(perf.json()["series"]) > 10

    risk = client.get("/api/risk/metrics", headers=headers)
    assert risk.status_code == 200
    assert "sharpe_ratio" in risk.json()["metrics"]

    corr = client.get("/api/risk/correlation", headers=headers)
    assert corr.status_code == 200
    assert len(corr.json()["matrix"]) > 0

    opt = client.post(
        "/api/optimizer/optimize",
        headers=headers,
        json={
            "symbols": ["AAPL", "MSFT", "BND", "GLD", "SHY"],
            "budget": 100000,
            "risk_tolerance": "Moderate",
            "investment_horizon_years": 5,
            "strategy": "max_sharpe",
        },
    )
    assert opt.status_code == 200
    assert abs(sum(opt.json()["weights"].values()) - 1.0) < 1e-3

    rec = client.get("/api/recommendations", headers=headers)
    assert rec.status_code == 200
    assert len(rec.json()["recommendations"]) >= 1

    mkt = client.get("/api/market/search?q=AAPL", headers=headers)
    assert mkt.status_code == 200
    assert mkt.json()["count"] >= 1

    hist = client.get("/api/market/AAPL/history?days=90&compare=MSFT", headers=headers)
    assert hist.status_code == 200
    assert len(hist.json()["history"]) > 10

    fc = client.get("/api/market/AAPL/forecast", headers=headers)
    assert fc.status_code == 200
    assert fc.json()["is_estimate"] is True

    upd_set = client.put(
        "/api/settings",
        headers=headers,
        json={"risk_tolerance": "Growth", "currency": "EUR", "investment_horizon_years": 10},
    )
    assert upd_set.status_code == 200
    assert upd_set.json()["risk_tolerance"] == "Growth"
    assert upd_set.json()["currency"] == "EUR"

    fleet = client.post(
        "/api/fleet/simulate",
        headers=headers,
        json={"num_clients": 10, "horizon_days": 90, "rebalance_interval_days": 21},
    )
    assert fleet.status_code == 200
    assert fleet.json()["summary"]["compliance_breaches"] == 0
    assert fleet.json()["summary"]["unsuitable_trades"] == 0
