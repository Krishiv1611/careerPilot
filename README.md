# CareerPilot

CareerPilot is a student-first application workspace for students and recent graduates applying for jobs in India. It connects focused job discovery, explainable resume matching, evidence-aware resume tailoring, GitHub project evidence, application tracking, and a focused growth plan.

## What students can do

- **Strict Job Discovery & Anti-Spam**: Search for fresher and entry-level roles across SerpAPI and Tavily (with dual-key fallback `TAVILY_API_KEY` / `TAVILY_SEARCH_API_KEY`). Automatic negative keyword filtering eliminates courses, bootcamps, placement fees, pay-after-placement ISAs, and laptop deposit scams.
- **Persistent Saved Jobs**: Save discovered jobs for later review in a persistent saved jobs workspace.
- **Deep Requirement Matching**: Multiline bullet requirement parsing separates hard blockers (`missing_must_haves`) from preferred gaps, with smart heuristics ignoring company founding history.
- **Truth-Guarded AI Tailoring**: Google Gemini AI and deterministic STAR bullet rewriting with strict truth-guarding that prevents hallucinated skills, tools, or quantitative metrics.
- **ATS-Compliant PDF Resume Engine**: Single-column Harvard/Stanford layout built with ReportLab Platypus, featuring clean typography, horizontal rule dividers, and indented bullets.
- **Platform Connectors Hub**:
  - **LeetCode Connector**: Public GraphQL integration fetching total/easy/medium/hard solved and global ranking with 1-click ATS bullet generation.
  - **GitHub Public Connector**: Public repository, star count, and language aggregator.
  - **LinkedIn Profile Import**: Extracts headline, education, and skills from exported profile text.
- **Recruiter Outreach Kit**: 1-click generation of LinkedIn connection request notes strictly under 300 characters (with live character counter), formal cold emails, and 3-5 day follow-up notes.
- **Interactive Applications Kanban Pipeline**: 6-stage Kanban board (`Saved`, `Preparing`, `Applied`, `Interview`, `Offer`, `Rejected`) with direct `Saved` $\to$ `Applied` transitions, reopening of withdrawn/rejected roles, and submitted resume download.
- **Focused Growth Plan & Today Engine**: Prioritized daily actions from real deadlines, follow-ups, and recurring skill gaps.

## Product workflow

```text
Today
  -> Find relevant provider job pages
  -> Check resume evidence
  -> Tailor and approve a resume version
  -> Apply externally and confirm tracking
  -> Follow next actions and recurring skill gaps
```

The application navigation contains five student destinations: **Today**, **Find Jobs**, **Resume & Profile**, **Applications**, and **Growth**.

## Multi-agent architecture

CareerPilot uses a deliberately small LangGraph workflow:

- The **Supervisor** routes each supported task and rejects unknown work.
- The **Job Discovery Agent** coordinates job providers, validation, fresher filtering, and deduplication.
- The **Resume & Evidence Agent** handles resume/JD analysis, truth-guarded prompt edits, and GitHub project evidence ranking.

Authentication, persistence, application state transitions, exports, and safety checks remain ordinary deterministic services. The project does not use an Interview Agent or the previous overlapping agent swarm.

## Technology

- React 19, Vite, Tailwind CSS, and React Router
- FastAPI, SQLAlchemy, PostgreSQL, and Alembic
- LangGraph for focused agent orchestration
- SerpAPI and Tavily for job discovery
- GitHub App installation tokens and the official GitHub MCP server
- HttpOnly cookie sessions with Argon2 password hashing

## Configuration

Copy `.env.example` to `.env` and replace the example values. Secrets stay on the backend and are never entered in the browser.

Required:

```env
DATABASE_URL=postgresql://careerpilot:careerpilot@localhost:5432/careerpilot
SECRET_KEY=replace-with-a-long-random-secret
```

For a production HTTPS deployment, set `ENVIRONMENT=production` and `COOKIE_SECURE=true`. See [Deployment](#deployment) for the Render setup.

After migration, run `python -m scripts.seed_companies --verify` from `backend` to load the employer registry. The command enables boards that return a valid public feed. Add `--dry-run` to check the seed without writing to the database. Set `DISABLED_PROVIDERS` to a comma-separated list to pause ingestion from specific providers.

The worker schedules reminders and saved-search digests in each user's time zone. Users can manage email preferences and copy or replace their private calendar URL in Settings. Delivery requires a verified address and a configured email provider.

**Same-origin API (required for login to persist):** the frontend calls `/api` on its own domain.
- Vercel: replace `REPLACE-WITH-RENDER-HOST` in `frontend/vercel.json` with your Render service host and do **not** set `VITE_BACKEND_URL` for the production build.
- Local dev: set `VITE_BACKEND_URL=http://127.0.0.1:8000` in `frontend/.env`.

AI resume tailoring (optional Google Gemini key):

```env
GOOGLE_API_KEY=
```

Job discovery (dual-key Tavily fallback supported):

```env
SERPAPI_API_KEY=
TAVILY_API_KEY=
TAVILY_SEARCH_API_KEY=
```

Private GitHub evidence is optional. Use a read-only GitHub App installation on the user's personal GitHub account.

```env
GITHUB_APP_ID=
GITHUB_APP_SLUG=
GITHUB_APP_PRIVATE_KEY=
GITHUB_CLIENT_ID=
GITHUB_CLIENT_SECRET=
GITHUB_MCP_URL=https://api.githubcopilot.com/mcp/
```

Enable **Request user authorization (OAuth) during installation** in the GitHub App registration. Set its callback URL to `https://<frontend-host>/api/github/callback` for the same-origin deployment, or to the local API's `/github/callback` for local development. Use `COOKIE_SAMESITE=lax` so the browser can send the session cookie when GitHub redirects back. [GitHub App registration](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration#requesting-user-authorization-oauth-during-installation)

Existing private repository connections must be authorized again. Disconnecting a verified connection also attempts to uninstall the GitHub App. If the uninstall fails, remove the installation from GitHub settings.

## Local development

Prerequisites: Python 3.12 or 3.13, Node.js 20+, and PostgreSQL.

Create a local PostgreSQL database and point `DATABASE_URL` in `.env` at it:

```powershell
Copy-Item .env.example .env
```

Backend, from the repository root:

```powershell
uv sync --locked
uv run alembic upgrade head
uv run uvicorn main:app --app-dir backend --reload
```

Commit `uv.lock` with dependency changes. CI, local development and the Render
deployment all install from it, so every environment runs the same versions.

Frontend:

```powershell
cd frontend
npm ci
npm run dev
```

The frontend uses `http://127.0.0.1:8000` by default. Set `VITE_BACKEND_URL` before building when the API is hosted elsewhere.

## Deployment

The backend runs on Render's native Python runtime and the frontend on Vercel. Render reads the Python version from `.python-version` and installs dependencies from `uv.lock`, so production runs the same versions CI tests. The `deploy-smoke` CI job runs the commands below against PostgreSQL on every push.

Render web service (Runtime: Python 3, Root Directory: blank):

| Setting | Value |
| --- | --- |
| Build Command | `uv sync --locked --no-dev` |
| Start Command | `cd backend && uv run --no-sync alembic upgrade head && uv run --no-sync uvicorn main:app --host 0.0.0.0 --port $PORT` |
| Health Check Path | `/healthz` |

The start command applies migrations before serving traffic. Set `DATABASE_URL`, `SECRET_KEY`, `ENVIRONMENT=production`, `COOKIE_SECURE=true`, `FRONTEND_URL`, `EMAIL_FROM` and `RESEND_API_KEY`, plus any optional keys from `.env.example`. Production startup fails with a message naming any missing required setting.

Render background worker: use the same build command, environment variables and database, and start it with `cd backend && uv run --no-sync python -m worker.run`.

Vercel: set the Root Directory to `frontend` and point `frontend/vercel.json` at the Render web service host (see [Configuration](#configuration)).

## Maintenance

Re-extract resumes uploaded before 2026-12-09 (older uploads lost every non-ASCII character such as ₹, bullets and accents):

```bash
cd backend && uv run python -m scripts.backfill_resume_text
```

Repair job descriptions that were stored as escaped HTML before 2026-12-09:

```bash
cd backend && uv run python -m scripts.repair_job_descriptions
```

PDF export embeds Noto Sans for accented Latin text, typographic punctuation, and the rupee symbol. Resume text retains Indic characters during upload. Full Indic script rendering in PDFs is pending. [Noto Sans font license](backend/assets/fonts/OFL.txt)

## Verification

Run the backend and repository checks from the repository root. These commands use an isolated SQLite database.

```powershell
uv lock --check
uv sync --locked
$env:ENVIRONMENT = 'test'
$env:DATABASE_URL = 'sqlite:///:memory:'
$env:CAREERPILOT_ALLOW_SQLITE_FOR_TESTS = 'true'
$env:SECRET_KEY = 'careerpilot-local-test-key-only-32-chars'
uv run --no-sync python -m unittest discover -s backend/tests -p 'test_*.py'
uv run --no-sync python -m unittest discover -s tests -p 'test_*.py'
```

Run PostgreSQL migrations against an empty PostgreSQL 16 test database, then verify the schema against the SQLAlchemy models.

```powershell
$env:DATABASE_URL = 'postgresql://careerpilot:ci@127.0.0.1:5432/careerpilot_ci'
$env:CAREERPILOT_VERIFY_POSTGRES = '1'
uv run --no-sync alembic upgrade head
uv run --no-sync python -m unittest discover -s backend/tests -p 'test_migration_contract.py'
```

Run the frontend checks from the repository root.

```powershell
cd frontend
npm ci
npm run lint
npm test
npm run build
```

GitHub Actions runs the backend, PostgreSQL migration, frontend, and deploy smoke jobs for pushes and pull requests. The deploy smoke job runs the Render build and start commands against PostgreSQL and checks `/healthz`. [CI workflow](.github/workflows/ci.yml)

### Measured engineering results

These are local verification results from the implementation branches.

| Metric | Verified result | How to reproduce |
| --- | --- | --- |
| Backend test suite | 452 passed on SQLite with Plan 3 complete, with 2 PostgreSQL-only checks run separately | Run the backend suite above, then run the migration and worker tests with `CAREERPILOT_VERIFY_POSTGRES=1` against a disposable PostgreSQL 16 database. |
| Frontend test suite | 115 tests passed with Plan 3 complete (46 Node, 69 Vitest) | Run `npm test` in `frontend`. |
| Browser coverage | 14 routes across 5 viewport, theme, and motion configurations, plus 2 interaction checks | See the [72 Edge captures](docs/superpowers/council/screens/2026-12-09/). |
| Production CSS | 11.68 kB → 7.99 kB gzipped, a 31.6% decrease | Compare `npm run build` output at the Task 1 baseline `3ea65a8` and Plan 2 completion `18e6b8b`. |
| Queue recovery | 5 attempts with 2, 4, 8, and 16 minute retry delays. A two-session PostgreSQL 16 test verified that one worker can claim the next job while the first holds a lock. | Run `python -m unittest discover -s backend/tests -p test_worker_queue.py` against the same isolated database. |
| Employer index coverage | 5 public ATS adapters exercised by fixtures. A live probe on Dec 12, 2026 returned valid feeds for 281 of 300 candidates. The seed includes 17 boards selected for India coverage. | Run `python -m scripts.seed_companies --verify --dry-run` from `backend` to repeat the probe. [Internship listings source](https://github.com/SimplifyJobs/Summer2027-Internships) |
| Loop metrics | Weekly active appliers and follow-up completion computed from the application event log; definitions pinned by 14 tests. No user figures are published: the deployment has no real users yet. | Run `python -m scripts.loop_metrics --weeks 4` from `backend` against the database. See [Loop metrics](#loop-metrics). |

Resume examples

- “Built a scheduled employer job index with 5 ATS adapters and verified public feeds for 281 of 300 candidate employer boards.”
- “Built a PostgreSQL background queue with idempotent scheduling and bounded retries. Verified concurrent claims with two database sessions and ran 452 backend tests.”

### Loop metrics

Two numbers track whether students come back and follow through. They are computed on demand from the application event log; the deployment has no real users yet, so no figures are reported here.

- **Weekly active appliers:** students who moved at least one application to Applied during the week. Weeks run Monday to Monday in each student's own time zone, the same boundaries as the Weekly Review.
- **Follow-up completion:** of the follow-ups whose date fell in the week, how many were marked done no later than 7 days after that date. A completion counts only toward the date that was current when it was marked. A date replaced or cleared before it arrives is not counted, unless the follow-up was already marked done (finishing early and snoozing counts as done). Applications already closed (Rejected, Ghosted, Withdrawn, Accepted, Declined) by the follow-up date are left out. A rate and 95% Wilson interval appear only once at least 5 follow-ups are due.

Run from `backend` with `DATABASE_URL` set. The command only reads.

```powershell
python -m scripts.loop_metrics                 # last complete week
python -m scripts.loop_metrics --week 2026-12-07
python -m scripts.loop_metrics --weeks 4 --json
```

## Current safety boundaries

- Provider credentials and session tokens are not stored in browser storage.
- GitHub access is installation-scoped, short-lived, repository-restricted, and revocable.
- A GitHub match cannot enter a resume until the student confirms their contribution.
- Resume edits are checked against evidence and remain a draft until each change is accepted or rejected.
- A match analysis does not silently create an application.
- Jobs are scoped to the authenticated student and marked as provider candidates unless live verification actually occurred.
- External provider failures are returned as partial-search warnings instead of fake results.

## Resume classification research

The resume-category notebook and model artifacts are kept for research. Duplicate leakage inflated the reported accuracy. Students set their own targets in CareerPilot. [Analysis notes](backend/analysis/README.md)

See [the product design](docs/plans/2026-08-09-careerpilot-student-application-os-design.md) and [implementation plan](docs/plans/2026-08-09-careerpilot-student-application-os-implementation.md) for the approved scope and delivery sequence.
