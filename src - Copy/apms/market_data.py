"""Market data provider with yfinance integration and deterministic multi-regime fallback."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class AssetMeta:
    """Metadata and statistical calibration parameters for a tradeable asset."""

    symbol: str
    name: str
    asset_class: str  # Equity | Fixed Income | Commodity | Real Estate | Cash Equivalent
    sector: str
    risk_tier: str  # Low | Medium | High
    base_price: float
    annual_mu: float
    annual_vol: float
    beta_equity: float
    beta_rates: float
    beta_commodity: float
    description: str
    dividend_yield: float = 0.0
    market_cap_b: float = 0.0


ASSET_UNIVERSE: Dict[str, AssetMeta] = {
    "AAPL": AssetMeta(
        symbol="AAPL",
        name="Apple Inc.",
        asset_class="Equity",
        sector="Technology",
        risk_tier="Medium",
        base_price=192.40,
        annual_mu=0.145,
        annual_vol=0.24,
        beta_equity=1.18,
        beta_rates=-0.12,
        beta_commodity=0.02,
        description="Consumer electronics, software, and services ecosystem leader.",
        dividend_yield=0.005,
        market_cap_b=2980.0,
    ),
    "MSFT": AssetMeta(
        symbol="MSFT",
        name="Microsoft Corporation",
        asset_class="Equity",
        sector="Technology",
        risk_tier="Medium",
        base_price=415.80,
        annual_mu=0.155,
        annual_vol=0.22,
        beta_equity=1.12,
        beta_rates=-0.15,
        beta_commodity=0.01,
        description="Enterprise cloud infrastructure, productivity software, and AI platforms.",
        dividend_yield=0.007,
        market_cap_b=3100.0,
    ),
    "NVDA": AssetMeta(
        symbol="NVDA",
        name="NVIDIA Corporation",
        asset_class="Equity",
        sector="Semiconductors",
        risk_tier="High",
        base_price=128.50,
        annual_mu=0.26,
        annual_vol=0.44,
        beta_equity=1.72,
        beta_rates=-0.22,
        beta_commodity=0.04,
        description="Accelerated computing GPUs and data-center AI infrastructure.",
        dividend_yield=0.001,
        market_cap_b=3150.0,
    ),
    "GOOGL": AssetMeta(
        symbol="GOOGL",
        name="Alphabet Inc.",
        asset_class="Equity",
        sector="Communication Services",
        risk_tier="Medium",
        base_price=174.20,
        annual_mu=0.14,
        annual_vol=0.26,
        beta_equity=1.15,
        beta_rates=-0.14,
        beta_commodity=0.02,
        description="Global search, cloud computing, digital advertising, and AI research.",
        dividend_yield=0.004,
        market_cap_b=2160.0,
    ),
    "AMZN": AssetMeta(
        symbol="AMZN",
        name="Amazon.com Inc.",
        asset_class="Equity",
        sector="Consumer Discretionary",
        risk_tier="Medium",
        base_price=198.60,
        annual_mu=0.15,
        annual_vol=0.28,
        beta_equity=1.22,
        beta_rates=-0.16,
        beta_commodity=0.03,
        description="E-commerce marketplace, AWS cloud services, and digital media.",
        dividend_yield=0.0,
        market_cap_b=2090.0,
    ),
    "JPM": AssetMeta(
        symbol="JPM",
        name="JPMorgan Chase & Co.",
        asset_class="Equity",
        sector="Financials",
        risk_tier="Medium",
        base_price=214.30,
        annual_mu=0.115,
        annual_vol=0.21,
        beta_equity=1.05,
        beta_rates=0.14,
        beta_commodity=0.03,
        description="Diversified global financial services, investment banking, and asset management.",
        dividend_yield=0.022,
        market_cap_b=610.0,
    ),
    "JNJ": AssetMeta(
        symbol="JNJ",
        name="Johnson & Johnson",
        asset_class="Equity",
        sector="Healthcare",
        risk_tier="Low",
        base_price=156.90,
        annual_mu=0.085,
        annual_vol=0.15,
        beta_equity=0.62,
        beta_rates=0.04,
        beta_commodity=0.02,
        description="Defensive pharmaceuticals and medical technology conglomerate.",
        dividend_yield=0.031,
        market_cap_b=378.0,
    ),
    "SPY": AssetMeta(
        symbol="SPY",
        name="SPDR S&P 500 ETF Trust",
        asset_class="Equity",
        sector="Broad Market",
        risk_tier="Medium",
        base_price=548.00,
        annual_mu=0.11,
        annual_vol=0.165,
        beta_equity=1.00,
        beta_rates=-0.06,
        beta_commodity=0.03,
        description="Benchmark U.S. large-cap equity index ETF tracking the S&P 500.",
        dividend_yield=0.013,
        market_cap_b=560.0,
    ),
    "QQQ": AssetMeta(
        symbol="QQQ",
        name="Invesco QQQ Trust",
        asset_class="Equity",
        sector="Growth / Nasdaq-100",
        risk_tier="High",
        base_price=478.20,
        annual_mu=0.145,
        annual_vol=0.225,
        beta_equity=1.24,
        beta_rates=-0.16,
        beta_commodity=0.02,
        description="Large-cap growth and innovation ETF tracking the Nasdaq-100 index.",
        dividend_yield=0.006,
        market_cap_b=285.0,
    ),
    "BND": AssetMeta(
        symbol="BND",
        name="Vanguard Total Bond Market ETF",
        asset_class="Fixed Income",
        sector="Investment Grade Bonds",
        risk_tier="Low",
        base_price=72.80,
        annual_mu=0.046,
        annual_vol=0.058,
        beta_equity=-0.08,
        beta_rates=0.82,
        beta_commodity=-0.02,
        description="Broad U.S. investment-grade taxable bond market index ETF.",
        dividend_yield=0.038,
        market_cap_b=112.0,
    ),
    "TLT": AssetMeta(
        symbol="TLT",
        name="iShares 20+ Year Treasury Bond ETF",
        asset_class="Fixed Income",
        sector="Long Duration Treasuries",
        risk_tier="Medium",
        base_price=93.40,
        annual_mu=0.052,
        annual_vol=0.145,
        beta_equity=-0.22,
        beta_rates=1.45,
        beta_commodity=-0.04,
        description="Long-duration U.S. Treasury bond exposure offering equity drawdown hedging.",
        dividend_yield=0.041,
        market_cap_b=58.0,
    ),
    "LQD": AssetMeta(
        symbol="LQD",
        name="iShares iBoxx Investment Grade Corporate Bond ETF",
        asset_class="Fixed Income",
        sector="Corporate Bonds",
        risk_tier="Low",
        base_price=108.90,
        annual_mu=0.055,
        annual_vol=0.082,
        beta_equity=0.15,
        beta_rates=0.95,
        beta_commodity=0.0,
        description="Liquid U.S. investment-grade corporate credit portfolio.",
        dividend_yield=0.045,
        market_cap_b=34.0,
    ),
    "GLD": AssetMeta(
        symbol="GLD",
        name="SPDR Gold Shares",
        asset_class="Commodity",
        sector="Precious Metals",
        risk_tier="Medium",
        base_price=236.50,
        annual_mu=0.075,
        annual_vol=0.14,
        beta_equity=0.05,
        beta_rates=0.22,
        beta_commodity=0.95,
        description="Physical gold bullion trust providing inflation and tail-risk hedge.",
        dividend_yield=0.0,
        market_cap_b=68.0,
    ),
    "VNQ": AssetMeta(
        symbol="VNQ",
        name="Vanguard Real Estate ETF",
        asset_class="Real Estate",
        sector="REITs",
        risk_tier="Medium",
        base_price=89.10,
        annual_mu=0.08,
        annual_vol=0.18,
        beta_equity=0.72,
        beta_rates=0.35,
        beta_commodity=0.12,
        description="Diversified U.S. real estate investment trusts (REITs) index ETF.",
        dividend_yield=0.039,
        market_cap_b=36.0,
    ),
    "SHY": AssetMeta(
        symbol="SHY",
        name="iShares 1-3 Year Treasury Bond ETF",
        asset_class="Cash Equivalent",
        sector="Short-Term Treasuries",
        risk_tier="Low",
        base_price=82.45,
        annual_mu=0.043,
        annual_vol=0.018,
        beta_equity=-0.02,
        beta_rates=0.24,
        beta_commodity=0.0,
        description="Ultra-low volatility short-duration U.S. Treasury liquidity reserve.",
        dividend_yield=0.044,
        market_cap_b=24.0,
    ),
}


def _generate_synthetic_universe(days: int = 800, seed: int = 42) -> pd.DataFrame:
    """
    Generate deterministic, correlated multi-regime daily closing prices for the universe.

    Includes bull, volatility shock / drawdown, and recovery regimes so stress testing,
    VaR, CVaR, and ML chronological forecasting operate on realistic dynamics.
    """
    rng = np.random.default_rng(seed)
    dt = 1.0 / 252.0
    sqrt_dt = np.sqrt(dt)

    # Three common macro factors: Equity market, Interest-rate duration, Commodities
    f_eq = rng.normal(0.0, 1.0, size=days)
    f_rt = rng.normal(0.0, 1.0, size=days)
    f_cm = rng.normal(0.0, 1.0, size=days)

    # Inject a realistic ~30-day market correction & volatility spike in the middle of the window
    shock_start = max(140, days // 3)
    shock_end = min(days - 80, shock_start + 32)
    f_eq[shock_start:shock_end] = f_eq[shock_start:shock_end] * 1.45 - 0.14
    f_rt[shock_start:shock_end] = f_rt[shock_start:shock_end] * 1.2 + 0.08
    f_cm[shock_start:shock_end] = f_cm[shock_start:shock_end] * 1.15 + 0.06

    # End dates aligned up to recent business days
    end_date = datetime(2026, 12, 4, tzinfo=timezone.utc).date()
    dates = pd.bdate_range(end=end_date, periods=days)

    prices: Dict[str, np.ndarray] = {}
    for idx, (sym, meta) in enumerate(ASSET_UNIVERSE.items()):
        idio = rng.normal(0.0, 1.0, size=days)
        # Factor weights scaled to match target annual volatility
        raw_factor = (
            meta.beta_equity * 0.68 * f_eq
            + meta.beta_rates * 0.55 * f_rt
            + meta.beta_commodity * 0.60 * f_cm
        )
        factor_norm = np.sqrt(
            (meta.beta_equity * 0.68) ** 2
            + (meta.beta_rates * 0.55) ** 2
            + (meta.beta_commodity * 0.60) ** 2
            + 0.45 ** 2
        )
        combined_shock = (raw_factor + 0.45 * idio) / max(factor_norm, 1e-6)

        daily_drift = (meta.annual_mu - 0.5 * meta.annual_vol ** 2) * dt
        daily_ret = daily_drift + meta.annual_vol * sqrt_dt * combined_shock

        # Start price back-calculated so ending price lands near base_price
        cum_log = np.cumsum(daily_ret)
        anchor_shift = np.log(meta.base_price) - cum_log[-1]
        series = np.exp(cum_log + anchor_shift)
        # Keep slight deterministic per-asset smoothness
        prices[sym] = np.round(series, 4)

    df = pd.DataFrame(prices, index=dates)
    df.index.name = "date"
    return df


@lru_cache(maxsize=4)
def _cached_synthetic_universe(days: int = 800, seed: int = 42) -> pd.DataFrame:
    return _generate_synthetic_universe(days=days, seed=seed)


def _try_yfinance_download(symbols: Tuple[str, ...], days: int) -> Optional[pd.DataFrame]:
    """Attempt live download via yfinance; return None on any network/module failure."""
    enable_yf = os.getenv("ENABLE_YFINANCE", "true").lower() in ("1", "true", "yes")
    if not enable_yf:
        return None
    try:
        import yfinance as yf  # type: ignore

        end_dt = datetime.now(timezone.utc)
        start_dt = end_dt - timedelta(days=int(days * 1.55))
        raw = yf.download(
            list(symbols),
            start=start_dt.strftime("%Y-%m-%d"),
            end=end_dt.strftime("%Y-%m-%d"),
            progress=False,
            auto_adjust=True,
            threads=False,
        )
        if raw is None or raw.empty:
            return None
        if isinstance(raw.columns, pd.MultiIndex):
            close = raw["Close"]
        else:
            close = raw[["Close"]].rename(columns={"Close": symbols[0]})
        close = close.dropna(how="all").ffill().bfill()
        if close.empty or len(close) < 60:
            return None
        for sym in symbols:
            if sym not in close.columns:
                return None
        return close[list(symbols)].tail(days)
    except Exception:
        return None


def fetch_price_history(
    symbols: Optional[List[str]] = None,
    days: int = 756,
    prefer_live: bool = True,
) -> Tuple[pd.DataFrame, str]:
    """
    Fetch historical daily prices for requested symbols.

    Returns (prices_dataframe, data_source) where data_source is either
    'yfinance' or 'synthetic_fallback'. Unknown tickers are synthesized deterministically
    so user-entered tickers also function cleanly.
    """
    requested = [s.upper().strip() for s in (symbols or list(ASSET_UNIVERSE.keys())) if s and s.strip()]
    if not requested:
        requested = list(ASSET_UNIVERSE.keys())

    known = tuple(s for s in requested if s in ASSET_UNIVERSE)
    if prefer_live and known and len(known) == len(requested):
        live_df = _try_yfinance_download(known, days)
        if live_df is not None and not live_df.empty:
            return live_df, "yfinance"

    base_df = _cached_synthetic_universe(days=max(days, 800), seed=42).tail(days).copy()
    missing = [s for s in requested if s not in base_df.columns]
    for sym in missing:
        # Deterministic custom ticker synthesis correlated to SPY
        sym_seed = sum(ord(ch) * (i + 1) for i, ch in enumerate(sym))
        rng = np.random.default_rng(sym_seed)
        spy_rets = base_df["SPY"].pct_change().fillna(0.0).values
        idio = rng.normal(0.0002, 0.012, size=len(base_df))
        comb = 0.85 * spy_rets + idio
        start_px = 50.0 + (sym_seed % 200)
        base_df[sym] = np.round(start_px * np.cumprod(1.0 + comb), 4)

    return base_df[requested], "synthetic_fallback"


def search_assets(query: str = "") -> List[dict]:
    """Search known asset universe by ticker, company name, sector, or asset class."""
    q = (query or "").strip().lower()
    prices_df, data_source = fetch_price_history(list(ASSET_UNIVERSE.keys()), days=260, prefer_live=False)

    results: List[dict] = []
    for sym, meta in ASSET_UNIVERSE.items():
        if q and not (
            q in sym.lower()
            or q in meta.name.lower()
            or q in meta.sector.lower()
            or q in meta.asset_class.lower()
        ):
            continue
        series = prices_df[sym]
        current_price = float(series.iloc[-1])
        prev_price = float(series.iloc[-2]) if len(series) > 1 else current_price
        month_ago = float(series.iloc[-22]) if len(series) > 22 else float(series.iloc[0])
        daily_change_pct = ((current_price / prev_price) - 1.0) * 100.0 if prev_price else 0.0
        monthly_change_pct = ((current_price / month_ago) - 1.0) * 100.0 if month_ago else 0.0

        results.append(
            {
                "symbol": sym,
                "name": meta.name,
                "asset_class": meta.asset_class,
                "sector": meta.sector,
                "risk_tier": meta.risk_tier,
                "current_price": round(current_price, 2),
                "daily_change_pct": round(daily_change_pct, 2),
                "monthly_change_pct": round(monthly_change_pct, 2),
                "dividend_yield": round(meta.dividend_yield * 100.0, 2),
                "market_cap_b": meta.market_cap_b,
                "description": meta.description,
                "data_source": data_source,
            }
        )
    return results


def get_current_prices(symbols: List[str], prefer_live: bool = False) -> Tuple[Dict[str, float], Dict[str, float], str]:
    """Return (latest_prices, prev_day_prices, data_source) for symbols."""
    df, source = fetch_price_history(symbols, days=30, prefer_live=prefer_live)
    latest = {sym: round(float(df[sym].iloc[-1]), 4) for sym in df.columns}
    prev = {
        sym: round(float(df[sym].iloc[-2]) if len(df) > 1 else float(df[sym].iloc[-1]), 4)
        for sym in df.columns
    }
    return latest, prev, source
