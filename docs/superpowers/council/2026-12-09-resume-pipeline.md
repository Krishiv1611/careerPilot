# Council Review: Resume Pipeline (2026-12-09)

Scope: upload/parsing, candidate profile, career-track classifier, AI tailoring + truth guard, prompt edits, bullet enhancer, ATS scorer, evidence review (former "Recruiter X-ray"), diff review, versions, PDF/DOCX export.
Reviewed the working tree as-is (uncommitted WIP included). Line numbers refer to the working tree.

**Bottom line:** The pipeline has no working LLM path right now. The only LLM call targets `gemini-2.0-flash`, which Google shut down on 2026-06-01. Every call returns 404, the error is swallowed at debug level, and the user gets a regex verb-swap with no notice. The main "Analyze resume" (tailor) action has never used an LLM. It reorders lines so that any line containing a matched skill moves above the candidate's name, which damages the resume and lowers its own ATS score. Upload strips every non-ASCII character, including `•` bullets, `–` dashes, and accented letters. That makes every bullet-based check report 0 bullets on real uploaded resumes, and it corrupts DOCX exports. The WIP did remove the fake "screen probability" dial and the canned persona verdicts from X-ray (good). The review/approval workflow and PDF generation are sound foundations.

---

## 1. Summary verdict table

| Feature | Verdict | Keep/Fix/Cut | Files |
|---|---|---|---|
| Resume upload (PDF/DOCX) + validation | PARTIAL | FIX | `routers/resume_router.py:30-103`, `services/pdf_reader.py`, `services/docx_resume_service.py:4-12`, `services/text_cleaner.py:34-50` |
| Text cleaning / parsing | BROKEN (data loss) | FIX | `services/text_cleaner.py:29-31,47` |
| Skill extraction (feeds everything) | HEURISTIC (honest, noisy) | FIX | `services/skill_extractor.py`, `services/skill_database.py:8-10` |
| Candidate profile (roles/locations/skills) | REAL (simple) | KEEP | `routers/profile_router.py`, `services/candidate_profile_service.py` |
| Career-track classifier ("% Signal") | PARTIAL, misleading confidence | CUT (or replace) | `services/career_track_classifier.py`, `backend/analysis/*.pkl`, `UploadResume.jsx:704-742` |
| "Analyze resume" = tailored version | HEURISTIC-DRESSED-AS-AI + destructive | FIX (rebuild) | `resume_studio_router.py:130-177`, `services/resume_tailoring_service.py:6-21,117-128` |
| Prompt edits (instruction bar) | PARTIAL: keyword router; LLM branch dead | FIX | `resume_studio_router.py:193-240`, `resume_tailoring_service.py:38-86`, `agents/resume_evidence_agent.py:29-45` |
| Gemini tailoring (`tailor_resume_with_ai`) | BROKEN (retired model, silent fallback) | FIX | `services/ai_tailoring_service.py:53-147` |
| Deterministic STAR fallback | MOCK-ish (canned verb inflation, garbles text) | CUT | `services/ai_tailoring_service.py:15-23,150-200` |
| Truth guard | PARTIAL (skills+numbers only, easily bypassed) | FIX | `resume_tailoring_service.py:24-35`, `ai_tailoring_service.py:40-50`, `resume_evidence_agent.py:37-39` |
| Bullet enhancer ("Polish bullet") | HEURISTIC (honest, near no-op) | FIX or CUT | `services/bullet_enhancer_service.py`, `ResumeStudio.jsx:1065-1115` |
| ATS scorer ("Resume checks") | HEURISTIC (honestly labelled now), numbers weakly meaningful | FIX | `services/ats_scorer_service.py`, `ResumeStudio.jsx:367-508` |
| Evidence review (ex-Recruiter X-ray) | REAL heuristic, honest; bullet count broken by cleaner | KEEP + FIX | `services/recruiter_xray_service.py`, `ResumeStudio.jsx:85-137,937-962` |
| X-ray heatmap / F-pattern / persona verdicts / screen probability | Was MOCK in HEAD (`1edc4fb`); REMOVED in WIP | Keep removed | HEAD `recruiter_xray_service.py` (base score 65 ± constants), HEAD `ResumeStudio.jsx:289-400` |
| Diff review (accept/reject per change) | REAL; one chaining bug | KEEP + FIX | `services/resume_diff_service.py`, `resume_studio_router.py:284-333`, `app/resume-proposals.js` |
| Manual draft save | REAL | KEEP | `resume_studio_router.py:243-281` |
| Version history | REAL, unscoped to selected resume | KEEP + FIX | `resume_studio_router.py:180-190`, `ResumeStudio.jsx:1499-1524` |
| Client-side "Changes" diff preview | BROKEN-ish (index-based, not LCS) | FIX | `ResumeStudio.jsx:49-83` |
| Approved PDF export | REAL (valid PDF from version text) | KEEP + FIX | `services/ats_pdf_service.py:79-194`, `resume_studio_router.py:367-372` |
| Approved DOCX export ("same template") | BROKEN (positional overwrite, char loss) | FIX | `services/docx_resume_service.py:15-36`, `resume_studio_router.py:348-365` |
| Direct "draft PDF" export | REAL, but unauthenticated and bypasses review | FIX | `resume_studio_router.py:107-116` |
| `/resume-studio/score-live` | DEAD in FE (tests only), unauthenticated | CUT or auth | `resume_studio_router.py:88-90`, `api.js:139` |
| `/resume-studio/recruiter-xray` (deprecated alias) | DEAD | CUT | `resume_studio_router.py:93` |
| `_create_pdf` helper | DEAD | CUT | `resume_studio_router.py:424-444` |
| `PDFReader.extract_chunks`, `TextCleaner.clean_for_embeddings`, `SkillExtractor.semantic_extract` | DEAD | CUT | respective files |
| `Resume.ats_score/ats_report/experience/education` columns | DEAD | CUT (migration) | `models/resume_model.py:20-27` |
| LinkedIn text import | HEURISTIC (first lines = name/headline) | Other slice; FIX | `services/linkedin_pdf_service.py` |
| `/resume-studio/application-pack` (cover letter) | Template string, unauthenticated | Other slice; FIX auth | `resume_studio_router.py:119-127`, `services/cover_letter_service.py` |
| `backend/analysis/` notebook + pickles | USED (classifier), quality unproven | CUT from runtime | `services/career_track_classifier.py:12-15,57-58` |

---

## 2. Detailed findings

### 2.1 LLM usage: which model, how, and what happens without a key
- The only LLM call is `services/ai_tailoring_service.py:83-147`. It uses a raw `urllib` REST POST to `generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key=...` (`:133`). There is no LangChain. (`langgraph` is used only as a trivial router, `agents/career_supervisor.py`.)
- **`gemini-2.0-flash` was shut down on the Gemini API on 2026-06-01** (Google deprecations page; calls now return HTTP 404). `.env` does contain a `GOOGLE_API_KEY`, but every call fails. The `except Exception` at `:145-147` logs at **debug** and returns `None`, so `tailor_resume_with_ai` silently returns the deterministic fallback (`:72`).
- With no key, the same deterministic fallback runs. The user is never told whether an LLM was involved. The API response carries no provenance field.
- The LLM path is only reached from the prompt bar, and only when the instruction contains none of the keywords `emphasize/highlight/prioritize/focus/shorten/concise/remove/delete/tailor/job description/match the jd` (`resume_tailoring_service.py:53-86`). "Analyze resume" never calls an LLM.
- The API key is sent in the URL query string (`:133`). Use the `x-goog-api-key` header so the key stays out of proxy and access logs.
- The timeout is 10 s with no retry, no streaming, and no structured-output validation beyond Pydantic parse.
- **Prompt injection:** resume text, JD, and the user instruction are f-string-interpolated with no delimiters (`:95-119`). The JD often comes from scraped third-party postings, so an attacker-controlled JD can steer output. The truth guard only checks skill-vocab tokens and digits, and the "draft PDF" export (`resume_studio_router.py:107`) lets unreviewed text leave the system. Mitigation: the human diff review gate exists for approved exports.

### 2.2 "Analyze resume" tailoring is a line reorder that damages the resume
- `resume_studio_router.py:150-164` calls `analyze_resume_for_job`, whose `tailored_text` is `_prioritize_lines(resume_text, matched_skills)` (`resume_tailoring_service.py:20,117-128`). This moves every line that mentions a matched skill to the very top of the document.
- Reproduced with a realistic resume and JD:
  ```
  Fixed bugs in the React dashboard and wrote unit tests
  Worked on Docker deployment for staging
  CampusCart Python, PostgreSQL
  Python, FastAPI, React, Docker, PostgreSQL, Git
  Priya Sharma                      <- name is now line 5
  priya@example.com | ...
  ...
  SKILLS                            <- empty section header at the end
  ```
- The app's own ATS score **drops from 60 to 50** after "tailoring" (name and contact no longer detected). The PDF export then renders "Fixed bugs in…" as the candidate name (`ats_pdf_service.py:35`).
- The UI presents this with a Sparkles icon under "Tailor a resume for the role". It is heuristic, presented as AI-like, and harmful.
- `project_suggestions` (`:100-114`) is an honest "build evidence for X" template. Fine.

### 2.3 Truth guard
- Implementation: `find_unsupported_claims` (`resume_tailoring_service.py:24-35`) diffs (a) skills found by the vocabulary regex extractor and (b) digit strings. It is applied in `tailor_resume_with_ai` (`ai_tailoring_service.py:67`) and again in `_edit_resume` against the original upload (`agents/resume_evidence_agent.py:37-39`). Good: it checks against the original upload, not the current draft.
- Probe: replacing a bullet with *"Led a team of 8 engineers building REST APIs in FastAPI, cutting latency 3.8x for 300 enterprise clients at Google"* flags only `8`. It misses the following:
  - The invented employer (Google), the leadership claim, and "enterprise clients".
  - `3.8x`: 3.8 exists as the GPA.
  - `300`: exists elsewhere in the resume.
- Numbers are matched globally, not per claim. Any number anywhere (GPA, year, phone digits) "licenses" that number in any context.
- Skills outside `SKILL_VOCAB` (about 150 entries) are invisible to the guard.
- Opposite failure: the vocabulary contains `go`, `r`, `c`, `swift`, `rust`, `express`, so prose like "go" or "express" in LLM output is flagged as an unsupported skill. This causes false rejections and false "missing skill" gaps. The probe extracted `['c','express','go','r','rust','swift']` from non-technical prose.
- The deterministic fallback is not guard-checked for inflation. It is "safe" only because it adds no vocab tokens or digits, but it does add claims (see 2.4).

### 2.4 Deterministic "STAR" fallback is canned inflation
- `ACTION_VERB_MAP` (`ai_tailoring_service.py:15-23`) rewrites `fixed` → "Diagnosed and resolved **critical** issues in", `did`/`created` → "Architected and implemented", `helped with` → "Collaborated on developing".
- Probe: *"Fixed bugs in the React dashboard"* became *"Diagnosed and resolved critical issues in bugs in the React dashboard"*. That is ungrammatical and claims severity the user never stated.
- `is_bullet` (`:168`) treats any line containing a skill as a bullet, so skills lines and headers can be rewritten too.
- The `changes_made` text claims "industry-standard STAR action verbs". Not acceptable under a "zero mock" goal. **CUT.**

### 2.5 Prompt edits (instruction bar)
- `apply_simple_prompt` (`resume_tailoring_service.py:38-86`) is a keyword router.
  - "shorten/concise" truncates to the first 25 lines (`:61`). That deletes content, it doesn't shorten. A 14-line resume is unchanged; a 60-line resume loses everything after line 25.
  - "emphasize X" and "tailor" both call `_prioritize_lines`, so they share the destructive reorder from 2.2.
  - "remove X" is a substring line delete (reasonable).
- **Chaining bug:** prompting on an unreviewed draft creates a new version with `base_content=version.content` (`resume_studio_router.py:221-223`). The new draft's diff only shows the latest edit, so approving it silently approves the previous draft's unreviewed changes. Reproduced: base `A,B,C`, draft `C,A,B`, prompt adds `D`, reject everything, approved = `C,A,B`.
  - The manual-draft endpoint handles this correctly (`:257`, `base_content = version.base_content if draft`). The prompt endpoint should do the same.

### 2.6 Upload and parsing
- Validation is good:
  - Extension allow-list (pdf/docx), 10 MB cap read with `read(MAX+1)`, magic bytes `%PDF` / `PK` (`resume_router.py:36-47`).
  - UUID storage names; file deleted on failure; career-track failure is non-blocking.
- Gaps:
  - There is no page-count or decompressed-size limit. A DOCX zip bomb or a 2,000-page PDF will be fully processed in-request.
  - No client-side size check (`UploadResume.jsx:207-212`).
  - The 422 message says "No readable text was found in this PDF" even for DOCX (`:62`).
  - Scanned PDFs get an honest 422 (no OCR).
  - Files are stored on local disk at `backend/data/resumes`, which won't survive multi-instance or ephemeral deploys.
  - `stored_filename` is exposed in `ResumeResponseModel`.
- **Data-loss bug:** `TextCleaner.clean_text` runs NFKD and then `remove_non_ascii` (`text_cleaner.py:29-31,47`). Effects:
  - Strips `•` bullets, so every uploaded resume has zero bullet markers. ATS `action_metrics` is pinned at 8/25 with "No standard bullet points detected (-15 pts)", Evidence review shows "0 of 0 detected bullets", and exported PDFs have no bullets.
  - Strips `–`/`—` (date ranges become "2021 2025"), `₹`/`€`, and accents ("José" → "Jose"). Non-Latin names vanish entirely.
  - `resume_text_signals.BULLET_MARKER` explicitly supports `•`/`–`, but it never sees them.
- `extract_docx_text` ignores headers, footers, and text boxes, where many templates place the name and contact block.

### 2.7 Candidate profile
- REAL and simple. Stores target roles, locations, and employment types; skills are the union of extracted resume skills with source resume IDs (`candidate_profile_service.py`). Inherits the skill-extractor false positives (`go`, `r`, `c`).
- There is no way to remove a wrongly extracted skill.

### 2.8 Career-track classifier (`backend/analysis/`)
- It is used: upload runs `suggest_career_tracks` through LangGraph. The pickles are SHA-256-verified before `pickle.load`, which is good hygiene.
- The model is weak, as `analysis/README.md` admits: the 962-row Kaggle set has only 166 unique resumes, uses a random split, and has 25 categories including "Advocate", "Arts", and "Health and fitness".
- Probe: a clearly backend/full-stack resume (FastAPI, React, Docker, PostgreSQL) was classified **"Data Science" at 0.9977**. The UI shows "99% Signal" with a progress bar under "Model inferences from your parsed accomplishments" (`UploadResume.jsx:707-742`).
- Overconfident, wrong, and stored as `resume_category`. **CUT** from runtime. If role suggestions are wanted, use an LLM over a curated role taxonomy with evidence citations, or simple skill-cluster rules without fake confidence.

### 2.9 ATS scorer ("Resume checks")
- Deterministic 25/35/25/15 rubric (`ats_scorer_service.py`). The WIP UI labels it honestly as "CareerPilot rubric for resume text and job keywords" (`ResumeStudio.jsx:397`). Its numbers are weakly meaningful:
  - Bullet section is broken on uploaded text (2.6).
  - Without a JD, having 6 or more vocab skills earns 30/35 (`:110`), which inflates the score.
  - The feedback says "-15 pts" while the code deducts 17 (`:147-148`).
  - Name detection is "first line has 2 or more words".
  - Section detection needs exact header lines from a fixed list.
- It does **not** simulate any real ATS (Workday, Greenhouse, Lever, iCIMS). None of those produce a 0-100 score this way. The response field is still called `ats_score`; rename it to `resume_check_score` to avoid implying an ATS pass rate.
- `_version_response` recomputes the score for every version on every list call (`resume_studio_router.py:395-399`). That is O(versions × vocab regex); fine now, slow later.

### 2.10 Evidence review (ex-Recruiter X-ray): heatmap, F-pattern, personas
- HEAD (`1edc4fb`) shipped a `ScreenProbabilityDial`: base score 65 plus green-flag bonuses minus fluff penalties, clamped to 15-95 and labelled "Simulated 6s initial glance pass probability". It also had three canned "persona verdicts" ("PASSED (Instant Callback)", "DISQUALIFY / PASS OVER") chosen by thresholds. None of that was grounded in any data. **The WIP removed all of it** (no heatmap, F-pattern, or persona strings remain in the working tree). Keep it removed.
- The current service (`recruiter_xray_service.py`) is an honest heuristic:
  - Buzzword list with line-cited excerpts and non-fabricating suggestions.
  - Measured-bullet detection.
  - Job keyword alignment with evidence excerpts.
- The WIP also added auth and a 50k length cap. KEEP. Its usefulness depends on fixing bullet preservation (2.6).

### 2.11 Bullet enhancer ("Polish bullet")
- `bullet_enhancer_service.py` strips "I/We", swaps 3 openings (`worked on`/`helped with` → "Contributed to", `fixed` → "Resolved"; `created` → "Created" is a no-op), fixes tech casing, and adds a period. It returns an empty `situation`/`task` and a prompt to add the outcome.
- It is honest (no invented metrics; the WIP removed the old fabrication) but nearly a no-op. The Sparkles icon oversells it. Either make it a real guarded LLM rewrite with "facts needed" questions (see feature 1), or rename it "Tidy wording".
- `target_role` is accepted but unused.

### 2.12 Diff review and versions
- Server diff is `difflib.SequenceMatcher` over lines (`resume_diff_service.py`). Every change must be explicitly accepted or rejected (`apply_change_decisions` raises otherwise), and approved versions are immutable new rows. The FE gates the approve button on `reviewProgress().complete`. Solid.
- The FE "Changes" preview `computeDiffLines` (`ResumeStudio.jsx:49-83`) compares by index. One inserted line marks every following line as removed and re-added. Use an LCS diff (e.g. `diff` npm package) or reuse the server's opcodes.
- Versions are not filtered by the selected resume (`ResumeStudio.jsx:889-901` loads all versions; `activeVersion` stays on another resume's version when the select changes). Resumes are labelled "Resume 1/2" although `original_filename` is available.

### 2.13 Export
- **PDF:** `generate_ats_pdf` (ReportLab Platypus, single-column, Helvetica, escaped XML) produces a valid PDF. Verified: it starts with `%PDF-` and round-trips through pypdf with text intact. It renders the user's actual version text, but name = first line and bullets only for `-`, `*`, `•` lines, both of which are broken by 2.2 and 2.6. Helvetica covers only Latin-1, which matters once the cleaner stops stripping non-ASCII; embed a TTF such as DejaVu or Noto.
- **DOCX "same template":** `create_tailored_docx` (`docx_resume_service.py:15-36`) overwrites the N-th non-empty paragraph with the N-th approved line. Probe: deleting one bullet shifted every following line into the wrong style. "SKILLS" was rendered as a List Bullet and "Python, React" as Heading 1. A reorder (the default tailoring) scrambles every style.
  - It writes the ASCII-stripped `resume.raw_text` lines back, so an *unchanged* export still loses em-dashes and accents. "Built REST APIs — FastAPI" became "Built REST APIs FastAPI".
  - The `len(paragraphs) < len(base_lines)` check (`:23`) is the only guard. Fix: map by `SequenceMatcher` opcodes (replace → edit that paragraph's runs; delete → remove paragraph; insert → clone the neighbour paragraph's style), using un-cleaned paragraph text as the base.
- **Direct "draft PDF"** (`resume_studio_router.py:107-116`) has no auth, no size cap, and exports unreviewed text. Acceptable as a "draft" feature but must be authenticated and capped. Note that `Applications.jsx:1317` also uses it.
- **FE error handling:** with `responseType: 'blob'` (`api.js:132-137,155-163`), `err.response.data` is a Blob, so server `detail` messages like "The original DOCX template is missing." or "Review every proposed change…" never appear (`ResumeStudio.jsx:1033-1034,1058-1059`). Parse the blob text on error.

### 2.14 Auth and limits
Unauthenticated endpoints in this router:
- `POST /resume-studio/score-live`
- `/enhance-bullet`
- `/export-pdf-direct`
- `/application-pack`

None has length caps (`ScoreLiveRequest`, `EnhanceBulletRequest`, `ExportPdfDirectRequest`, `ApplicationPackRequest` have no `max_length`). `ResumePromptRequest.instruction` and `ResumeAnalysisRequest.job_description` are also uncapped. Together these are an open CPU/DoS surface (ReportLab on megabytes of text, about 150 regexes per extraction).

---

## 3. FE↔BE mismatches

| FE call (`api.js`) | Endpoint | Status |
|---|---|---|
| `uploadResume` | `POST /resume/upload` multipart | OK. axios 1.13 drops the explicit multipart header for FormData so the boundary is set. |
| `getAllResumes` / `deleteResume` | `GET /resume/all`, `DELETE /resume/{id}` | OK |
| `getCandidateProfile` / `updateCandidateProfile` | `GET/PUT /profile` | OK (shape `{target_roles, preferred_locations, employment_types, skills, skill_sources, id}`) |
| `analyzeResumeForJob` | `POST /resume-studio/analyze` | OK shape; output content is destructive (2.2) |
| `getResumeVersions` | `GET /resume-studio/versions` | OK, but FE never passes `resume_id`, so versions are not scoped (2.12) |
| `saveResumeDraft` | `POST /versions/{id}/draft` | OK |
| `promptResumeVersion` | `POST /versions/{id}/prompt` | OK shape; base-content chaining bug (2.5) |
| `reviewResumeVersion` | `POST /versions/{id}/review` | OK. `buildReviewPayload` would send `'pending'` (422 from the `Literal`), but the FE gates on completeness first. |
| `downloadResumeVersion` | `GET /versions/{id}/download` (blob) | Works; **error `detail` lost** (Blob) |
| `exportPdfDirect` | `POST /export-pdf-direct` (blob) | Works; error detail lost; endpoint unauthenticated |
| `enhanceBullet` | `POST /enhance-bullet` | OK fields; `target_role` ignored server-side |
| `reviewResumeEvidence` | `POST /evidence-review` | OK. FE reads `wording_findings`, `measured_bullets`, `bullets_count`, `ats_diagnostic`, `job_alignment.{has_target,matched_skills[{skill,excerpts}],required_gaps,other_gaps}`, all returned. |
| `scoreResumeLive` | `POST /score-live` | **DEAD in FE** (exported, never imported) |
| (none) | `POST /recruiter-xray` (deprecated alias) | DEAD |
| `getApplicationPack` (Applications page) | `POST /application-pack` | Works; unauthenticated; template output (other slice) |

Other FE issues:
- `UploadResume.jsx:56` renders "Reading {fileName}**?**". The ellipsis was lost to an encoding error, and the "no mojibake" test doesn't catch it.
- `UploadResume.jsx:3` has an unused `useReducedMotion` (the only eslint error in slice files).
- The copy "Extracting Evidence AST…", "AST skills cloud", and "Extracted AST skills **verified**" (`:344,380,603,801`) is misleading: there is no AST and nothing is verified.
- "DOCX preserves high-fidelity layout" (`:269`) is untrue given 2.13.

---

## 4. Test results

Environment: no `pytest` in `.venv` (it isn't a dependency), and `uv run --extra dev` fails (no `dev` extra). The tests are `unittest`-based.

- Slice unit tests:
  - Command: `cd backend && ../.venv/Scripts/python.exe -m unittest tests.test_ai_tailoring_service tests.test_ats_pdf_service tests.test_ats_scorer_service tests.test_bullet_enhancer_service tests.test_candidate_profile_service tests.test_career_track_classifier tests.test_docx_resume_service tests.test_recruiter_xray_service tests.test_resume_career_track_integration tests.test_resume_diff_service tests.test_resume_tailoring_service tests.test_skill_extractor`
  - Result: **36 tests, OK**.
- Router-level tests:
  - Command: `tests.test_cover_letter_service tests.test_live_scoring tests.test_product_workflow_integration tests.test_agent_orchestration_evals tests.test_application_ownership`
  - Result: **25 tests, OK**.
- Full backend:
  - Command: `python -m unittest discover -s tests -p "test_*.py"`
  - Result: **192 tests, 1 error**. `test_migration_contract` fails because the Alembic `script_location` is cwd-relative (`backend\migrations` not found when run from `backend/`). Not in this slice.
- Frontend:
  - `npm test` (node --test): **30/30 pass**.
  - `eslint` on the slice pages: 1 error (unused import, `UploadResume.jsx:3`).
- **Coverage gaps:** tests pass while the critical bugs exist. No test covers:
  - upload text with `•` bullets through the cleaner;
  - that `tailored_text` keeps the name/contact first;
  - DOCX export after a line deletion;
  - prompt-on-draft chaining;
  - truth guard against invented employers or reused numbers.
- Probe scripts were run from a temp directory (outside the repo) to reproduce every finding above. No source files were modified.

---

## 5. Required fixes

### P0 (blocks "zero mock / real product")
1. **Restore a real LLM path with honest failure.**
   - Make the model configurable (`GEMINI_MODEL` env, defaulting to a currently supported Flash model). Use `httpx` with the `x-goog-api-key` header and Gemini structured output (`response_schema`).
   - On missing key, HTTP error, or guard failure, return an explicit error or `{"provider":"none","reason":...}` to the UI. Never return the silent verb-swap.
   - Add a `provenance` field (`llm:<model>` / `rule:<name>`) to every generated version and show it in the UI.
2. **Replace "Analyze resume" line reordering** with real tailoring.
   - Parse the resume into sections and bullets.
   - Have the LLM propose per-bullet rewrites tied to JD requirements, each citing source bullet IDs.
   - Never move lines across sections or above the header. Until that lands, make `/analyze` produce **zero content changes** and only the evidence map and gaps.
3. **Stop destroying text at upload.**
   - `clean_text` must keep Unicode. Remove `remove_non_ascii`; use NFC instead of NFKD.
   - Normalize bullet glyphs (`• ▪ ● – ◦ `) to a canonical `- ` marker rather than deleting them.
   - Re-extract existing resumes from the stored files with a migration or backfill.
   - Embed a Unicode TTF in the PDF export.
4. **Fix DOCX export:** map approved changes onto paragraphs via diff opcodes (replace, delete, insert-with-cloned-style) against the *original* paragraph text, not positional overwrite of cleaned text. Add a test for delete, insert, and reorder.
5. **Cut the deterministic STAR fallback** (`ACTION_VERB_MAP`, `_deterministic_star_tailor`) and the "shorten = first 25 lines" branch.
   - Free-form instructions without an LLM should return 503 with the message "AI editing is unavailable".
   - Keep the honest deterministic commands (`remove`, `move <section> first`) but make them section-aware.
6. **Fix prompt-on-draft chaining:** in `prompt_resume_version`, use `base_content = version.base_content if version.approval_status == "draft" else version.content` and diff against that (mirror `save_manual_resume_draft`).
7. **Auth and limits:**
   - Require `get_current_user` on `/score-live`, `/enhance-bullet`, `/export-pdf-direct`, `/application-pack`.
   - Add `max_length` to every text field (50k resume and JD, 2k instruction, 1k bullet).
   - Cap PDF pages (e.g. 10) and DOCX uncompressed size before parsing.

### P1
8. **Strengthen the truth guard into a claim-level guard.**
   - Have the LLM return each rewritten bullet with `source_bullet_ids`.
   - Verify that each number appears in the **cited source bullet** (not anywhere in the resume), that each named entity (org, product, title) exists in the source (cheap capitalized-span or NER diff), and that each vocab skill is in the source.
   - Have a second, cheap LLM "entailment" pass flag unsupported qualitative claims ("led", "critical", "enterprise").
   - Show flagged spans in the diff UI instead of silently discarding them.
9. **Remove the career-track classifier** from upload and UI (or hide confidence). Drop the pickles from runtime; keep the notebook as research only.
10. **Skill extractor precision:**
    - Context-gate ambiguous tokens (`go`, `r`, `c`, `swift`, `rust`, `express`, `spring`). Require list/skills-section context or casing (`Go`, `R`).
    - Let users delete wrong skills on the profile.
11. **ATS scorer honesty:**
    - Rename `ats_score` to `resume_check_score`.
    - Fix the bullet dependency, the no-JD inflation (30/35 for 6 or more skills), and the "-15 pts" text.
    - Show the rubric as checks (pass/fail lists) rather than a pseudo-precise 0-100 grade.
12. **FE:**
    - Parse Blob errors for downloads.
    - Use an LCS diff in the preview.
    - Scope versions to the selected resume and show `original_filename`.
    - Fix the "Reading …?" mojibake and the AST/"verified"/"high-fidelity layout" copy.
    - Fix the eslint error.
13. **Prompt-injection hygiene:** wrap resume, JD, and instruction in tagged delimiters. Add a system instruction that content inside the tags is data. Truncate the JD. Strip zero-width and control characters.

### P2
14. Delete dead code:
    - `_create_pdf`, the `/recruiter-xray` alias, `scoreResumeLive` (FE) or its endpoint;
    - `extract_chunks`, `clean_for_embeddings`, `semantic_extract`;
    - the unused `Resume` columns (Alembic migration).
15. Add a `pytest` dev dependency or document the `unittest` command. Fix the cwd-relative Alembic path in `test_migration_contract`.
16. Move resume storage behind a storage interface (local/S3) and stop exposing `stored_filename`.
17. Cache or persist the ATS diagnostic per version instead of recomputing on every list call.
18. Make the bullet enhancer either the guarded LLM rewrite (feature 1) or rename it "Tidy wording" and drop the Sparkles icon.
19. Parse DOCX headers, footers, and text boxes for name and contact.

---

## 6. Proposed new features

### Feature 1: Evidence-cited tailored resume (per job)
Data/LLM approach:
- Parse the upload into a structured resume: sections, roles, and bullets with stable IDs.
- For a selected job, one structured-output Gemini call returns per-bullet proposals, each shaped as `{bullet_id, rewritten, jd_requirement_ids, source_bullet_ids, new_facts_needed[]}`.
- The claim-level truth guard (P1-8) validates every proposal. Anything needing a new fact is returned as a **question** ("What was the latency before and after?") instead of an invented metric.

Backend:
- New `resume_structure` table (or JSON on `Resume`).
- `POST /resume-studio/tailor` replaces `/analyze`. It reuses `ResumeVersion` plus the existing diff/review pipeline, with `changes[].citations`.

UI:
- The existing ChangeReview gains per-change chips: "Addresses: 'Experience with REST APIs' (JD)" and "Source: Acme intern bullet 2".
- Flagged spans appear in amber, with inline "answer question to unlock this rewrite" fields.

Feasibility: high. Most plumbing (versions, review gate, export) exists, and the work is mainly the parser, the prompt, and the guard (~1-1.5 weeks).

### Feature 2: Real ATS parse simulation ("What the ATS sees")
Data approach, with no fake score:
- Run the user's **original uploaded file** through 2-3 real open parsers: pypdf text order, `pdfminer.six` layout extraction, and an open-source resume parser (e.g. pyresparser-style section and entity extraction).
- Show side by side what each extracts: name, email, phone, each job's title, company, and dates, education, and skills.
- Flag concrete parse failures:
  - contact block living in a header/footer or text box;
  - multi-column reading-order scramble (detected by comparing extraction orders);
  - dates not matching common patterns;
  - image-only text.

Backend: `POST /resume/{id}/parse-check`, cached per file hash.

UI: a three-column "Parser view" with red highlights on fields that came out empty or garbled, plus one-click fixes where safe (e.g. "move contact out of header" in the DOCX).

Feasibility: medium-high. This is genuinely useful because it replaces the fictional ATS score with observable facts.

### Feature 3: Resume version to outcome tracking (A/B linked to applications)
Data approach:
- `Application.resume_id` already exists. Add `resume_version_id` and require choosing an approved version when marking an application "applied".
- Aggregate response rate (screen or interview vs. rejected or ghosted) per version and per change type (e.g. "projects-first ordering", "quantified bullets").
- Show results only above a minimum sample size (e.g. 5 or more applications), with Wilson confidence intervals. No LLM is needed; an optional LLM summary can explain the differences between the two best versions.

Backend: migration, `GET /resume-studio/versions/outcomes`.

UI:
- A version-history row shows "Sent to 7 · 2 interviews · 1 pending".
- A compare drawer diffs two versions alongside their outcomes.

Feasibility: high (data model mostly exists). Value grows with usage and is honest about small samples.

### Feature 4: Interview-defensibility check per bullet
LLM approach:
- For each approved bullet, generate the 2-3 follow-up questions an interviewer would most likely ask ("How did you measure 300 users?", "Why FastAPI over Flask?").
- The student records a short typed answer. The LLM grades only *consistency with the bullet* (not correctness of tech opinions) and flags bullets the student cannot back up.
- The grounding source is the bullet text plus linked GitHub evidence (existing `github_evidence` flow).

Backend: `POST /resume-studio/versions/{id}/defensibility`, storing Q&A per bullet ID. Coordinate with the Applications slice's "stress test" to avoid duplication; this is the resume-side, pre-application version.

UI: a per-bullet shield badge (green: answered and consistent, amber: unanswered, red: inconsistent) inside the editor gutter, with a focused practice drawer.

Feasibility: medium (one structured LLM call per bullet batch). It directly reinforces the product's "truth-first" positioning.

---

Sources: [Gemini deprecations (Google AI Studio)](https://aistudio.google.com/docs/deprecations), [gemini-2.0-flash shut down Jun 1, 2026](https://manifest.build/models/gemini-api/gemini-2.0-flash/)
