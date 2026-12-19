# Deployment and operating guide

## Local and cloud

The desktop launcher runs the packaged Next.js output, FastAPI, SQLite and a single scheduling loop on the user's computer. Closing the process stops it. A cloud server with the API, persistent database and active workers is necessary for continuous operation. No hosting account is linked by default.

The Compose example runs a Next.js web service, a Python API, a one-shot Alembic migration, PostgreSQL, Redis with append-only storage, one Celery worker and one Beat process. Keep a single owner per deployment. The web listener binds to loopback on the host. Place a TLS reverse proxy in front of it. Never expose the database, broker or development server publicly.

1. Copy .env.example to .env. Use restricted file permissions. Choose a URL-safe random POSTGRES_PASSWORD. Generate DATA_KEY with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` inside the installed Python environment. Store the key separately from backups. Losing it makes encrypted columns unreadable.
2. Set ENVIRONMENT=production, PUBLIC_ORIGIN to the exact HTTPS site origin, OWNER_EMAIL to your Google email, and configure both Google client variables. Register the corresponding redirect URL. Keep ENABLE_LIVE=false. Do not commit secrets.
3. Run `docker compose config --quiet`, then `docker compose up -d --build`. Check `docker compose ps` and `docker compose logs migrate api worker beat`. The migration must complete before the API starts. Configure your proxy to allow up to 7 MB, forward the original Origin and Host and avoid logging OAuth callback query strings. Verify /api/health and sign in.
4. Confirm the Auto Apply screen shows a recent worker heartbeat. Test manual imports, downloads, source availability and emergency stop in sandbox. Verify authentication, CSP, cookie behavior, access revocation, data deletion, restore and every authorized external adapter in staging before enabling real delivery.
5. Schedule encrypted PostgreSQL backups and a restore drill. Protect encryption keys, credentials, broker and backup access. Track storage growth, failed tasks and OAuth grant expiration. An account deletion clears rows in the active database. Backup retention and third-party copies must be managed separately.

## Other hosting and free-tier cloud architecture

Recommended cloud stack for continuous operation:

- **GitHub**: Source code management and CI checks (`.github/workflows/ci.yml`).
- **Vercel**: Host `frontend/` as the Next.js root directory. Set `API_INTERNAL_URL` to your Railway backend HTTPS URL so `/api/*` rewrites proxy cleanly over same-origin HTTPS.
- **Railway**: Deploy `infrastructure/api.Dockerfile` for the FastAPI service. Run `alembic upgrade head` before starting or via a release command.
- **Supabase**: Managed PostgreSQL database. Set `DATABASE_URL` (the backend automatically normalizes `postgres://` or `postgresql://` to `postgresql+psycopg://`).
- **Upstash**: Managed serverless Redis with TLS (`rediss://...`). Set `REDIS_URL` (the Celery worker automatically enables TLS when `rediss://` is used).
- **Cloud-based scheduled automation**: On free-tier plans where always-on Celery Beat + Worker containers may exceed free compute hours, consider either:
  1. Running a lightweight Railway worker/beat service (`celery -A backend.app.worker:celery worker -B --loglevel=INFO --concurrency=1`) within monthly free credits, or
  2. Triggering `backend.app.scheduler.cycle()` on a schedule via a protected cron job / Railway Cron / GitHub Actions scheduled webhook, keeping `ENABLE_LIVE=false` until staging is verified.

Keep `PUBLIC_ORIGIN` equal to the browser-facing Vercel HTTPS origin, register `${PUBLIC_ORIGIN}/api/oauth/callback` (or set `GOOGLE_REDIRECT_URI`) in Google Cloud Console, and keep `ENABLE_LIVE=false` until every adapter and OAuth flow is verified in staging. The one-click Windows build serves static assets directly and needs no Next.js proxy.

## Reliability and privacy

- SQLAlchemy maintains a permanent application row per vacancy. Unique URL, employer/title/location signatures and requisition keys prevent exact repeats. Similar descriptions add a conservative check. Distinct jobs at the same company with identical title and location may be grouped. Review the activity log before relying on counts.
- A database owner-row write lock serializes reservations across workers. Each application has one proof row and a stable key. The system does not assume an external employer respects idempotency keys. After an uncertain network result or stale reservation, it requires verification. A process crash can leave a hold for 15 minutes. Pending scheduled tasks live in the database. Safe analysis tasks have a bounded retry count. Discovery errors log and wait for a later scan.
- Encrypted columns hold profile facts, answers, documents, OAuth tokens and message content. Job identity, application stages, some indexes, dates and company details remain queryable. Local encryption keys share the device with the database. Use disk encryption and OS account protection. Sessions use random bearer cookies with a stored digest. Production requires HTTPS. A reverse proxy should enforce distributed request limits. The application rate limiter is per process.
- Job descriptions and resumes are treated as data. HTML is displayed as text. File inputs are size checked. Rendering runs in a timed subprocess. The optional model can suggest existing strings and project order only. Scam detection is heuristic and can miss new schemes. Sensitive fields, signatures and assessments stay manual.
- The dashboard counts receipt-backed submissions. A rolling report includes newly discovered jobs, confirmed submissions within the period, current pending work and recent stage changes. Weekly and monthly windows use 7 and 30 days. Email reply counts include automated acknowledgments. No offer acceptance, interview confirmation or negotiation is automated.

## Approximate monthly budget in USD

| Item | Planning amount |
| --- | --- |
| Existing computer with local keyword matching and public feeds | $0 incremental hosting and API fees, excluding internet and electricity |
| Example always-on VPS for the combined stack | $24–48 for a 4–8 GiB server, excluding backups, storage upgrades, tax and domain |
| Local Ollama | No API subscription. Memory and compute needs vary by model |
| OpenAI, Gemini, Adzuna and JSearch | Optional. Usage and account plans determine actual price. Set billing limits before enabling |
| Managed databases, hosting, monitoring, OAuth verification | Provider-specific. Obtain an estimate before deployment |

Reference [DigitalOcean Droplet pricing](https://www.digitalocean.com/pricing/droplets). The VPS range is a planning example for one account. Hosting, provider access and API quota are not included. A server with additional RAM may be needed for local language models or multiple browser sessions.

## Validation limits

The included tests isolate OAuth, API integrations and submissions. The local verification used a temporary SQLite database, offline Chromium and a test client. The PDF reader used the pypdf fallback because PyMuPDF and Tesseract were unavailable in the build environment. PostgreSQL SQL was generated offline and Compose configuration was validated. PostgreSQL, Redis, Celery and real employer browsers were not run here. Validate on your own hosts before production use. Do not infer delivery from a local test.
