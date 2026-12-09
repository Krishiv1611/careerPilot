# CareerPilot Product Strategy: From Resume Project to Paid Product

**Date:** 2026-12-09
**Council seat:** Product strategy
**Inputs read:** `PROJECT.md`, `README.md`, `docs/PRODUCTION_SAAS_AUDIT_AND_IMPLEMENTATION_PLAN.md`, `docs/plans/2026-08-09-careerpilot-student-application-os-design.md`, all `docs/superpowers/specs/*.md`, plan headers in `docs/superpowers/plans/*.md`, `frontend/src/app/navigation.js`, `frontend/src/App.jsx`, `frontend/src/services/api.js`, every router in `backend/routers/`, the services those routers call, the core models, and the page files that show the user journey. The working tree was read as is, with its uncommitted WIP. That WIP deletes about 8.2k lines and adds about 2.8k, mostly rewriting hype copy into honest deterministic output.

---

## 0. TL;DR

- **The engine works, but there is no product loop.** Matching, truth-guarded tailoring, PDF export, the tracker and Today all persist real data. But the product gives a student no reason to come back tomorrow, and its first useful result depends on paid search APIs and a pasted job description.
- **The "hero features" are mostly one computation shown five times.** Match analysis, Resume Studio analysis, evidence review (formerly "Recruiter X-Ray"), `score-live`, and Autopsy's pre-mortem all wrap `match_resume_to_job()` and `calculate_ats_score()`. The Stress Test is 7 hard-coded regex topics, and the cover letter is a single fixed template.
- **The moat is freshness plus proof.** CareerPilot should be the place where a fresher sees *real, eligible, just-posted* roles first (read straight from company ATS boards). It should help them apply with claims they can *prove* (Proof Graph) and run the follow-up loop for them. No incumbent combines those three for India's freshers.

---

## 1. Product diagnosis

### 1.1 Who the user is

The approved design (`docs/plans/2026-08-09-...-application-os-design.md`) is correct, and the code agrees with it: the user is an **Indian student or recent graduate (0–2 years) applying for tech roles**. The skill catalog (`skill_database.py`, roughly 150 tech terms), the Growth blueprints (Docker, Kubernetes, Redis, Kafka, FastAPI, PostgreSQL, React, TypeScript), and the fresher filter (`is_fresher_job`) all assume a software or data candidate. Recommendation: say this explicitly ("for CS/IT freshers") rather than pretending to be general. A non-tech user currently gets empty skill matches.

Sub-segments worth designing for:

| Segment | Context | What they lack |
|---|---|---|
| Final-year student, off-campus | Campus placement didn't land or wasn't enough. Applies to 50–200 roles per season | A trustworthy, fresh feed, eligibility filtering (batch year, degree, bond), and a way to stand out with projects |
| Recent grad, 0–12 months, unemployed or underemployed | High anxiety, high volume, no feedback | Signal on what's working and accountability (follow-ups) |
| Self-taught / switcher | Has GitHub, no brand names | Evidence that substitutes for pedigree |

### 1.2 Core job-to-be-done

> "When placement season is on (or I'm still looking after graduating), help me **find real roles I'm actually eligible for before everyone else does**, **apply with a resume I can defend**, and **keep every application moving**, so that I get interviews instead of silence."

Three verbs: **find (fresh and eligible)**, **apply (truthfully, quickly)**, **follow through (accountably)**. Everything else is supporting or decoration.

### 1.3 Where the journey breaks

| Stage | What happens today (from code) | Break |
|---|---|---|
| Landing | `LandingPage.jsx` has 3 generic steps, no demo, and nothing that shows value before signup | No reason to sign up over Teal, Simplify or ChatGPT |
| Signup → Today | `today_service.choose_today_action` → "Add your current resume" | Fine, but it's a single action with no setup wizard and no target-role, location or batch-year capture |
| Upload | Parse, then an advisory ML career-track suggestion (research-grade model with known leakage per README) | The structured profile is not visibly built or confirmed. The ML suggestion adds noise |
| First jobs | `/discovery/search` runs SerpAPI + Tavily + `ats_feed_service` **synchronously on each search**. The ATS feed hits 10 boards sequentially with a 4s timeout each (up to about 40s) | Without API keys, results are close to empty. When quotas run out, the product looks broken. Nothing is pre-indexed |
| Fit | The user must open a job and click analyze (`/matches/analyze`) | Fit is not used to rank the feed, so a fresher still scrolls an unranked list |
| Tailor | Resume Studio: analyze → prompt (Gemini plus TruthGuard) → per-change accept/reject → PDF | **This is the best part of the product.** It is also 3+ screens away from the job and needs a JD in hand |
| Apply/track | `POST /applications`, a kanban, deadlines, follow-ups, a timeline JSON, ICS download | Reminders exist only if the user opens the app. Nothing reaches out (no email, no calendar feed) |
| Retention | Growth comes only from `missing_skills` across *tailored resume versions*, covers 7 skills, and verifies a repo URL | No daily or weekly trigger, and no "what's working" feedback. Growth completion doesn't change anything else in the product |

**Net:** time to first value is long and depends on third-party quotas. Nothing pulls the user back. The "aha" (a truth-guarded tailored resume) is buried.

### 1.4 Gimmick vs. core: current feature audit

| Feature (code) | Verdict | Why |
|---|---|---|
| Truth-guarded tailoring with per-change diff (`ai_tailoring_service`, `resume_tailoring_service`, `/resume-studio/versions/*`) | **Core, the crown jewel** | Real Gemini call, deterministic unsupported-claim check, approval loop, persisted versions. Competitors hallucinate. This one doesn't |
| Deterministic matching (`matching_service`) with must-have vs. preferred gaps and an evidence map | **Core** | Explainable, cites resume lines. Limited by the tech-only vocabulary |
| Application tracker with state machine, timeline, deadlines, follow-ups, resume version link | **Core** | The retention backbone, if it gets triggers |
| Today plus ICS export (`today_service`, `application-calendar.js`) | **Core (seed of the loop)** | Right idea. Needs push (email, subscribable feed) and a queue instead of a single action |
| Job discovery anti-spam / fresher filter | **Core** | Genuinely India-relevant (bootcamp, ISA and "placement fee" scams) |
| Direct ATS feed (`ats_feed_service`) | **Core, but currently broken in ways that matter** | See §1.6. It fakes `posted_at` as fetch time, uses `abs(hash(url))` IDs (Python hash is salted per process, so the IDs are unstable), runs sequentially in the request path, and has a 10-company US-centric list whose board/provider pairings should be re-validated (e.g. Stripe and Cloudflare appear to publish on Greenhouse, not Lever; failures are silently swallowed) |
| ATS PDF export (ReportLab) | **Core utility** | Needed, not a differentiator |
| "100-point ATS score" (`ats_scorer_service`) | **Useful checks, misleading label** | Real ATSs don't score résumés this way. Keep the checks (contact, sections, action verbs, metric density). Rename to "Resume checks" and drop the "ATS score/grade" framing |
| Job Reality audit (`job_reality_service`) | **Half gimmick** | The red-flag *checklist* is useful. The `role_health_score` (start at 85, subtract 35/25/12…) and "ghost job risk" (description under 35 words → "High") are arbitrary numbers presented as diagnostics. Replace them with real signals from posting history (§3, F1) |
| Evidence review / "Recruiter X-Ray" (`recruiter_xray_service`) | **Redundant** | A 9-word filler list plus `match_resume_to_job`. The heatmap and "6-second verdict" in the plans were theater. Fold it into Resume checks |
| Resume Defense Stress Test (`interview_stress_test_service`) | **Gimmick in current form** | 7 regex topics mapped to fixed questions. Same questions for every user who mentions "Docker". The *concept* (defend your own claims) is excellent; the implementation isn't. Replace with F8 |
| Application Autopsy (`application_autopsy_service`) | **Redundant** | It is the match diff plus a Growth link. The real autopsy value is *outcome data* (which stage, which resume, which source), and that isn't captured |
| Cover letter + "application pack" (`cover_letter_service`) | **Gimmick** | One fixed 4-line template, a 16-keyword list, and screening "answers" that are instructions ("Choose one responsibility…"). Presented as a generated pack |
| Outreach generator (`outreach_service`) | **Thin template** | Fine as a starter. Not worth a "feature" label |
| Bullet enhancer (`bullet_enhancer_service`) | **Cut** | Fixes casing and replaces "worked on" with "Contributed to". The Studio prompt flow does this better |
| LeetCode / GitHub-public / LinkedIn connectors (`connector_router`) | **Island features** | Fetched and displayed in Settings, **never persisted**, never feed the profile, matching or resume. LinkedIn "connector" is a text parser |
| GitHub App + MCP evidence (`github_router`, `github_mcp_service`) | **Over-engineered for the user** | Requires deploying a GitHub App with a private key. The 2026-10-28 spec itself says 99% of students can't use it. It is also a *third* GitHub path (alongside `/connectors/github` and `/growth/verify-repo`) |
| Growth blueprints + repo verifier | **Right idea, narrow** | 7 hand-written blueprints. The verifier is real. Completion doesn't feed back into matching |
| Career-track ML classifier | **Hide** | The README admits leakage-inflated accuracy. Ask for the target role directly instead |

### 1.5 Redundancy map: the "AI verdict" sprawl

```
match_resume_to_job() + calculate_ats_score()
   ├── POST /matches/analyze                (job detail "fit")
   ├── POST /resume-studio/analyze          (studio sidebar)
   ├── POST /resume-studio/evidence-review  (ex-"Recruiter X-Ray")
   ├── POST /resume-studio/score-live       (unused by frontend, unauthenticated)
   ├── POST /applications/{id}/autopsy      (pre-/post-mortem)
   └── POST /jobs/custom                    (auto-match on paste)
```

Six entry points, three UI vocabularies ("fit", "evidence", "autopsy"), one computation. Users experience this as "the app keeps telling me the same thing with different names."

**Recommendation: one persisted object, the Fit Report**, keyed by `(resume_version_id or resume_id, job_id, engine_version)`. `MatchResult` already exists for this. Show it in three places with one vocabulary:
- **Job detail:** eligibility, matched and missing must-haves with cited resume lines, resume checks.
- **Studio sidebar:** the same report, live as you edit.
- **Application drawer:** the same report, frozen at submission, plus an outcome section once closed.

### 1.6 Merge / cut list

| Action | Items | Result |
|---|---|---|
| **Merge →** Fit Report | `/matches/analyze`, `/resume-studio/analyze` (analysis part), `/evidence-review`, `/score-live`, Autopsy pre-mortem, ATS score | One cached, versioned report. "ATS score" renamed to Resume checks |
| **Merge →** Application Pack (F4) | `/application-pack`, cover letter, screening answers, `/outreach/generate`, resume version download | One per-application pack, frozen at submit time |
| **Merge →** GitHub evidence (one path) | `/connectors/github`, `/growth/verify-repo`, GitHub App/MCP evidence | Public-API-by-username default. OAuth for private repos is optional and later. The GitHub App path becomes an advanced option or is removed |
| **Merge →** Mock interview (F8) | Stress test | Until F8 ships, relabel as "Practice topics" and stop calling it a stress test |
| **Merge →** "Profile & Proof" nav | Resume & Profile + Growth + Settings connectors | Growth becomes "gap → proof sprints" inside the proof area |
| **Replace** | `role_health_score`, `ghost_job_risk` | Red-flag checklist (keep) plus real signals: posted date, first-seen date, repost count, still-open check |
| **Cut** | `/enhance-bullet`, `/export-pdf-direct` (unauthenticated, and bypasses approved versions), `/score-live` (unused), LinkedIn URL "connector", LeetCode "ATS bullet" | Smaller surface, fewer unauthenticated endpoints |
| **Hide** | Career-track classifier | Replace with explicit target-role chips in onboarding |
| **Fix now (security/product integrity)** | `/resume-studio/score-live`, `/enhance-bullet`, `/export-pdf-direct`, `/application-pack` have **no `get_current_user` dependency**. Gemini key is sent as a `?key=` query parameter (move it to the `x-goog-api-key` header so it stays out of logs) | Necessary before any paid tier |
| **Docs** | 8 plans and 4 specs with contradictory directions (Interview OS → Application OS → Command Center "zero extensions" → Production Transformation "Chrome extension" → Cyber Obsidian vs Modern Minimalist) | One `docs/PRODUCT.md` as source of truth. Archive the rest under `docs/archive/`. The strategy thrash is itself a product risk |

---

## 2. The core loop

### 2.1 The loop

```
              ┌──────────── DAILY (2–5 min) ─────────────┐
              │  "Fresh for you" — new eligible roles     │
              │  posted in last 24–72h, ranked by fit     │
              │  Triage: Save / Skip / Watch company      │
              └───────────────┬───────────────────────────┘
                              ▼
   ┌─────────── TODAY QUEUE (≤3 items, from real records) ───────────┐
   │ 1. Apply to top saved role → Application Pack (resume+letter)   │
   │ 2. Follow-up due (drafted, one click to copy / mailto)           │
   │ 3. Interview in 2 days → practice session generated from JD     │
   └───────────────┬──────────────────────────────────────────────────┘
                   ▼
   Events (applied / interview / rejected / offer) update the tracker
   → trigger next actions (follow-up date, prep session, outcome capture, offer desk)
                   ▼
              ┌──────────── WEEKLY (Sunday digest) ───────────┐
              │ Funnel: sent → responses → interviews          │
              │ What's working: resume version, source, role   │
              │ Market gap: "Docker appears in 41% of roles    │
              │   you match" → 1 proof sprint → unlocks N roles│
              └────────────────────────────────────────────────┘
```

**Why users return:**
1. **Daily:** new roles appear every day and early applicants have an edge. This only works if CareerPilot owns a crawled index (F1). Push via email or alert, not just in-app.
2. **Event-driven:** follow-ups and interviews are dates the user can't afford to miss. Push via email and a *subscribable* calendar feed (F5).
3. **Weekly:** a progress mirror (F6). This is what makes a job search feel manageable and is the strongest anti-churn lever during a long search.

**North-star metric:** *weekly active appliers*, i.e. users who create or advance at least one application in the week.
**Activation:** an exported application pack (or a tracked application) in session 1.
**Leading indicators:** median hours from posting to user application, and the follow-up completion rate.

### 2.2 The first 5 minutes

Goal: a **real, fresh, eligible role with a tailored, truthful resume exported** before minute 5. It must not depend on SerpAPI or Tavily quotas.

| Time | Step | Implementation notes |
|---|---|---|
| 0:00 | Sign up (email, later Google OAuth) | Existing auth |
| 0:20 | **Bring your evidence**: upload a resume, *or* paste LinkedIn profile text, *or* enter a GitHub username (any one) | Reuse `resume_router`, `linkedin_pdf_service`, `github_public_service`. Show the parsed profile as editable chips (skills, projects, education) so it feels built, not uploaded |
| 1:00 | **Three questions**: target role(s) as chips suggested from skills, preferred city/remote, graduation year/batch | Extend `CandidateProfile` with `graduation_year`, `degree`. Drop the ML classifier from this step |
| 1:30 | **"Fresh for you"**: 10 eligible roles from the pre-crawled index, posted in the last 7 days, ranked by fit. Each shows "matches 5/6 must-haves · posted 2 days ago · via Greenhouse" | Served from DB (F1), no live search call. The Fit Report is computed in a batch, deterministic and cheap |
| 2:30 | Pick one → **"Prepare application"** → tailored resume diff (accept all or per line) plus a drafted cover letter | Existing Studio flow, surfaced inline. Only one LLM call here |
| 4:00 | Download PDF → "Did you apply?" → **Track**. A follow-up date is auto-set. Offer "Add CareerPilot to my calendar" and "Send me new matches daily" | Application with `resume_version_id`. Follow-up rule (F5). Email opt-in |
| 5:00 | Today now shows: 9 more fresh roles, 1 follow-up scheduled, and the weekly review date | The loop has started |

If the index has nothing eligible for the user's role and city, say so honestly. Fall back to a live search (SerpAPI/Tavily) and offer "watch these companies".

---

## 3. New features (premium, differentiated)

Competitor baseline used below:
- **Teal:** resume builder, AI bullets/cover letters, tracker, Chrome extension.
- **Jobscan:** keyword match-rate scanner, LinkedIn optimizer.
- **Simplify:** autofill extension, curated new-grad lists (US-centric), tracker.
- **Huntr:** tracker, contacts, AI resume tailoring, extension.
- **LinkedIn:** jobs, "connections who work here", Premium insights.

None of these is India-fresher-specific. None enforces truthfulness. None ties claims to verifiable proof. None owns posting-history data.

### F1. Fresh Board: direct ATS ingestion with freshness, dedupe, eligibility and early alerts

- **User problem:** aggregated feeds are stale, reposted or scams. Freshers lose to people who applied in the first 48 hours. "0–2 years" hides batch-year, degree and bond constraints.
- **Unique vs. competitors:**
  - Simplify curates new-grad lists, but US-centric and with no fit against *your* evidence.
  - LinkedIn has stale reposts and no eligibility parsing.
  - CareerPilot would offer: (a) India and remote boards, (b) *first-seen / still-open / repost* history it records itself, (c) eligibility parsing (batch year, degree, CGPA cutoff, bond or service agreement), (d) per-company "watch" alerts within hours of posting.
- **Data sources (public, embed-intended endpoints; review each ToS and send a polite UA):**
  - Greenhouse Job Board API `boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true` (`updated_at`, plus `first_published` where present).
  - Lever Postings API `api.lever.co/v0/postings/{site}?mode=json` (`createdAt`).
  - Ashby `api.ashbyhq.com/posting-api/job-board/{board}?includeCompensation=true` (`publishedAt`, comp).
  - Workable widget `apply.workable.com/api/v1/widget/accounts/{slug}`.
  - SmartRecruiters `api.smartrecruiters.com/v1/companies/{id}/postings`.
  - Recruitee `{company}.recruitee.com/api/offers`.
  - schema.org `JobPosting` JSON-LD on company career pages, which most pages publish for Google Jobs.
  - Existing SerpAPI/Tavily as a *fallback discovery* source only.
- **Board registry growth (network effect):** whenever any user captures or pastes a Greenhouse/Lever/Ashby/Workable URL (F2), extract the board slug and add it to the registry (with admin review). The index grows with usage, which is a compounding moat.
- **Backend:**
  - Models:
    - `CompanyBoard(id, company, provider, slug, country_tags, active, last_crawled_at, last_status, etag)`
    - `JobPostingSnapshot(job_id, content_hash, seen_at)`
    - Extend `Job`: `provider`, `provider_job_id`, `canonical_key = sha1(provider:board:provider_job_id)`, `posted_at` (from provider, never `now()`), `first_seen_at`, `last_seen_at`, `closed_at`, `repost_of`, `eligibility` JSON (`batch_years`, `degrees`, `min_cgpa`, `bond_months`, `experience_range`), `requirements` JSON (LLM-extracted once per job, see cost note).
    - `CompanyWatch(user_id, company_board_id)`
  - Services:
    - `ats_feed_service` split into per-provider adapters.
    - `crawler_worker`: scheduled every 6h, with concurrency, ETag/If-Modified-Since, backoff, and per-host rate limits.
    - `dedupe_service`: canonical key first, then fuzzy (company + normalized title + location) to flag reposts.
    - `eligibility_parser`: regex first ("2025 batch", "B.E./B.Tech", "CGPA ≥ 7", "service agreement of 18 months"), LLM fallback.
  - When a job stops appearing, set `closed_at`. **Never** infer that an application was rejected.
  - Endpoints:
    - `GET /feed?since=&role=&city=&eligible_only=` (precomputed fit)
    - `POST /companies/{id}/watch`
    - `GET /companies/{id}/postings`
- **Frontend:**
  - "Fresh for you" on Today and Jobs, with badges: `posted 2d ago`, `first seen 6h ago`, `reposted 3×`, `closed`, `eligible: 2025 batch ✓`.
  - Watch-company toggle.
  - Company page with the posting list.
- **LLM and cost:** run requirement and eligibility extraction **once per job, globally, not per user**, cached by `content_hash`, with a Flash-tier model and structured output. With N users that's N× cheaper than per-user analysis. Per-user fit stays deterministic.
- **Effort:** L (adapters S each; worker, dedupe and eligibility M).
- **Depends on:** `ats_feed_service`, `job_discovery_service` (spam and fresher filters), `user_job_service`, `MatchResult`. Requires a scheduler or worker (Phase 1).
- **Decision: accept. Highest priority.**

### F2. Capture Anywhere: bookmarklet first, extension later

- **User problem:** roles are found on LinkedIn, WhatsApp groups and career pages. Copy-pasting JDs is friction.
- **Unique:**
  - Teal, Huntr and Simplify capture via extensions, but store raw text.
  - CareerPilot *resolves the canonical source*. If the URL is a Greenhouse/Lever/Ashby/Workable posting, it fetches the official JSON (real dates and full JD). Otherwise it reads the page's `JobPosting` JSON-LD. Only then does it fall back to the pasted text.
  - Capturing also grows the F1 registry.
- **Data:** the page URL. Server-side fetch of the canonical ATS JSON or JSON-LD. Respect robots and never fetch authenticated pages. LinkedIn job URLs fall back to user paste; don't scrape LinkedIn.
- **Backend:**
  - `POST /jobs/capture {url, selected_text?}` → `capture_service.resolve(url)`, in this order: provider URL patterns, JSON-LD parse, readability-style text extraction, then a "needs paste" response.
  - Creates a `Job` plus `UserJob(saved)` plus a Fit Report. Replaces the ad-hoc `/jobs/custom` path, which remains as manual entry.
- **Frontend:**
  - A bookmarklet that opens `app/capture?url=<encoded>` in a small popup (same-origin cookies, so no cross-site cookie problems).
  - The popup shows the parsed job, a fit summary, and Save/Track.
  - Later: an MV3 extension with the same endpoint, click-only and no background reading.
- **LLM:** none in the happy path. Reuses F1's per-job extraction.
- **Effort:** S (bookmarklet + resolver) / M (extension).
- **Decision: accept.** Reject the "confirmation tab sniffer" and form autofill for now: they need invasive permissions, carry ToS risk, and invite spam-apply behavior.

### F3. Proof Graph: every resume claim linked to verifiable evidence

- **User problem:** freshers lack brand names. Recruiters discount unverifiable claims. AI resume tools make this worse by inflating claims.
- **Unique:** no competitor models *claims* at all. Teal and Jobscan optimize keywords, and ChatGPT invents. CareerPilot already has TruthGuard (blocks unsupported additions). Proof Graph extends this from "didn't invent" to "can prove".
- **Data sources:**
  - **GitHub public REST:**
    - repos, languages, topics;
    - commits authored by the user (`/repos/{o}/{r}/commits?author=`);
    - file-tree checks (Dockerfile, tests, CI workflows);
    - contributor stats;
    - deployed homepage URL (HTTP 200 check).
  - **LeetCode** public GraphQL (existing `leetcode_service`).
  - **Certificates:** a URL to the issuer's verification page (Credly, Coursera, NPTEL, AWS), fetched and stored with a snapshot hash. A user-uploaded PDF is labeled "self-reported".
  - **Kaggle / Hugging Face** public profiles: optional, later.
- **Backend:**
  - Models:
    - `Claim(id, user_id, resume_id, text_span, line_no, kind[skill|project|metric|role|cert], normalized_value)`
    - `Evidence(id, user_id, source[github_repo|github_commits|leetcode|cert_url|deployed_url|manual], ref_url, fetched_at, snapshot_hash, facts JSON)`
    - `ClaimEvidence(claim_id, evidence_id, strength[verified|supported|self_reported], rationale)`
    - Reuse and replace `GitHubEvidence` and the `GrowthPriority.evidence_url` handling.
  - `claim_extractor`: a deterministic pass (skills via `SkillExtractor`, metrics via `MEASURE_PATTERN`, projects via section parse), with the LLM only for project-to-repo matching suggestions.
  - `evidence_linker`: ranks repos per claim (reuse `github_project_ranker`). The **user confirms** each link, as in the existing approval principle.
  - Endpoints:
    - `GET /proof` (graph)
    - `POST /proof/evidence` (add a source)
    - `POST /proof/links/{id}/confirm`
    - `POST /proof/refresh`
- **Frontend:**
  - "Profile & Proof" page: the resume rendered with a margin gutter where each claim gets a dot (green verified, blue supported, grey self-reported, amber unsupported). Click a dot to see the evidence card.
  - Coverage meter: "14 of 22 claims backed by evidence".
  - Feeds: tailoring (prefer verified claims), mock interview (F8), public portfolio (F10), Fit Report ("Docker: in resume, *verified* via repo X").
- **LLM and cost:** a one-time link suggestion per resume upload (one call), cached by `(resume_hash, repo_set_hash)`. Everything else is deterministic API facts.
- **Effort:** L (v1 with GitHub + LeetCode + cert URL is M).
- **Depends on:** `github_public_service`, `github_project_ranker`, `leetcode_service`, `truth_guard`/`find_unsupported_claims`, `growth_service._fetch_repo_meta`.
- **Decision: accept. Flagship differentiator.**

### F4. Application Pack: per-application tailored resume, cover letter and screening answers, frozen at submit

- **User problem:** each application needs a tailored resume, cover letter and answers. Users lose track of what they sent and can't prepare from it later.
- **Unique:**
  - Teal and Huntr generate content, but ungrounded.
  - CareerPilot's pack is (a) truth-guarded against the Proof Graph, (b) **frozen as an immutable snapshot** linked to the application, so prep and the weekly review know exactly what was sent, and (c) exportable as a single PDF or a ZIP (resume PDF/DOCX plus letter).
- **Data:** the user's resume version, Proof Graph, job requirements (F1), and optionally company facts (F9).
- **Backend:**
  - Model `ApplicationPack(id, application_id, resume_version_id, cover_letter, screening_answers JSON, outreach JSON, created_at, frozen_at, content_hash)`.
  - `pack_service.generate(application_id)`: one structured LLM call that returns the letter, answers to *the posting's actual questions* (user pastes them, or they are extracted from the JD) and an outreach note. Every sentence passes `find_unsupported_claims` plus Proof Graph checks, and unsupported sentences are rewritten or dropped.
  - Export via `ats_pdf_service` plus `docx_resume_service`.
  - Endpoints:
    - `POST /applications/{id}/pack`
    - `POST /applications/{id}/pack/freeze`
    - `GET /applications/{id}/pack.pdf`
    - `GET /applications/{id}/pack.zip`
  - Delete `cover_letter_service`'s fixed template.
- **Frontend:** a "Prepare application" step from any saved job:
  - Tabs: Resume diff | Cover letter (editable) | Screening answers | Outreach.
  - "Export & mark applied" sets the status to Applied, freezes the pack and schedules the follow-up.
- **LLM and cost:** 1 Flash call per pack, about 3–5k tokens. Cached until the inputs change. Free tier: 3 packs/month.
- **Effort:** M.
- **Depends on:** Studio versions, `ats_pdf_service`, `docx_resume_service`, `outreach_service`, F3 (works without it, but stronger with it).
- **Decision: accept.**

### F5. Follow-up Autopilot: real reminders by email and a subscribable calendar

- **User problem:** freshers don't follow up, and follow-ups measurably help. The tracker only works if users remember to open it.
- **Unique:**
  - Huntr and Teal have reminders inside their apps.
  - CareerPilot adds: (a) a **subscribable ICS feed** (`webcal://…/calendar/{secret}.ics`) so deadlines, follow-ups and interviews live in the user's own Google or Outlook calendar and update automatically, (b) rule-based scheduling tied to stage changes, and (c) drafted follow-ups grounded in the frozen pack.
  - It **never sends on the user's behalf**. Actions are copy, `mailto:` or open LinkedIn.
- **Data:** the user's own applications.
- **Backend:**
  - `ReminderRule` (defaults: Applied +7 business days → follow-up 1. +14 → follow-up 2 or "mark stale". Interview scheduled → thank-you within 24h of interview time. Assessment deadline → T-24h).
  - `Notification(user_id, kind, due_at, channel[email|in_app], sent_at, application_id)`.
  - A scheduler sends a daily email digest via Resend, SES or SMTP (one email per day maximum, user-controlled).
  - Endpoints:
    - `GET /calendar/{token}.ics` (token rotatable, no PII in the URL path)
    - `POST /calendar/token/rotate`
    - `GET/PUT /notifications/preferences`
  - Reuse `application_schedule()` and `application-calendar.js` logic server-side.
- **Frontend:**
  - Today queue items with "Draft follow-up" → modal with an editable draft and Copy / Open email.
  - A "Subscribe in Google Calendar" button on Applications.
  - Notification settings.
- **LLM:** template by default. An optional LLM personalization uses the frozen pack (1 small call, Pro only).
- **Effort:** M.
- **Depends on:** `today_service`, `Application.follow_up_at/deadline/timeline`, a worker (Phase 1).
- **Decision: accept. Core loop.**

### F6. Weekly Career Review: digest plus funnel attribution

- **User problem:** job searches feel like a void. Users can't tell whether a resume version, role type or source is working, so they keep doing what fails.
- **Unique:**
  - No consumer tool does attribution: response rate by **resume version × source × role family × days-to-apply**.
  - CareerPilot can, because it owns the pack snapshot (F4), posting dates (F1) and status events.
  - Honest small-sample labeling: "3 of 11, too few to conclude".
- **Data:** application events (convert the `timeline` JSON into an `ApplicationEvent` table, as audit doc §19.3 suggests), packs, and jobs.
- **Backend:**
  - `ApplicationEvent(application_id, type, occurred_at, source[user|email_forward|inferred], evidence)`. Status is a projection of these events.
  - `review_service.weekly(user_id)`: deterministic aggregates plus the top 3 next-week priorities (reusing the Today ranking).
  - Stored as `WeeklyReview(user_id, week, payload)` so trend lines work.
  - Endpoint `GET /reviews/weekly?week=`. Emailed on Sunday.
- **Frontend:** a "Week in review" page with a funnel, a "what's working" table, stale applications to close or follow up, market gap (from F7), and streaks (applications per week, not vanity).
- **LLM:** optional 1-paragraph summary (1 small call per user per week, Pro). The numbers stay deterministic.
- **Effort:** S/M.
- **Depends on:** tracker, F4 for attribution, F5 for email.
- **Decision: accept. Core loop.**

### F7. Gap → Proof Sprints with "unlock count" (Growth, reborn)

- **User problem:** "learn Docker" advice is generic. Students don't know which gap matters most *for the roles they want* or whether closing it changes anything.
- **Unique:**
  - Gaps are computed from the **market the user is targeting** (F1 index: the share of fresh, eligible roles matching their target role that require skill X), not from the handful of JDs they tailored to.
  - Each sprint ends in *verified proof* (F3), and the product then **re-scores the feed and tells them how many more roles they now clear**: "Docker proof verified → 14 more roles now pass all must-haves."
  - No competitor closes this loop.
- **Data:** F1 requirements and F3 evidence. The existing blueprint DB is expanded. LLM-drafted blueprints are human-reviewed and cached per skill globally.
- **Backend:**
  - `market_gap_service(user)`: aggregate `requirements` over eligible jobs in the last 30 days for the target roles, minus the user's verified skills.
  - `GrowthPriority` gains `market_share`, `unlock_count_before/after`, `evidence_id`.
  - Completion = a verified `Evidence` (repo checks via the existing verifier), not a checkbox.
  - Endpoints: `GET /growth/market-gaps`, `POST /growth/sprints`, `POST /growth/sprints/{id}/verify`.
- **Frontend:** in "Profile & Proof", show the top 3 gaps with their market share, a sprint card (outcome, file-tree requirements, test criteria, due date), a "Verify my repo" action, and an unlock animation listing the newly eligible roles.
- **LLM:** blueprint generation per skill is a one-time global cost. Verification is deterministic GitHub API.
- **Effort:** M.
- **Depends on:** `growth_service`, `growth_blueprint_database`, F1, F3.
- **Decision: accept.**

### F8. Defend-Your-Resume Mock Interview (JD + claims grounded, rubric-scored)

- **User problem:** freshers get grilled on resume claims they can't defend, and generic question banks don't match the job.
- **Unique:**
  - Generic mock-interview tools ask generic questions.
  - Here, questions are generated from **this JD's requirements × this user's frozen pack claims × Proof Graph evidence**, and answers are scored on a **published rubric**:
    - STAR completeness;
    - specificity (concrete nouns and numbers);
    - **consistency with your own evidence** (flags "you said you used Kafka; your repo shows Redis queues");
    - technical correctness, judged by the LLM with a reference outline.
  - The scores are rubric-derived, never fabricated (the audit doc's §3.7 problem).
- **Data:** the frozen pack (F4), Proof Graph (F3) and job requirements (F1).
- **Backend:**
  - Models:
    - `PracticeSession(id, application_id, questions JSON, rubric_version)`
    - `PracticeAnswer(session_id, q_idx, answer_text, scores JSON, evidence_conflicts JSON, feedback)`
  - `practice_service`: 1 generation call per session (6–8 questions with reference outlines), then 1 evaluation call per answer (structured JSON scores per rubric dimension, with quoted spans).
  - Endpoints: `POST /applications/{id}/practice`, `POST /practice/{id}/answers`, `GET /practice/{id}`.
  - Auto-offered when an application moves to Interview or Assessment (F5 trigger).
- **Frontend:** a focused practice room: one question at a time, text answer (voice later), rubric breakdown with highlighted spans, "retry" to see improvement, and a session history per application. This replaces the Stress Test drawer.
- **LLM and cost:**
  - About 9 Flash calls per session (~15–25k tokens total).
  - Free: 1 session/month. Pro: 15/month.
  - Hard caps on answer length.
  - Cache sessions per `(pack_hash, jd_hash)`.
- **Effort:** M/L (text-only M, voice later L).
- **Depends on:** F4 (strongly), F3 (for consistency checks). Replaces `interview_stress_test_service`.
- **Decision: accept (text-first). Defer voice.**

### F9. Company Brief with hiring velocity

- **User problem:** freshers walk into interviews knowing nothing about the company. Glassdoor-style data is anecdotal and often scraped illegally.
- **Unique:** the brief is built from **attributable, first-party public sources plus CareerPilot's own posting history**:
  - "This company posted 14 engineering roles in 90 days, 3 fresher-eligible. Typical stack across postings: Go, PostgreSQL, Kubernetes. Median posting stays open 21 days."
  - Hiring velocity and posting longevity are proprietary data no competitor shows.
  - Every fact has a source link and a retrieval date. Unknowns are labeled unknown.
- **Data:**
  - F1 posting history.
  - GitHub org public repos and languages (real stack).
  - The company's engineering blog RSS (if the URL is known).
  - Tavily search with citations (existing key) for recent news, max 5 cited snippets.
  - Pay ranges **only from posting-provided compensation fields** (Ashby `includeCompensation`, Greenhouse pay-transparency fields). Never scraped salary aggregators.
- **Backend:**
  - `CompanyResearchSnapshot(company_board_id, facts JSON with source+fetched_at, generated_at, ttl)`, shared across users (global cache, 7-day TTL).
  - `company_brief_service`.
  - Endpoint `GET /companies/{id}/brief`.
- **Frontend:** a Brief tab on job detail and in the application drawer, with "questions to ask your interviewer" generated from the brief and the JD.
- **LLM:** 1 summarization call per company per week, globally. Very cheap at scale.
- **Effort:** M.
- **Depends on:** F1, Tavily integration.
- **Decision: accept (Phase 3).**

### F10. Warm Paths: referral finder from the user's own LinkedIn export

- **User problem:** referrals are the highest-converting channel in India, but freshers don't know who they know at a company.
- **Unique:**
  - LinkedIn shows "connections at company" only on LinkedIn-hosted jobs.
  - CareerPilot maps the user's **own** connections export against *every* tracked job (Greenhouse, Lever, captured career pages). It also optionally maps an alumni list the user provides (e.g. a college placement-cell CSV).
  - It generates referral-request drafts grounded in the pack (never sent automatically).
- **Data:** the LinkedIn data export `Connections.csv` (First/Last name, URL, Company, Position, Connected On), uploaded by the user. It is processed only for that user, with deletion on request. No scraping and no LinkedIn API.
- **Backend:**
  - `Contact(user_id, name, profile_url, company_normalized, position, connected_on, source)`.
  - `company_normalizer`: alias table plus fuzzy match.
  - `warm_path_service.for_job(job_id)`, ranked by role relevance (engineer > recruiter > other) and recency.
  - Endpoints: `POST /contacts/import`, `GET /jobs/{id}/warm-paths`, `DELETE /contacts`.
- **Frontend:** a "You know 3 people at Acme" chip on job cards and the drawer. A referral-ask draft modal (reuses outreach). Contacts are logged to the application timeline.
- **LLM:** template plus optional personalization (1 small call).
- **Effort:** S/M.
- **Decision: accept.** Be clear in the UI about the data source. Store only the CSV columns needed.

### Smaller accepted items

| Item | Decision | Notes | Effort |
|---|---|---|---|
| **Offer Desk: CTC decoder + negotiation brief** | Accept (Phase 3) | Very India-specific value: split a CTC into fixed, variable, joining bonus, retention, ESOP, employer PF and gratuity to get estimated monthly in-hand. Flag bond or service-agreement clauses and notice periods. Compare 2–3 offers side by side. The negotiation brief comes from the *user's* competing offers and posting comp ranges only (no scraped market data). Deterministic calculator plus 1 LLM call for the script | S/M |
| **Public Proof Portfolio** (`/p/{handle}`) | Accept (Phase 3, after F3) | Shareable page of projects with *evidence-linked* claims (badge text: "evidence linked", not "verified hire-ready"). Opt-in per claim, noindex by default. Viral loop, as recruiters see the CareerPilot footer | M |
| **Command palette** (⌘K) | Accept (Phase 2, polish) | Jump to job, application or action. "Capture URL", "New pack". Not a differentiator, but makes the product feel premium for power users | S |

### Rejected or deferred ideas

| Idea | Decision | Reason |
|---|---|---|
| Generic AI career chatbot | Reject | Commodity. ChatGPT is free. Dilutes the truth-guard positioning |
| Auto-apply / form autofill bots | Reject | Platform ToS risk, spam-apply culture, quality harms the user. Revisit only "autofill my own profile fields on click" in the extension, much later |
| Confirmation-tab sniffer | Reject | Needs broad browsing permissions. Feels like surveillance |
| Gmail/Outlook inbox sync | Defer (post-revenue) | Gmail restricted scopes require OAuth verification and a security assessment. Start with a **forwarding address** (`apps+token@…`) in Phase 3 if demand is shown |
| Salary benchmarks (levels.fyi/Glassdoor-style) | Reject scraping | Licensing and legal risk. Use only posting-provided comp ranges plus user-provided offers |
| Voice mock interviews | Defer | Text-first F8 proves value at a fraction of the cost and complexity |
| Recruiter/employer product (audit doc "Interview OS") | Reject for now | Two-sided focus before one-sided PMF is fatal. Already superseded by the 2026-08-09 decision |
| ML career-track classifier | Hide | Research-grade (README admits leakage). Ask the user instead |
| LeetCode counts as resume bullets | Cut | Weak signal on a resume. Keep only as evidence in F3 |

---

## 4. Prioritized roadmap

### Phase 1: Foundation / de-mock. "Everything that exists is real or removed" (about 3–4 weeks)

Exit criterion: every visible feature has an authenticated endpoint, persisted data, and an honest label. No arbitrary numbers. No unauthenticated compute endpoints. First value doesn't depend on paid search quotas for users in seeded roles.

| # | Item | Effort |
|---|---|---|
| 1.1 | Add `get_current_user` to `/resume-studio/score-live`, `/enhance-bullet`, `/export-pdf-direct`, `/application-pack`, then delete the cut ones (score-live, enhance-bullet, export-pdf-direct). Move the Gemini key to the `x-goog-api-key` header | S |
| 1.2 | **Fit Report consolidation:** one service and one persisted `MatchResult` (versioned), used by job detail, Studio and the application drawer. Remove evidence-review and autopsy-pre-mortem endpoints. Rename "ATS score/grade" to "Resume checks" | M |
| 1.3 | Job Reality: keep the red-flag checklist and remove `role_health_score` and `ghost_job_risk` until F1 posting-history signals exist | S |
| 1.4 | Fix `ats_feed_service`: provider-supplied `posted_at`, stable `sha1` IDs, re-validate board/provider pairs, concurrent fetch with an overall timeout, log failures instead of swallowing them, and add India/remote-relevant boards | S |
| 1.5 | Scheduler/worker skeleton (one worker process with a Postgres-backed job table or APScheduler; Redis optional). The first job is crawling the ATS feed into the DB every 6h, so `/discovery/search` reads the index first and live APIs second | M |
| 1.6 | Application pack honesty: until F4 ships, label the cover letter as "Starter template" and screening "answers" as "How to answer". Never present them as generated | S |
| 1.7 | GitHub consolidation: one public-username path. `/connectors/github` results persist as evidence. Growth `verify-repo` writes to the same store. The GitHub App/MCP flow becomes optional or advanced (hidden by default) | M |
| 1.8 | Connectors: persist LeetCode and GitHub summaries to the profile, or remove them from Settings. Drop the LinkedIn URL "connector". Keep LinkedIn text import as an onboarding path | S |
| 1.9 | Hide the career-track classifier. Add `graduation_year`, `degree` and target roles to `CandidateProfile` | S |
| 1.10 | Stress Test → relabel "Practice topics" (honest) until F8 | S |
| 1.11 | Onboarding wizard v1 (evidence → 3 questions → first matches from the index → first tailored version) per §2.2 | M |
| 1.12 | Docs: create `docs/PRODUCT.md` (this strategy plus the 2026-08-09 design) and move superseded specs and plans to `docs/archive/` | S |
| 1.13 | Convert application `timeline` JSON to an `ApplicationEvent` table with status as a projection. The foundation for F5 and F6 | M |

### Phase 2: Core loop. Find → apply → follow through → review (about 5–7 weeks)

| # | Item | Effort |
|---|---|---|
| 2.1 | **F1 Fresh Board:** provider adapters (Greenhouse, Lever, Ashby, Workable, SmartRecruiters, JSON-LD), board registry, dedupe/repost detection, first/last-seen and closed tracking, eligibility parser, per-job global requirement extraction, `GET /feed` ranked by fit, company watch | L |
| 2.2 | **F2 Capture:** `POST /jobs/capture` resolver plus bookmarklet popup, which also feeds the board registry | S |
| 2.3 | **F4 Application Pack:** truth-guarded LLM letter, real screening answers, outreach, freeze on Applied, PDF/ZIP export | M |
| 2.4 | **F5 Follow-up Autopilot:** reminder rules, daily email digest, subscribable ICS feed, follow-up drafts | M |
| 2.5 | **F6 Weekly Review:** deterministic funnel and attribution, Sunday email | S/M |
| 2.6 | Today queue v2: up to 3 ranked items from real records (fresh matches, due follow-ups, prep) instead of a single action | S |
| 2.7 | **F3 Proof Graph v1:** claims extraction, GitHub + LeetCode + cert-URL evidence, user-confirmed links, gutter UI | M |
| 2.8 | **F7 Gap → Proof sprints** with market share and unlock count (needs 2.1 + 2.7) | M |
| 2.9 | Command palette | S |
| 2.10 | Nav: Today · Jobs · Applications · Profile & Proof (absorbs Growth) · Settings | S |

### Phase 3: Premium differentiators and monetization (about 6–8 weeks)

| # | Item | Effort |
|---|---|---|
| 3.1 | **F8 Defend-Your-Resume mock interview** (text, rubric, evidence-consistency checks), auto-offered on Interview status | M/L |
| 3.2 | **F10 Warm Paths** (Connections.csv import, company mapping, referral drafts) | S/M |
| 3.3 | **F9 Company Brief** with hiring velocity and cited sources | M |
| 3.4 | **Offer Desk** (CTC decoder, bond flags, offer comparison, negotiation brief) | S/M |
| 3.5 | **Public Proof Portfolio** | M |
| 3.6 | Proof Graph v2 (Kaggle, Hugging Face, deployed-URL checks, evidence refresh) | M |
| 3.7 | Billing: Razorpay (India) plus Stripe (global), plan entitlements, usage meter for LLM features | M |
| 3.8 | MV3 extension (capture + fit side panel, click-only) | M |
| 3.9 | Forwarding inbox for application emails (parse confirmations and interview invites → *suggested* events the user confirms) | M |

---

## 5. Monetization sketch

Job search is **episodic and seasonal** (placement season, the post-graduation scramble). Monthly subscriptions churn as soon as the user gets a job, which is the success case. Price for the episode.

| | **Free** | **Pro: "Season Pass"** (e.g. ₹299/mo or ₹799 per 3 months; ~$9/mo international) |
|---|---|---|
| Fresh Board | Browse the feed, 7-day window, daily refresh | Full history, **watch-company alerts within hours**, eligibility filters |
| Fit Report + resume checks | Unlimited (deterministic, near-zero cost) | Same |
| Tracker, Today, ICS download | Unlimited | **Subscribable calendar feed, email reminders, follow-up drafts** |
| Application Pack (LLM) | 3/month | Unlimited (fair use ~100/month) |
| Proof Graph | GitHub + LeetCode evidence | + certificates, public portfolio with custom handle |
| Weekly Review | In-app funnel | + attribution by resume version and source, emailed, LLM summary |
| Mock interview | 1 session/month | 15 sessions/month |
| Company Brief, Warm Paths, Offer Desk | Not included | Included |

How pricing shapes the features:
- Keep everything **deterministic free and generous**, because that's the trust and habit layer.
- Charge for **speed (alerts), automation (reminders, feeds), and LLM-heavy generation**.
- Never charge per passive sync or view.
- Campus deals (placement cells buying seats) are a later B2B2C channel, enabled by F10 alumni CSVs and the portfolio.

**LLM cost guardrails (all features):**
- Flash-tier model by default.
- Structured JSON output.
- Cache by content hash (`resume_version_hash`, `jd_hash`, `pack_hash`).
- **Per-job and per-company extraction computed once globally, not per user.**
- Deterministic checks first, with the LLM only for generation.
- Per-user daily caps enforced server-side.
- A `task_runs` table recording tokens per feature for cost dashboards.

Rough unit cost for a heavy Pro user is about 40 packs, 10 mock sessions and weekly summaries per month. At Flash-tier pricing that should stay well under ₹40/month. Validate it with the `task_runs` metering before fixing prices.

---

## 6. Risks and open questions for the council

1. **Index coverage in India.** Many Indian startups use Lever, Greenhouse, Ashby or Workable, but many large employers use Workday, SuccessFactors or in-house portals with no public JSON. JSON-LD capture (F2) and user captures cover part of this. Measure "% of user-tracked applications whose source is in the index" as a coverage KPI.
2. **Provider ToS.** Job-board APIs are published for embedding and job distribution. Confirm each provider's terms, attribute the source, link out to apply, and honor rate limits and robots. Keep a kill switch per provider.
3. **The skill vocabulary is the bottleneck for matching quality.** Per-job LLM requirement extraction (F1) should replace or augment the 150-term `SKILL_VOCAB` for requirements. Keep deterministic matching on normalized skills.
4. **Strategy thrash.** Five competing direction documents in four months. The council should ratify one product document and a "no new hero feature until the Phase 2 loop metrics move" rule.
