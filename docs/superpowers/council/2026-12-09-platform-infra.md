# Council Review: Platform Foundations (auth, data, config, ops, shell, tests)

Date: 2026-12-09. Reviewer slice: platform infrastructure. Reviewed the working tree as-is (about 60 modified files plus 5 untracked files). No source files were modified.

## Summary

The core platform is in much better shape than the prior audit (`docs/PRODUCTION_SAAS_AUDIT_AND_IMPLEMENTATION_PLAN.md`) describes. Most of that audit's P0s are fixed: tenant scoping, httpOnly cookies, startup secret validation, login throttling, Alembic, Postgres in compose, and `.dockerignore`. Three things still block a real launch:

1. The Alembic migration no longer matches the ORM models. A fresh `alembic upgrade head` on Postgres produces a schema that every applications query fails against.
2. The deployed topology (Vercel frontend plus Render API on different registrable domains) cannot carry a `SameSite=lax` session cookie, so production login is broken unless the API is proxied same-site.
3. The account lifecycle is missing entirely: no password reset, no email verification, no session refresh, no account deletion.

| Area | Status | Severity |
|---|---|---|
| Password hashing (argon2) | Good | - |
| Session token storage (httpOnly cookie) | Good, but breaks cross-site | P0 |
| Session lifetime / refresh / revocation | 30 min hard expiry, no refresh, no revocation, frontend does not handle 401 | P1 |
| Password reset / email verification / account delete | Absent | P0 for launch |
| Rate limiting | Login only, in-memory, per process | P1 |
| CORS / CSRF | CORS env-driven; no CSRF defence if cookie becomes `SameSite=None` | P1 |
| Tenant ownership on DB lookups | Enforced on every by-id lookup I checked | OK |
| Unauthenticated compute endpoints | 4 resume-studio endpoints are public | P2 |
| GitHub App callback | `installation_id` not bound to the user | P1 |
| Migrations vs models | 6 columns missing from migration | **P0** |
| DB engine | Postgres enforced; SQLite only for tests | OK |
| DB pooling (Neon pooler) | No `pool_pre_ping` / recycle | P2 |
| Config / `.env.example` | Exists, but incomplete (`GOOGLE_API_KEY`, LangSmith) | P1 |
| Third-party data egress (LangSmith tracing on) | Resume PII may ship to LangSmith | P1 |
| Health check | `/` only, no DB check | P1 |
| Logging / error tracking | No logging config, no request IDs, no Sentry | P1 |
| Background jobs | None (needed for discovery and reminders) | P1 |
| File storage | Local disk, ephemeral on Render | P1 |
| Docker / compose | Builds; root user; dev bind mount; single uvicorn worker | P2 |
| CI | None | P1 |
| Frontend routing / protected routes | Present | OK |
| Error boundary / 404 page | Absent | P1 |
| Frontend build | Green | OK |
| Frontend lint | **4 errors** | P2 |
| Frontend tests | 30/30 pass | OK |
| Backend tests | 192/192 pass (unittest) | OK |
| Root "E2E" tests | 236 pass, but they test a re-implementation, not the product | P1 |
| Mock / fake data sweep | Clean; nothing fake reaches production paths | OK |

## Auth & security

**Password hashing.** Argon2 is used through passlib (`backend/utils/auth.py:19`). Passwords must be 10 to 128 characters (`backend/services/auth_security_service.py:5-15`, `backend/routers/auth_router.py:23`). There is no breached-password check.

**JWT.**
- `SECRET_KEY` comes from the environment. The app fails loudly at import if it is missing, shorter than 32 characters, or still the example value (`utils/auth.py:12-15`, `auth_security_service.py:18-25`).
- HS256 signing; `ACCESS_TOKEN_EXPIRE_MINUTES = 30` is hardcoded (`utils/auth.py:16-17`).
- The `sub` claim is the email address, not a user id (`routers/auth_router.py:82-84`, `utils/auth.py:57-63`). Tokens carry no `jti`, `iat`, or token version, so they cannot be revoked server-side.

**Token storage.** An httpOnly cookie `careerpilot_session` (`auth_router.py:87-95`); `Secure` and `SameSite` come from env (`COOKIE_SECURE` defaults to `false`). The frontend uses `withCredentials: true` (`frontend/src/services/api.js:5-11`). I found no `localStorage` use in `frontend/src`, so the prior audit's localStorage finding is **fixed**. `get_current_user` also accepts an `Authorization: Bearer` header (`utils/auth.py:53`). That is fine.

**Refresh.** There is none. The session hard-expires after 30 minutes and the user is silently logged out mid-task. There is no axios 401 interceptor (`grep interceptors frontend/src` finds nothing), so `AuthContext` keeps `user` set while every call fails with "Could not validate credentials".

**Logout.** It only deletes the cookie (`auth_router.py:99-102`). A stolen token stays valid for up to 30 minutes.

**Rate limiting.** `LoginThrottle` is in-memory and per process (`auth_security_service.py:28-61`, wired at `auth_router.py:15-18, 63-79`). Its keys are IP plus email, but behind Render's proxy `request.client.host` is the proxy IP, because uvicorn runs without `--proxy-headers` (`backend/Dockerfile:43`). Signup has no throttling. `/discovery/search` has none either, and it spends paid SerpAPI and Tavily quota (`routers/discovery_router.py:26`). Gemini-backed tailoring has none.

**Email verification and password reset.** Both are **absent**. Searching for reset, forgot, verify_email, or email_verified returns nothing. The `User` model (`backend/models/user_model.py`) has no `email_verified`, `is_active`, `last_login_at`, or `token_version`. A user who forgets their password is locked out for good.

**Email case.** Login filters `User.email == form_data.username` exactly (`auth_router.py:71`), but the throttle key uses casefold (`:64`). `Foo@x.com` and `foo@x.com` can be two separate accounts.

**CORS.** `CORS_ORIGINS` is an env list with `allow_credentials=True` (`backend/main.py:31-40`). Fine.

**Cross-site cookie (P0).** The local `.env` sets `VITE_BACKEND_URL` to an `onrender.com` host and `CORS_ORIGINS` to a `vercel.app` host. Both domains are on the Public Suffix List, so the frontend and API are **different sites**. A `SameSite=lax` cookie set by the API will not be sent on XHR from the Vercel app. Login returns 200 and then `/auth/me` returns 401. `SameSite=None; Secure` would fix that technically, but Safari, Firefox, and Chrome's third-party-cookie controls still block it. It would also open CSRF on body-less POSTs (`/jobs/{id}/save`, `/applications/{id}/stress-test`, `/github/connect`) and on the multipart `/resume/upload`. **Fix:** proxy the API same-origin (a Vercel rewrite `/api/(.*)` to the Render URL, or a custom domain with `app.` and `api.` subdomains of one site). Keep `SameSite=lax` and set `Secure=true`. `frontend/vercel.json` currently has only the SPA rewrite.

**GitHub App callback (P1).** `/github/callback` (`backend/routers/github_router.py:70-94`) takes `installation_id` from the query string and attaches it to the user named in the signed `state`. It never checks that this user installed or can access that installation; GitHub's docs say to verify this through the user-to-server OAuth code. An attacker with their own valid `state` can attach another user's installation id and read that user's repositories with the app token. Today this only works if the victim's connection row is gone, because of the unique constraint at `models/github_connection_model.py:13`.

**Gemini key leak risk.** The Gemini API key goes in the URL query string (`backend/services/ai_tailoring_service.py:133`). The failure is logged with `{err}` (`:146`), and a `requests` HTTPError string contains the full URL, so the key can land in logs at DEBUG level. Use the `x-goog-api-key` header. The model `gemini-2.0-flash` is hardcoded.

**`utils/encryption.py:16`** still defaults to `"supersecretkey"`. It has no callers (grep finds no uses of `encrypt_api_key` / `decrypt_api_key`), so it is dead code. Delete it.

**Security headers.** There are none: no CSP, HSTS, X-Frame-Options, or Referrer-Policy, in either FastAPI or `frontend/nginx.conf`.

**Unauthenticated endpoints.** These are deterministic and make no LLM calls, but they do unbounded CPU work:
- `POST /resume-studio/score-live` (`backend/routers/resume_studio_router.py:88`)
- `/enhance-bullet` (`:102`)
- `/export-pdf-direct` (`:107`, ReportLab PDF generation)
- `/application-pack` (`:119`)

`GET /growth/blueprints/{skill}` (`backend/routers/growth_router.py:94`) is static and fine. `/github/callback` relies on the signed state.

## Data & ownership

**Engine.** Postgres is enforced. SQLite is rejected unless `CAREERPILOT_ALLOW_SQLITE_FOR_TESTS=true` (`backend/models/database.py:6-30`). `create_engine` is called with no pool options (`:26`). The `.env` targets the Neon *pooler* endpoint, so add `pool_pre_ping=True` and `pool_recycle`, or use `NullPool` with PgBouncer.

**Migrations vs models: P0 drift.** I ran `alembic upgrade head` on a scratch DB and then `alembic.autogenerate.compare_metadata` against `Base.metadata`. It reports 7 differences:

| Table | Column in model but missing from migration |
|---|---|
| applications | `resume_version_id` (FK `resume_versions.id`), plus the FK |
| growth_priorities | `blueprint_title` |
| match_results | `hard_blockers` (NOT NULL), `preferred_gaps` (NOT NULL), `ats_score`, `ats_diagnostic` |

Consequences:
- On a freshly migrated Postgres, every ORM `SELECT` on `applications` includes `resume_version_id` and fails. That breaks `/applications/all`, `/today`, application create, autopsy, and stress-test.
- `/matches/analyze` and `/jobs/custom` fail on INSERT into `match_results`.
- `/growth/plan` fails.

The drift is in committed HEAD (commit `3cc07e4` added the ATS diagnostic columns without a migration). There is still only one revision (`backend/migrations/versions/20260809_01_product_foundation.py`).

Tests stay green because they build schemas with `create_all` on SQLite. `backend/tests/test_migration_contract.py` only asserts a hand-picked subset of columns. **Fix:** add revision `20261209_01` with these columns and replace the subset assertions with a `compare_metadata(...) == []` test.

There are two `alembic.ini` files (the root one and `backend/alembic.ini`) with different `script_location` values. Both work, but pick one.

**Ownership.** I enumerated all 56 route handlers.
- Every by-id lookup filters by `user_id`: applications (`application_router.py:41-65, 260-262`), resumes (`resume_router.py:120-165`), versions (`resume_studio_router.py:186, 376-388`), GitHub evidence (`github_router.py:182-193`), growth priorities (`growth_router.py:118-121`), matches (`match_router.py:76-78`), and profile.
- Jobs are a shared catalog joined through `user_jobs`.
- `_get_user_job` refuses to reveal another user's manual job (`job_router.py:184-192`).
- Application and match creation require a `find_user_job` hit (`application_router.py:35`, `match_router.py:32`).
- `application_router.py:243` loads `Job` by id without a user filter, but only after the owned application was found, so it is safe.

**The prior audit's tenant P0s are resolved.** Test coverage is thin: `test_route_security.py` only covers job routes, and `test_application_ownership.py` covers applications. There is no IDOR test matrix for the other routers.

**Datetimes.** Naive and aware datetimes are mixed: `Application.deadline`, `follow_up_at`, and `created_at` are naive with `datetime.utcnow` (`backend/models/application_model.py:22-34`), while `User` and `UserJob` are timezone-aware. That gives 12 `utcnow` call sites in non-test code.

**Files.** Resume binaries go to `backend/data/resumes` on local disk (`resume_router.py:25-53`). The DOCX "same template" download reads them back (`resume_studio_router.py:349-350`). On Render's ephemeral disk, DOCX template export breaks after every deploy.

**Blocking work in async handlers.** `upload_resume` is `async def` but runs PDF parsing, skill extraction, and the LangGraph workflow synchronously (`resume_router.py:31-97`), which blocks the event loop. The same applies to `find_github_evidence` (`github_router.py:111+`, which calls synchronous `run_career_workflow`).

## Config & env vars

`.env.example` exists at the root (`/.env.example`) and at `frontend/.env.example`.

| Var | Read at | Default | Missing behaviour | In `.env.example`? |
|---|---|---|---|---|
| `DATABASE_URL` | `models/database.py:6`, `migrations/env.py:15` | none | **Fails loudly** | yes |
| `SECRET_KEY` | `utils/auth.py:12`; `github_mcp_service.py:18,34,153`; `utils/encryption.py:16` | none (`"supersecretkey"` in dead `encryption.py`) | **Fails loudly** (length and example-value check) | yes |
| `CAREERPILOT_ALLOW_SQLITE_FOR_TESTS` | `models/database.py:17` | `false` | - | no (correct) |
| `CORS_ORIGINS` | `main.py:33` | localhost:5173 / 3000 | Silent; prod frontend blocked | yes |
| `COOKIE_SECURE` | `auth_router.py:85` | `false` | **Silent insecure default** | yes |
| `COOKIE_SAMESITE` | `auth_router.py:86` | `lax` | See the cross-site P0 | yes |
| `AUTH_LOGIN_MAX_ATTEMPTS` / `_WINDOW_SECONDS` | `auth_router.py:16-17` | 5 / 300 | ok | yes |
| `FRONTEND_URL` | `github_router.py:93` | `http://localhost:5173` | Silent; prod redirect goes to localhost | yes |
| `SERPAPI_API_KEY` | `job_discovery_service.py:480` | none | Honest warning: "SerpAPI is not configured", no fake jobs | yes |
| `TAVILY_API_KEY` / `TAVILY_SEARCH_API_KEY` | `job_discovery_service.py:507` | none | Honest warning | only `TAVILY_API_KEY` (local `.env` uses the other name; both are accepted) |
| `GOOGLE_API_KEY` | `ai_tailoring_service.py:63` | none | **Silent** fallback to deterministic tailoring; failures logged at DEBUG only; response does not say which engine ran | **no** |
| `GITHUB_APP_ID` / `_SLUG` / `_PRIVATE_KEY` | `github_mcp_service.py:15-17,160,165` | none | Explicit 503 "not configured" | yes |
| `GITHUB_MCP_URL` | `github_mcp_service.py:120` | githubcopilot MCP | ok | yes |
| `LANGCHAIN_TRACING_V2` / `_API_KEY` / `_PROJECT` / `_ENDPOINT` | read implicitly by langchain-core / langsmith (installed) | off | Local `.env` has tracing **on**: LangGraph runs, including full resume text, are sent to LangSmith | **no** |
| `VITE_BACKEND_URL` (frontend, build time) | `frontend/src/services/api.js:3` | `http://127.0.0.1:8000` | Silent; a prod build without it points at localhost | yes (frontend) |
| `BACKEND_URL` | unused | - | dead | - |

Public GitHub and LeetCode connectors call the APIs unauthenticated (`github_public_service.py`, `leetcode_service.py`). GitHub's 60 requests per hour per server IP is shared by every user. There is no `GITHUB_TOKEN` option.

No settings module exists. Config is read ad hoc with `os.getenv` across 8 files. Introduce a `pydantic-settings` `Settings` class that validates on boot. In production it should refuse `COOKIE_SECURE=false` and a localhost `FRONTEND_URL`.

## Ops

**Health check.** Only `GET /` returns a static message (`main.py:59-61`). There is no `/healthz` with a DB ping, no readiness probe, and no Docker `HEALTHCHECK`.

**Logging.** There is no `logging` configuration anywhere. Four services create module loggers; everything else is silent, and nothing produces request IDs or structured (JSON) logs. There is no error tracking (no Sentry or equivalent).

**Background jobs.** None: no Celery, RQ, arq, APScheduler, or `BackgroundTasks`. The Today page computes due follow-ups on read (`services/today_service.py:23-41`), so nothing reminds a user who doesn't open the app. Discovery is synchronous, user-initiated, and costs paid API calls on every search.

**Caching.** None: no provider-response cache, no LRU, no Redis.

**Docker.**
- `backend/Dockerfile` builds from `requirements.txt`, which is hand-synced with `pyproject.toml`/`uv.lock`; both list the same packages today.
- It runs as root and has a single uvicorn worker, even though gunicorn is installed (`:43`).
- It has no `--proxy-headers` and no `HEALTHCHECK`.
- Migrations run inside the web CMD, so they race with multiple replicas.

**docker-compose.yml.**
- It bind-mounts `./backend:/app` (line 23), which overrides the built image. That is dev mode in what is otherwise a prod-ish file.
- Images are tagged `:latest` under a personal Docker Hub namespace.
- The Postgres service and healthcheck are now present (fixed since the prior audit).

**Frontend Dockerfile and nginx.** Fine for SPA serving. nginx has no gzip, no cache headers for hashed assets, and no security headers.

**CI.** There is no `.github/`. Nothing runs the 192 backend tests, the frontend lint, tests, or build, or `uv lock --check`.

**Repo hygiene.**
- `backend/build_log.txt` (a UTF-16 Vite log) is still tracked.
- `frontend/dist/` exists locally but is ignored and untracked. Good.
- `frontend/vite.audit.*.log` is ignored by `*.log`. Fine; delete locally.
- No `__pycache__` is tracked.
- `backend/analysis/` (CSV dataset, notebook, two pickles) is tracked. The pickles are SHA-256 pinned before load (`services/career_track_classifier.py:4-14,113-115`), which is an acceptable mitigation.
- **5 untracked files are imported by modified tracked files:** `backend/services/resume_text_signals.py`, `frontend/src/components/auth/AuthForm.jsx`, `components/layout/Brand.jsx`, `components/studio/ApplicationReviewDrawers.jsx`, `app/application-calendar.js`. Committing the WIP without them would break the build.

## Frontend shell

**Routing.** `frontend/src/App.jsx:33-50` lazy-loads 10 pages and wraps protected routes in `RequireAuth`. Legacy routes redirect.

**404.** `<Route path="*" element={<Navigate to="/" />}>` (`App.jsx:50`) silently bounces unknown URLs to the landing page. There is no 404 page.

**Error boundary.** None (`grep ErrorBoundary` finds nothing). Any render exception white-screens the whole app.

**Auth bootstrap.** `AuthProvider` renders nothing (`{!loading && children}`, `frontend/src/context/AuthContext.jsx:75`) until `/auth/me` resolves, with no timeout. A Render free-tier cold start (30-60 s) shows a blank page. The `Loading...` branch in `RequireAuth.jsx:8-10` is therefore unreachable.

**Post-login redirect.** Login always goes to `/dashboard` (`AuthContext.jsx:38`), ignoring the `state.from` that `RequireAuth` saves.

**API client.**
- `api.js` has no interceptors, no timeout, and no retry. A 401 does not clear auth state or redirect.
- `app/api-errors.js` maps FastAPI `detail` (string or validation array) to a message. That is good, but it is applied ad hoc per page.
- Several connector errors in `pages/Settings.jsx:100-118` swallow the server message and show generic text.

**Loading states.** Present: a Suspense `PageFallback` plus per-page spinners and skeletons.

**Mock data.** None found in shared code (see the sweep below). `pages/Settings.jsx:122-147` already provides a client-side JSON export, but it omits match results, GitHub evidence, and growth priorities.

## Test & build results

| Command | Result |
|---|---|
| `cd backend && python -m pytest tests -q` | **Cannot run.** pytest is not a project dependency (system Python, and also `.venv`). The documented runner is unittest (`README.md:128-129`). |
| `uv run python -m unittest discover -s backend/tests -p "test_*.py"` | **Ran 192 tests in 11.1s: OK** (0 failures, 0 errors). Warnings: `datetime.utcnow` deprecation, langgraph `allowed_objects` deprecation. |
| `uv run python -m unittest discover -s tests -p "test_*.py"` | **Ran 236 tests in 0.125s: OK.** See the caveat below. |
| `uv lock --check` | OK (174 packages) |
| `npm run build` | **Green.** Built in 4.5s. Largest chunks: `index` 280 kB (93 kB gzip), `StudioPrimitives` 171 kB (57 kB gzip). |
| `npm run lint` | **4 errors**: unused `Icon` at `pages/Home.jsx:104`, `pages/LandingPage.jsx:28,39`; unused `useReducedMotion` at `pages/UploadResume.jsx:3`. Plus a stale `baseline-browser-mapping` notice. |
| `npm test` | **30/30 pass** |
| Alembic-vs-model drift (my scratch check) | **7 diffs** (see Data) |

**E2E caveat.** `tests/e2e/test_tier*.py` import only from `tests/e2e/harness.py`, an 894-line *standalone re-implementation* of the contracts (its own `build_search_query`, `TRUSTED_JOB_DOMAINS`, and so on). Nothing in `harness.py` imports `services` or `routers`. The 230 tests "described" in `TEST_INFRA.md` therefore verify the harness, not CareerPilot, and give no regression protection. Either rewire them to call the real services through `TestClient`, or delete them and stop counting them.

**Test isolation.** Tests that import `main` use `os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")` (for example `backend/tests/test_application_ownership.py:10`). If a developer's shell exports `DATABASE_URL`, which is the remote Neon DB in the local `.env`, `models.database.engine` binds to it. Most tests override `get_db`, but those that don't would touch the real DB. Use a hard assignment, or a guard that refuses non-SQLite URLs under test.

## Mock sweep

I searched `backend/` (excluding `tests/` and `analysis/`) and `frontend/src` (excluding `*.test.js`) for: mock, fake, dummy, demo, sample, placeholder, lorem, `Math.random`, `random.*`, `setTimeout(`, TODO, FIXME, example.com, john/jane/doe, acme, testimonial, and "trusted by". Every hit:

| file:line | Hit | Judgement |
|---|---|---|
| `backend/services/cover_letter_service.py:51` | "demonstrates" | Copy text, fine |
| `backend/services/growth_blueprint_database.py:107` | "demonstrating" | Curated static blueprint copy, fine |
| `backend/services/recruiter_xray_service.py:8` | "demonstrates" | Copy text, fine |
| `backend/services/job_discovery_service.py:120` | "fake placement offers" | Anti-scam filter comment, fine |
| `backend/services/github_public_service.py:8` | `REPOSITORY_SAMPLE_LIMIT=30` | Real pagination cap, fine (surfaced in the response) |
| `backend/services/ai_tailoring_service.py:58,71` | "deterministic fallback" | Real fallback, but **silent**: user isn't told Gemini didn't run. P2 |
| `frontend/src/pages/Applications.jsx:127` | `setTimeout` | Toast auto-dismiss, fine |
| `frontend/src/pages/Applications.jsx:990,1309`; `Growth.jsx:158`; `Settings.jsx:66`; `UploadResume.jsx:593` | `setTimeout` | "Copied" badge reset, fine |
| `frontend/src/pages/Home.jsx:41`; `Settings.jsx:142` | `setTimeout` | `revokeObjectURL` cleanup, fine |
| `frontend/src/pages/ResumeStudio.jsx:941` | `setTimeout` | Debounce plus AbortController for a real API call, fine |
| `frontend/src/pages/ResumeStudio.jsx:1088,1107,1111` | `setTimeout` | Feedback message reset, fine |
| `frontend/src/pages/ResumeStudio.jsx:699,1344` | placeholder | Input placeholders, fine |
| `frontend/src/pages/Applications.jsx:560` | "Empty Stage Placeholder" | JSX comment for an empty state, fine |
| `frontend/src/pages/Applications.jsx:1417` | "Download Harvard ATS PDF" | Unverifiable brand claim; rename to "ATS-friendly PDF". P2 |

No `Math.random`, `random.*`, lorem, TODO, FIXME, hardcoded people, or fabricated metrics reach production code. The frontend test `theme.test.js` ("workspace no longer displays fabricated engine status") guards one regression. **Verdict: clean.**

## Required fixes

### P0 (block any external user)

1. **Migration drift.** Add revision `20261209_01` adding `applications.resume_version_id` (and its FK), `growth_priorities.blueprint_title`, and `match_results.hard_blockers`/`preferred_gaps` (with `server_default='[]'`), `ats_score`, and `ats_diagnostic`. Add a `compare_metadata == []` test. Evidence: the scratch `compare_metadata` run; `backend/tests/test_migration_contract.py` only checks a subset.
2. **Same-site API.** Serve the API same-origin through a Vercel rewrite (`/api/*` to Render) or under one registrable domain. Set `COOKIE_SECURE=true` in production and fail boot when it is false and the frontend is not localhost (`auth_router.py:85-95`, `frontend/vercel.json`).
3. **Account recovery.** Add a password-reset flow (hashed single-use tokens, 30-minute TTL, transactional email) and email verification. Users currently cannot recover accounts (`models/user_model.py`; no routes).
4. **Account deletion endpoint.** `DELETE /auth/me` should cascade resumes, versions, evidence, matches, applications, user_jobs, the GitHub connection, profile, and disk files. This is required for GDPR and DPDP compliance, and students will ask for it.
5. **Session handling.** Add an axios 401 interceptor that clears `user` and redirects to `/login?next=`. Then either add sliding refresh (re-issue the cookie on `/auth/me` when within N minutes of expiry) or move to a 7-day session with `token_version` on `User` so logout and password reset revoke it (`utils/auth.py:17`, `AuthContext.jsx`).

### P1 (before public beta)

6. Bind the GitHub installation to the user by verifying through the OAuth `code` on callback (`github_router.py:70-94`).
7. Rate limiting with a shared store (Postgres or Redis): signup, login, `/discovery/search`, Gemini tailoring, and the public resume-studio endpoints (or require auth on them: `resume_studio_router.py:88,102,107,119`).
8. Add `/healthz` with a DB `SELECT 1`, logging config with JSON and request-id middleware, and Sentry for both FastAPI and React.
9. Add a React `ErrorBoundary` around `<Routes>`, a real 404 page (replacing `App.jsx:50`), a bootstrap timeout and spinner in `AuthProvider` (`:75`), and honour `state.from` after login.
10. Move resume binaries to object storage (S3 or R2) with per-user prefixes (`resume_router.py:25-53`, `resume_studio_router.py:349-350`).
11. Turn off LangSmith tracing in production, or disclose and redact it. Add `GOOGLE_API_KEY` and `LANGCHAIN_*` to `.env.example`. Send the Gemini key in a header, not the URL (`ai_tailoring_service.py:133,146`).
12. Add CI: a GitHub Actions workflow running `uv lock --check`, the backend unittest suite, the migration-drift test, and frontend `lint`, `test`, and `build`.
13. Rewire or delete the `tests/e2e` harness tests, which test a copy rather than the product.
14. Move blocking work out of `async def` handlers: make them `def`, or offload with `run_in_threadpool` (`resume_router.py:31`, `github_router.py:111`).

### P2

15. Fix the 4 lint errors. Delete `utils/encryption.py` and `backend/build_log.txt`. Collapse to one `alembic.ini`.
16. Normalize emails to lowercase at signup and login (`auth_router.py:38,71`).
17. Add `pool_pre_ping=True` and `pool_recycle=300` (`models/database.py:26`).
18. Docker: non-root user, `HEALTHCHECK`, `gunicorn -k uvicorn.workers.UvicornWorker` with `--forwarded-allow-ips`, a separate migration job, no bind mount in the default compose, pinned image tags.
19. nginx and FastAPI security headers (CSP, HSTS, frame-ancestors, Referrer-Policy) plus gzip and immutable caching for `/assets`.
20. Make all `DateTime` columns timezone-aware and replace `datetime.utcnow`.
21. A typed `Settings` (pydantic-settings) validated at boot.
22. Commit the 5 untracked files with the WIP.

## Proposed platform features

| # | Feature | Why a real product needs it | Feasibility |
|---|---|---|---|
| 1 | **Account lifecycle: reset, verify, delete, export** | No password recovery means permanent lockout and support load. Deletion and export are legal requirements (GDPR, India DPDP). Export is half-built client-side (`Settings.jsx:122`). | **High, about 3-4 days.** Add `email_verified_at`, `token_version`, and `password_reset_tokens` (hashed); a transactional email provider (Resend or Postmark); `DELETE /auth/me` with cascades; a server-side `GET /auth/me/export` zip. |
| 2 | **Background worker and scheduler** for saved-search discovery, follow-up and deadline reminders (email or digest), and offloading resume parsing and LangGraph runs | Today nothing happens unless the student opens the app. Reminders are the retention loop. Blocking LLM and parse work in request handlers will exhaust workers. | **Medium, about 4-5 days.** Postgres-backed queue (`procrastinate` or `pg-boss`-style SKIP LOCKED) to avoid adding Redis; a Render cron or worker service; `saved_searches` and `notifications` tables; idempotent job keys; dedupe discovered jobs against `user_jobs`. |
| 3 | **Usage metering and per-user quotas** for SerpAPI, Tavily, and Gemini | Every search and tailoring call spends real money with no cap. This is also the prerequisite for any paid tier. | **High, about 2-3 days.** A `usage_events(user_id, provider, units, cost_estimate, created_at)` table written by a provider wrapper; daily quota check in a dependency (doubles as rate limiting); a Settings "usage this month" panel. Billing (Stripe) can come later on the same table. |
| 4 | **Production baseline: observability, CI/CD, and same-site deploy** | Without it the P0s above recur silently. Migration drift shipped because nothing checks it. | **High, about 2-3 days.** GitHub Actions (backend tests, drift test, frontend lint/test/build, Docker build); Sentry (backend and frontend); JSON logs with request ids; `/healthz`; a Vercel `/api` rewrite; a separate Render pre-deploy `alembic upgrade head` step. |
