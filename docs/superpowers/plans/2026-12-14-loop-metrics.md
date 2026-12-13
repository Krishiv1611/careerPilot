# Loop Metrics Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A read-only command that computes weekly active appliers and follow-up completion from the application event log, with tests that pin both definitions, documented in the README without any usage figures.

**Architecture:** A pure-read service module (`services/loop_metrics_service.py`) computes both metrics for one calendar week using each user's own time zone; a thin `scripts/loop_metrics.py` CLI wraps it. No schema, API or UI change.

**Tech Stack:** Python 3.12, SQLAlchemy, `unittest` with the existing `ApiHarness` (SQLite), argparse.

**Spec:** `docs/superpowers/specs/2026-12-14-loop-metrics-design.md`

## Global Constraints

- Read-only: the service and script never write, commit, or enqueue.
- Week windows are Monday 00:00 → next Monday 00:00 in each user's `users.timezone` (default `Asia/Kolkata`), built with `reminder_service.user_zone` and `reminder_service.as_utc`, as `weekly_review_service.build_review` does.
- Rate and interval only when `due >= MIN_SAMPLE` (5); reuse `weekly_review_service.wilson_interval` and `MIN_SAMPLE`; otherwise both `None`.
- Completion grace period: 7 days after the due moment.
- Terminal statuses: `application_service.TERMINAL_APPLICATION_STATUSES`.
- The README must not contain any usage figure from these metrics.

## Review Focus

1. **Completed early, then snoozed** — user marks done on day 5 of 7, snooze sets a new date: the original counts as due *and completed*. Pinned in Task 1 `test_done_before_due_then_snoozed_counts_completed`.
2. **Follow-up cleared before it arrives** (`follow_up_set` with `date: null`) — not counted as due. Pinned in Task 1 `test_cleared_follow_up_not_due`.
3. **IST boundary** — an Applied at Sunday 23:30 IST (18:00 UTC) belongs to that week, not the next. Pinned in Task 1 `test_week_uses_user_timezone`.
4. **One user, many Applied events** counts once toward weekly active appliers. Pinned in Task 1 `test_active_appliers_are_distinct_users`.
5. **Application that closed (Rejected) before its follow-up date** — excluded from `due`. Pinned in Task 1 `test_terminal_application_excluded`.

---

### Task 1: Loop metrics service

**Files:**
- Create: `backend/services/loop_metrics_service.py`
- Test: `backend/tests/test_loop_metrics.py`

**Interfaces:**
- Consumes: `ApplicationEvent` (`kind`, `from_status`, `to_status`, `data`, `occurred_at`, `id`, `user_id`, `application_id`); `follow_up_set` events carry `data["date"]` = ISO UTC datetime string or `None`; `follow_up_done` events mark completion; `record_event(db, application, kind, *, occurred_at=None, from_status=None, to_status=None, **data)` for fixtures.
- Produces:
  - `weekly_active_appliers(db, week_start: date) -> int`
  - `follow_up_completion(db, week_start: date) -> dict` → `{"due": int, "completed": int, "rate": float | None, "ci": [float, float] | None}`
  - `loop_metrics(db, week_start: date) -> dict` → `{"week": "YYYY-MM-DD" (the Monday), "weekly_active_appliers": int, "follow_ups": <follow_up_completion dict>}`
  - All three normalize `week_start` to its Monday (`weekly_review_service.monday`).

- [ ] **Step 1: Write the failing tests** in `backend/tests/test_loop_metrics.py`

Fixtures: `ApiHarness`; users created with `make_user` (timezone defaults to `Asia/Kolkata`); week `date(2026, 12, 7)` (Monday). A helper `app(user, status="Applied")` adds an `Application`; events are written with `record_event(..., occurred_at=...)` and `follow_up_set` data `date=<utc datetime>.isoformat()` or `None`.

```python
def test_active_appliers_are_distinct_users(self):
    # user A: two Applied events in the week; user B: one; user C: Applied the week before
    self.assertEqual(2, weekly_active_appliers(self.db, date(2026, 12, 9)))  # any day normalizes to Monday

def test_week_uses_user_timezone(self):
    # Applied at 2026-12-13 18:00 UTC = Sunday 23:30 IST
    self.assertEqual(1, weekly_active_appliers(self.db, date(2026, 12, 7)))
    self.assertEqual(0, weekly_active_appliers(self.db, date(2026, 12, 14)))

def test_follow_up_due_and_completed_within_grace(self):
    # set on Dec 1 for due 2026-12-08 (IST); done at due + 6 days -> completed;
    # second app due Dec 9, done at due + 8 days -> due but not completed
    result = follow_up_completion(self.db, date(2026, 12, 7))
    self.assertEqual({"due": 2, "completed": 1, "rate": None, "ci": None}, result)

def test_superseded_date_not_due(self):
    # set for Dec 8, then on Dec 5 re-set to Dec 20 -> nothing due in the Dec 7 week
    self.assertEqual(0, follow_up_completion(self.db, date(2026, 12, 7))["due"])

def test_cleared_follow_up_not_due(self):
    # set for Dec 8, then on Dec 5 follow_up_set with date=None
    self.assertEqual(0, follow_up_completion(self.db, date(2026, 12, 7))["due"])

def test_done_before_due_then_snoozed_counts_completed(self):
    # set for Dec 8; follow_up_done Dec 6; follow_up_set (snooze) Dec 6 -> Dec 13;
    # follow_up_done Dec 14 for the snoozed date (within grace)
    result = follow_up_completion(self.db, date(2026, 12, 7))
    self.assertEqual((2, 2), (result["due"], result["completed"]))  # Dec 8 and Dec 13 both due and completed

def test_terminal_application_excluded(self):
    # follow-up due Dec 9; status_changed to Rejected on Dec 8
    self.assertEqual(0, follow_up_completion(self.db, date(2026, 12, 7))["due"])

def test_rate_and_interval_from_five_due(self):
    # 5 due, 5 completed
    result = follow_up_completion(self.db, date(2026, 12, 7))
    self.assertEqual(1.0, result["rate"])
    self.assertEqual(list(wilson_interval(5, 5)), result["ci"])

def test_loop_metrics_shape(self):
    self.assertEqual({"week": "2026-12-07", "weekly_active_appliers": 0,
                      "follow_ups": {"due": 0, "completed": 0, "rate": None, "ci": None}},
                     loop_metrics(self.db, date(2026, 12, 10)))
```


- [ ] **Step 2: Run to verify they fail**

Run (repo root, with the README's test env vars set): `uv run --no-sync python -m unittest discover -s backend/tests -p test_loop_metrics.py`
Expected: ImportError, `services.loop_metrics_service` missing.

- [ ] **Step 3: Implement the three functions** in `backend/services/loop_metrics_service.py`

Iterate users (`select(User)`), per user build the local window, and read that user's events ordered by `(occurred_at, id)`. Follow-up rule per application:

```
for each follow_up_set S with a non-null date D (due moment, UTC):
    local_due = D in user zone; skip unless week_start <= local_due.date() < week_start + 7
    done = first follow_up_done with occurred_at >= S.occurred_at (tie: id > S.id)
    next_set = first follow_up_set after S
    if next_set and next_set.occurred_at < D and not (done and done.occurred_at <= next_set.occurred_at): skip  # superseded
    status_at_due = to_status of last status_changed with occurred_at <= D
    if status_at_due in TERMINAL_APPLICATION_STATUSES: skip
    due += 1; completed += 1 if done and done.occurred_at <= D + 7 days
```

Compare datetimes through `as_utc` (SQLite returns naive values).

- [ ] **Step 4: Run to verify they pass**

Run: same command. Expected: `OK`, 9 tests.

- [ ] **Step 5: Commit**

```bash
git add backend/services/loop_metrics_service.py backend/tests/test_loop_metrics.py
git commit -m "feat(metrics): weekly active appliers and follow-up completion"
```

---

### Task 2: `loop_metrics` command and README

**Files:**
- Create: `backend/scripts/loop_metrics.py`
- Modify: `README.md` (§ "Measured engineering results" table + new "Loop metrics" subsection after it)
- Test: `backend/tests/test_loop_metrics.py` (add `LoopMetricsCommandTests`)

**Interfaces:**
- Consumes: `loop_metrics(db, week_start)` from Task 1; `models.database.SessionLocal`.
- Produces: `main(argv: list[str] | None = None, *, session_factory=SessionLocal, today: date | None = None) -> int`; module runnable as `python -m scripts.loop_metrics` from `backend`.
  - `--week YYYY-MM-DD`: single week. Default: last complete week = `monday(today) - 7 days`, `today` defaulting to the current UTC date.
  - `--weeks N` (1–52): the N most recent complete weeks, oldest first. Mutually exclusive with `--week`.
  - `--json`: print one JSON array of `loop_metrics` dicts. Otherwise one line per week:
    `Week of 2026-12-07: 3 active appliers · follow-ups 4/6 completed` and, when `rate` is set, ` (67%, 95% CI 30–90%)`; when `due == 0`, `follow-ups none due`.

- [ ] **Step 1: Write the failing tests**

```python
def test_default_is_last_complete_week_and_text_output(self):
    # session_factory bound to the harness engine; today=date(2026, 12, 16)
    code, out = run_main([], today=date(2026, 12, 16))
    self.assertEqual(0, code)
    self.assertTrue(out.startswith("Week of 2026-12-07: "))

def test_weeks_json_oldest_first(self):
    code, out = run_main(["--weeks", "3", "--json"], today=date(2026, 12, 16))
    self.assertEqual(["2026-11-23", "2026-11-30", "2026-12-07"], [row["week"] for row in json.loads(out)])

def test_week_and_weeks_are_exclusive(self):
    with self.assertRaises(SystemExit):
        run_main(["--week", "2026-12-07", "--weeks", "2"])

def test_command_never_writes(self):
    # count rows in application_events and users before/after main(); equal
```

`run_main` captures stdout with `contextlib.redirect_stdout` and passes a `sessionmaker` bound to `ApiHarness().engine`.

- [ ] **Step 2: Run to verify they fail** — same command; expected ImportError for `scripts.loop_metrics` (tests run with `backend` on `sys.path` via `support`).

- [ ] **Step 3: Implement `main`** in `backend/scripts/loop_metrics.py` following `scripts/seed_companies.py` (argparse, module docstring as description, `if __name__ == "__main__": raise SystemExit(main())`). Open the session read-only with `session_factory()` in a `with` block and never commit.

- [ ] **Step 4: Run to verify they pass** — expected `OK`, 13 tests.

- [ ] **Step 5: Update the README**
  - Table: replace the backend and frontend rows' figures with the current totals from running the full suites now (backend: `Ran N tests … OK (skipped=2)`; frontend: node `ℹ pass` + vitest `Tests … passed`), and change "through Plan 3 Task 6" to "with Plan 3 complete".
  - Table: add row `Loop metrics` | `Weekly active appliers and follow-up completion computed from the application event log; definitions pinned by 13 tests. No user figures are published: the deployment has no real users yet.` | `Run python -m scripts.loop_metrics --weeks 4 from backend against the database.`
  - New `### Loop metrics` subsection: the two definitions from the spec (items 3 and 4, in plain words, including the 7-day grace period, superseded dates, early completion, terminal exclusion, and the n ≥ 5 rule), and the command with its three options.
  - Do not add a resume bullet for these metrics.

- [ ] **Step 6: Full verification**

Run the backend suite and repo-level suite from the README's Verification section. Expected: `OK (skipped=2)` and `OK`.

- [ ] **Step 7: Commit**

```bash
git add backend/scripts/loop_metrics.py backend/tests/test_loop_metrics.py README.md
git commit -m "feat(metrics): loop_metrics command; document definitions in README"
```
