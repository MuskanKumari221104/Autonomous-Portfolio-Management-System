# Technical Submission Report

**Submission Header:** Problem 5 – Autonomous Portfolio Management System  
**Candidate Name:** [Candidate Full Name]  
**Institution & Roll Identifier:** [College Name | Roll Number]  
**GitHub Repository Link:** [Public GitHub URL]  
**Target Commit Hash:** [Exact 7-to-40 character SHA]

---

## 1. Problem Definition
Build an autonomous multi-agent portfolio management platform capable of continuously managing 50 heterogeneous client accounts over a two-year (504 trading-day) horizon with **zero compliance breaches and zero unsuitable trades**, paired with an interactive full-stack institutional web dashboard, quantitative risk engine, and chronological machine-learning forecasting pipeline.

## 2. Solution Approach & Use Case
1. **Mandate Onboarding & KYC Policy Mapping:** Each client profile (`Conservative`, `Moderate`, `Growth`, `Aggressive`) maps deterministically to hard quantitative boundaries (max equity share, single-asset concentration cap, minimum liquidity buffer, volatility ceiling, and restricted ticker list).
2. **Continuous Multi-Agent Loop:** On each rebalance cycle, the Market Regime Agent extracts trailing return windows (no lookahead), the Quant Allocation Agent solves constrained portfolio optimization, the Compliance Guardrail Agent projects weights onto the compliant polytope and validates every trade ticket, and the Execution Agent settles SELLs before BUYs with 5 bps transaction costs.
3. **Interactive Wealth Console:** Portfolio managers monitor live NAV, VaR/CVaR, Euler risk attribution, ML return estimates, simulated paper orders, and the 50-client compliance fleet via a React/FastAPI web platform.
4. **Decision Trade-Off:** Selected deterministic SLSQP constrained optimization with polytope projection over black-box end-to-end RL trading policies so every allocation decision remains mathematically auditable and provably compliant.

## 3. User Interface Design
Built a dark-navy fintech SaaS interface (`React + TypeScript + Tailwind + Recharts`) spanning Authentication, Executive Dashboard, Portfolio Book (CRUD + search/filter/sort), Risk Analytics (VaR/CVaR, Drawdown, Correlation Matrix, Euler Risk Share), AI Optimizer, AI Recommendations, Market Search, Simulated Transactions, Multi-Agent Fleet Monitor, and Settings.

## 4. System Architecture & Technical Approach
- **Covariance & Optimization (`src/apms/optimizer.py`):** Uses annualized shrinkage covariance ($\Sigma_{\text{shrunk}} = 0.85\,\Sigma_{\text{sample}} + 0.15\,\text{diag}(\Sigma_{\text{sample}}) + 10^{-6}I$) and SLSQP to solve `max_sharpe`, `min_volatility`, `risk_parity`, `equal_weight`, and `target_return` objectives subject to $\sum w_i = 1$ and $0 \le w_i \le w_{\max}$.
- **Chronological ML (`src/apms/ml_models.py`):** Model 1 predicts forward 21-day realized volatility via causal rolling Ridge regression + HHI/correlation scoring. Model 2 forecasts 5-day forward returns via strictly chronological 75/25 split (`RandomForestRegressor`, `XGBRegressor`, and EWMA baseline) with zero lookahead leakage.
- **Persistence & API (`backend/app/`):** FastAPI REST layer with PBKDF2-SHA256 + HS256 JWT auth and SQLAlchemy models supporting PostgreSQL with automatic local SQLite fallback.

## 5. Invariants, Concurrency & Edge Conditions
- **Non-Negotiable Invariants (`src/apms/compliance.py`):**
  1. Weight conservation: $|\sum w_i - 1.0| \le 10^{-4}$.
  2. Zero shorting/leverage ($w_i \ge 0$) and zero restricted or high-volatility assets for Conservative/short-horizon mandates.
  3. Equity ceiling, single-asset cap, minimum cash reserve (`SHY`), and projected volatility ceiling enforced via iterative polytope projection.
  4. Order invariants: SELLs executed prior to BUYs; zero overselling; cash balance strictly $\ge 0$.
- **Adversarial Testing (`tests/`):** Verified against 100% `NVDA` proposals on `Conservative` accounts, negative/NaN weights, oversell attempts, and insufficient-cash BUY orders.

## 6. Empirical Benchmarks & Performance Metrics
Executed `PYTHONPATH=src python -m apms.cli` (`50 clients × 504 trading days = 25,200 client-days`, 21-day rebalance cadence, 5 bps cost, multi-regime synthetic market fallback `seed=42`, risk-free rate `4.25%`):
- **Compliance Breaches / Unsuitable Trades:** `0` / `0` across `9,179` compliance checks (`59` pre-trade guardrail repairs).
- **Fleet Performance:** Initial AUM `\$99,490,000.00` → Ending AUM `\$104,938,056.38` (`+2.82%` avg annualized return, `5.99%` avg max drawdown, `7,183` trades executed).
- **Latency & Runtime:** Total simulation runtime `27.355s`; per-rebalance latency `p50 = 12.40 ms`, `p95 = 77.82 ms`, `p99 = 103.24 ms`.
- **Automated Tests:** `9/9` pytest tests passing (invariant, adversarial, ML, optimizer, and FastAPI integration suites).

## 7. Trade-Off Analysis & Scalability Limits
- **Trade-Off:** Moment-based warm-started SLSQP caching (`optimize_from_moments`) reduced 50-client runtime from `112.40s` to `27.36s` (4.1× speedup) at the cost of holding an in-memory per-rebalance target cache keyed by `(risk_tolerance, horizon <= 2, eligible_tuple)`.
- **10× Scale Bottlenecks & Remediation:** At 500+ clients or daily rebalances, sequential Python SLSQP solves and single-process SQLite writes become bottlenecks. Remediation: vectorize batch QP solving via `cvxpy`/OSQP or analytical closed-form risk-parity updates, distribute client batches across worker processes, and run PostgreSQL with read replicas and connection pooling.

## 8. AI Assistance Audit Log (Mandatory)
- **Tools Used:** Antigravity agentic coding assistant (Gemini model).
- **Flawed Logic Diagnosed & Fixed:**
  1. *Performance Bottleneck:* Initial simulation recomputed `DataFrame.pct_change().cov()` inside all 1,250 client rebalance calls (`112.40s` runtime). Diagnosed via profiling and refactored `optimizer.py` to separate `optimize_from_moments()` with warm-started weights, cutting runtime to `27.36s`.
  2. *Test DB Binding Bug:* `init_db_and_seed(db)` initially called `Base.metadata.create_all(bind=engine)` on the global module `engine` instead of `db.get_bind()`, causing `sqlite3.OperationalError: no such table: assets` under FastAPI `TestClient` isolation. Fixed by binding DDL creation to `db.get_bind()` and patching `main.SessionLocal` in the test fixture.
