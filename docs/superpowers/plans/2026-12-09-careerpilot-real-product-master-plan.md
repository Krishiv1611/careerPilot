# CareerPilot: Resume Project → Real Product — Master Plan

> **For agentic workers:** This is the index. Execute the three child plans in order with superpowers:subagent-driven-development (recommended) or superpowers:executing-plans. Plans 1 and 2 may run in parallel in separate worktrees after Plan 1 Task 0 lands (see "Ordering"). Steps use checkbox (`- [ ]`) syntax.

**Goal:** Every feature CareerPilot shows is real (persisted data, honest provenance, authenticated), the frontend is a calm Apple-grade monochrome product with purposeful framer-motion, and a daily/weekly core loop (fresh jobs → apply with a truthful pack → follow-ups → weekly review) makes it something students return to and pay for.

**Architecture:** FastAPI + SQLAlchemy + Alembic on Postgres, a new Postgres-backed background worker for ingestion and reminders, one shared LLM client (Gemini over HTTPS with structured output, metered and quota-capped), React 19 + Vite + Tailwind 4 with a token-only design system on Radix primitives and framer-motion `LazyMotion`.

**Tech Stack:** Python 3.12+, FastAPI, SQLAlchemy 2, Alembic, httpx, pydantic-settings, ReportLab, python-docx; React 19, Vite 7, Tailwind 4, framer-motion, radix-ui, sonner, cmdk (Plan 3), @fontsource-variable/inter, vitest + @testing-library/react (component tests).

**Spec:** The council reports are the spec. Executors read the report for their slice before each task:
- `docs/superpowers/council/2026-12-09-jobs-discovery.md`
- `docs/superpowers/council/2026-12-09-resume-pipeline.md`
- `docs/superpowers/council/2026-12-09-applications-today.md`
- `docs/superpowers/council/2026-12-09-growth-connectors.md`
- `docs/superpowers/council/2026-12-09-platform-infra.md`
- `docs/superpowers/council/2026-12-09-design-motion.md`
- `docs/superpowers/council/2026-12-09-product-strategy.md`

## Child plans

| # | Plan | Delivers | Est. |
|---|---|---|---|
| 1 | [`2026-12-09-plan1-backend-truth-and-security.md`](2026-12-09-plan1-backend-truth-and-security.md) | Schema/migration integrity, auth & account lifecycle, one honest LLM client, real tailoring with claim-level truth guard, correct job data, Fit Report merge, state machine v2, connector honesty, CI | ~3–4 wks |
| 2 | [`2026-12-09-plan2-monochrome-design-system.md`](2026-12-09-plan2-monochrome-design-system.md) | Tokens, guardrail tests, motion system, ~30 primitives, new shell, every page rebuilt, 4 signature motion moments, dark theme | ~3–4 wks |
| 3 | [`2026-12-09-plan3-core-loop-features.md`](2026-12-09-plan3-core-loop-features.md) | Worker, Fresh Board (direct ATS index), eligibility extraction, freshness signals, saved searches + notifications, Capture Anywhere, Application Pack v2, follow-up autopilot + ICS feed + email, Weekly Review, Today v2, onboarding, command palette | ~5–7 wks |
| 4 | Premium differentiators (outlined below; write its detailed plan after Plan 3 metrics are live) | Proof Graph, Gap→Proof sprints, Defend-Your-Resume mock interview, Offer Desk, Warm Paths, Company Brief, public portfolio, billing, MV3 extension | ~6–8 wks |

### Ordering
1. **Plan 1 Task 0** (baseline commit + product doc) first, alone.
2. Then **Plan 1** and **Plan 2** in parallel worktrees. Plan 2 never edits `backend/`; Plan 1 only edits `frontend/src/services/api.js`, `frontend/src/context/AuthContext.jsx`, and `frontend/vercel.json` on the frontend side — Plan 2 does not touch those three files until its Task 5 (shell), which must start after Plan 1 Task 13 (session handling) merges.
3. **Plan 3** after both merge. Its UI tasks use Plan 2 primitives; its backend tasks use Plan 1's `llm_client`, `usage` quotas, `ApiHarness`, and `Settings`.

## Council verdict summary (what is mock, broken, or real today)

| Area | Real | Broken / mock / dressed-up | Disposition |
|---|---|---|---|
| Schema | Postgres enforced, ownership filters on every by-id route | 7 model columns never migrated → `/applications`, `/today`, `/matches/analyze`, `/growth/plan` 500 on a migrated DB | Plan 1 T1 |
| Auth | argon2, httpOnly cookie, login throttle | cross-site cookie fails on Vercel↔Render; no reset/verify/delete; 30-min hard expiry; 4 unauthenticated compute endpoints; Gemini key in URL | Plan 1 T2–T4, T12–T14 |
| LLM | — | only call targets retired `gemini-2.0-flash`; failures silently replaced by regex verb-swap; "Analyze" reorders lines above the name; STAR fallback inflates text | Plan 1 T5–T8 |
| Resume I/O | approved PDF export valid | upload strips all non-ASCII; DOCX export overwrites by position | Plan 1 T9–T10 |
| Jobs | saved/dismiss/manual add | ATS HTML stored escaped; spam filter deletes Airbnb; query semantics ignored; dead board slugs; fake `posted_at`/"Remote"/"Entry level"; regex "ghost risk" | Plan 1 T15–T17, Plan 3 T2–T5 |
| Fit/ATS | deterministic matcher honestly labelled | five endpoints wrap the same computation; "ATS score" pseudo-precise | Plan 1 T18 |
| Applications | CRUD, notes, deadlines, timeline, ICS | outreach 500; kanban drops illegal transitions; version link dead; cover letter is a 2-sentence template sold as "Truth-Guarded" | Plan 1 T19–T20, Plan 3 T8 |
| Interview practice | — | 7 fixed regex topics, no evaluation | Plan 1 T20 relabel → Plan 4 mock interview |
| Growth/connectors | GitHub evidence → user-approved proposal | GitHub install hijack; "Verified" on any handle; failures shown as "not found"; Settings persists nothing; broken `/search-jobs` links | Plan 1 T21–T23, Plan 2 |
| Frontend | builds, 30/30 tests | three competing aesthetics; 31 `outline-none`; dialogs without focus trap; emoji/"Mission Deck" copy; 1700-line pages | Plan 2 |
| Ops | `uv lock` clean, 192/192 backend tests | no CI, no healthz, no logging config; `tests/e2e` tests a copy, not the product | Plan 1 T24 |

## Product decisions (ratified from the strategy report)

- **Merge** match / studio analyze / evidence-review / score-live / autopsy pre-mortem → one persisted **Fit Report**. "ATS score" → **Resume checks** (pass/fail list + one overall ring).
- **Merge** cover letter / application-pack / outreach / screening answers → one per-application **Application Pack**, frozen at Applied.
- **Merge** three GitHub paths → public-username path by default; GitHub App path kept only after the hijack fix, labelled "Private repositories (optional)".
- **Cut**: `/resume-studio/score-live`, `/enhance-bullet`, `/export-pdf-direct`, `/recruiter-xray` alias, `_create_pdf`, deterministic STAR fallback, LinkedIn URL connector, LeetCode "STAR bullet", LangGraph discovery pass-through, `utils/encryption.py`, `tests/e2e` copy-harness.
- **Hide**: ML career-track classifier (replaced by explicit target roles + graduation year in onboarding).
- **Rename** Stress Test → "Practice topics" until the Plan 4 mock interview ships.
- **Nav** becomes: Today · Jobs · Applications · Profile & Proof · Settings (Growth folds into Profile & Proof in Plan 3 T14).
- **Docs**: `docs/PRODUCT.md` is the single source of truth; earlier specs/plans move to `docs/archive/` (Plan 1 T0).

## Plan 4 outline — premium differentiators (detail later)

Each becomes its own plan once Plan 3's loop metrics (weekly active appliers, follow-up completion) are live.

| Feature | Core idea | Depends on | Effort |
|---|---|---|---|
| Proof Graph | Every resume claim linked to verifiable evidence (GitHub commits/languages/deps, LeetCode with ownership code, certificate URLs); gutter badges in Resume Studio | Plan 1 T8 bullet IDs, T22 platform_accounts | M→L |
| Gap → Proof sprints | Top market gaps across the Fresh Board for the user's targets, "proving Docker unlocks 14 more eligible roles", repo verification via dependency manifests | Plan 3 T2–T4, Proof Graph | M |
| Defend-Your-Resume mock interview | JD- and bullet-grounded questions; text (then voice) answers scored on a rubric that checks consistency with the user's evidence; auto-offered on Interview status | Plan 1 T5 llm_client, T8 bullets | M/L |
| Offer Desk | India CTC decoder (fixed/variable/joining/ESOP/bond), offer comparison, negotiation brief | Applications v2 | S/M |
| Warm Paths | Import the user's own LinkedIn `Connections.csv`; map to target companies; referral request drafts | Plan 3 company registry | S/M |
| Company Brief | Hiring velocity from ingestion history, open roles by team, cited public sources | Plan 3 T2/T5 | M |
| Public portfolio | Opt-in shareable page of verified evidence at `/p/{handle}` | Proof Graph | M |
| ATS parse simulation | Run the original file through pypdf + pdfminer layout; show what each extracts and where it breaks | Plan 1 T9 | M |
| Billing | Razorpay (INR) + Stripe; entitlements on top of Plan 1 `usage_events` | Plan 1 T6 | M |
| MV3 extension | Capture + fit side panel, click-only | Plan 3 T7 | M |

## Definition of done (whole program)

- `uv run python -m unittest discover -s backend/tests -p "test_*.py"` green, including the migration-drift and IDOR matrix tests.
- `cd frontend && npm run lint && npm test && npm run build` green, including the design guardrail test over all of `src/`.
- A fresh Postgres, migrated with `alembic upgrade head`, serves every route the UI calls (Plan 1 T1 test + Plan 1 T24 CI job).
- With `GOOGLE_API_KEY` unset, every AI surface shows an explicit "AI is unavailable" state; no generated-looking text appears.
- No string in the copy blocklist (Plan 2 Global Constraints) renders anywhere.
