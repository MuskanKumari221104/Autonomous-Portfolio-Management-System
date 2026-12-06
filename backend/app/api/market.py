"""Market Search, historical prices, and ML forecast endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from apms.market_data import ASSET_UNIVERSE, fetch_price_history, search_assets
from apms.ml_models import forecast_asset_returns
from app.api.deps import get_current_user
from app.models.models import User

router = APIRouter(prefix="/market", tags=["Market Data"])


@router.get("/search")
def market_search(
    q: str = Query(default="", max_length=60),
    current_user: User = Depends(get_current_user),
):
    """Search stock & ETF universe by ticker, company name, sector, or asset class."""
    results = search_assets(q)
    data_source = results[0]["data_source"] if results else "synthetic_fallback"
    return {
        "query": q,
        "count": len(results),
        "data_source": data_source,
        "is_demo_data": data_source != "yfinance",
        "results": results,
    }


@router.get("/{symbol}/history")
def market_history(
    symbol: str,
    days: int = Query(default=180, ge=30, le=756),
    compare: str = Query(default="", max_length=60),
    current_user: User = Depends(get_current_user),
):
    """Return historical daily price series and optional multi-asset comparison normalized to 100."""
    sym = symbol.upper().strip()
    compare_syms = [s.upper().strip() for s in compare.split(",") if s.strip() and s.upper().strip() != sym]
    all_syms = list(dict.fromkeys([sym] + compare_syms))

    df, data_source = fetch_price_history(all_syms, days=days, prefer_live=False)
    meta = ASSET_UNIVERSE.get(sym)

    series = df[sym]
    latest = float(series.iloc[-1])
    prev = float(series.iloc[-2]) if len(series) > 1 else latest
    start = float(series.iloc[0])

    step = max(1, len(df) // 120)
    idx_list = list(range(0, len(df), step))
    if (len(df) - 1) not in idx_list:
        idx_list.append(len(df) - 1)

    history_points = []
    for i in idx_list:
        dt_str = df.index[i].strftime("%Y-%m-%d")
        row = {"date": dt_str, "price": round(float(df[sym].iloc[i]), 2)}
        row[sym] = round((float(df[sym].iloc[i]) / float(df[sym].iloc[0])) * 100.0, 2)
        for cs in compare_syms:
            if cs in df.columns:
                row[cs] = round((float(df[cs].iloc[i]) / float(df[cs].iloc[0])) * 100.0, 2)
        history_points.append(row)

    return {
        "symbol": sym,
        "name": meta.name if meta else f"{sym} Security",
        "asset_class": meta.asset_class if meta else "Equity",
        "sector": meta.sector if meta else "Custom",
        "description": meta.description if meta else "Simulated or live security price series.",
        "current_price": round(latest, 2),
        "daily_change_pct": round(((latest / prev) - 1.0) * 100.0, 2) if prev else 0.0,
        "period_change_pct": round(((latest / start) - 1.0) * 100.0, 2) if start else 0.0,
        "compare_symbols": compare_syms,
        "data_source": data_source,
        "is_demo_data": data_source != "yfinance",
        "history": history_points,
    }


@router.get("/{symbol}/forecast")
def market_forecast(
    symbol: str,
    current_user: User = Depends(get_current_user),
):
    """Run chronological ML return forecast (Model 2) for a symbol."""
    sym = symbol.upper().strip()
    df, data_source = fetch_price_history(list(dict.fromkeys([sym, "SPY"])), days=360, prefer_live=False)
    fc = forecast_asset_returns(df, sym, benchmark_symbol="SPY")
    fc["data_source"] = data_source
    return fc
