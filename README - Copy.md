# Autonomous Portfolio Management System (AegisQuant APMS)

An end-to-end **Full-Stack, Machine Learning, Quantitative Finance, and Multi-Agent Portfolio Management System** featuring a FastAPI + SQLAlchemy backend, React + TypeScript + Tailwind + Recharts SaaS dashboard, chronological ML return & risk forecasting, constrained mathematical portfolio optimization, and a 50-client 2-year compliance-verified multi-agent simulation engine.

> **Disclaimer:** This platform is designed strictly for educational, quantitative research, and simulated portfolio management purposes. It does not execute real brokerage orders or provide regulated financial advice.

---

## Key Features

- **Authentication & Security:** JWT (HS256) authentication, PBKDF2-HMAC-SHA256 salted password hashing, protected routes, registration, and 1-click demo login (`admin@portfolio.demo` / `demo123`).
- **Executive Dashboard:** Dynamic portfolio value, cost basis, total P&L, daily change, ML Risk Score, Sharpe ratio, historical performance vs. benchmark curve, asset allocation donut, top/underperformers, recent transactions, and AI insights.
- **Portfolio Book:** Full CRUD holdings management with ticker/company search, asset-class filtering, multi-column sorting, asset details modal, and dynamic allocation weights.
- **Quantitative Risk Analytics:** Annualized volatility, Sharpe, Sortino, Maximum Drawdown & underwater curve, Historical VaR & CVaR (95% & 99%), Portfolio Beta, HHI concentration, Euler risk contribution by asset, and interactive Pearson correlation matrix.
- **AI Portfolio Optimizer (Model 3):** Constrained SLSQP optimization across 5 strategies (`max_sharpe`, `min_volatility`, `risk_parity`, `equal_weight`, `target_return`) with configurable budget, risk tolerance, investment horizon, and max asset caps, plus before/after comparison charts.
- **Machine Learning Forecasting & Insight Engine (Models 1, 2 & 4):**
  - **Model 1:** Rolling Ridge + multi-factor Portfolio Risk Score (0–100) and 30-day volatility prediction.
  - **Model 2:** Strictly chronological (75/25 split, zero lookahead) `RandomForestRegressor` / `XGBRegressor` / EWMA baseline asset return forecasting with uncertainty intervals.
  - **Model 4:** Metric-traceable AI Recommendation Engine detecting concentration, excess volatility, correlation overlap, drawdown breaches, and underperforming holdings.
- **Market Search & Comparison:** Search equities, fixed income, commodities, and REITs, compare normalized trajectories, inspect ML forecasts, and add securities directly to the portfolio (`yfinance` with deterministic multi-regime synthetic fallback).
- **Simulated Transaction Ledger:** Execute simulated BUY/SELL orders that enforce cash/quantity invariants and immediately update Portfolio Book holdings.
- **Multi-Agent 50-Client Fleet Engine:** Simulates 50 distinct client mandates over 504 trading days (25,200 client-days) with a hard `ComplianceGuardrailAgent` guaranteeing **0 compliance breaches** and **0 unsuitable trades**.
- **Settings:** Configurable user profile, risk tolerance policy, horizon, benchmark, currency (`USD`, `EUR`, `GBP`, `INR`), and theme.

---

## Technology Stack

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide React, React Router, Axios
- **Backend:** Python 3.13, FastAPI, Pydantic, SQLAlchemy, Uvicorn
- **Database:** PostgreSQL (production) with automatic local SQLite fallback
- **ML & Quant:** NumPy, Pandas, SciPy (SLSQP), Scikit-learn, XGBoost, `yfinance` (with synthetic fallback)
- **Deployment:** Docker, Docker Compose, Render (`render.yaml`)

---

## Project Folder Structure

```text
autonomous-portfolio-management-system/
├── README.md
├── SUBMISSION.md
├── Makefile
├── Dockerfile
├── pyproject.toml
├── requirements.txt
├── docker-compose.yml
├── render.yaml
├── .env.example
├── src/apms/                     # Core Quant, ML, Optimizer, Compliance & Multi-Agent Engine
│   ├── config.py
│   ├── market_data.py
│   ├── risk_analytics.py
│   ├── ml_models.py
│   ├── optimizer.py
│   ├── compliance.py
│   ├── agents.py
│   └── cli.py
├── backend/                      # FastAPI REST API + SQLAlchemy ORM + Seed Data
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
├── frontend/                     # React + TypeScript + Tailwind + Recharts SaaS UI
│   ├── Dockerfile
│   ├── nginx.conf
│   └── src/
├── tests/                        # Automated Invariant, Quant/ML & API Integration Tests
├── data/
└── notebooks/
```

---

## Quick Start & One-Command Execution

### 1. One-Command Multi-Agent Simulation (Yubi Challenge Evaluation)
Run the complete 50-client, 2-year (504 trading-day) multi-agent simulation and invariant check end-to-end:
```bash
make run
# or via Docker:
docker build -t apms-engine . && docker run --rm apms-engine
```

### 2. Local Backend Setup
```bash
cd autonomous-portfolio-management-system
pip install -r requirements.txt
cd backend
PYTHONPATH=../src:. uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
- Swagger API Docs: `http://localhost:8000/docs`
- Health Check: `http://localhost:8000/api/health`

### 3. Local Frontend Setup
```bash
cd autonomous-portfolio-management-system/frontend
npm install
npm run dev
```
- Access Web App: `http://localhost:5173`
- Demo Credentials: `admin@portfolio.demo` / `demo123`

### 4. Run Full Automated Test Suite
```bash
cd autonomous-portfolio-management-system
PYTHONPATH=src:backend pytest tests -v
```

### 5. Run Full Stack with Docker Compose
```bash
cd autonomous-portfolio-management-system
docker compose up --build
```
- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000/docs`

---

## Deployment on Render

This repository includes a production-ready `render.yaml` Blueprint:
1. Push `autonomous-portfolio-management-system/` to GitHub.
2. Open **Render Dashboard -> Blueprints -> New Blueprint Instance** and select your repository.
3. Render automatically provisions:
   - `apms-postgres`: Managed PostgreSQL database
   - `apms-backend`: FastAPI Docker web service (`/api/health` healthcheck, auto-generated `JWT_SECRET_KEY`)
   - `apms-frontend`: Vite static site (`VITE_API_BASE_URL` pointing to your backend `/api`)
4. Update `CORS_ORIGINS` on `apms-backend` and `VITE_API_BASE_URL` on `apms-frontend` if using custom domains.
