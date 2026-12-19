# CareerPilot AI

An AI-assisted job discovery, resume tailoring, and permission-based application tracking platform built for a single candidate. Runs locally with SQLite and Sandbox Mode enabled by default, or in containers with PostgreSQL, Redis, and Celery.

---

## Features

- **Resume Parsing & Profile Management**: Upload PDF or DOCX resumes (up to 6 MB / 12 pages) via PyMuPDF, `pypdf`, and `python-docx` (with optional Tesseract OCR for scanned PDFs). Review and confirm structured profile facts, compensation expectations, and reusable Q&A answers.
- **Job Discovery & Deduplication**: Import listings from configured feeds (Adzuna, JSearch, or employer-approved HTTPS JSON feeds in `EMPLOYERS_JSON`) or paste job descriptions manually. Deduplicates by URL, requisition key, and employer/title/location signatures.
- **Deterministic Matching & Optional AI**: Rule-based scoring (skills, role, experience, education, compensation, location, work mode) with hard exclusions and scam heuristics. Optional extractive suggestions and semantic ranking via OpenAI, Gemini, or local Ollama.
- **Tailored Document Generation**: Generates role-tailored PDF and DOCX resumes, cover letters, recruiter messages, and Excel tracking exports.
- **Application Tracking & Receipts**: Permanent application ledger with stage tracking, capacity reservations, and verifiable receipt recording.
- **Gmail OAuth Integration**: Optional read/send Gmail integration for tracking application replies, acknowledgments, and follow-ups.
- **Permission-Based Automation & Sandbox Mode**: Daily scheduled workflow (discovery, validation, scoring, ranking, preparation, email check, reporting) with Sandbox Mode enabled by default (`ENABLE_LIVE=false`), manual approval mode, daily limits (max 50/day), and emergency stop.

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | Next.js 15, React 19, TypeScript, Tailwind CSS, Radix UI, Lucide Icons, Framer Motion, Recharts |
| **Backend** | Python 3.13+, FastAPI, Uvicorn, Pydantic, SQLAlchemy 2.0, Alembic, Cryptography (Fernet) |
| **Database** | SQLite (local development), PostgreSQL 17 (production / Docker / Supabase) |
| **Queue & Workers** | Local DB scheduler (`backend/app/scheduler.py`), Celery + Celery Beat + Redis (Docker / Upstash) |
| **Documents & Browser** | PyMuPDF, `pypdf`, `python-docx`, ReportLab, OpenPyXL, Playwright (Chromium) |

---

## Architecture

```mermaid
flowchart LR
    User["Candidate Browser"] -->|"HTTPS / Localhost:3000"| Web["Next.js Frontend"]
    Web -->|"/api/* Rewrite Proxy"| API["FastAPI Backend (:8075)"]
    API --> DB[("SQLite / PostgreSQL\n(Encrypted Columns)")]
    API --> Docs["Document Engine\n(PDF / DOCX / XLSX)"]
    API <-->|"OAuth 2.0"| Gmail["Google OAuth & Gmail API"]
    API <-->|"Optional"| AI["Local Rules / Ollama / OpenAI / Gemini"]
    Scheduler["Local Scheduler / Celery Beat"] -->|"Scheduled Slots"| Worker["Task Worker"]
    Worker --> DB
    Worker <-->|"Broker"| Redis[("Redis / Upstash")]
    Worker --> Feeds["Configured Job Feeds\n(Adzuna / JSearch / Employer JSON)"]
```

---

## Folder Structure

```text
careerpilot-ai/
├── .github/workflows/       # CI pipeline (backend tests, typecheck, Next.js build, security checks)
├── backend/
│   ├── app/
│   │   ├── ai.py            # Optional LLM integration (Ollama, OpenAI, Gemini)
│   │   ├── connectors.py    # Job feed adapters & normalization
│   │   ├── db.py            # SQLAlchemy models, Fernet encryption, DB connection
│   │   ├── defaults.json    # Configurable default profile, preferences & schedule
│   │   ├── documents.py     # PDF/DOCX parsing & tailored resume generation
│   │   ├── forms.py         # Browser form field mapping & receipt verification
│   │   ├── gmail.py         # Google OAuth 2.0 & Gmail API integration
│   │   ├── main.py          # FastAPI routes, auth middleware & rate limiting
│   │   ├── matching.py      # Deterministic scoring & eligibility rules
│   │   ├── scheduler.py     # Timezone-aware daily automation loop
│   │   ├── schemas.py       # Pydantic request/response validation
│   │   ├── worker.py        # Celery worker & Beat configuration
│   │   ├── workflow.py      # Application reservation & execution state machine
│   │   └── writing.py       # Cover letters, messages & spreadsheet exports
│   ├── tests/               # Pytest automated test suite
│   └── requirements.txt     # Python dependencies
├── docs/
│   ├── API.md               # API reference
│   ├── DEPLOYMENT.md        # Local, Docker & cloud deployment guide
│   ├── INTEGRATIONS.md      # Feed, OAuth & automation rules
│   └── openapi.json         # OpenAPI schema
├── frontend/
│   ├── app/                 # Next.js App Router pages & components
│   ├── components/ui/       # Reusable UI primitives
│   ├── next.config.mjs      # API proxy rewrites & security headers
│   ├── package.json         # Node dependencies & scripts
│   └── package-lock.json    # Locked dependency tree
├── infrastructure/
│   ├── api.Dockerfile       # FastAPI + Playwright + Tesseract container
│   ├── web.Dockerfile       # Next.js production container
│   └── schema.sql           # Reference PostgreSQL DDL
├── migrations/              # Alembic database migrations
├── scripts/                 # Local launcher, browser E2E test & packaging scripts
├── .env.example             # Environment variable template
├── .gitignore               # Exclusion rules for secrets, DBs, resumes & build artifacts
├── alembic.ini              # Alembic configuration
├── CareerPilot-Google-Setup.py # Local Windows GUI helper for Google OAuth setup
├── docker-compose.yml       # Full stack (Postgres, Redis, Migrate, API, Worker, Beat, Web)
└── Start-CareerPilot.cmd    # Windows one-click local launcher
```

---

## Installation & Local Development Setup

### Prerequisites
- **Python**: 3.12 or 3.13 (64-bit)
- **Node.js**: 20+ or 22+ with `npm`
- **Optional**: Docker & Docker Compose (for containerized PostgreSQL/Redis/Celery)

### Quick Start (Windows)

Double-click `Start-CareerPilot.cmd` or run from PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Set-Location frontend
npm.cmd install
npm.cmd run build
Set-Location ..
.\.venv\Scripts\python.exe scripts\local.py
```

Open `http://127.0.0.1:3000`. On first launch, sign in using the generated key in `.local/LOCAL_KEY`.

### Development Mode (Hot Reload)

Run each process in a separate terminal from the repository root:

```powershell
# Terminal 1: FastAPI Backend
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8075 --reload --no-access-log

# Terminal 2: Local Automation Scheduler
.\.venv\Scripts\python.exe -m backend.app.scheduler

# Terminal 3: Next.js Frontend
Set-Location frontend
npm.cmd run dev
```

### Docker Compose

```bash
cp .env.example .env
# Set POSTGRES_PASSWORD and DATA_KEY in .env
docker compose config --quiet
docker compose up -d --build
```

---

## Environment Variable Configuration

Copy `.env.example` to `.env` and configure as needed:

| Variable | Default / Example | Description |
| --- | --- | --- |
| `ENVIRONMENT` | `development` | `development` or `production` (enforces HTTPS `PUBLIC_ORIGIN`, PostgreSQL, `OWNER_EMAIL`, and `DATA_KEY`) |
| `PUBLIC_ORIGIN` | `http://127.0.0.1:3000` | Browser-facing origin URL |
| `API_INTERNAL_URL` | `http://127.0.0.1:8075` | Backend URL used by Next.js `/api/*` rewrites |
| `DATABASE_URL` | *(unset -> local SQLite)* | SQLAlchemy URL (`postgresql+psycopg://...`, `postgresql://...`, or `postgres://...`) |
| `REDIS_URL` | `redis://redis:6379/0` | Celery broker URL (`redis://` or TLS `rediss://` for Upstash) |
| `DATA_KEY` | *(auto-generated in dev)* | Fernet symmetric encryption key for sensitive DB columns |
| `OWNER_EMAIL` | *(empty)* | Google account email allowed to sign in |
| `GOOGLE_CLIENT_ID` | *(empty)* | Google OAuth 2.0 Web Client ID |
| `GOOGLE_CLIENT_SECRET` | *(empty)* | Google OAuth 2.0 Web Client Secret |
| `GOOGLE_REDIRECT_URI` | `${PUBLIC_ORIGIN}/api/oauth/callback` | Optional explicit OAuth callback URI override |
| `ADZUNA_ID` / `ADZUNA_KEY` | *(empty)* | Optional Adzuna job search API credentials |
| `JSEARCH_KEY` | *(empty)* | Optional JSearch (RapidAPI) key |
| `EMPLOYERS_JSON` | `{}` | JSON map of employer-approved HTTPS job feeds |
| `AI_PROVIDER` | `local` | `local`, `ollama`, `openai`, or `gemini` |
| `ENABLE_LIVE` | `false` | Must remain `false` for Sandbox Mode |

---

## Google OAuth and Gmail Integration

1. Create a Google Cloud project and configure the OAuth consent screen (External, add your `OWNER_EMAIL` as a Test User).
2. Enable the **Gmail API** if using inbox tracking or email features.
3. Create an OAuth 2.0 **Web application** client and register the exact redirect URI:
   - Local: `http://127.0.0.1:3000/api/oauth/callback`
   - Cloud: `https://YOUR-DOMAIN/api/oauth/callback` (or your `GOOGLE_REDIRECT_URI`)
4. Set `OWNER_EMAIL`, `GOOGLE_CLIENT_ID`, and `GOOGLE_CLIENT_SECRET` in `.env` (or run `python CareerPilot-Google-Setup.py` locally on Windows).

See [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md) for full details.

---

## Database Configuration

- **Local**: Leave `DATABASE_URL` unset to use `.local/pilot.db` (SQLite with WAL mode and foreign keys enabled).
- **Production / PostgreSQL**: Set `DATABASE_URL` to a PostgreSQL connection string (`postgresql+psycopg://...`, `postgresql://...`, or `postgres://...`).
- **Migrations**: Run `alembic upgrade head` before starting the API against a new PostgreSQL database. See `migrations/` and `infrastructure/schema.sql`.

---

## Job Discovery & Automation Workflow

- **Sources**: Without configured credentials (`ADZUNA_*`, `JSEARCH_KEY`, `EMPLOYERS_JSON`), no external job requests are made; jobs can still be added manually via **Add job**.
- **Schedule**: Default timezone is `Asia/Kolkata` with slots for discovery (`09:00`), deduplication (`09:15`), analysis (`09:30`), ranking (`09:45`), preparation (`10:00`), afternoon refresh (`13:00` / `16:00`), email sync (`18:00`), and reporting (`20:00`).
- **Safety Controls**: `ENABLE_LIVE=false` keeps the platform in Sandbox Mode. Even in live mode, submissions require a verified profile, allowed employer configuration, active schedule, and in-app authorization, capped at 50 daily attempts.

---

## Testing

All tests run against isolated temporary databases and never send real emails or submit live applications:

```powershell
# Backend unit & integration tests
.\.venv\Scripts\python.exe -m pytest backend\tests -q

# Frontend TypeScript check & production build
Set-Location frontend
npm.cmd run check
npm.cmd run build
Set-Location ..

# Optional end-to-end browser test (requires Playwright Chromium)
$env:NODE_PATH = "$PWD\frontend\node_modules"
$env:TEST_PYTHON = "$PWD\.venv\Scripts\python.exe"
node scripts\browser.cjs
```

---

## Security & Privacy

- Sensitive database columns (profile facts, answers, resumes, generated documents, OAuth tokens, message bodies) are encrypted at rest using Fernet (`DATA_KEY`).
- Sessions use random bearer tokens stored as cryptographic digests in `HttpOnly` cookies (`Secure` in production).
- Mutating API requests enforce `Origin` matching `PUBLIC_ORIGIN` and the `X-CareerPilot: 1` header.
- `.env`, `.local/`, databases, OAuth JSONs, uploaded resumes, and generated documents are excluded via `.gitignore`.

---

## Current Limitations

- Single-owner architecture (one candidate per deployment).
- No general auto-apply for LinkedIn, Naukri, or Indeed; public boards and pasted jobs use manual completion.
- Per-process in-memory rate limiting (use a reverse proxy / edge WAF for distributed rate limiting in production).
- Local desktop launcher stops scheduling when the terminal/PC is closed.

---

## Future Cloud Deployment Architecture

Target free-tier-compatible cloud stack (not yet deployed):

- **Source & CI**: GitHub (private repository + GitHub Actions CI)
- **Frontend**: Vercel (`frontend/` root directory, `API_INTERNAL_URL` pointing to Railway backend)
- **Backend API & Worker**: Railway (`infrastructure/api.Dockerfile` for FastAPI; separate worker service or scheduled trigger for Celery/scheduler)
- **Database**: Supabase (managed PostgreSQL with `DATABASE_URL`)
- **Broker**: Upstash (serverless Redis with `rediss://` TLS `REDIS_URL`)

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for deployment checklists and free-tier considerations.
