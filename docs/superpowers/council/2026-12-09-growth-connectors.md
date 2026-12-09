# Council Review: Growth & Platform Connectors

Date: 2026-12-09. Reviewer slice: growth blueprint / skill-gap plan, career-track suggestions, GitHub (public lookup + GitHub App/"MCP" + evidence + project ranker), LeetCode, LinkedIn import, Settings page.
Reviewed the uncommitted working tree as-is (no source changes). Line numbers refer to the working tree on this date.

## Summary verdict table

| Feature | Verdict | Keep/Fix/Cut | Files |
|---|---|---|---|
| Growth plan (top-3 skill gaps from tailored resume versions) | BROKEN on a migrated DB (missing column); logic itself REAL | FIX (P0) | `backend/routers/growth_router.py:34-91`, `backend/services/growth_service.py:11-34`, `backend/models/growth_priority_model.py:20`, `backend/migrations/versions/20260809_01_product_foundation.py:288-304` |
| Priority completion & progress persistence | REAL (persisted in `growth_priorities`), self-attested | KEEP | `growth_router.py:111-141`, `growth_service.py:37-54`, `Growth.jsx:497-520` |
| Skill blueprint "database" (48h sprints) | HEURISTIC (honest static content, 8 skills only, no external URLs) | FIX (gate UI, expand) | `backend/services/growth_blueprint_database.py:12-228`, `Growth.jsx:126-302, 740-747` |
| "Check GitHub files" repo verification | HEURISTIC-DRESSED-AS-VERIFICATION (root-name match; `src` "verifies" React) | FIX | `growth_service.py:71-144`, `growth_blueprint_database.py:77,102,148,170`, `Growth.jsx:304-327, 762-769` |
| Career-track suggestions (TF-IDF + GBC model) | PARTIAL (real model, weak/leaky training data, uncalibrated "% Signal") | FIX or CUT | `backend/services/career_track_classifier.py`, `backend/routers/resume_router.py:65-89`, `frontend/src/pages/UploadResume.jsx:696-770`, `frontend/src/app/career-track-suggestions.js` |
| GitHub App connection ("Official GitHub MCP") | PARTIAL; real API calls but account-linking hole and unverified MCP compatibility | FIX (P0 security) | `backend/routers/github_router.py:46-107, 259-271`, `backend/services/github_mcp_service.py` |
| GitHub evidence retrieval + ranking + human approval | REAL (keyword ranking, explicit user confirmation) with error-handling bugs | KEEP / FIX | `github_router.py:110-256`, `github_mcp_service.py:85-141`, `github_project_ranker.py`, `github_evidence_service.py`, `frontend/src/app/github-evidence.js`, `ResumeStudio.jsx:512-660, 1145-1215` |
| GitHub public lookup (Settings) | PARTIAL; real unauthenticated API, failures masked as "not found", "Verified" label false | FIX (fold into connection) | `backend/services/github_public_service.py`, `backend/routers/connector_router.py:30-36`, `Settings.jsx:88-105, 276-380` |
| LeetCode lookup (Settings) | PARTIAL; real GraphQL, failures masked, nothing persisted, "Verified STAR" label false | FIX | `backend/services/leetcode_service.py`, `connector_router.py:21-27`, `Settings.jsx:69-86, 162-274` |
| LinkedIn text import | PARTIAL / DEAD-END (positional parse, result discarded) | CUT (or rebuild as PDF upload that merges into profile) | `backend/services/linkedin_pdf_service.py`, `connector_router.py:39-47`, `Settings.jsx:107-120, 382-465` |
| Settings: export workspace | PARTIAL (client-side stitch of 5 endpoints, incomplete) | FIX (server export) | `Settings.jsx:122-148, 467-476` |
| Settings: account (view + sign out) | REAL but minimal; no profile edit, no deletion, no password change | FIX (add deletion) | `Settings.jsx:478-524`, `backend/routers/auth_router.py` (no delete route) |
| Candidate profile API (target roles/locations/types) | REAL | KEEP | `backend/routers/profile_router.py`, used from `UploadResume.jsx:157-176` |
| `utils/encryption.py` (Fernet helper) | DEAD (no callers) with insecure fallback key | CUT | `backend/utils/encryption.py:16` |

Direct answers to the specific questions:
- **Is the growth blueprint a hardcoded DB of courses/resources?** It is a hardcoded dict of 8 project blueprints (docker, kubernetes, redis, kafka, fastapi, postgresql, react, typescript) plus 5 aliases. It contains no course/resource URLs, so there is nothing stale to link-rot. Content is generic but honest. Any other skill (aws, java, graphql, ml...) gets a 404 blueprint while the UI still shows a "View 48h Blueprint" button for it.
- **Is progress tracked and persisted?** Yes: `GrowthPriority` rows with status/completion_source/evidence_url/completed_at. Completion is self-attested: a link or "I finished this elsewhere" checkbox. The repo check result is never persisted or tied to completion.
- **Does the GitHub connector call the API with rate-limit/caching/error handling?** Public lookup and repo check: real but unauthenticated (60 req/h shared by the whole server IP), no caching, no rate-limit detection; failures collapse into "not found". GitHub App path: real REST (`requests`) + MCP calls, 20-30s timeouts, no caching of installation tokens, no pagination beyond 100 repos, blocking I/O inside an `async` endpoint.
- **Is the GitHub token encrypted at rest?** No token is stored at all. The design is GitHub App installation tokens minted per request from `GITHUB_APP_PRIVATE_KEY` (env). Only `installation_id` and `account_login` are persisted (`github_connection_model.py:11-15`). That is a better design than storing tokens. `utils/encryption.py` is unused and falls back to the literal `"supersecretkey"`.
- **Does LeetCode GraphQL still work?** Could not be verified without a live network call, and tests mock `_query_leetcode_graphql`. The query shape (`matchedUser.profile.ranking`, `submitStats.acSubmissionNum{difficulty,count}`) matches the long-standing public schema. The request sends no `Referer: https://leetcode.com` header, which LeetCode's edge commonly requires, and any 403 becomes "No public LeetCode profile found". Needs an opt-in live smoke test.
- **Are connector failures shown honestly?** No. See P0-4.
- **Does Settings persist anything?** No. It sends no writes. Connector lookups disappear on reload. Profile preferences are edited on `/profile` (UploadResume), not in Settings. There is no account deletion, password change, or server-side export.

## Detailed findings

### 1. Growth plan — BROKEN on migrated databases (P0)
- `GrowthPriority.blueprint_title` exists in the model (`backend/models/growth_priority_model.py:20`) but the only Alembic migration creates `growth_priorities` without it (`20260809_01_product_foundation.py:288-304`).
- Reproduced: I ran `alembic upgrade head` on a temp SQLite DB, then `session.query(GrowthPriority)...` failed with `OperationalError: no such column: growth_priorities.blueprint_title`. `GET /growth/plan` (`growth_router.py:50`) therefore returns 500, and the Growth page shows its load error. On top of that it also renders the "needs job evidence" empty state (see FE issues).
- The same schema diff found drift outside my slice: `match_results` is missing `ats_score, hard_blockers, preferred_gaps, ats_diagnostic`, and `applications` is missing `resume_version_id`. `test_migration_contract.py` only checks hand-picked columns, so it passes anyway.
- Logic: gaps come from `ResumeVersion.missing_skills`, deduped to the latest version per job or JD (`growth_router.py:39-48`). `build_growth_plan` counts each skill once per target (`growth_service.py:14-15`) and takes the top 3. That is honest and grounded in the user's own targets. But the FE heading claims "Ordered by market occurrence frequency" (`Growth.jsx:683`), which is false: it is "your tailored targets".
- `GET /growth/plan` writes and commits on a GET (`growth_router.py:56-86`). Skills are case-sensitive in `Counter` but looked up casefolded, so "Docker" and "docker" from different versions can produce two new rows in one request. The unique constraint is case-sensitive, so it does not catch this (P2).
- `_priority_response` drops `blueprint_available` and fabricates a title (`growth_router.py:149`). The FE therefore cannot tell which skills have a blueprint.

### 2. Blueprint DB and repo check
- `growth_blueprint_database.py` holds 8 static blueprints. They are reasonable content, but "48-Hour Sprint" is marketing; there is no time model.
- `verify_github_growth_submission` (`growth_service.py:96-144`) lists only the repo root via unauthenticated `GET /repos/{o}/{r}/contents`. It sets `verified: True` if any root name matches a clue. The clues are trivially satisfied: react → `src` or `package.json`, postgresql → `models`, redis → `cache`, kafka → `producer`. So any JS repo with `src/` "verifies" React, and any Django app with `models/` "verifies" PostgreSQL. The WIP copy is more honest ("Matching file or folder names found"), but the card heading still says "Verification Standard" (`Growth.jsx:765`) and the API key is `verified`.
- The check is not persisted, not tied to completion, not authenticated (`growth_router.py:102-108` requires login but calls GitHub anonymously), has no per-user throttle and no cache. A 403 rate limit is reported as "could not return the repository files" (`growth_service.py:118-120`), which is honest but not actionable.
- The WIP removed the earlier fake "Terminal Simulator" / "[SUCCESS] Authentic repository verified with high confidence!" / "AST & commit verified" copy (see `git diff frontend/src/pages/Growth.jsx`). That is good progress.

### 3. Career-track suggestions
- A real scikit-learn TF-IDF + GradientBoosting model, loaded only after SHA-256 checksum verification (`career_track_classifier.py:77-128`). The checksums match the checked-in artifacts. Failure is non-blocking. Good engineering.
- Quality is weak, and `backend/analysis/README.md` documents why: 962 rows but only 166 unique resumes, and the 99.48% accuracy comes from a leaky split. The 25 labels include "Advocate", "Arts", "Health and fitness", "Hadoop" and "SAP Developer", which are poor targets for a student tech job search.
- UI framing over-claims: "Predicted Career Track Signals… Model inferences from your parsed accomplishments" and "{n}% Signal" bars (`UploadResume.jsx:705-737`) present uncalibrated GBC probabilities as a signal strength.
- `resume_router.py:76` writes the top suggestion into `Resume.resume_category` automatically. That contradicts the README's "never used as … automatic profile label". It is currently unused downstream (dead field).
- "Use as Target Role" writes the raw category string ("Python Developer", "Hadoop") into `target_roles`, which feeds discovery queries.

### 4. GitHub App / "MCP" connection
- Flow: `POST /github/connect` builds `https://github.com/apps/{slug}/installations/new?state=<JWT>` (`github_mcp_service.py:13-29`). `GET /github/callback` decodes state → user_id, fetches `/app/installations/{id}`, and stores `installation_id` (`github_router.py:70-94`).
- **Security (P0): the callback trusts `installation_id` from the query string.** GitHub's docs warn that this parameter is spoofable. Any logged-in user can mint a valid `state` for themselves and pass another account's `installation_id`. The ID is a sequential integer, and `get_installation_details` only proves the installation exists. CareerPilot then mints installation tokens for that installation and reads its (possibly private) repos via `/github/repositories` and `/github/evidence`.
  - The `unique=True` on `installation_id` (`github_connection_model.py:13`) only helps while the victim's row exists.
  - `DELETE /github/connection` (`github_router.py:259-271`) deletes the row but never uninstalls the app (`DELETE /app/installations/{id}`). The installation stays live and claimable, and the user is told "GitHub connection … deleted".
- MCP usage: two MCP tool calls per repo (`get_file_contents` README.md, `get_repository_tree`) via `api.githubcopilot.com/mcp/`, authenticated with a GitHub App installation token. These have not been verified against the live service:
  - Whether the remote MCP server accepts server-to-server installation tokens (`ghs_…`).
  - Whether `get_repository_tree` is in its default toolset.
  - Tests mock all of it.
  The installed `mcp==2.0.0` client works with the `httpx.AsyncClient` that is passed in (I probed it against a closed local port and got a clean `ConnectError`).
- `_mcp_result_text` ignores `CallToolResult.is_error` (`github_mcp_service.py:130-141`). A missing `README.md` (e.g. `readme.md`, `README.rst`) returns error text, which is stored as `evidence["readme"]` and fed to the skill extractor and the DB.
- `find_github_evidence` is `async` but calls blocking `requests` (`create_installation_token`, `list_installation_repositories`, 20s timeouts each), which stalls the event loop. It then runs up to 5 repos × 2 sequential MCP sessions × 30s each in one HTTP request.
- A new installation token is minted on every request (no 1h cache). Repositories are capped at `per_page=100` with no pagination (`github_mcp_service.py:63-82`).
- Callback errors return JSON 400 on the API host, so the user is stranded off the SPA. `setup_action=request` (org approval pending, no installation_id) gives a 422. The FE ignores `?github=connected` (`ResumeStudio.jsx:848-849` reads only `job`).

### 5. GitHub evidence → resume proposal
- Real and well-guarded:
  - Repos are limited to the installation's approved list (`github_router.py:128-135`).
  - Skills must come from retrieved evidence (`github_evidence_service.py:21-34`).
  - It requires the "this is my contribution" confirmation, ≥10-char contribution and wording.
  - It creates a draft `ResumeVersion` rather than mutating.
- Ranking is keyword extraction over README + tree text intersected with `missing_skills`, with score = fraction of gaps covered (`github_project_ranker.py`). That is an honest heuristic.
- Gaps:
  - No commit-authorship check (`/repos/{o}/{r}/commits?author=login`), so a forked or cloned repo counts.
  - The resume line is appended to the end of the document (`github_router.py:211`), not into a Projects section (P2).

### 6. Public GitHub lookup (Settings)
- `github_public_service.py` fetches only the first 30 owner repos (`REPOSITORY_SAMPLE_LIMIT`), drops forks, and reports `public_repos = len(original_repos)`. The resulting bullet says "GitHub portfolio includes 30 public repositories" for a user with 120 (`github_public_service.py:62-80`), and Settings labels it "Public Repos" without the sample caveat (`Settings.jsx:326-329`).
- It swallows every exception and returns `found: False` (`:14-16`). A rate limit (60/h per server IP for all users) or timeout is shown as "No public GitHub repositories found for that handle" (`Settings.jsx:95-97`).
- There is no ownership check. Typing `torvalds` yields a bullet under the heading **"Verified Project STAR Bullet"** (`Settings.jsx:355`). It is neither verified nor STAR, and the user can copy it onto a resume.
- Nothing is persisted. It duplicates the GitHub App connection with a weaker, unauthenticated path.

### 7. LeetCode (Settings)
- Real GraphQL POST (`leetcode_service.py:28-50`). The username is passed as a GraphQL variable (safe).
- It sends no `Referer`/`Origin`, swallows all exceptions → `found: False`, and Settings shows "No public LeetCode profile found" for outages or 403s.
- No ownership verification, yet the result is labelled "Verified Resume STAR Bullet" (`Settings.jsx:249`). Nothing is persisted, so there is no history.

### 8. LinkedIn import
- `parse_linkedin_text_profile` assumes line 0 is the name, line 1 the headline, and line 2 the location only if it contains "area" or a comma (`linkedin_pdf_service.py:7-14`). Text from a real LinkedIn "Save to PDF" export usually starts with the sidebar ("Contact", email, "Top Skills", …), so the name or headline will commonly be wrong.
- It is named `linkedin_pdf_service` but accepts pasted text only.
- The output is displayed and then discarded: no "apply to profile", and not merged into skills or target roles. The "Profile AST" badge (`Settings.jsx:392`) is jargon with nothing behind it.

### 9. Settings page
- It makes no persistent writes. The only stateful actions are the client-side export and sign out.
- Export (`Settings.jsx:122-148`) stitches `/profile`, `/jobs/saved`, `/applications/all`, `/resume/all` and `/resume-studio/versions`. It omits growth priorities, GitHub connection and evidence, match results, outreach drafts and the uploaded resume files. One failing call aborts the whole export.
- No account deletion endpoint exists (`auth_router.py` has signup/login/logout/me only), and neither do password change or notification preferences. For a product holding resumes, deletion is table stakes (GDPR/CCPA).
- Unused imports (`Eye, KeyRound, Layers, Loader2`) suggest removed features. ESLint passes, presumably via a capitalized-var ignore pattern.

### 10. Encryption util
- `backend/utils/encryption.py` has no callers. `get_encryption_key()` falls back to `"supersecretkey"` (`:16`), whereas `utils/auth.py:12-15` correctly hard-fails on a missing or weak `SECRET_KEY`. If anyone adopts this helper later, secrets would be encrypted with a public key whenever env is missing. Delete it, or make it require a dedicated `ENCRYPTION_KEY` and use MultiFernet for rotation.

## FE ↔ BE mismatches

| # | Frontend | Backend | Problem |
|---|---|---|---|
| 1 | `Growth.jsx:581, 907` `<Link to="/search-jobs">` (also `Applications.jsx:394`) | Route is `/jobs` (`App.jsx:39`); `*` → `/` | Both Growth CTAs, including the only empty-state CTA, send users to the landing page |
| 2 | `Growth.jsx:740-747` always shows "View 48h Blueprint" | `_priority_response` drops `blueprint_available` (`growth_router.py:144-156`); `/growth/blueprints/{skill}` 404s for skills outside the 8 | Most priorities open a "No curated blueprint" drawer |
| 3 | `Growth.jsx:428-431` on load failure sets error, keeps `priorities: []` | — | Error banner and the "needs job evidence" empty state render together |
| 4 | `Settings.jsx:95-97, 76-78` interpret `found:false` as "not found" | `github_public_service.py:14-16`, `leetcode_service.py:48-50` return `found:false` on any exception | Outages and rate limits are shown as user error |
| 5 | `Settings.jsx:326-329` "Public Repos" | `public_repos` = non-fork count within a 30-repo sample; `sample_limit` returned but unused | Misleading count, also baked into the bullet |
| 6 | `Settings.jsx` ignores `top_projects`, LinkedIn `location` | returned by BE | Dead payload |
| 7 | `ResumeStudio.jsx:848-849` reads only `?job` | `github_router.py:94` redirects with `?github=connected`; errors return JSON on API host | No success or failure feedback after the GitHub install |
| 8 | `api.js:272` `encodeURIComponent(skill)` | `/growth/blueprints/{skill}` path param | Skills with `/` (e.g. `ci/cd`) → `%2F` → route mismatch (P2) |
| 9 | `Growth.jsx:308` "Fetching the repository?s root entries" | — | Literal `?` (mangled apostrophe) |
| 10 | `Growth.jsx:683` "Ordered by market occurrence frequency" | Ordered by count across the user's own tailored targets | False claim |

## Test results

- `uv run … pytest` is not available: pytest is not installed in `.venv`. The suites are `unittest`-based.
- Slice run: `cd backend && ../.venv/Scripts/python.exe -m unittest tests.test_growth_service tests.test_github_evidence_service tests.test_github_project_ranker tests.test_platform_connectors tests.test_career_track_classifier tests.test_resume_career_track_integration tests.test_candidate_profile_service tests.test_route_security` → **Ran 25 tests, OK**.
- Full backend: `python -m unittest discover -s tests` from `backend/` → 192 tests, 1 error (`test_migration_contract`, cwd-dependent alembic path). Re-run from the repo root it **passes**, but only because it checks a hand-picked column list. My model-vs-migration diff shows `growth_priorities.blueprint_title`, `match_results.{ats_score, hard_blockers, preferred_gaps, ats_diagnostic}` and `applications.resume_version_id` are missing from the migrated schema.
- Frontend: `npm test` → 30/30 pass (includes `career-track-suggestions.test.js` and `github-evidence.test.js`). `eslint` on Growth/Settings/helpers is clean.
- Coverage gaps:
  - No router-level tests for `/growth/*`, `/connectors/*`, or `/github/callback`.
  - No test asserting that connector failures differ from "not found".
  - No live or contract smoke test for LeetCode GraphQL or GitHub MCP. All network calls are mocked.
- No real network calls were made during this review.

## Required fixes

### P0
1. **Add the missing Alembic migration(s).** `growth_priorities.blueprint_title`, plus cross-slice `match_results.*` and `applications.resume_version_id`. Then make `test_migration_contract` compare `Base.metadata` against the migrated inspector for every table and column, and make it cwd-independent. Until this lands, `/growth/plan` 500s on any migrated DB.
2. **Close the GitHub installation hijack.**
   - Enable "Request user authorization (OAuth) during installation" on the GitHub App.
   - In `/github/callback`, exchange `code` for a user-to-server token, call `GET /user/installations`, and accept `installation_id` only if it is listed there. Discard the user token afterwards, or store it encrypted only if needed.
   - On `DELETE /github/connection`, call `DELETE /app/installations/{id}` with the app JWT (or at least instruct the user and mark the row revoked), and say so accurately in the response.
3. **Stop presenting unverified connector output as "Verified".**
   - Rename the Settings headings to "Draft bullet from public stats" or similar.
   - Use `GET /users/{u}` `public_repos` for counts and state the sample size.
   - Only allow GitHub bullets for the login bound through the GitHub App (`GitHubConnection.account_login`).
   - Require LeetCode ownership proof before anything is labelled yours, e.g. a one-time code placed in the LeetCode profile summary and checked via GraphQL `profile.aboutMe`.
4. **Make connector failures honest.**
   - `github_public_service`/`leetcode_service` should return a typed status (`ok | not_found | rate_limited | upstream_error`), with HTTP 404 versus 429/502 from `connector_router`. Parse `X-RateLimit-Remaining`/`Retry-After`.
   - Authenticate server-side GitHub calls (installation token or a server `GITHUB_TOKEN`).
   - Add a small TTL cache (e.g. 15 min per username or repo).
   - Add `Referer: https://leetcode.com` to LeetCode requests.
   - The FE should show "LeetCode/GitHub is unavailable, try later" and keep "not found" for real 404s.
5. **Fix the broken Growth CTAs and error state.** Change `/search-jobs` to `/jobs` (`Growth.jsx:581, 907`, `Applications.jsx:394`). Render the error state instead of the empty state when `getGrowthPlan` fails (`Growth.jsx:428-431, 883`).

### P1
6. **Real repo verification.** Replace root-name matching with:
   - an authenticated recursive tree (`/git/trees/{default_branch}?recursive=1`)
   - dependency-manifest parsing (package.json deps, requirements/pyproject, Dockerfile, docker-compose, k8s `kind:` keys)
   - `/languages`
   - an authorship check (`/commits?author={login}`)

   Persist the result on the priority (`verification` JSON + `verified_at`). Set `completion_source="github_verified"` only when the check passes. Rename the "Verification Standard" copy accordingly.
7. **Return `blueprint_available` from `/growth/plan`.** Hide or replace the blueprint button when it is false. For uncovered skills, either expand the curated set (top 30 gaps by actual user data) or generate a sprint via the existing LLM tailoring service, clearly labelled as generated.
8. **GitHub evidence pipeline robustness.**
   - Check `result.is_error` in `_mcp_result_text`.
   - Use `GET /repos/{o}/{r}/readme` (case-insensitive) instead of `README.md`.
   - Move the blocking `requests` calls to a threadpool or `httpx.AsyncClient`.
   - Fetch repos concurrently with an overall timeout.
   - Cache installation tokens until about 5 minutes before expiry.
   - Paginate installation repos.
   - Strongly consider replacing the two MCP calls with direct REST, which is deterministic, testable, and doesn't depend on remote-MCP toolset and token-type support. Drop the "Official GitHub MCP" branding from user-facing copy unless MCP is verified in staging.
9. **Persist connectors.** Add a `platform_accounts` table (user_id, provider, handle, verified_at, last_snapshot JSON, fetched_at). Load it on Settings mount, show "last synced", and offer a refresh. Make Settings the single connectors hub, including GitHub App status and disconnect (currently only in Resume Studio).
10. **Account data rights.**
    - Add `GET /account/export`: a server-side ZIP/JSON of all user tables plus the original resume files.
    - Add `DELETE /account`: cascade-delete all user rows and files, uninstall the GitHub App installation, then log out. Confirm with a typed confirmation.
    - Settings uses these instead of the client-side stitch.
11. **Career tracks.** Either cut the classifier from the UI or re-frame it:
    - Hide "% Signal" bars and say "rough suggestion from a small public dataset".
    - Map the 25 labels to student-relevant search queries; drop non-tech labels.
    - Stop auto-writing `resume_category` (`resume_router.py:76`).

    Better replacement: derive tracks from the user's saved and applied job titles plus the extracted skills.
12. **Copy honesty on Growth.** Change "Ordered by market occurrence frequency" to "Ordered by how many of your targeted jobs list it". Drop "unshakeable evidence" and "automated GitHub repo inspection" unless #6 ships.
13. **LinkedIn.** Either CUT, or convert to PDF upload (reuse `PDFReader`) with section-aware parsing (Contact/Top Skills/Experience/Education headers) and an "Apply to profile" diff that merges skills and target roles into `CandidateProfile`.

### P2
14. Delete `backend/utils/encryption.py`, or require `ENCRYPTION_KEY` with no default and use MultiFernet.
15. Casefold-normalize skills in `build_growth_plan` and store a canonical lowercase key, so the unique constraint is effective.
16. Move plan materialization out of GET: add `POST /growth/plan/refresh`, or accept GET-writes with idempotency.
17. Callback UX: redirect errors to `${FRONTEND_URL}/settings?github=error&reason=…`, handle `setup_action=request`, and show a toast on `?github=connected`.
18. Insert approved GitHub evidence lines into a Projects section rather than appending at EOF (`github_router.py:211`).
19. Fix the `repository?s` glyph (`Growth.jsx:308`), remove unused icon imports, and use a `{skill:path}` route or a query param for blueprint lookup.
20. Add router tests for `/growth/*`, `/connectors/*` and the `/github/callback` state/installation checks. Add an opt-in (`CAREERPILOT_LIVE_CONTRACT=1`) smoke test for LeetCode GraphQL and GitHub REST.

## Proposed new features

### 1. Verified Proof-of-Skill portfolio (public, shareable)
A public page at `/p/{slug}` that shows only evidence CareerPilot actually verified:
- approved GitHub evidence items, each with repo, skills, the user-written contribution, commit-authorship count and last-commit date
- completed growth priorities with a verified repo check
- an ownership-verified LeetCode snapshot with a "fetched on" date

Every item carries provenance ("verified via GitHub App on 2026-12-01", "self-reported").

Backend:
- `public_profiles` table (user_id, slug, visibility toggles per item, published_at)
- read-only unauthenticated `GET /public/{slug}` that serializes from `github_evidence` (approved), `growth_priorities` (completed) and `platform_accounts`
- no PII beyond what the user toggles on

UI: a "Portfolio" tab in Settings with per-item toggles and a live preview; the public page uses the existing studio primitives. A link the student can put on the resume header gives recruiters a claim-by-claim proof trail.

Feasibility: medium, about 1-1.5 weeks after P0-2 and P1-6/9, since it reuses existing data.

### 2. Weekly skill-gap sprint tied to real target jobs
Turn the static top-3 list into a weekly sprint. Each Monday, pick one gap, weighting `missing_skills` by job state (applied or interviewing > saved > tailored), deadline proximity, and how many saved jobs it would "unlock". Show that impact explicitly: "Adding Docker evidence raises 4 saved jobs above your match threshold", computed by re-running `matching_service` with the skill hypothetically satisfied.

The sprint has 3-5 checklist tasks, from the curated blueprint or LLM-generated and labelled as such. Tasks auto-check when the connected repo shows matching manifest or commit evidence (P1-6 verifier, polled on Today load).

Backend: `growth_sprints` table (week_start, skill, tasks JSON, impacted_job_ids, status) and `POST /growth/sprints/current`; Today integrates it via `today_service`.

Feasibility: medium. Matching and growth plumbing already exist; the new parts are impact simulation and task state.

### 3. Connected-accounts evidence sync with history
A single Settings "Connections" hub:
- GitHub via the App with verified login
- LeetCode with a bio-code ownership challenge
- optionally Codeforces/Kaggle via public APIs

A scheduled refresh (APScheduler or a cron endpoint) stores snapshots in `platform_snapshots`. The UI shows deltas ("+18 Medium this month", "3 new commits to docker-api") and generates bullet drafts with provenance, never "Verified" unless ownership is proven. Failures display as "Last sync failed: rate-limited, retrying at 14:00".

Feasibility: medium. The fetchers exist; this adds persistence, scheduling, ownership verification and honest status.

### 4. Repository skill ledger feeding the matcher
For each approved repo, parse dependency manifests and config files (package.json, requirements.txt/pyproject, go.mod, pom.xml, Dockerfile, compose, k8s manifests, GitHub Actions workflows) plus `/languages`. That yields a per-repo skill ledger: skill, evidence file path, first and last commit by the user, and lines of code in that language.

Surface it in Resume Studio as "evidence available" next to each missing skill. With one-click user approval, feed it into `matching_service`, so a skill backed by a real repo stops counting as a gap and the growth plan shrinks as the student builds.

Backend: `skill_evidence` table plus a deterministic manifest parser (no LLM needed). UI: a ledger panel in Growth and evidence chips in Resume Studio.

Feasibility: medium-high value, about 1 week. Deterministic and testable, and it replaces today's README keyword ranker with stronger signals.
