# Loop metrics — design

**Size:** small change. **Status:** awaiting approval.

## Intent

The master plan gates Plan 4 on two Plan 3 loop metrics: weekly active appliers and follow-up completion. CareerPilot is deployed but has no real users, so there are no honest numbers to publish. The goal is to make the measurement exist and be provably correct, and to document it in the README's engineering results without claiming any usage figures.

- **Goals:** a reproducible command that computes both metrics from the application event log; tests that pin the definitions on known data; README documentation of the definitions and command; the stale test-count rows in the README brought up to date.
- **Non-goals:** a dashboard, admin role, or API endpoint; analytics vendors; per-user display.
- **Anti-goals:** any README figure or resume bullet that reads as real usage. Seeded or synthetic data presented as measurement.

## Approaches

- **A. Measure, test, document without figures (chosen).** Builds the measurement now, so it works from the first real user; nothing claimed is untrue.
- B. Seeded demo database with reported figures. Rejected: would read as usage numbers and not survive an interviewer's question.
- C. Skip, waive the Plan 4 gate, go to Proof Graph. Rejected: leaves the follow-up logging gap, so early users' history would be unmeasurable.

## Decided

1. **No logging change needed.** (Corrected while planning.) The automatic +7-day follow-up set on Applied already flows through `_update_event_field` in `application_router.update_application_status`, which records a `follow_up_set` event (labelled `source="user"`). Follow-up history is therefore complete in the event log; the metrics read it as is.
2. **Command:** `python -m scripts.loop_metrics` from `backend`, reading `DATABASE_URL`. Read-only.
   - `--week YYYY-MM-DD` (any date; normalized to its Monday). Default: last complete week.
   - `--weeks N` prints the N most recent complete weeks. `--json` for machine output.
3. **Weekly active appliers (week W):** distinct users with at least one `status_changed` event to `Applied` whose `occurred_at` falls in W, using each user's own time zone for the Mon 00:00–Mon 00:00 window (same boundaries as the Weekly Review).
4. **Follow-up completion (week W):**
   - A follow-up *comes due* in W when the date most recently set for an application (latest `follow_up_set` at or before that date) falls in W in the user's time zone, and the application was not in a terminal status at that date.
   - A date replaced (or cleared) by a later `follow_up_set` before it arrives is superseded and not counted — unless a `follow_up_done` came first, since completing early and snoozing is a completed follow-up, not a skipped one.
   - It is *completed* if a `follow_up_done` event for that application occurs on or after the setting event, before any later `follow_up_set` replaced it, and no later than 7 days after the due date. (Added after final review: one completion must not credit two dates.)
   - Report `completed / due` with the count. The rate and Wilson 95% interval are shown only when `due ≥ 5`, reusing the Weekly Review's `wilson_interval` and `MIN_SAMPLE`.
5. **README:** a "Loop metrics" subsection with both definitions and the command, stating plainly that there are no user figures yet. One table row describing the instrumentation and the test count that pins it. Update the backend and frontend test-count rows to current totals.

## Left to the builder

Module layout (a service function the script wraps is preferred so tests call it directly); exact output formatting; test fixture design, which must cover time-zone boundaries, superseded dates, snoozes, terminal applications, and the small-sample cutoff.
