# ShiftShield

> **Earn from anywhere. Understand everything. Stay financially prepared.**

Standalone mobile-first financial companion for gig workers with irregular or multi-source income. See [ShiftShield_Product_Blueprint.md](ShiftShield_Product_Blueprint.md) for the full product requirements and build order.

## Current Status — Phase 6 (Demo Ready)

Implemented and verified across all 6 phases of [ShiftShield_Product_Blueprint.md](ShiftShield_Product_Blueprint.md):
- **FastAPI Backend (`backend/`):**
  - PostgreSQL-compatible SQLAlchemy ORM models & initial Alembic migration (`0001_initial_schema.py`) covering `workers`, `worker_categories`, `income_sources`, `earnings`, `expenses`, `obligations`, `savings_goals`, `financial_alerts`, `scenario_runs`, `consent_records`, and `audit_events` (verified against both live PostgreSQL 16 and SQLite).
  - Worker onboarding and profile endpoints (`/api/v1/workers`) with bearer-token access control preventing cross-worker record access.
  - Multi-source income ledger (`/api/v1/sources`, `/api/v1/earnings`) preserving `data_provenance` (`manual`, `imported`, `partner_verified`, `estimated`, `hypothetical`), `verification_status`, and duplicate `(worker_id, source_id, reference_id)` protection.
  - CSV payout import preview, `.csv` upload validation (1 MB / UTF-8 limit), and SHA-256 fingerprint + reference deduplication (`/api/v1/earnings/import/preview`, `/upload-preview`, `/commit`).
  - Expense ledger (`/api/v1/expenses`) separating `work_related`, `household`, `financial_obligation`, and `other` costs.
  - Editable obligations and emergency reserve targets (`/api/v1/obligations`, `/api/v1/reserves`).
  - Deterministic Python calculation engine (`app/services/financial_engine.py`) using `Decimal` arithmetic:
    - Net work earnings (`GET /api/v1/summary/net-earnings`), explicitly labelled **net of recorded work costs**.
    - Cash-flow estimate (`GET /api/v1/summary/cash-flow`) with period bounds and inflow provenance.
    - Safe-to-spend estimate (`POST /api/v1/summary/safe-to-spend`) with included/excluded items, shortfall detection, and missing-data warnings.
  - Deterministic **Income Shock Radar** (`POST /api/v1/income-shock/analyze`, `GET /api/v1/income-shock/alerts`, `PATCH /api/v1/income-shock/alerts/{id}/dismiss`).
  - Deterministic **What-If Financial Simulator** (`POST /api/v1/scenarios/simulate`, `GET /api/v1/scenarios`).
  - **LangGraph Supervisor Copilot & Voice Interfaces** (`/api/v1/copilot/query`, `/api/v1/copilot/confirm-entries`, `/api/v1/voice/status`, `/api/v1/voice/utterance`).
  - **ScamShield** (`POST /api/v1/scamshield/analyze`) detecting suspicious message indicators without ever guaranteeing safety.
  - **Consent & Audit Trail** (`GET /api/v1/consent`, `POST /api/v1/consent/{id}/revoke`, `POST /api/v1/consent/{id}/grant`, `GET /api/v1/audit/events`).
  - **Paytm Partner Payout Adapter** (`app/integrations/paytm.py`, `/api/v1/integrations/paytm/sample-incentives`, `/api/v1/integrations/paytm/payouts`) defaulting to `MockPayoutProvider` (Demo simulation / Sandbox) with explicit state transitions.
  - Idempotent synthetic worker profiles (`demo-ravi`, `demo-meera`, `demo-arjun`) via `/api/v1/demo/profiles`.
- **React Native + TypeScript Mobile Shell (`mobile/`):**
  - 5-tab bottom navigation (`Home`, `Income`, `Plan`, `Ask AI` with Copilot & ScamShield, `Profile` with Sandbox Payout, Consent Revocation, & Audit Trail) connected to the FastAPI backend.
- **Demo Assets:**
  - Timed demo script, architecture/competitor notes, and honest limitations guide in [docs/DEMO_AND_PITCH_GUIDE.md](docs/DEMO_AND_PITCH_GUIDE.md).
  - Sample CSV payout file in [demo_data/ravi_quickbite_sample.csv](demo_data/ravi_quickbite_sample.csv).

Not yet implemented / external dependencies:
- Live Paytm partner payouts (requires authorised Paytm credentials and partner approval), live external LLM/Sarvam speech API calls (requires API keys), and screenshot OCR for ScamShield.

## Running Locally

### 1. Optional PostgreSQL + Redis via Docker
`docker-compose.yml` binds PostgreSQL to host port `5435` and Redis to `6382` by default (`SHIFTSHIELD_PG_PORT` / `SHIFTSHIELD_REDIS_PORT` can override):
```bash
docker compose up -d
```
By default without `DATABASE_URL` set, the backend uses a local SQLite file (`backend/shiftshield_dev.db`) for zero-setup development. To use PostgreSQL from `docker-compose.yml`, copy `.env.example` to `backend/.env` and run Alembic migrations:
```bash
cd backend
.\.venv\Scripts\alembic upgrade head
```

### 2. Backend API & Tests
```bash
cd backend
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\uvicorn app.main:app --reload --port 8002
```

### 3. Mobile App Shell
```bash
cd mobile
npm run typecheck
npm start
```
