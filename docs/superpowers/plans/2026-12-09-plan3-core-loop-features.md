# Plan 3 — Core Loop Features Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give students a reason to come back daily and weekly: a fresh index of real employer postings with eligibility and freshness facts, one-click capture, a truthful per-application pack, follow-ups that actually reach them (email + subscribable calendar), a weekly review that shows what's working, and an onboarding that delivers a tailored application in five minutes.

**Architecture:** A Postgres-backed job queue (`background_jobs`, `SKIP LOCKED`) run by a separate `worker` process schedules board syncs, digests, and reminders. Ingestion writes a lifecycle-tracked job index (`first_seen_at/last_seen_at/closed_at`, fingerprint dedupe) with deterministic requirement/eligibility extraction stored with evidence sentences. Search and the "Fresh for you" feed read the index; live SerpAPI/Tavily become a quota-limited "widen search" fallback. Application events become a table, which drives follow-ups, the ICS feed, Today, and the Weekly Review.

**Tech Stack:** Plan 1 backend (Settings, `llm_client`, `usage`, `ApiHarness`, Fit Report, `claim_guard`, `email_service`) + Plan 2 frontend primitives; new: `cmdk`; Postgres full-text search (`tsvector` + GIN) with a SQLite `LIKE` fallback for tests.

**Spec:** `docs/superpowers/council/2026-12-09-product-strategy.md` (§2 loop, §3 F1–F7), `…-jobs-discovery.md` §6.1–6.4, `…-applications-today.md` §6.2, and the master plan.

## Global Constraints

- All Plan 1 and Plan 2 Global Constraints apply.
- Provider etiquette: identify as `CareerPilot/1.0 (+<frontend_url>/about)` User-Agent (no personal data); ≤ 1 request/second per provider host; honor `Retry-After`; per-provider kill switch `settings.disabled_providers: list[str]`. Attribute source and link out to apply; never re-host apply forms.
- Board sync interval: 6 h per board; a job absent from its board on two consecutive successful syncs is marked `closed_at`.
- Freshness facts shown to users only after ≥ 14 days of history for that board; before that show "Tracking since {date}".
- Emails: only to verified addresses (`email_verified_at` not null), every email has a one-click unsubscribe link per category (`digest`, `reminders`, `weekly`), and nothing is sent in `development` without `resend_api_key` (dev transport logs).
- ICS feed URLs use a per-user random 32-byte token (rotatable); no PII in the URL.
- LLM calls: only in Application Pack (T8). Everything else here is deterministic.
- Effort ceilings: worker ≤ 4 concurrent jobs; each job idempotent by `dedupe_key`.

## Review Focus

1. **The same job seen via two sources** (Greenhouse + SerpAPI, or re-posted) shows once, with both sources listed. Pinned by T2 `test_fingerprint_dedupe_merges_sources`.
2. **A board that errors or rate-limits** doesn't close all its jobs. Pinned by T2 `test_failed_sync_does_not_close_jobs`.
3. **Timezones** — reminders fire on the user's local date (`users.timezone`, default `Asia/Kolkata`), ICS uses UTC with `TZID`-free all-day events for dates. Pinned by T10 `test_due_today_uses_user_timezone`.
4. **Small samples in Weekly Review** — no rate is shown with fewer than 5 applications; intervals are Wilson 95%. Pinned by T11 `test_rates_hidden_below_min_sample`.
5. **Pack after Applied** is frozen — editing the resume afterwards doesn't change what was sent. Pinned by T8 `test_pack_frozen_on_applied`.

---

### Task 1: Background worker and scheduler

**Files:**
- Create: `backend/models/background_job_model.py`, migration `20261210_01_background_jobs.py`, `backend/worker/__init__.py`, `backend/worker/queue.py`, `backend/worker/registry.py`, `backend/worker/run.py`, `backend/tests/test_worker_queue.py`
- Modify: `docker-compose.yml` (add `worker` service: same image, `command: python -m worker.run`), `README.md` (Render: add a Background Worker service with the same command)

**Interfaces:**
- Table `background_jobs`: `id`, `kind` (str), `payload` JSON, `dedupe_key` (unique, nullable), `run_at` (tz, indexed), `status` (`queued|running|done|failed`), `attempts` int, `last_error` text, `locked_at`, `created_at`.
- `enqueue(db, kind: str, payload: dict, *, run_at: datetime | None = None, dedupe_key: str | None = None) -> BackgroundJob` (no-op returning the existing row when `dedupe_key` already queued/running).
- `claim_next(db, now) -> BackgroundJob | None` — Postgres `SELECT … FOR UPDATE SKIP LOCKED`; SQLite plain select (tests only).
- `@task(kind: str, schedule: str | None = None)` decorator in `registry.py` registers a handler `fn(db, payload) -> None`; `schedule` is a simple spec `"every:6h"` / `"daily:07:30"` / `"weekly:sun:18:00"` (times in each user's timezone are handled inside handlers, the scheduler runs these in UTC).
- `run_once(db, now) -> int` (processes due jobs; retries with backoff `2^attempts` min, max 5 attempts → `failed`); `tick_schedules(db, now) -> int` enqueues scheduled kinds with `dedupe_key=f"{kind}:{period_start_iso}"`.

- [ ] **Step 1: Failing tests:** `test_enqueue_dedupes`, `test_run_once_executes_and_marks_done`, `test_failure_retries_with_backoff_then_fails`, `test_tick_schedules_is_idempotent_within_period`.
- [ ] **Step 2–4:** FAIL → implement → PASS (drift test green).
- [ ] **Step 5:** Commit `feat(worker): postgres-backed queue and scheduler`.

---

### Task 2: Fresh Board ingestion (company registry + provider adapters + lifecycle)

**Files:**
- Create: `backend/models/company_model.py` (`companies`), `backend/models/job_source_model.py` (`job_sources`), migration `20261210_02_job_index.py`, `backend/ingest/__init__.py`, `backend/ingest/adapters/{greenhouse,lever,ashby,workable,smartrecruiters}.py`, `backend/ingest/sync.py`, `backend/ingest/fingerprint.py`, `backend/data/companies_seed.json`, `backend/scripts/seed_companies.py`, `backend/tests/test_ingest_sync.py`, fixtures under `backend/tests/fixtures/ats/`
- Modify: `backend/models/job_model.py` (add `provider`, `provider_job_id`, `fingerprint` (indexed), `first_seen_at`, `last_seen_at`, `closed_at`, `is_remote`, `posted_at` DateTime; unique `(provider, provider_job_id)`), `backend/services/ats_feed_service.py` (normalizers move into adapters; keep `html_to_text`)

**Interfaces:**
- `companies`: `id`, `name`, `provider`, `board_slug`, `website`, `country_focus` (`IN|GLOBAL`), `active` bool, `first_synced_at` (set on first successful sync; used by Task 5 maturity), `last_synced_at`, `last_status` (`ok|not_found|rate_limited|error`), `consecutive_failures` int; unique `(provider, board_slug)`.
- `job_sources`: `job_id` FK, `source` (`greenhouse|lever|…|serpapi|tavily|capture`), `url`, `seen_at`; unique `(job_id, source, url)`.
- Adapter protocol: `fetch(slug: str, client: httpx.Client) -> AdapterResult` where `AdapterResult = {"status": "ok"|"not_found"|"rate_limited"|"error", "postings": list[NormalizedPosting]}` and `NormalizedPosting` = Plan 1 T15 keys.
- `fingerprint(company: str, title: str, location: str | None) -> str` — sha1 of casefolded company + title with seniority/level noise removed (`ii|iii|i|new grad|2025|2026`) + first location token.
- `sync_company(db, company, client, now) -> SyncStats{"seen","new","updated","closed"}`: upsert by `(provider, provider_job_id)`; else merge by `fingerprint` (add `job_sources` row, keep the longer description); mark `last_seen_at=now`; close jobs not seen in this and the previous successful sync; on non-ok status update `last_status`, increment failures, close nothing.
- Worker task `@task("ingest.sync_all", schedule="every:6h")` enqueues `ingest.sync_company` per active company with `dedupe_key=f"sync:{company.id}:{window}"`.
- `companies_seed.json`: ~300 early-career-friendly employers (India + remote-first), each verified by `seed_companies.py --verify` (probes the board, sets `active` only on 200).

- [ ] **Step 1: Failing tests:** `test_new_posting_inserted_with_first_seen`, `test_unchanged_posting_updates_last_seen_only`, `test_job_closed_after_two_missed_syncs`, `test_failed_sync_does_not_close_jobs`, `test_fingerprint_dedupe_merges_sources`, `test_longer_description_wins`, one adapter fixture test per provider (title, location, posted_at, url).
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** Commit `feat(index): verified employer job index with lifecycle tracking`.

---

### Task 3: Eligibility, compensation, and requirements extraction

**Files:**
- Create: `backend/ingest/extract.py`, `backend/tests/test_extract.py`
- Modify: `backend/models/job_model.py` (add `facts` JSON), migration `20261210_03_job_facts.py`, `backend/ingest/sync.py` (extract on insert/description change)

**Interfaces:** `extract_facts(title: str, description: str, provider_comp: dict | None) -> Facts` where
```
Facts = {"salary": {"min","max","currency":"INR"|"USD"|…,"period":"year"|"month"|"hour","evidence"} | None,
         "years": {"min","max","evidence"} | None,
         "batch_years": {"values":[int],"evidence"} | None,
         "work_auth": {"requirement": str, "evidence"} | None,
         "degree": {"values":[str],"evidence"} | None,
         "must_haves": [{"text","evidence"}], "preferred": [{"text","evidence"}]}
```
Rules: `₹X–Y LPA` → INR/year ×100000; `stipend ₹Z/month` → INR/month; `$X–$Y` → USD; `(\d)\+? years` and ranges; `20(2[4-9]|3[0-2]) (batch|graduates|pass[- ]?outs)`; "authorized to work in (the )?(US|United States|…)"; must-have vs preferred from section headers (reuse Plan 1 multiline bullet parser). Provider compensation (Ashby `compensation`) wins over text. Every non-null fact carries the source sentence in `evidence`.

- [ ] **Step 1: Failing tests:** `test_lpa_range`, `test_monthly_stipend`, `test_usd_range`, `test_years_range_and_plus`, `test_batch_years_list` ("2025/2026 batch" → [2025, 2026]), `test_us_work_auth`, `test_no_fact_without_evidence`, `test_company_founding_years_not_experience` ("founded 10 years ago" → years None).
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** Commit `feat(index): deterministic eligibility and compensation facts with evidence`.

---

### Task 4: Index search and "Fresh for you" feed

**Files:**
- Create: `backend/services/index_search.py`, `backend/routers/feed_router.py`, migration `20261210_04_job_fts.py` (Postgres only: generated `tsvector` column + GIN index; no-op on SQLite), `backend/tests/test_index_search.py`, `backend/tests/test_feed.py`
- Modify: `backend/routers/discovery_router.py` (index first; `widen=true` adds SerpAPI/Tavily under quota), `backend/main.py` (include feed router), `frontend/src/services/api.js` (`getFeed`, `searchJobs({…, widen})`), `frontend/src/features/jobs/` (feed section "Fresh for you", "Widen search" button, eligibility chips)

**Interfaces:**
- `search_index(db, q: SearchQuery, *, posted_within_days: int | None = None, include_closed: bool = False, limit: int = 50, offset: int = 0) -> list[Job]` — FTS on title+description (title weight A), plus Plan 1 `title_matches`, `location_matches`.
- `eligibility(job_facts, profile) -> {"status": "eligible"|"ineligible"|"unknown", "reasons": [str]}` — batch year vs `profile.graduation_year`; years.min > 2 → ineligible for graduation within the last 2 years; `work_auth` outside profile's country → ineligible.
- `GET /feed?days=7` → up to 30 open jobs from the index for the user's `target_roles` × `preferred_locations`, eligible or unknown, not dismissed, ranked by Fit Report `coverage` (computed lazily, cached via Plan 1 upsert) then recency. Response items: `{job, facts, eligibility, coverage, first_seen_at, sources: [str]}`.
- Frontend chips: salary ("₹6–9 LPA"), "Eligible: 2026 batch" / "Requires US work authorization" (danger tone), "Posted 2 days ago · still open (checked 3h ago)".

- [ ] **Step 1: Failing tests:** `test_search_returns_only_title_matches`, `test_closed_excluded_by_default`, `test_posted_within_days`, `test_feed_uses_profile_targets`, `test_feed_excludes_ineligible_batch`, `test_widen_respects_search_quota` (429 when over), frontend `jobs.test.jsx` additions (feed renders chips; ineligible reason visible in sheet).
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** Commit `feat(feed): index-backed search and Fresh-for-you feed`.

---

### Task 5: Freshness signals (replacing "ghost risk")

**Files:**
- Create: `backend/ingest/signals.py`, `backend/tests/test_signals.py`
- Modify: `backend/ingest/sync.py` (compute after sync), `backend/models/job_model.py` (`signals` JSON), migration `20261210_05_job_signals.py`, `frontend/src/features/jobs/PostingChecklist.jsx` → `PostingFacts.jsx`

**Interfaces:** `compute_signals(db, job, now) -> Signals` = `{"days_open": int, "repost_count_90d": int, "redated": bool, "company_close_rate_14d": float | None, "tracking_since": date, "mature": bool}` where `mature = (now - company.first_synced_at) >= 14 days`. `repost_count_90d` counts closed jobs with the same `fingerprint` reopened within 90 days. UI renders only facts: "Open 94 days · Reposted twice since August", each with a tooltip explaining the data; when not mature: "Tracking since 2 Dec".

- [ ] **Step 1–5:** tests (`test_repost_counted_by_fingerprint`, `test_redated_when_updated_without_content_change`, `test_not_mature_hides_rates`) → FAIL → implement → PASS → commit `feat(index): factual freshness and repost signals`.

---

### Task 6: Saved searches and notifications

**Files:**
- Create: `backend/models/saved_search_model.py`, `backend/models/notification_model.py`, migration `20261210_06_saved_searches_notifications.py`, `backend/routers/notification_router.py`, `backend/ingest/match_saved.py`, `backend/tests/test_saved_searches.py`, `frontend/src/features/notifications/{NotificationsMenu.jsx,notifications.test.jsx}`
- Modify: `frontend/src/components/shell/Topbar.jsx` (bell → `NotificationsMenu`), `frontend/src/features/jobs/SearchBar.jsx` ("Save this search" toggle)

**Interfaces:**
- `saved_searches`: `id`, `user_id`, `query` JSON (`SearchQuery` + `posted_within_days`), `alert` bool, `created_at`; ≤ 10 per user.
- `notifications`: `id`, `user_id`, `kind` (`new_matches|saved_job_closed|follow_up_due|deadline|weekly_review`), `title`, `body`, `link` (app path), `read_at`, `created_at`, `dedupe_key` unique.
- Worker `@task("alerts.match_saved", schedule="every:6h")` after sync: for each alerting saved search, new open jobs since last run → one `new_matches` notification (dedupe per search per window). Saved job (`user_jobs.state='saved'`) whose job closed and has no application → `saved_job_closed`.
- Routes: `GET/POST/DELETE /saved-searches`, `GET /notifications?unread=1`, `POST /notifications/{id}/read`, `POST /notifications/read-all`. All by-id routes appended to `IDOR_MATRIX`.

- [ ] **Step 1–5:** tests (`test_limit_10_saved_searches`, `test_new_matches_notification_once_per_window`, `test_closed_saved_job_notifies_unless_applied`, `test_read_marks_only_own`) + UI (unread count badge, mark read) → FAIL → implement → PASS → commit `feat(alerts): saved searches and in-app notifications`.

---

### Task 7: Capture Anywhere (URL resolver + bookmarklet)

**Files:**
- Create: `backend/services/capture_service.py`, `backend/tests/test_capture.py`, fixtures `backend/tests/fixtures/capture/{jsonld_jobposting.html,greenhouse_url.txt}`, `frontend/src/features/capture/{CapturePage.jsx,BookmarkletCard.jsx,capture.test.jsx}`
- Modify: `backend/routers/job_router.py` (`POST /jobs/capture`), `frontend/src/App.jsx` (route `/capture` protected — popup target), Settings → "Capture from any site" section with the bookmarklet

**Interfaces:**
- `resolve_url(url: str, client) -> NormalizedPosting | CaptureMiss` — recognizes `boards.greenhouse.io/{slug}/jobs/{id}`, `job-boards.greenhouse.io/...`, `jobs.lever.co/{slug}/{id}`, `jobs.ashbyhq.com/{slug}/{id}`, `apply.workable.com/{slug}/j/{id}` → provider JSON API; otherwise fetch HTML (≤ 2 MB, 8 s, http/https only, block private IP ranges) and parse `<script type="application/ld+json">` `JobPosting`. `CaptureMiss = {"reason": "unsupported"|"not_found"|"blocked"}`.
- Side effect: unknown `(provider, slug)` from a successful ATS capture is added to `companies` as `active=false` pending verification (enqueue `companies.verify`).
- `POST /jobs/capture {url, page_text?}` → creates/merges job via fingerprint, adds `job_sources(source="capture")`, saves to user workspace; returns the job. On `CaptureMiss` with `page_text` provided → creates a manual job from text (existing custom-job path) flagged `source="capture_text"`.
- Bookmarklet: `javascript:` that opens `${origin}/capture?url=${encodeURIComponent(location.href)}` in a 480×640 popup; it sends no page content unless the user clicks "Use page text" in the popup (which asks the opener via `postMessage`; if unavailable, the user pastes).

- [ ] **Step 1–5:** tests (`test_greenhouse_url_resolves_to_api`, `test_jsonld_parsed`, `test_private_ip_blocked` (`http://127.0.0.1`, `http://10.0.0.5`, `http://169.254.169.254`), `test_unknown_board_added_inactive`, `test_capture_dedupes_with_index`) + UI → FAIL → implement → PASS → commit `feat(capture): capture jobs from any page`.

---

### Task 8: Application Pack v2 (truthful, LLM-drafted, frozen at Applied)

**Files:**
- Create: `backend/models/application_pack_model.py`, migration `20261210_07_application_packs.py`, `backend/services/pack_service.py`, `backend/tests/test_pack_service.py`
- Modify: `backend/routers/application_router.py` (`POST /applications/{id}/pack`, `GET /applications/{id}/pack`, `GET /applications/{id}/pack/export?format=pdf|zip`), `backend/services/application_service.py` (freeze on Applied), `frontend/src/features/applications/PackDialog.jsx`, `OutreachDrafts.jsx`
- Delete: `/resume-studio/application-pack`, `/outreach/generate` (folded in), `backend/services/cover_letter_service.py` template path and `outreach_service.py` (keep LinkedIn ≤ 299-char validator as a helper in `pack_service`)

**Interfaces:**
- `application_packs`: `id`, `application_id` (unique), `user_id`, `resume_version_id`, `job_snapshot` JSON (title, company, description hash + text), `cover_letter` text, `screening` JSON `[{"question","answer","source_bullet_ids","flags"}]`, `outreach` JSON `{"linkedin_note","email_subject","email_body"}`, `flags` JSON, `provenance`, `frozen_at`, `created_at`, `updated_at`.
- `build_pack(db, *, user, application, screening_questions: list[str] | None) -> ApplicationPack` — requires a linked approved resume version (else 409 `{"code":"resume_version_required"}`); one `llm_client.generate_json` call (`feature="application_pack"`) with parts `resume` (rendered structure with bullet IDs), `job`, `evidence` (approved GitHub evidence lines), `questions`; schema returns letter paragraphs each with `source_bullet_ids`, screening answers with `source_bullet_ids`, outreach fields. Every paragraph/answer runs through `claim_guard.check_claims`; flagged items are returned with `flags` and highlighted, not silently dropped. LinkedIn note > 299 chars → truncated at sentence boundary, never mid-word.
- `LLMUnavailable` → 503 `ai_unavailable`; UI offers "Write it yourself" (empty editor), no template.
- Freeze: `change_status(... → "Applied")` sets `frozen_at` if a pack exists; frozen packs are read-only (`PUT` → 409); export uses the frozen snapshot.
- Export: PDF (letter only, Unicode font from Plan 1 T9) and ZIP (resume PDF from linked version + `cover-letter.pdf` + `screening.txt` + `outreach.txt`).
- Add pack routes to `IDOR_MATRIX`.

- [ ] **Step 1: Failing tests:** `test_requires_linked_approved_version`, `test_invented_metric_in_letter_is_flagged` (patched LLM returns "improved revenue 40%" not in resume), `test_linkedin_note_max_299`, `test_pack_frozen_on_applied`, `test_export_zip_contents`, `test_503_without_key`, `test_usage_recorded_for_pack`.
- [ ] **Step 2–4:** FAIL → implement → PASS; UI shows `ProvenanceBadge` "Drafted by AI", flags inline, frozen state "Sent version — read only".
- [ ] **Step 5:** Commit `feat(pack): truthful per-application pack frozen at submit`.

---

### Task 9: Application events table

**Files:**
- Create: `backend/models/application_event_model.py`, migration `20261210_08_application_events.py` (creates table and backfills from `applications.timeline` JSON), `backend/tests/test_application_events.py`
- Modify: `backend/services/application_service.py`, `backend/routers/application_router.py`, frontend `Timeline.jsx` (reads events)

**Interfaces:** `application_events`: `id`, `application_id` (indexed), `user_id`, `kind` (`status_changed|resume_linked|pack_built|pack_frozen|follow_up_set|follow_up_done|note|interview_round`), `from_status`, `to_status`, `data` JSON, `occurred_at`. `record_event(db, application, kind, **data) -> ApplicationEvent`. `applications.status` remains the projection; `timeline` JSON column is dropped after backfill in the same migration. `GET /applications/{id}/events`.

- [ ] **Step 1–5:** tests (`test_backfill_preserves_order_and_count`, `test_status_change_writes_event`, `test_events_owner_only`) → FAIL → implement → PASS → commit `feat(applications): event log replaces timeline JSON`.

---

### Task 10: Follow-up Autopilot (email reminders + subscribable calendar)

**Files:**
- Create: `backend/services/reminder_service.py`, `backend/routers/calendar_router.py`, `backend/models/user_prefs_model.py` (`user_prefs`), migration `20261210_09_prefs_calendar.py`, `backend/tests/test_reminders.py`, `backend/tests/test_calendar_feed.py`
- Modify: `backend/models/user_model.py` (`timezone` str default `Asia/Kolkata`), `backend/routers/application_router.py` (`POST /applications/{id}/follow-up/complete {snooze_days?}`), frontend Settings → "Notifications" section (toggles + calendar URL with Copy + Rotate), application sheet "Mark followed up"

**Interfaces:**
- `user_prefs`: `user_id` PK, `email_digest` bool (default true), `email_reminders` bool (true), `email_weekly` bool (true), `calendar_token` (unique, 43-char urlsafe), `unsubscribe_token`.
- `due_items(db, user, today_local: date) -> list[DueItem]` with `DueItem = {"kind": "follow_up"|"deadline"|"interview", "application_id", "title", "company", "date", "overdue": bool}`.
- Worker `@task("reminders.daily", schedule="every:1h")`: for each user whose local time just passed 07:30, if `email_reminders` and verified and `due_items` non-empty → one email (dedupe per user per local date) + `follow_up_due`/`deadline` notifications. Email contains a drafted follow-up (deterministic: references the role, date applied, one line from the frozen pack's letter if present) with a `mailto:` only if the user stored a recruiter email.
- `GET /calendar/{token}.ics` (no auth; token is the secret): VCALENDAR with all-day `VEVENT`s for follow-ups/deadlines/interviews, stable `UID = f"{kind}-{application_id}@careerpilot"`, `DTSTAMP` UTC; 404 for unknown token. `POST /calendar/rotate` (auth) → new token. `GET /email/unsubscribe/{token}?category=` → 200 page, flips the pref.
- `follow-up/complete` records `follow_up_done` event and sets next `follow_up_at = today + snooze_days` (default 7) or null when `snooze_days=0`.

- [ ] **Step 1: Failing tests:** `test_due_today_uses_user_timezone` (IST user, 23:30 UTC previous day), `test_one_email_per_user_per_day`, `test_unverified_users_get_no_email`, `test_ics_valid_and_stable_uids` (parse with stdlib line checks: `BEGIN:VCALENDAR`, CRLF line endings, folded at 75 octets), `test_ics_unknown_token_404`, `test_rotate_invalidates_old_token`, `test_unsubscribe_flips_pref`, `test_complete_follow_up_snoozes`.
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** Commit `feat(followups): reminder emails, subscribable calendar, follow-up completion`.

---

### Task 11: Weekly Review

**Files:**
- Create: `backend/services/weekly_review_service.py`, `backend/routers/review_router.py`, `backend/tests/test_weekly_review.py`, `frontend/src/features/review/{ReviewPage.jsx,FunnelChart.jsx,review.test.jsx}`
- Modify: `frontend/src/App.jsx` (route `/review`), worker task `@task("review.weekly", schedule="every:1h")` (Sunday 18:00 local)

**Interfaces:**
- `build_review(db, user, week_start_local: date) -> Review` = `{"week": iso, "funnel": {"saved","applied","responses","interviews","offers","rejected","ghosted"}, "by_resume_version": [{"version_id","label","applied","responses","rate": float|None,"ci": [lo,hi]|None}], "by_source": [...same keys with "source"], "top_gaps": [{"skill","share_of_matched_roles"}], "next_week": [str]}`.
- "Response" = any transition from Applied to Assessment/Interview/Offer/Rejected within the window; Ghosted = Applied ≥ 21 days with no event (computed, not auto-transitioned; the UI suggests "Mark as ghosted").
- `rate`/`ci` null when `applied < 5`; Wilson 95% otherwise.
- `GET /review?week=YYYY-MM-DD` (defaults to last complete week). Weekly email (if `email_weekly`) renders the funnel as text + link.
- Frontend: funnel as a horizontal ink bar chart (follow `dataviz` skill: single hue ink, labels on bars, no legend), tables for versions and sources with "Not enough data yet (n=3)" when null.

- [ ] **Step 1–5:** tests (`test_rates_hidden_below_min_sample`, `test_wilson_interval_values` (5/10 → approx [0.237, 0.763]), `test_ghosted_suggestion_after_21_days`, `test_review_owner_only`) → FAIL → implement → PASS → commit `feat(review): weekly funnel and attribution`.

---

### Task 12: Today queue v2

**Files:** Modify `backend/services/today_service.py`, `backend/routers/today_router.py`, `frontend/src/features/today/*`; tests `backend/tests/test_today_service.py`, `today.test.jsx`.

**Interfaces:** `/today` → `{"queue": [QueueItem] (≤3), "upcoming": [DueItem] (next 14 days + overdue), "fresh_count": int, "pipeline": {status: count}, "review_ready": bool}`. `QueueItem = {"kind": "apply"|"follow_up"|"prepare_interview"|"review_fresh", "title", "reason", "action": {"label","href"}}`. Ranking: overdue follow-ups > interview within 3 days > top saved job with closing risk (`signals.days_open` high or saved-job closed alerts) > fresh feed ≥ 3 new.

- [ ] **Step 1–5:** tests (`test_queue_max_three`, `test_overdue_follow_up_first`, `test_empty_user_gets_onboarding_item`) → FAIL → implement → PASS → commit `feat(today): ranked daily queue from real records`.

---

### Task 13: Onboarding wizard (first value in five minutes)

**Files:** Create `frontend/src/features/onboarding/{OnboardingPage.jsx,EvidenceStep.jsx,TargetsStep.jsx,FirstMatchesStep.jsx,FirstApplicationStep.jsx,onboarding.test.jsx}`; modify `backend/models/user_model.py` (`onboarded_at`), `backend/models/user_prefs_model.py` (`onboarding_step` int default 0), migration `20261210_10_onboarding.py` (both columns), `backend/routers/auth_router.py` (`POST /auth/me/onboarded`), `frontend/src/App.jsx` (redirect authenticated users without `onboarded_at` to `/welcome`).

**Interfaces:** Steps per strategy report §2.2: (1) evidence — resume upload **or** pasted LinkedIn text **or** GitHub username (any one; parsed skills shown as removable chips); (2) targets — role chips suggested from skills, locations, graduation year (`PATCH /profile`); (3) first matches — `GET /feed` top 10 with eligibility + coverage; empty → honest message + "Widen search" + "Watch these companies" (saved search); (4) first application — pick one → `POST /resume-studio/tailor` → review → approve → `POST /applications` + `PATCH …/resume` → "Download PDF" → "Did you apply?" Yes → status Applied (follow-up auto-set) → offers calendar subscription + email digest opt-in. Skippable at every step; progress persisted server-side in `user_prefs.onboarding_step`.

- [ ] **Step 1–5:** tests (any single evidence source unlocks step 2; skip marks onboarded; empty feed shows honest message, not placeholder jobs; completing step 4 creates an Applied application with follow-up date) → FAIL → implement → PASS → commit `feat(onboarding): five-minute first application`.

---

### Task 14: Command palette and navigation consolidation

**Files:** Create `frontend/src/features/palette/{CommandPalette.jsx,usePaletteIndex.js,palette.test.jsx}`; modify `frontend/package.json` (`cmdk`), `frontend/src/components/shell/{Topbar.jsx,Sidebar.jsx,MobileTabBar.jsx}`, `frontend/src/app/navigation.js`, routes: `/profile` becomes "Profile & Proof" with Growth as a section (`/growth` redirects to `/profile#growth`).

**Interfaces:** Nav: Today · Jobs · Applications · Profile & Proof · Settings (+ Review reachable from Today and palette). Palette opens with `Ctrl+K`/`⌘K` and the topbar trigger; groups: Pages, Actions (Add a job, Capture from URL, Upload resume, Toggle theme), Recent applications (from cached list), Saved jobs; Enter navigates; Esc closes; inside Radix Dialog (Plan 2 `Dialog`).

- [ ] **Step 1–5:** tests (`Ctrl+K` opens; typing "appl" filters to Applications; Enter navigates; `/growth` redirects) → FAIL → implement → PASS; run Plan 2 Task 13 Step 3 browser pass again for new screens → commit `feat(nav): command palette and five-item navigation`.

---

## Self-review notes

- Strategy F1 → T2–T5; F2 → T7; F4 → T8; F5 → T10; F6 → T11; Today v2 → T12; onboarding §2.2 → T13; palette + nav → T14. Jobs report 6.1 → T2/T4, 6.2 → T5, 6.3 → T3, 6.4 → T6. Applications report 6.2 → T10.
- Deferred to Plan 4 (master plan outline): Proof Graph, Gap→Proof sprints, mock interview, Offer Desk, Warm Paths, Company Brief, portfolio, billing, MV3 extension, forwarding inbox, ATS parse simulation.
