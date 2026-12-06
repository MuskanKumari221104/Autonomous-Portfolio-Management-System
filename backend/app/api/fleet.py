"""Multi-Agent 50-Client 2-Year Fleet Simulation & Compliance Verification endpoints."""

from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, Depends

from apms.agents import FleetSimulationEngine
from app.api.deps import get_current_user
from app.models.models import User
from app.schemas.schemas import FleetSimulateRequest

router = APIRouter(prefix="/fleet", tags=["Multi-Agent Fleet"])

_LAST_SIMULATION_CACHE: Optional[dict] = None


@router.get("/summary")
def get_fleet_summary(current_user: User = Depends(get_current_user)):
    """Return latest 50-client 2-year multi-agent compliance simulation (runs once on first request)."""
    global _LAST_SIMULATION_CACHE
    if _LAST_SIMULATION_CACHE is None:
        engine = FleetSimulationEngine(tx_cost_bps=5.0)
        _LAST_SIMULATION_CACHE = engine.run_simulation(
            num_clients=50,
            horizon_days=504,
            rebalance_interval_days=21,
            prefer_live=False,
        )
    return _LAST_SIMULATION_CACHE


@router.post("/simulate")
def run_fleet_simulation(
    req: FleetSimulateRequest,
    current_user: User = Depends(get_current_user),
):
    """Execute a live multi-agent asset management simulation across up to 50 accounts over 2 years."""
    global _LAST_SIMULATION_CACHE
    engine = FleetSimulationEngine(tx_cost_bps=5.0)
    result = engine.run_simulation(
        num_clients=req.num_clients,
        horizon_days=req.horizon_days,
        rebalance_interval_days=req.rebalance_interval_days,
        prefer_live=False,
    )
    _LAST_SIMULATION_CACHE = result
    return result
