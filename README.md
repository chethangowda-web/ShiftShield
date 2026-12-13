<div align="center">

# 🛡️ ShiftShield

### **Plan Smart. Work Secure.**
*A voice-first AI financial copilot for India's gig and daily-wage workforce.*

[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Expo & React Native](https://img.shields.io/badge/Frontend-Expo%20%7C%20React%20Native-002E6E?style=flat-square&logo=expo&logoColor=white)](https://expo.dev/)
[![LangGraph](https://img.shields.io/badge/AI%20Orchestration-LangGraph-1C3C3C?style=flat-square)](https://www.langchain.com/langgraph)
[![Sarvam AI](https://img.shields.io/badge/Speech-Sarvam%20AI-00BAF2?style=flat-square)](https://www.sarvam.ai/)
[![Pytest](https://img.shields.io/badge/Tests-43%20Passing-16A34A?style=flat-square)](.github/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue?style=flat-square)](LICENSE)

</div>

---

## Overview

Gig workers across Swiggy, Zomato, Uber, Ola, Rapido, Zepto, Blinkit, and Porter earn across multiple platforms with fluctuating daily payouts, fuel and maintenance costs, and irregular household obligations.

**ShiftShield** brings together a **deterministic Python financial engine**, a **LangGraph AI copilot**, and **hands-free regional speech interaction** (English, Kannada, Hindi, and Malayalam) inside a Paytm-inspired mobile experience — helping workers log shifts by voice, track what they actually keep after costs, anticipate income shocks, simulate financial what-if scenarios, and detect suspicious scam messages.

> **Core Principle:** LLMs handle language understanding and tool orchestration, while **Python `Decimal` math owns 100% of financial calculations** and ledger writes always wait for explicit worker confirmation.

---

## ✨ Key Capabilities

| Pillar | What It Does | Implementation |
|---|---|---|
| 🎙️ **100% Voice-First Copilot** | Hands-free VAD audio capture, automatic silence detection, multilingual speech-to-text & native TTS across **English (`en`)**, **Kannada (`kn`)**, **Hindi (`hi`)**, and **Malayalam (`ml`)**, plus zero-typing voice navigation (`"Open my income log"`, `"Open digital twin"`). | [`copilot.py`](backend/app/services/copilot.py), [`voice.py`](backend/app/services/voice.py), [`VoiceCommandDock.tsx`](mobile/src/components/VoiceCommandDock.tsx) |
| 🧮 **Deterministic Financial Engine** | Computes **Net Work Earnings** (gross minus platform deductions & recorded work costs), **Safe-to-Spend**, and **Cash-Flow** projections using exact `Decimal` arithmetic with explicit provenance tags (`manual`, `imported`, `partner_verified`, `estimated`, `hypothetical`). | [`financial_engine.py`](backend/app/services/financial_engine.py) |
| 📈 **30-Day Financial Digital Twin** | Interactive 30-day cash-flow timeline with exponential-smoothing income bands, weekday vs. weekend split, obligation due dates, and what-if shock simulations (*fuel hike*, *days off*, *vehicle repair*, *payout delay*). | [`digital_twin.py`](backend/app/services/digital_twin.py), [`scenarios.py`](backend/app/services/scenarios.py) |
| 🚨 **Income Shock Radar & Briefings** | Detects earnings drops against a worker's baseline and generates proactive daily financial briefings and shortfall alerts via APScheduler. | [`income_shock.py`](backend/app/services/income_shock.py), [`proactive_briefing.py`](backend/app/services/proactive_briefing.py) |
| 📸 **Receipt & Screenshot Extraction** | Extracts earnings and expense entries from uploaded screenshots/receipts (Vision LLM when configured, deterministic fallback otherwise) and imports `.csv` payout statements with SHA-256 deduplication. | [`document_extractor.py`](backend/app/services/document_extractor.py), [`csv_import.py`](backend/app/services/csv_import.py) |
| 🛡️ **ScamShield, Grievances & BFSI** | Flags suspicious payment/OTP/kyc scam indicators (never falsely guaranteeing safety), prepares payout-dispute grievance tickets, surfaces micro-insurance/savings readiness bundles, and tracks revocable user consent & audit logs. | [`scamshield.py`](backend/app/services/scamshield.py), [`trust_bundle.py`](backend/app/services/trust_bundle.py), [`audit.py`](backend/app/services/audit.py) |
| 💳 **Paytm Partner Adapter (Sandbox)** | Pluggable payout & incentive adapter defaulting to `MockPayoutProvider` sandbox state transitions until authorized production credentials exist. | [`paytm.py`](backend/app/integrations/paytm.py) |

---

## 🏗️ Architecture

```text
  Mobile / Web App (Expo React Native + TypeScript)
  ├── Localized UI: English · ಕನ್ನಡ · हिन्दी · മലയാളം
  ├── VoiceCommandDock (Auto-VAD WAV Recorder + Native TTS Playback)
  └── Screens: Splash · Onboarding · Home · Income Ledger · Plan (Twin) · Ask AI · Profile
         │
         ▼  REST API (/api/v1/*)
  FastAPI Backend (Python + SQLAlchemy + Alembic)
  ├── LangGraph Supervisor Copilot (copilot.py)
  │    ├── Intent & Multilingual Slot Extraction (Sarvam AI STT/TTS + Gemini LLM)
  │    ├── Confirmation Gate (proposed earnings/expenses staged before DB commit)
  │    └── Navigation / Language / Profile / Grievance UI Actions
  ├── Deterministic Financial Core (Decimal arithmetic)
  │    ├── financial_engine.py · digital_twin.py · income_shock.py · scenarios.py
  │    └── document_extractor.py · csv_import.py · proactive_briefing.py
  └── Trust, Safety & Storage
       ├── scamshield.py · trust_bundle.py · audit.py · paytm.py (mock sandbox)
       └── PostgreSQL 16 (docker-compose) or SQLite (local zero-setup) + APScheduler
```

---

## 📂 Repository Structure

```text
ShiftShield/
├── .github/workflows/ci.yml        # GitHub Actions CI (Alembic + Pytest + TypeCheck + Expo Web)
├── backend/
│   ├── alembic/                    # Database migrations (0001_initial_schema, 0002_worker_preferences)
│   ├── app/
│   │   ├── api/routes/             # 19 FastAPI route modules (/voice, /copilot, /summary, /digital-twin, ...)
│   │   ├── core/                   # Settings, SQLAlchemy engine/sessions, bearer auth
│   │   ├── integrations/           # Paytm sandbox payout adapter
│   │   ├── models/                 # Relational tables for workers, ledgers, alerts, consent, audit
│   │   ├── schemas/                # Strict Pydantic request/response contracts
│   │   └── services/               # LangGraph copilot, Decimal engine, Digital Twin, Voice, ScamShield
│   ├── tests/                      # 14 test files (43 passing tests)
│   └── requirements.txt
├── mobile/
│   ├── assets/                     # Gig worker hero illustrations & avatar assets
│   ├── src/
│   │   ├── api/client.ts           # Typed backend client + voice audio upload helpers
│   │   ├── components/             # VoiceCommandDock, MotionPrimitives, PaytmBrandLogo, QuickPrimitives
│   │   ├── i18n/translations.ts    # Full app localization (en, kn, hi, ml)
│   │   ├── screens/                # Splash, Onboarding, Home, IncomeLedger, Plan, AskAi, Profile
│   │   └── utils/wavRecorder.ts    # Client-side WAV audio & Voice Activity Detection (VAD)
│   ├── App.tsx
│   └── package.json
├── demo_data/                      # Sample Swiggy/QuickBite CSV payout statement
├── docs/                           # Demo script & pitch documentation
├── docker-compose.yml              # Optional PostgreSQL 16 (port 5435) & Redis (port 6382)
└── ShiftShield_Product_Blueprint.md
```

---

## 🚀 Quick Start (Local Development)

### Prerequisites
- **Python 3.12+**
- **Node.js 20+** and **npm**
- *(Optional)* **Docker** for PostgreSQL + Redis (`docker compose up -d`)

### 1. Environment Configuration
Copy [`.env.example`](.env.example) to `backend/.env` if you want to enable optional AI & speech keys or PostgreSQL:

```powershell
Copy-Item .env.example backend\.env
```

Without external API keys, the backend runs out of the box with local SQLite (`shiftshield_dev.db`), deterministic financial/copilot fallback, and seeded demo worker profiles (`demo-ravi`, `demo-meera`, `demo-arjun`).

To enable **Gemini** and **Sarvam AI** voice STT/TTS, set inside `backend/.env`:
```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_gemini_api_key
SPEECH_PROVIDER=sarvam
SARVAM_API_KEY=your_sarvam_api_key
```

### 2. Start the Backend API

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8002 --reload
```

Interactive API docs will be available at **http://127.0.0.1:8002/docs**.

### 3. Start the Mobile / Web App

```powershell
cd mobile
npm install
npm run web
```

*(Or run `npx expo start` to scan the QR code in Expo Go on Android/iOS, making sure `EXPO_PUBLIC_API_BASE_URL` points to your machine's LAN IP.)*

---

## 🧪 Running Verification & CI Checks

All automated checks match [`.github/workflows/ci.yml`](.github/workflows/ci.yml):

```powershell
# Backend Alembic migration check + Pytest suite (43 tests)
cd backend
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m pytest -v

# Mobile TypeScript check + Expo web production export
cd ..\mobile
npm run typecheck
npx expo export --platform web
```

---

## 🔒 Security & Honest Boundaries

- **Financial Precision:** All net earnings, safe-to-spend, and timeline math run in deterministic Python `Decimal` code — never LLM-estimated arithmetic.
- **Explicit Confirmation:** Voice-extracted earnings and expenses are staged as proposals (`requires_confirmation: true`) and only persisted when confirmed by the user.
- **Sandbox Integrations:** Paytm payout flows default to `PAYOUT_PROVIDER_MODE=mock` (`MockPayoutProvider`) until authorized partner credentials are configured.
- **ScamShield Disclaimer:** Risk analysis highlights suspicious indicators (`low` / `medium` / `high` signals) and never guarantees any unflagged message is safe.

---

## 📄 License

Licensed under the [Apache License 2.0](LICENSE).
