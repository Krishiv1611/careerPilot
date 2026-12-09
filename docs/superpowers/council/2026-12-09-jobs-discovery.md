# Council Review: Job Discovery, Search, Matching, Saved Jobs, Job Reality Audit

Date: 2026-12-09. Reviewed the working tree as it is, including uncommitted WIP. No source files were modified.

Method: read every router, service, model and page in this slice. Then ran the real public ATS endpoints and the app's own normalisers against live Greenhouse and Ashby payloads (912 Greenhouse postings from Airbnb, GitLab, Reddit and Canonical, plus Linear on Ashby). This was to measure the filters on real data instead of fixtures. SerpAPI and Tavily were **not** called live, so the user's paid quota was left alone. Findings for those two come from reading the code plus offline normaliser runs on realistic titles and URLs.

---

## 1. Summary verdict table

| Feature | Verdict | Keep/Fix/Cut | Files |
|---|---|---|---|
| Job search (`POST /discovery/search`) | PARTIAL: real providers, but the results are badly polluted (see the ATS, Tavily and filter rows) | FIX | `routers/discovery_router.py`, `services/job_discovery_service.py`, `agents/job_discovery_agent.py` |
| Direct employer ATS feed (Greenhouse/Lever/Ashby) | BROKEN in practice. It makes real API calls, but 4 of 10 boards 404, Greenhouse text is entity-escaped HTML, the query filter matches almost everything, and several fields are made up | FIX (this should become the core data source) | `services/ats_feed_service.py` |
| SerpAPI Google Jobs | PARTIAL: real, needs a key; the query is polluted, salary and posted date are thrown away, and Indeed apply links are dropped | FIX | `job_discovery_service.py:479-575` |
| Tavily web search | PARTIAL/poor: snippets are stored as descriptions, the "company" is often the job board name, and location is hardcoded | CUT (or demote to "web leads") | `job_discovery_service.py:359-387, 506-535, 578-585` |
| Fresher/seniority filter | HEURISTIC. Reasonably honest, but every job that survives is labelled "Entry level" | FIX | `job_discovery_service.py:152-356` |
| Spam/training-program filter | HEURISTIC and BROKEN on real data: it ignores negation and drops 100% of Airbnb postings | FIX | `job_discovery_service.py:95-137` |
| De-duplication | PARTIAL: URL-only. It strips query strings, so different jobs can merge, and the same job on two providers never merges | FIX | `job_discovery_service.py:390-412, 588-594`, `discovery_router.py:267-312` |
| Job feed (`GET /jobs/all`) | REAL. It recomputes the reality audit on every request, which costs about 39 ms of CPU per job | KEEP (fix perf) | `routers/job_router.py:89-104, 195-224` |
| Saved jobs (save/unsave/dismiss, `GET /jobs/saved`) | REAL, with ownership checks and a 409 guard on tracked applications | KEEP | `job_router.py:107-171`, `services/user_job_service.py`, `frontend/src/app/job-workspace.js` |
| Add a job manually (`POST /jobs/custom`) | REAL: validated, auto-saves, auto-matches | KEEP | `job_router.py:24-86` |
| Posting checklist (job reality audit) | HEURISTIC. The UI frames it honestly ("Details to clarify"), but the backend still computes and ships `role_health_score`, `health_verdict` and `ghost_job_risk` from regexes with large false-positive rates | FIX | `services/job_reality_service.py`, `SearchJobs.jsx:56-90` |
| Explainable resume match (`POST /matches/analyze`) | HEURISTIC (keyword-set overlap), honestly labelled "Detected requirement coverage". PARTIAL: the evidence lines are never shown and saved matches are never reloaded | FIX | `routers/match_router.py`, `services/matching_service.py`, `SearchJobs.jsx:92-152` |
| "ATS score" written to Application on match | HEURISTIC-DRESSED-AS-AI: a home-grown rubric presented as an "ATS score" | FIX (rename it or stop writing it) | `match_router.py:58-63`, `services/ats_scorer_service.py:33` |
| `GET /matches/job/{job_id}` | DEAD: the frontend never calls it | FIX (wire it up) | `match_router.py:70-82` |
| `GET /jobs/{job_id}` | DEAD from the frontend, and the GET has a side effect (it creates a UserJob row) | CUT or make read-only | `job_router.py:174-192` |
| "Job discovery agent" (LangGraph) | DEAD weight: a one-node graph that passes straight through to `run_job_search`, with no model call | CUT (call the service directly) | `agents/career_supervisor.py`, `agents/job_discovery_agent.py` |
| `posted_date`, `salary_range`, `skills` on Job | DEAD columns: always null or `[]` from every provider | FIX (populate) | `models/job_model.py`, every normaliser |
| Career-track classifier | REAL ML (TF-IDF + GBC, checksum-verified pickle), but trained on a 25-category Kaggle set and overconfident: a FastAPI+React resume came back "Data Science" at 0.998. Not used by discovery or matching | KEEP (out of search path) | `services/career_track_classifier.py`, `routers/resume_router.py:66-79` |
| "Application Pack" button on job cards | Cross-slice: a template cover letter behind an **unauthenticated** endpoint | FIX (owner: resume-studio slice) | `resume_studio_router.py:119-127`, `Applications.jsx:1274` |

---

## 2. Detailed findings

### 2.1 Direct ATS feed (`services/ats_feed_service.py`): the most valuable piece, and currently the most broken

**a) 40% of the curated board list returns 404, and the errors are swallowed.** `CURATED_PUBLIC_ATS_COMPANIES` (`ats_feed_service.py:11-14`) maps Stripe, Figma, Postman and Cloudflare to **Lever**. Live check today:
- `api.lever.co/v0/postings/{stripe,figma,postman,cloudflare}` returns **404** for all four.
- `boards-api.greenhouse.io/v1/boards/{stripe,figma,cloudflare}/jobs` returns **200**. Those three companies use Greenhouse.

`_fetch_json_endpoint` (`:24-33`) catches every exception and returns `None`, so nobody learns that the feed is dead: no log, no warning.

**b) Greenhouse descriptions are HTML-entity-escaped, and the tag stripper does nothing to them.** With `?content=true`, Greenhouse returns `content` as `&lt;div class=&quot;content-intro&quot;&gt;&lt;p&gt;…`. The code at `:62` (`re.sub(r"<[^>]+>", " ", content)`) finds no `<` characters, so the stored and displayed description is raw escaped markup. Confirmed live: every GitLab result's description starts with `'&lt;div class=&quot;content-intro&quot;&gt;&lt;p&gt;GitLab is the inte…'`. `SearchJobs.jsx:427` then renders that text with `whitespace-pre-wrap`. The same problem affects requirement-section parsing in `matching_service._extract_must_have_skills`, which needs newlines and never gets them.

**c) The keyword filter uses the decorated web query, so it matches nearly everything.** `run_job_search` passes `build_search_query(...)` to every provider (`job_discovery_service.py:443-449`). That string has `"fresher graduate entry level -course -courses …"` appended (`:39-40`). `fetch_direct_ats_jobs` splits it into keywords (`ats_feed_service.py:104`) and keeps any posting that contains **any** of them (`:140`), so `"level"`, `"entry"`, `"graduate"` and `"india"` all qualify. A live run of `search_direct_ats` for **"python developer / India / full-time"** took 7.8 s and returned 10 jobs. All 10 were GitLab. They included "Business Development Representative, Remote North America" and two Ruby backend roles. None were in India. Location is never used to filter.

**d) Sequential fetching plus a greedy `limit` means one company dominates.** The boards are fetched one after another, each with a 4 s timeout (`:30`). The first board that yields 10 survivors fills `limit=10` (`:142-145`), so the user sees a single employer. Each search also re-downloads 2–3.6 MB per Greenhouse board with `content=true`.

**e) Made-up metadata (zero-mock violation):**
- `posted_at = datetime.now()` (`:95`) for every posting. The real fields exist: Lever `createdAt`, Greenhouse `first_published` / `updated_at`, Ashby `publishedAt`. One Linear posting in the live Ashby payload was published in **2021**.
- Ashby location reads `raw_posting.get("locationName")` (`:68`). That field does not exist; the payload has `location`, `isRemote` and `workplaceType`. As a result **every Ashby job is labelled "Remote"**.
- Greenhouse `employment_type = "Full-time"` is hardcoded (`:59`), so internships show as full-time. Lever falls back to "Full-time" and "Remote". Ashby passes through the raw enum `"FullTime"`.
- `"id": f"ats-…-{abs(hash(job_url)) % 10000000}"` (`:88`) is unstable across processes because of Python hash randomisation. It is also never used, since the router assigns a uuid4.

**f) `verification_status: "verified_ats"`** is shown as "Employer job board" (`SearchJobs.jsx:43`). That claim is fair for these sources. However, `search_direct_ats` sets `fetched_at` to the provider's fake `posted_at`, which is effectively now.

### 2.2 Spam/training filter: drops legitimate employers wholesale
`SPAM_TRAINING_PATTERNS[2]` (`job_discovery_service.py:99`, `\bpay\s+(?:a\s+)?…(?:fee|amount|…)`) ignores negation. Airbnb's anti-fraud footer says "We'll also never ask you to **pay a fee**, send money…". Across 912 live Greenhouse postings the filter flagged **186, which is every Airbnb posting (186 of 186)**, and this one pattern accounted for all of them. The filter runs twice: in `normalize_ats_posting` (`ats_feed_service.py:84`) and in `run_job_search` (`:466`). An anti-scam notice therefore removes an employer from results entirely. Verified employer ATS boards are not where training scams live, so this filter should not gate them at all.

### 2.3 Fresher filter: permissive, then mislabels
`is_fresher_job` (`:309-356`) rejects only senior titles and explicit year counts of 3 or more. Live results:
- GitLab: 87 of 232 pass. Survivors include "Business Development Representative" (×5), "Candidate Experience Specialist, Contractor" and mid-level "Backend Engineer" roles.
- Reddit: 3 of 175. Airbnb: 17 of 186, before the spam filter removes all of them.

Every provider then hardcodes `"experience_level": "Entry level"` (`:379, 427, 555`). That is a made-up claim. Fix: store the years that were actually detected (for example "asks for 0–2 yrs" or "no experience requirement stated"), and add role-family filtering (engineering vs. sales) based on the query.

### 2.4 Tavily: low-value data
- The company comes from splitting the page title (`_split_title_and_company`, `:578-585`). Offline runs on realistic titles gave:
  - LinkedIn "Acme hiring Python Developer in Bengaluru… | LinkedIn" → company **"LinkedIn"**
  - Internshala "… at Acme - Internshala" → company **"Internshala"**
  - Naukri → company **"Acme Pvt Ltd - 0 to 2 years - Naukri.com"**
- `location` is hardcoded to `"Not specified"` (`:377`). Because it is a string rather than null, the UI prints "Not specified" as if it were a real location.
- `description` is the search snippet. It is usually under 35 words, so the reality audit marks every Tavily result as **High ghost risk** (`job_reality_service.py:79-86`), and the match runs against a snippet.
- `TRUSTED_JOB_DOMAINS` includes `boards.greenhouse.io` but not `job-boards.greenhouse.io`, which is the host Greenhouse now uses for `absolute_url`.

### 2.5 SerpAPI Google Jobs
- The query sent to `google_jobs` includes `"fresher graduate entry level -course -courses -training …"` (`:39-40`). Web-search operators and filler words make Google Jobs results worse. Location is folded into `q` instead of being sent as SerpAPI's `location`/`gl` parameters.
- Real data is discarded: `detected_extensions.posted_at`, `detected_extensions.salary`, and the `job_highlights` qualifications and benefits. `salary_range` is always `None` (`:558`).
- The URL is `apply_options[0]` (`:567-570`). If that link goes to Indeed (`/viewjob?jk=`), `is_job_page` rejects it (verified: `is_job_page('https://in.indeed.com/viewjob?jk=abc', …) == False`) and the whole result is lost, even when another apply option points at the employer's ATS. The code should pick the first apply option whose host is an ATS or the employer.
- Only the first page is fetched, with no `next_page_token`.

### 2.6 De-duplication and persistence
- `_canonical_url` (`:588-594`) drops the query string and fragment. Different jobs that differ only in query parameters therefore collapse into one: LinkedIn `/jobs/search/?currentJobId=…` passes `is_job_page` because the path contains `/jobs/` and canonicalises to `https://www.linkedin.com/jobs/search`, and Google share links reduce to `https://www.google.com/search`.
- Cross-provider duplicates never merge. A Google Jobs apply URL and the Greenhouse `absolute_url` for the same posting differ, and the title|company fallback only applies when the URL is missing (`:396-397`).
- `_save_jobs` (`discovery_router.py:270-289`) looks up `Job` by exact URL, and `Job.url` has no index and no unique constraint, giving an N+1 pattern and a race that can create duplicates. Because `Job` rows are **shared across users**, an existing row's `description`, `title` and `source` are overwritten by whichever provider snippet came last. One user's Tavily snippet can replace the full ATS description another user is reading.
- `fetched_at` is refreshed on every re-discovery (`:285`). The 30-day visibility window (`user_job_service.should_show_user_job`) is therefore really "last time someone searched for it". There is no detection of postings that have closed.

### 2.7 Job reality audit (`services/job_reality_service.py`)
The WIP diff rewrote the flag text into neutral "ask about X" wording, and the UI no longer shows a score. Good direction. Remaining problems:
- **False positives on real postings.** "agency" or "confidential" anywhere, which includes standard EEO and recruiter boilerplate such as "we do not accept agency resumes" or "confidential information", sets ghost risk to **High** and costs 25 points. That fired on **69 of 593** live GitLab, Airbnb and Reddit postings, more than any other flag. "Lead generation / business development" is flagged as a "disguised role" even when the job really is a BDR role (10 hits).
- **Hidden fields that sound like facts.** `role_health_score`, `health_verdict` ("High Quality" / "High-Risk Post") and `ghost_job_risk` are computed from regexes and returned in every job payload (`:105-112`). Nothing in the slice renders them now, but they are one UI change away from being shown as authoritative. "Ghost job" is a factual claim that regexes cannot support.
- **Performance.** One audit took about 39 ms on real descriptions (100 audits in 3.87 s), mostly from about 200 regex scans in `SkillExtractor`. `_job_response` runs it for **every job on every list, save, unsave and dismiss response** (`job_router.py:195-202`, `discovery_router.py:315-320`). A workspace with 200 jobs costs about 8 s of CPU per `GET /jobs/all`.

### 2.8 Matching (`services/matching_service.py`, `routers/match_router.py`)
- The heuristic is honestly labelled in the UI ("Detected requirement coverage", "No blockers detected" / "Review possible gaps"). Good.
- **Skill vocabulary false positives.** `SKILL_VOCAB` contains `c`, `r` and `go`. Running `SkillExtractor().extract_skills("We are a Series C company with an R&D team. Go to market plan…")` returns `['c', 'go', 'r']`. These count as job requirements, then show up as "Gap: c" chips and lower coverage.
- **Must-have detection fails on ATS text.** `_extract_must_have_skills` looks for a section header followed by a newline. Greenhouse and Ashby text is flattened by tag stripping, so must-haves are only found through the inline `required` pattern. On a live GitLab "Associate Backend Engineer" posting, `must_have_skills == []`.
- **Evidence is computed but hidden.** `evidence_map` (the resume lines proving each skill) is returned, but the UI only shows chips labelled "Evidence: python" with no lines (`SearchJobs.jsx:127-134`).
- **Saved matches are never reloaded.** `GET /matches/job/{id}` exists, but `api.js` has no wrapper for it. `matchesByJob` is component state, so every reload loses the result. Each click on "Check my match" inserts a new `MatchResult` row.
- **The "ATS score" is a home-grown rubric.** `analyze_match` copies `ats_score`, a rubric score from `ats_scorer_service`, onto `Application.ats_score` (`match_router.py:58-63`). Real ATSs do not score resumes like this. Rename it ("resume checklist score") or stop writing it.

### 2.9 Routing, auth, env
- **Auth:** every `/jobs`, `/discovery` and `/matches` route depends on `get_current_user`. Ownership is enforced through `find_user_job` and filters on `user_id`. `GET /jobs/{id}` and the save/dismiss helpers call `_get_user_job`, which **adopts any non-manual job by id into the caller's workspace** (`job_router.py:184-192`). The ids are uuid4 and the data is public postings, so the risk is low, but a GET with a write is wrong.
- **Unauthenticated endpoint reachable from this page:** `POST /resume-studio/application-pack` has no `current_user` dependency (`resume_studio_router.py:119-120`).
- **Blocking and cost:** the routes are sync `def`, so they run in a threadpool, which is fine. But `/discovery/search` holds a DB session (via `Depends(get_db)`) for 10–60 s of outbound calls: SerpAPI timeout 20 s, Tavily advanced search, and the ATS fetch at up to 10×4 s sequentially. The default SQLAlchemy pool is 5 plus 10 overflow (`models/database.py:26`). There is no caching or per-user rate limit, so every click spends SerpAPI searches (a limited monthly quota) and Tavily "advanced" credits.
- **Env vars needed:**
  - `SERPAPI_API_KEY` (optional)
  - `TAVILY_API_KEY`, falling back to `TAVILY_SEARCH_API_KEY` (optional). The local `.env` sets `TAVILY_SEARCH_API_KEY` and `SERPAPI_API_KEY`.
  - The ATS feeds need no keys.
  - Missing keys degrade to user-visible warnings that name the vendor ("SerpAPI is not configured on the server."). End users should not see vendor names; show provider health in an admin view instead.
- **Over-engineering:** discovery goes through a LangGraph `StateGraph` (`career_supervisor.py`) to reach one function. It adds latency and import weight and does nothing an "agent" would. There is no LLM anywhere in this slice. That is fine, but the product copy should not call any of it "AI".

### 2.10 Frontend (`SearchJobs.jsx`)
- Initial load uses `Promise.all([getAllJobs, getSavedJobs, getCandidateProfile])` (`:496-500`). If the profile call fails, the job list does not render either. Use `Promise.allSettled`.
- The search button says "Filtering…" while it waits up to about 60 s on a network request. There is no `AbortController` or timeout, and no progress information per provider.
- No sorting or filtering by match, date, location or remote. The cards show no posted date because the data never has one.
- Emoji button labels ("📦 Pack") do not match the rest of the design system.
- Shapes match (see section 3). `job-workspace.js` state helpers are correct and tested.

---

## 3. FE↔BE contract check

| api.js function | Route | Status |
|---|---|---|
| `getAllJobs` | `GET /jobs/all` → `list[JobResponseModel]` | OK |
| `getSavedJobs` | `GET /jobs/saved` | OK |
| `saveJob` / `unsaveJob` / `dismissJob` | `POST /jobs/{id}/save\|unsave\|dismiss` | OK. The dismiss 409 detail is shown in the UI |
| `addCustomJob` | `POST /jobs/custom` `{title, company, location\|null, url\|null, description}` | OK |
| `discoverJobs` | `POST /discovery/search` `{query, location, employment_type}` → `{query, jobs, warnings}` | OK. Minor drift: the discovery `_job_response` (`discovery_router.py:315-338`) has no `posted_date` and no `response_model`, while `/jobs/*` uses `JobResponseModel`. Two copies of `_job_response` are drifting apart |
| `analyzeJobMatch` | `POST /matches/analyze` `{job_id, resume_id}` | OK. UI reads `coverage_percent`, `eligibility_status`, `eligibility_reasons`, `matched_skills`, `missing_skills`, all present. `evidence_map`, `hard_blockers` and `preferred_gaps` are returned but unused |
| (missing) | `GET /matches/job/{job_id}` | **No wrapper: dead endpoint.** Saved matches are never shown after reload |
| (missing) | `GET /jobs/{job_id}` | **No wrapper: dead endpoint** with a write side effect |
| `getCandidateProfile` | `GET /profile` → `target_roles`, `preferred_locations`, `employment_types` | OK. Employment-type values (`full-time`, `internship`, `contract`) match `UploadResume.jsx:538` |
| `getApplicationPack` (via `ApplicationPackModal`) | `POST /resume-studio/application-pack` | Shape OK, but **no auth**. Defaults `'Software Engineer'` / `'Company'` are filled in when the job lacks data (`Applications.jsx:1276-1277`) |
| Deep link `/profile/tailor?job=` | `ResumeStudio.jsx:848-849` reads `job` | OK |

No 404 or shape-mismatch calls were found in this slice.

---

## 4. Test results

- `pytest` is **not installed** in `.venv` (`No module named pytest`). The backend tests are `unittest`-based, so they were run with `python -m unittest`:
  - `tests.test_job_discovery_service`, `test_ats_feed_service`, `test_job_reality_service`, `test_matching_service`, `test_user_job_service`, `test_discovery_job_health`, `test_custom_job_ingestion`, `test_skill_extractor`, `test_career_track_classifier`, `test_adversarial_heuristics`, `test_live_scoring`, `test_route_security`, `test_application_ownership`: **91 tests, OK**.
  - `test_product_workflow_integration`, `test_agent_workflows`, `test_agent_orchestration_evals`, `test_today_service`: **24 tests, OK**.
- Frontend: `node --test src/app/job-workspace.test.js`: **9/9 pass**. `npx vitest run` on the same file reports a "failed suite" because it uses `node:test` and the project's `npm test` uses `node --test`, so this is not a real failure.
- **Gap:** every ATS and provider test mocks the HTTP layer with hand-written fixtures (for example `test_ats_feed_service.py:52-66`). None of them would catch the 404 boards, the entity-escaped Greenhouse HTML, the `locationName` field that does not exist, the decorated-query keyword leak, or the Airbnb anti-fraud false positive. All of those were found only against live payloads. **Recommendation:** commit recorded real payloads (one per provider, trimmed) as fixtures and add contract tests against them. Also add an opt-in `-m live` smoke test that hits each configured board.

---

## 5. Required fixes (prioritised)

### P0: wrong data shown to users, or core data source broken
1. **Unescape and properly convert ATS HTML.** In `normalize_ats_posting` (`ats_feed_service.py:60-71`), run `html.unescape()` first. Then convert HTML to text while keeping block structure: `<li>`/`<p>`/`<br>` become newlines, which the stdlib `html.parser` can do. That keeps requirement sections parseable. Re-normalise the existing `jobs` rows that start with `&lt;`.
2. **Stop the spam filter removing real employers.**
   - Skip `_is_spam_training_program` for `verified_ats` sources entirely.
   - For web sources, strip anti-fraud boilerplate sentences first (sentences containing "never ask", "will not ask", "do not ask", "scam", "fraud") and make the fee patterns negation-aware.
   - Add a regression fixture from Airbnb's real footer.
3. **Fix the ATS query semantics.**
   - Pass the raw `role` and `location` to `search_direct_ats` instead of the decorated web query. Change the provider signature to `provider(role, location, employment_type)` and build the web query only inside the SerpAPI and Tavily adapters.
   - Match role tokens against the **title**, requiring all tokens, with synonyms such as backend/back-end and SWE/software engineer.
   - Filter by location using the structured fields (Greenhouse `location.name` / `offices`, Ashby `location` / `secondaryLocations` / `isRemote`, Lever `categories.location` / `workplaceType`).
4. **Fix the board registry and stop silent failures.**
   - Move Stripe, Figma and Cloudflare to Greenhouse. Verify Postman, or drop it.
   - Fetch boards in parallel with a `ThreadPoolExecutor` and a shared `requests.Session`.
   - Round-robin results per company instead of first-come `limit`.
   - Log every non-200 response and count failed boards in a health metric.
   - Better still, implement feature 6.1: scheduled ingestion instead of fetching per search.
5. **Remove made-up metadata.**
   - Use the real `posted_at`: Lever `createdAt` (ms epoch), Greenhouse `first_published`, Ashby `publishedAt`. Write it to `Job.posted_date` and show it on cards.
   - Fix the Ashby location to `location` plus `isRemote`.
   - Set `employment_type` to `None` when the provider does not state it. Map Ashby `FullTime` / `Intern` to readable labels.
   - Remove the hardcoded `"experience_level": "Entry level"` at `job_discovery_service.py:379, 427, 555` and replace it with the detected years (or `None`).
   - Change Tavily `location` from `"Not specified"` to `None`.
6. **Fix Tavily company extraction, or cut Tavily.** `_split_title_and_company` must not return job-board names: add a deny-list of LinkedIn, Naukri, Internshala, Indeed, Wellfound and Cutshort, and parse "X hiring Y" and "Y at X". It should also strip "- N to M years - Naukri.com". Recommendation: once 6.1 lands, demote Tavily to "Web leads (unverified)" or remove it.

### P1: correctness, cost, performance
7. **Reality audit:**
   - Remove the "agency/confidential → High ghost risk" rule. If kept at all, limit it to "Confidential company" appearing in the *company* or *title* field.
   - Stop returning `role_health_score`, `health_verdict` and `ghost_job_risk` until they come from real signals such as repost history and posting age (see 6.2).
   - Compute the audit once at ingest and store it in a `job_health` JSON column, instead of recomputing it in every `_job_response`.
8. **Skill extractor ambiguity:** for `c`, `r` and `go`, require context, such as appearing in a skills list or near another language ("C/C++", "Go (Golang)", "R programming", "in Go"). Otherwise use `golang` / `r language` aliases only. This affects matching, the reality audit and resume parsing.
9. **Match persistence and evidence:**
   - Add `getLatestMatch(jobId)` to `api.js` and load it when the inspector opens.
   - Upsert `MatchResult` per (user, resume, job) instead of inserting on every click.
   - Show the `evidence_map` lines under each "Evidence:" chip.
   - Rename or stop writing `ats_score` to Application.
10. **Search cost and stability:**
    - Cache `run_job_search` results by normalised (role, location, type) for about 6 h (in a DB table or Redis).
    - Add a per-user rate limit, for example 10 searches per hour.
    - Release the DB session during outbound calls: run the search first, then open the session to persist.
    - Add a frontend `AbortController` and per-provider progress.
11. **De-duplication and shared-row integrity:**
    - Canonicalise URLs but keep identity query params (`jk`, `currentJobId`, `gh_jid`, `lever-source` removed, and so on).
    - Add a `fingerprint` column (normalised company + title + location) with a unique index, and a unique index on `canonical_url`.
    - Never overwrite a longer ATS description with a shorter snippet. Keep per-source rows in a `job_sources` table.
12. **SerpAPI:**
    - Send clean `q` = role. Use the `location` parameter plus `gl=in` / `hl=en`.
    - Pick the apply option whose host is an ATS or the employer.
    - Keep `detected_extensions.posted_at` and `salary`.
    - Parse `job_highlights` into requirements.
13. **Fresher filter:** add a role-family guard so sales, recruiting and support roles do not come back for an engineering query. Treat "no stated years" as "unknown", not "entry level".
14. **Add auth to `/resume-studio/application-pack`** (cross-slice).

### P2: cleanup
15. Unify the two `_job_response` builders behind `JobResponseModel`, and add `response_model` to `/discovery/search`.
16. Make `GET /jobs/{id}` read-only (return 404 unless the job is in the caller's workspace), or delete it.
17. Replace the LangGraph indirection for discovery with a direct service call.
18. User-facing warnings: replace vendor names with "Some sources were unavailable"; expose provider health in admin logs.
19. Use `Promise.allSettled` for the initial load. Change the "Filtering…" label to "Searching…". Replace emoji labels with icons.
20. Remove the unstable `abs(hash(...))` id; add `Job.url` / fingerprint indexes (an Alembic migration).

---

## 6. Proposed new features (premium, genuinely useful)

### 6.1 Verified employer job index (scheduled ATS ingestion plus local search)
**Data:** free public, no-auth board APIs:
- Greenhouse `boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true`
- Lever `api.lever.co/v0/postings/{slug}?mode=json`
- Ashby `api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true`
- SmartRecruiters `api.smartrecruiters.com/v1/companies/{id}/postings`
- Workable `apply.workable.com/api/v1/widget/accounts/{slug}`

Seed a `companies` registry of about 300–1,000 early-career-friendly employers (India and remote-first first). Auto-verify each slug with a one-time probe, and let users submit "add my target company" (store the slug after the probe succeeds).

**Backend:** a periodic worker (APScheduler or a cron container; the repo already has docker-compose) syncs each board every 6–12 h with ETag/`If-Modified-Since` where supported, upserts `jobs` keyed by `(provider, provider_job_id)`, and records `first_seen_at`, `last_seen_at` and `closed_at` (a job missing from the board on a sync is marked closed). Search then becomes a Postgres full-text query (`tsvector` on title and description, a GIN index) plus structured location, remote and employment filters. It returns in well under 100 ms with no paid API calls. SerpAPI becomes an optional "widen search" fallback.

**UI:** "Posted 3 days ago · Still open (checked 2h ago)" badges, a filter for postings from the last 7 days, and a "Closed" state on saved jobs.

**Feasibility:** high. The endpoints are already in the code; this mostly moves the fetch out of the request path. Bandwidth is about 3 MB per board per sync, so pass `content=true` only for new or changed ids, using the list endpoint without content to diff.

### 6.2 Evidence-based ghost-job and freshness signals (replacing the regex "ghost risk")
**Data:** the ingestion history from 6.1.

**Backend:** compute signals that are real and explainable:
- days open since `first_published`
- repost count, from the same fingerprint (company + normalised title + location) closing and reopening within 90 days
- whether the posting was silently re-dated (`updated_at` bumped while content is unchanged)
- company-level open-role churn (postings opened vs. closed per month)

Store these per job.

**UI:** replace "Details to clarify" ghost wording with facts, for example "Open 94 days · Reposted twice since August · Company closed 40% of similar roles within 2 weeks". Each fact links to its data. Keep the honest regex checklist only for the wording-based items (commission pay, weekend availability).

**Feasibility:** high once 6.1 exists. It needs 2–4 weeks of history before it is useful, so show "tracking since …" until then.

### 6.3 Real compensation and requirements extraction
**Data:**
- Ashby `includeCompensation=true` (structured salary ranges)
- Greenhouse pay-transparency ranges (`/jobs/{id}?pay_transparency=true`)
- SerpAPI `detected_extensions.salary`
- Parsed text: "₹X–Y LPA", "$X–$Y", "stipend ₹Z/month"

Also extract experience years, degree requirements, graduation-year windows ("2025/2026 batch") and work authorisation ("must be authorised to work in the US"). For Indian students these are the hard blockers that matter more than skills.

**Backend:** a deterministic extractor at ingest that stores `salary_min`, `salary_max`, `currency`, `period`, `years_min`, `years_max`, `batch_years` and `work_auth`, with the source sentence kept as evidence. Add a role×city salary aggregate over ingested postings, always labelled "based on N postings". Optionally add an LLM pass behind a flag for postings the regexes miss. It must cite the sentence, and when it cannot cite one the field stays null.

**UI:** salary chips on cards. "Eligible batches: 2026, 2027" checked against the profile's graduation year. "Requires US work authorisation" appears as a hard blocker in the match panel.

**Feasibility:** medium. All sources are free; the batch and work-auth rules are the highest-value and easiest part.

### 6.4 Saved searches with ranked daily digest and closure alerts
**Data:** user profile (target roles, locations, types), the latest resume, and the ingested index from 6.1.

**Backend:**
- A `saved_searches` table.
- After each ingestion run, match new jobs against each saved search, then score them with `match_resume_to_job`. Cache results in `match_results` keyed by (resume_version, job), invalidated when the resume changes.
- Generate a digest row per user, sent in-app plus optional email (Resend or SMTP free tier).
- Also notify when a **saved** job closes or changes (the `closed_at` / `updated_at` diff).

**UI:**
- A "New for you" section on Jobs and Today, sorted by detected requirement coverage with the evidence lines shown inline.
- A "Save this search" toggle next to the search bar.
- A notification "Stripe – Software Engineer, New Grad closed today. You had it saved but hadn't applied."

**Feasibility:** high. It reuses existing matching and user_job state. Email is the only external dependency, and it is optional.
