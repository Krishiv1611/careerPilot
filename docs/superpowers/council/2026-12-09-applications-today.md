# Council Review: Applications & Today Dashboard

**Date:** 2026-12-09
**Scope:** Applications kanban/list, application state machine, Application Pack (cover letter + outreach + screening), Outreach modal, Application Review (autopsy/pre-mortem), Interview Practice (stress test), Today/Home dashboard, calendar export.
**Tree reviewed:** working tree as-is (uncommitted WIP included). No source files were modified. Behaviour was verified with a throwaway in-memory TestClient probe and a throwaway Alembic upgrade on a temp SQLite DB. Both were deleted afterwards.

---

## 1. Summary verdict table

| Feature | Verdict | Keep/Fix/Cut | Files |
|---|---|---|---|
| Application CRUD + ownership | REAL | KEEP | `backend/routers/application_router.py:29-170,259-267` |
| Application state machine (BE) | REAL but incomplete | FIX | `backend/services/application_service.py:4-13` |
| Kanban board (drag/drop, Move buttons) | PARTIAL: drops break for grouped statuses | FIX | `frontend/src/pages/Applications.jsx:248-277,404-571`; `frontend/src/app/application-pipeline.js:1-46` |
| List/detail view, timeline, notes, deadline, follow-up | REAL (persists in DB) | KEEP | `Applications.jsx:574-943`; `application_router.py:113-158` |
| DB schema for applications (prod path) | BROKEN: `resume_version_id` column missing from migrations | FIX (P0) | `backend/models/application_model.py:15`; `backend/migrations/versions/20260809_01_product_foundation.py:156-176` |
| Linking a resume or resume version to an application | DEAD from the UI | FIX | `frontend/src/services/api.js:69-76`; `frontend/src/pages/SearchJobs.jsx:604` |
| "Submitted Resume" download | DEAD (needs a version link) and BROKEN for DOCX (saved as `.pdf`) | FIX | `Applications.jsx:232-246,1312-1334`; `backend/routers/resume_studio_router.py:336-370` |
| Application Pack: cover letter | HEURISTIC-DRESSED-AS-AI (2-sentence string template sold as a "Truth-Guarded 3-paragraph" letter) | FIX | `backend/services/cover_letter_service.py:16-37`; `Applications.jsx:1389,1427-1431` |
| Application Pack: screening "answers" | MOCK-ish (generic coaching tips shown as copyable "Grounded answers") | FIX | `cover_letter_service.py:45-58`; `Applications.jsx:1648-1690` |
| Application Pack: outreach tabs | HEURISTIC (templates; ignore resume and JD) | FIX | `backend/services/outreach_service.py:7-45` |
| Outreach modal (Applications) | BROKEN: every first open returns HTTP 500 | FIX (P0) | `backend/routers/outreach_router.py:24`; `Applications.jsx:961-975` |
| `/resume-studio/application-pack` auth | No auth on the endpoint | FIX | `resume_studio_router.py:119-127` |
| Application Review (autopsy / pre-mortem) | REAL, honest keyword-gap heuristic | KEEP + FIX (add depth) | `backend/services/application_autopsy_service.py`; `ApplicationReviewDrawers.jsx:74-123` |
| Interview Practice (stress test) | HEURISTIC: 7 hardcoded backend-only regex topics; answers never collected or evaluated | FIX (rebuild) | `backend/services/interview_stress_test_service.py:4-86`; `ApplicationReviewDrawers.jsx:125-171` |
| Today next-best-action | REAL (computed from DB) | KEEP + FIX (edge cases) | `backend/services/today_service.py:8-122`; `backend/routers/today_router.py` |
| Today counts | REAL (one count is inconsistent) | KEEP | `today_router.py:16-61` |
| Application dates schedule | REAL but never prunes past entries | FIX | `today_service.py:137-152`; `frontend/src/pages/Home.jsx:77-100` |
| Calendar `.ics` export | REAL (static file, no reminders) | KEEP + upgrade to a subscription feed | `frontend/src/app/application-calendar.js` |
| Follow-up reminders | PARTIAL (persisted, but only shown when the user opens Today; no notification) | FIX | `today_service.py:21-37` |
| `generateClientOutreachNote` (FE) | DEAD + fabricated claim ("verified project evidence") | CUT | `frontend/src/app/application-pipeline.js:48-69` (+ its test) |
| Applications empty-state CTA | BROKEN link `/search-jobs` (lands on the marketing page) | FIX | `Applications.jsx:394` |

---

## 2. Detailed findings

### 2.1 Application CRUD, ownership: REAL, KEEP
- Every per-application route goes through `_get_owned_application` (`application_router.py:259-267`), which filters on `user_id`. Creation checks job, resume and version ownership, and requires an approved version that matches the job (`:35-60`).
- **Probe result:** user B received **404** on GET, PATCH, DELETE, `/stress-test` and `/autopsy` for user A's application, and `/applications/all` returned 0 rows. Ownership holds.
- Test gap: `tests/test_application_ownership.py` only covers cross-user *creation* inputs. No test covers cross-user read, update or delete. Add one.
- `_resolve_application_context` (`:206-256`) loads the Job without a user filter. That is acceptable because Job is a shared catalog and the application is already owned.

### 2.2 State machine: REAL but product-incomplete, FIX
- Backend (`application_service.py:4-13`) and frontend (`application-pipeline.js:10-19`) duplicate the same transition table. Drift risk: it should come from one source (e.g. `GET /applications/statuses`).
- Gaps a real job seeker hits:
  - There is no `Applied -> Saved/Preparing` undo for a mis-click (TEST_INFRA.md even claims "Recovery from accidental application status changes").
  - There is no `Interview -> Assessment` (take-home after a screen) and no multi-round interview tracking.
  - `Offer` can't go to `Rejected` (rescinded), and there is no `Accepted` or `Declined` terminal state. `Offer -> Applied` is allowed, which is nonsensical.
  - There is no `Ghosted` status, even though autopsy handles `"ghosted"` (`application_autopsy_service.py:11`). That branch is dead.
- `update_application_details` (`application_router.py:152-155`) is a PATCH with full-replace semantics. Omitted fields are set to `None`. The FE always sends all four fields, so nothing breaks today, but the contract is fragile. Detail edits are not written to `timeline`.
- `ApplicationResponseModel.job_id: str` (`schemas.py:76`) is required, but the column is nullable. A null `job_id` row would 500 the whole `/applications/all` list.

### 2.3 Kanban board: PARTIAL, FIX
- There are 6 columns (`APPLICATION_STATUSES`) for 8 statuses. `Assessment` is rendered in **Applied** and `Withdrawn` in **Rejected** (`application-pipeline.js:30-40`).
- `handleDrop` (`Applications.jsx:267-277`) compares `app.status !== targetStatus` and fires the PATCH with no client-side check against `ALLOWED_NEXT_STATUSES`:
  - Dragging a Withdrawn card within its own (Rejected) column sends `Withdrawn -> Rejected`. **Probe: 400** "Cannot move an application from Withdrawn to Rejected."
  - Dragging an Assessment card within Applied sends `Assessment -> Applied`, which also returns 400.
  - Any illegal drop shows a red raw error banner instead of an un-droppable column.
- Pipeline stats (`:292-295`) are computed from real data.
- Card title and company come from `GET /jobs/all` (`:137-146`). That endpoint hides jobs where `should_show_user_job` is false (`user_job_service.py:17-28`). After a user **unsaves** a job they applied to (state goes to `discovered`), and once it is more than 30 days old (or immediately for custom jobs with null `fetched_at`), the card shows the placeholder "Saved Engineering Role / Company". Fix: embed a job summary in the application response (`/today` already `joinedload`s the job).
- Copy leaks internal planning jargon: "Hero 2 & 4 Mission Deck" (`:305`), "Initializing Studio Mission Deck & Telemetry..." (`:285`).
- Empty-state CTA links to `/search-jobs` (`:394`). That route doesn't exist (`App.jsx:39` is `/jobs`), so the `*` route redirects to the landing page `/`. `Growth.jsx:581,907` has the same bug (other slice).

### 2.4 Schema/migration gap: BROKEN on the real deploy path, P0
- `Application.resume_version_id` is mapped (`application_model.py:15`), but the only Alembic revision creates `applications` without it (`20260809_01_product_foundation.py:156-176`) and never adds it in the upgrade branch (`:54-67`).
- **Verified:** running `alembic upgrade head` on an empty temp DB gives `applications` columns `[id, user_id, resume_id, job_id, status, ..., created_at]`, with **no `resume_version_id`**.
- The Dockerfile runs `alembic upgrade head && uvicorn` (`backend/Dockerfile:43`). SQLAlchemy selects every mapped column, so `/applications/all`, `/applications`, `/today` and job dismiss would all fail with `UndefinedColumn` on a fresh Postgres.
- Tests miss this because they use `Base.metadata.create_all`. `test_migration_contract.py` doesn't assert application columns, and it errors when run from `backend/` because it resolves `alembic.ini` relative to cwd.

### 2.5 Resume/version linking: DEAD from the UI
- `api.createApplication(jobId, resumeId=null)` never sends `resume_version_id` (`api.js:69-76`). The only caller passes only `job.id` (`SearchJobs.jsx:604`). No endpoint or UI sets the version afterwards.
- As a result, the "Submitted Resume"/"PDF" buttons (`Applications.jsx:527-536,765-773`) never render. The pack's version branch (`:1253,1262-1265`) is dead. Stress test and autopsy always fall back to the **latest resume** (`application_router.py:230-237`), not the one actually submitted.
- When a version *is* linked and the base resume is DOCX, `/versions/{id}/download` returns a `.docx` (`resume_studio_router.py:347-361`), but the FE saves it as `submitted-tailored-resume.pdf` / `*_Harvard_ATS_Resume.pdf` (`Applications.jsx:238,1323`). The result is a corrupt-looking file. `new Blob([blob])` also drops the MIME type.

### 2.6 Application Pack: HEURISTIC-DRESSED-AS-AI, FIX
- **Cover letter** (`cover_letter_service.py:16-37`) is a fixed template: one greeting, one sentence naming up to 3 keywords from a 16-term list, and a generic close. Probe output for a Python/FastAPI resume:
  > Dear Hiring Team at Acme, I'm interested in the Backend Intern position. My resume includes work involving Python. I'd welcome the opportunity to discuss...
- The UI presents it as **"Truth-Guarded Tailored Cover Letter: 3-paragraph letter grounded exclusively in your verified technical skills"** and the spinner says "Generating truth-guarded cover letter..." (`Applications.jsx:1389,1427-1431`). The copy is false and the letter is not usable.
- **Screening "answers"** (`cover_letter_service.py:45-58`) are coaching instructions ("Choose one responsibility from the posting..."). The UI labels them "Grounded answers tailored to your tech stack for 1-click ATS application form pasting" and provides a "Copy Answer" button (`Applications.jsx:1648-1690`). Pasting them into an ATS form would be harmful. This is MOCK behaviour.
- **Outreach** in the pack calls `generate_outreach_package(role, employer, name)` with no skills (`cover_letter_service.py:38`), so the drafts are generic.
- Candidate name: the profile has no `full_name` field, so the FE guesses the name from the first resume line (`Applications.jsx:1267-1269`). The server should use `User.full_name`.
- The endpoint `/resume-studio/application-pack` has **no authentication** (`resume_studio_router.py:119-127`; probe: 200 with no user). Neighbours `score-live`, `enhance-bullet` and `export-pdf-direct` are also unauthenticated. This becomes a cost-abuse vector the moment an LLM is wired in.
- The "Harvard ATS" branding of the PDF is marketing copy. It should be renamed to plain "ATS-friendly PDF" unless the template really is the Harvard OCS format.
- There is an LLM path in the repo already: `services/ai_tailoring_service.py` calls Gemini via `GOOGLE_API_KEY` with `truth_guard_check` (`:40-150`). It can be reused for the pack.

### 2.7 Outreach modal: BROKEN, P0
- `outreach_router.py:24` reads `current_user.name`, but `User` only has `full_name` (`models/user_model.py`). The FE never sends `candidate_name` (`Applications.jsx:963-967`).
- **Probe:** `POST /outreach/generate` without `candidate_name` returns **500**. With `candidate_name` it returns 200. Every user who clicks "Outreach" sees "Could not load outreach drafts."
- `tests/test_outreach_service.py` only tests the service, never the router.
- Even after this fix the content is a template (`outreach_service.py:20-44`). It ignores the resume, the JD, the recruiter's role and the application's status. Drafts are not saved to the application, and there is no "mark sent" step that sets `follow_up_at`.

### 2.8 Application Review (autopsy / pre-mortem): REAL, honest heuristic. KEEP and FIX for depth
- Uses `match_resume_to_job` plus `SkillExtractor`. It quotes the exact posting line for each gap and links Growth blueprints only when one exists (`application_autopsy_service.py:17-68`). It never invents a rejection reason ("CareerPilot has no confirmed reason from the employer"). This honesty is good.
- **Probe:** for a resume with Python, FastAPI and latency work, and a JD requiring Docker and PostgreSQL, it returned gaps `['docker', 'postgresql']` with posting excerpts. Correct.
- Weaknesses:
  - It is effectively the same keyword-gap analysis as Match. Post-mortem and pre-mortem differ only by one sentence.
  - It ignores signals the product actually has: time in each stage from `timeline`, the stage reached (rejected after Applied vs after Interview), notes, whether a tailored version was used, and the user's aggregate rejection patterns.
  - Skill coverage is limited to the skill catalog. Non-SWE roles get "No skills from the CareerPilot catalog were identified."

### 2.9 Interview Practice (stress test): HEURISTIC, FIX by rebuilding
- `interview_stress_test_service.py:4-48` holds 7 regex topics (performance, containers, apis, databases, orchestration, caching, testing). Each has **one fixed question** and a fixed checklist. The resume or JD line is shown as an "excerpt", but the question text never changes.
- **Probe:** a Backend Intern resume and JD produced 4 generic questions ("How would you make an API endpoint reliable when a dependency slows down?", ...).
- There is no topic for frontend, React, ML, data, mobile, or behavioral questions. A React/frontend role gets only the single fallback question.
- **No answer input, no evaluation, no scoring, no history.** It is a static checklist. The UI copy is honest ("Interview practice", "Answer in your own words"), so this is not a lie. It is just low value.
- The API name `generate_resume_defense_matrix` and route `/stress-test` are leftover marketing names.

### 2.10 Today dashboard: REAL, KEEP and FIX edge cases
- `GET /today` counts real rows and selects one next action from a priority list: follow-up due, deadline within 24h, resume draft, add resume, find jobs, review job, recorded `next_action`, growth (`today_service.py:8-122`). There is no hardcoded data. Home renders only API data (`Home.jsx:16-120`). Routes match `App.jsx` (`/profile`, `/profile/tailor`, `/jobs`, `/growth`, `/applications?application=`).
- Issues:
  - **Overdue deadlines** fall into `deadline <= now+1d` and are labelled "Deadline within 24 hours" (`today_service.py:39-55`). A passed deadline stays the top action forever.
  - There is no "done/snooze" for a follow-up. After following up, the user must manually edit `follow_up_at`, or Today keeps nagging.
  - Only **one** action is surfaced. With 3 follow-ups due, 2 are invisible except in the schedule list.
  - `application_schedule` (`:137-152`) includes all past dates with no "overdue" or "past" marking and no window.
  - `counts.jobs` counts every non-dismissed `UserJob` (`today_router.py:25-28`), while `/jobs/all` hides stale ones. The two numbers disagree.
  - There is no time-zone handling. Dates are naive UTC; the FE posts `YYYY-MM-DDT12:00:00`. This is fine for India, but `toDateInput` (`Applications.jsx:1704`) shifts the date for users at UTC+12 or beyond.
- **Calendar `.ics`** (`application-calendar.js`) is correct RFC 5545: escaping, 75-octet folding, all-day `VALUE=DATE`. It is a one-off download, though: no `VALARM`, no `URL`/`DESCRIPTION`, and later changes don't sync.

### 2.11 Dead/misleading frontend helpers
- `generateClientOutreachNote` (`application-pipeline.js:48-69`) is unused in app code (only its test uses it). It hard-codes the claim "Experienced in ${keySkill} with **verified project evidence**", which is the kind of fabricated claim the WIP is trying to remove. Cut it and its test.

---

## 3. FE ↔ BE contract check

| FE call (`api.js`) | Endpoint | Status |
|---|---|---|
| `getAllApplications` :59 | `GET /applications/all` | OK (but fails on a migrated DB, see 2.4) |
| `createApplication` :69 | `POST /applications` | OK. **Never sends `resume_version_id`**; caller never sends `resume_id` |
| `updateApplicationStatus` :78 | `PATCH /applications/{id}/status` | OK; FE sends only `{status}` |
| `updateApplicationDetails` :83 | `PATCH /applications/{id}` | OK (full-replace semantics) |
| `deleteApplication` :88 | `DELETE /applications/{id}` | OK. Hard delete with no undo or archive |
| `getResumeDefenseStressTest` :93 | `POST /applications/{id}/stress-test` | OK. Shape `{company, drill_down_questions[], context}` matches the drawer |
| `getApplicationAutopsy` :98 | `POST /applications/{id}/autopsy` | OK. Shape `{mode, outcome_summary, application_notes, summary, gaps[], context}` matches |
| `getApplicationPack` :173 | `POST /resume-studio/application-pack` | Shape matches (`cover_letter_text`, `outreach_note_300`, `alumni_casual_note`, `cold_email_pitch`, `screening_answers`). **Unauthenticated** |
| `generateOutreach` :250 | `POST /outreach/generate` | **BROKEN: 500** (`current_user.name` AttributeError) |
| `downloadResumeVersion` :132 | `GET /resume-studio/versions/{id}/download` | **Mismatch:** BE may return DOCX, FE always names the file `.pdf` |
| `exportPdfDirect` :155 | `POST /resume-studio/export-pdf-direct` | OK. Unauthenticated |
| `getToday` :64 | `GET /today` | OK. `{action, schedule[], counts}` matches `Home.jsx` |
| `getAllJobs` :34 (for card titles) | `GET /jobs/all` | Semantic mismatch: filters out unsaved or stale jobs, so application cards lose their titles |
| Link `/search-jobs` | none | **Broken route**, falls through to `/` |

---

## 4. Test results

- **Backend, slice modules** (`uv run python -m unittest` with test_application_autopsy_service, test_application_ownership, test_application_state_machine, test_cover_letter_service, test_interview_stress_test_service, test_outreach_service, test_product_workflow_integration, test_today_service): **39 tests, OK**.
  - pytest is not installed in the uv env (`No module named pytest`). The project uses `unittest` (README.md:128).
- **Backend, full suite** run from `backend/`: **192 tests, 1 error**. `test_migration_contract` fails with `Path doesn't exist: backend\migrations` because it is cwd-dependent. Run from the repo root it **passes**, but it does not assert `applications.resume_version_id`, so it misses the P0 gap.
- **Frontend** `npm test`: **30/30 pass**. `vite build` succeeds. `eslint` on the slice reports 1 likely-false-positive (`Home.jsx:104 'Icon' unused`; it is a JSX alias).
- **Coverage gaps:**
  - No router test for `/outreach/generate`. That is why the 500 shipped.
  - No cross-user read, update or delete test for applications.
  - No drag/drop or kanban grouping-vs-transition test.
  - No test that copy claims match backend capability.
- **Ad-hoc probe** (throwaway script, deleted):
  - Ownership: 404 for every cross-user route.
  - Outreach: 500 without `candidate_name`.
  - Withdrawn→Rejected: 400.
  - application-pack unauthenticated: 200.
  - `/today` unauthenticated: 401.

---

## 5. Required fixes

### P0 (broken or dishonest; ship-blockers)
1. **Add an Alembic revision for `applications.resume_version_id`** (String, FK `resume_versions.id`, nullable, indexed). Extend `test_migration_contract` to compare every mapped table/column against the migrated schema, and make it cwd-independent (`Config(str(PROJECT_ROOT/'alembic.ini'))` plus `script_location` set absolutely).
2. **Fix the outreach 500.** In `outreach_router.py:24` use `current_user.full_name`. Add a router test without `candidate_name`.
3. **Make the Application Pack honest or real.**
   - Short term: change the copy to "Draft cover letter (template)", remove "Truth-Guarded", "3-paragraph", "verified", "High-conversion" and "Grounded answers", and rename screening items to "How to answer" with no "Copy Answer".
   - Real fix: generate the letter, outreach and screening answers with an LLM through a shared `llm_client` (reuse the Gemini path in `ai_tailoring_service.py`). Input should be the linked resume version plus the JD plus the user's approved GitHub evidence. Run `truth_guard_check` on the output so no skill, metric or title absent from the resume is accepted. Show unsupported-claim warnings inline. Fall back to the template with an explicit "template" badge when no key is configured.
4. **Kanban drop guard.** Only allow drops to `ALLOWED_NEXT_STATUSES[app.status]` (column dims when illegal). Give `Assessment` and `Withdrawn` real columns, or a sub-badge plus a menu instead of a lossy grouping.
5. **Auth on `/resume-studio/application-pack`, `/export-pdf-direct`, `/score-live` and `/enhance-bullet`** (`Depends(get_current_user)`), plus per-user rate limiting before any LLM is wired in. Better: move the pack to `POST /applications/{id}/pack` so it resolves the resume and JD server-side with ownership (reusing `_resolve_application_context`).

### P1 (real gaps that make the feature hollow)
6. **Link resume versions to applications.** Add a resume-version picker in "Add to Applications" and a `PATCH /applications/{id}/resume` that validates ownership, approval and the job. Record it in `timeline` (`{"event":"resume_linked"}`).
7. **Download file type.** Read `Content-Disposition`/`Content-Type` from the response, keep the blob type, and stop hard-coding `.pdf` and "Harvard ATS".
8. **Embed a job summary in `ApplicationResponseModel`** (`job: {title, company, location, url, description}` via `joinedload`). Stop depending on `/jobs/all` for card titles.
9. **State machine v2:**
   - Add `Accepted`, `Declined` and `Ghosted`.
   - Allow `Applied -> Saved/Preparing` (undo), `Interview -> Assessment`, `Interview -> Interview` (a new round with a round label in the timeline), and `Offer -> Rejected/Declined/Accepted`.
   - Remove `Offer -> Applied`.
   - Serve the transition table from the BE and delete the FE copy.
10. **Follow-up lifecycle:**
    - On `-> Applied`, default `follow_up_at = now + 7d` (editable).
    - Add `POST /applications/{id}/follow-up/complete`, which appends to the timeline and snoozes or clears the follow-up.
    - Today should list *all* due items (follow-ups, overdue and upcoming deadlines, each labelled correctly) instead of one.
11. **Rebuild Interview Practice:**
    - LLM-generated questions grounded in the specific resume bullets and JD lines, mixing technical, behavioral and project deep-dive questions, and covering any role (not only 7 backend regexes).
    - Add an answer textarea or voice input and `POST /applications/{id}/practice/{qid}/answer`, which returns a rubric-based evaluation (STAR structure, specificity, claims supported by resume, missing points).
    - Persist attempts in an `interview_practice_attempts` table.
12. **Fix the `/search-jobs` links** (`Applications.jsx:394`, `Growth.jsx:581,907`) to `/jobs`.
13. **Add router-level tests:** cross-user read, update and delete; outreach router; the kanban grouping vs transitions invariant.

### P2 (polish)
14. Remove internal jargon copy ("Hero 2 & 4 Mission Deck", "Telemetry", "📦 Pack" emoji buttons).
15. Make `PATCH /applications/{id}` a true partial update (`model_fields_set`) and log detail changes to the timeline.
16. Make `counts.jobs` use the same visibility rule as `/jobs/all`.
17. Store dates as date-only (or tz-aware) and fix `toDateInput` for UTC+12 or beyond.
18. Schedule: add a `window` param (e.g. past 7 days through next 60) and an `overdue` flag.
19. Delete `generateClientOutreachNote` and its test.
20. Make the `ApplicationResponseModel.job_id` optional, or make the column non-null.
21. Autopsy: make it stage-aware.
    - Use the `timeline` to report the stage reached, days in each stage, and whether a tailored version was used.
    - Add a cross-application "patterns" view (e.g. "4 of 5 rejections were for roles that list Docker as required").
    - Drop the dead `ghosted` branch or add the status.

---

## 6. Proposed new features (up to 4)

### 6.1 Inbox sync: auto-move status from Gmail/Outlook
**Approach:** OAuth with the `gmail.readonly` scope (Google) or Graph `Mail.Read` (Microsoft), with incremental sync through Gmail `history.list` or a push `watch` to Pub/Sub.

**Backend:**
- New `email_connections` table (encrypted refresh token, reusing the Fernet pattern from `github_connection_model`) and an `email_events` table.
- A worker classifies messages from known ATS senders (greenhouse.io, lever.co, myworkday, ashby, smartrecruiters) plus subject/body cues into `application_received | assessment_invite | interview_invite | rejection | offer`. Rules first; LLM classification only for ambiguous mail.
- It matches mail to an application by company domain and job title, then writes a *proposed* status change with `status_source="email"` and an evidence snippet. The user confirms it, which preserves the "no silent changes" principle already in `change_status`.

**UI:**
- An "Inbox suggestions" tray on Today and on each card: "Greenhouse says you were invited to an interview. Move to Interview?" with an Accept button.
- Extracted interview times become deadline entries.

**Feasibility:** medium-high. Gmail restricted-scope verification is the main hurdle for production. Start with a user-forwarded alias (`apply+<token>@inbound.careerpilot`, parsed via Postmark or SES inbound), which needs no OAuth review.

### 6.2 Real follow-up nudges with scheduling and delivery
**Approach:** turn `follow_up_at`/`deadline` into a reminder system.

**Backend:**
- A `reminders` table (`application_id`, `kind`, `due_at`, `channel`, `sent_at`, `snoozed_until`, `completed_at`).
- A scheduler (APScheduler in-process, or a cron container running `python -m jobs.send_reminders` every 15 min) sends an email digest (SES or Resend) and web push (VAPID) at the user's local 9am.
- Default rules: Applied plus 7 days with no change gives a follow-up nudge with a pre-drafted follow-up email (from `outreach_service.follow_up_note`, LLM-personalised). Interview scheduled gives a prep reminder 24 hours before plus a thank-you-note reminder 2 hours after.
- A per-user subscription `.ics` feed: `GET /calendar/{token}.ics` with `VALARM`, replacing the static download so Google or Apple Calendar stays in sync.

**UI:**
- Today shows a "Due today / Overdue / This week" list with Done, Snooze 3d and Copy follow-up actions.
- Settings gets a notification-preferences panel.

**Feasibility:** high. All the data already exists. The main work is the worker plus email provider setup.

### 6.3 Voice and text mock interview with rubric scoring
**Approach:** replace the static stress test with a session-based interviewer.

**Backend:**
- `POST /applications/{id}/mock-interviews` creates a session. An LLM generates 6-8 questions from the linked resume version, the JD and approved GitHub evidence, mixing behavioral, project deep-dive and role-technical questions.
- Each answer (text, or audio transcribed with Whisper or the browser Web Speech API) is evaluated against a rubric: STAR completeness, specificity, quantified outcome, consistency with the resume (run `truth_guard_check` to flag claims not on the resume), and JD coverage. Store a JSON score plus 2-3 concrete improvements.
- An adaptive follow-up question probes the weakest point, as a real interviewer would.
- Persist sessions in `mock_interview_sessions` and `mock_interview_answers`.

**UI:**
- A full-screen practice mode with timer, mic button, live transcript, and a per-answer scorecard.
- A session summary with trend across attempts and "Practice weakest 3 again".
- A link from Today when an application is in Interview status.

**Feasibility:** medium. Text-only v1 needs about a week on top of a shared LLM client. Voice adds STT cost and latency. Strict JSON schemas and rubric anchors keep scoring stable.

### 6.4 Offer comparison and decision workspace
**Approach:** when an application reaches `Offer`, capture structured offer data and compare offers side by side.

**Backend:**
- An `offers` table: `application_id`, base, bonus, equity (grant, vesting, strike), joining bonus, location, remote policy, start date, `deadline_to_respond`, benefits JSON, currency.
- `GET /offers/compare` normalises to annualised total compensation per year 1-4, applying a cost-of-living index per city with a static, cited dataset and a user-editable multiplier, plus currency conversion via a daily FX snapshot.
- The response deadline feeds the reminder system (6.2). Optional: LLM-drafted negotiation email grounded only in the user's entered competing offers. The product doesn't recommend an offer; it shows the numbers.

**UI:**
- An "Offers" tab in Applications with a comparison table, a year-by-year comp chart, a weighted-criteria scorer (user sets weights for comp, learning, location, brand), and a countdown to each response deadline.
- New `Accepted`/`Declined` statuses close the loop.

**Feasibility:** high, with no external dependency except FX. This is a real differentiator for students juggling campus offers. It must avoid personalised financial advice: show arithmetic and the user's own weights, not recommendations.
