"""FastAPI application entrypoint for Autonomous Portfolio Management System."""

from __future__ import annotations

import sys
from contextlib import asynccontextmanager
from pathlib import Path

# Ensure core src/apms package is importable when running from backend/ or repo root
_REPO_ROOT = Path(__file__).resolve().parents[2]
_SRC_DIR = _REPO_ROOT / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    auth,
    dashboard,
    fleet,
    market,
    optimizer,
    portfolio,
    recommendations,
    risk,
    settings,
    transactions,
)
from app.core.config import get_settings
from app.database.seed import init_db_and_seed
from app.database.session import SessionLocal


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database schema and seed demo portfolio on startup."""
    db = SessionLocal()
    try:
        init_db_and_seed(db)
    finally:
        db.close()
    yield


app_settings = get_settings()

app = FastAPI(
    title=app_settings.APP_NAME,
    description=(
        "AI-Powered Autonomous Portfolio Management System with quantitative optimization, "
        "chronological ML return/risk forecasting, and multi-agent compliance verification."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=app_settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["Health"])
@app.get("/api/health", tags=["Health"])
def health_check():
    """Health-check endpoint for Render / Docker readiness probes."""
    return {
        "status": "healthy",
        "service": app_settings.APP_NAME,
        "environment": app_settings.ENVIRONMENT,
    }


API_PREFIX = "/api"
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(portfolio.router, prefix=API_PREFIX)
app.include_router(dashboard.router, prefix=API_PREFIX)
app.include_router(risk.router, prefix=API_PREFIX)
app.include_router(optimizer.router, prefix=API_PREFIX)
app.include_router(recommendations.router, prefix=API_PREFIX)
app.include_router(market.router, prefix=API_PREFIX)
app.include_router(transactions.router, prefix=API_PREFIX)
app.include_router(settings.router, prefix=API_PREFIX)
app.include_router(fleet.router, prefix=API_PREFIX)
