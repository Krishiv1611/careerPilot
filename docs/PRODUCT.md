# CareerPilot — Product

Single source of truth. Superseded docs live in docs/archive/.

## Who it is for

Indian CS students and freshers (final-year, recent graduates, 0–2 years) applying to software, data, and adjacent engineering roles — mostly on campus-adjacent timelines, often on mid-range Windows laptops, often without a referral network.

## Job to be done

"Help me find roles I'm actually eligible for while they're fresh, apply with a resume that's tailored but still true, and keep every application moving until I get an offer."

## Core loop

```
DAILY (2–5 min)     Fresh for you — new eligible roles from employer boards, ranked by fit
                    Triage: Save / Skip / Watch company
        │
TODAY QUEUE (≤3)    1. Apply to the top saved role → Application Pack (tailored resume + letter)
                    2. Follow-up due → drafted, one click
                    3. Interview soon → practice from the JD and your own bullets
        │
EVENTS              Applied / Interview / Rejected / Offer update the tracker and schedule the next action
        │
WEEKLY (Sunday)     Funnel and what's working (resume version, source, role), top market gap → one proof sprint
```

North star: weekly active appliers (users who create or advance at least one application in a week).
Activation: a tracked application with a tailored resume in the first session.

## Navigation

Today · Jobs · Applications · Profile & Proof · Settings (Growth folds into Profile & Proof).

## Principles

1. **Nothing fake.** Every number comes from the user's data or a cited source. A missing key or provider failure shows an honest "unavailable" state, never generated-looking filler.
2. **Every suggestion shows its evidence.** Tailored lines cite the resume line they came from; job facts cite the posting sentence.
3. **The user's resume stays theirs.** Nothing is invented; claims the guard can't verify are flagged, not silently inserted.
4. **Nothing is sent without the user.** CareerPilot drafts; the user sends.
5. **Calm, document-first interface.** Light-first monochrome, one accent, motion only to explain change.

## Decisions (ratified 2026-12-09)

- **Merge** match / studio analyze / evidence-review / score-live / pre-mortem → one persisted **Fit Report**. "ATS score" → **Resume checks**.
- **Merge** cover letter / application pack / outreach / screening answers → one per-application **Application Pack**, frozen when the user marks Applied.
- **Merge** GitHub paths → public-username path by default; the GitHub App path is optional ("Private repositories").
- **Cut**: `/resume-studio/score-live`, `/enhance-bullet`, `/export-pdf-direct`, `/recruiter-xray`, deterministic STAR fallback, LinkedIn URL connector, LeetCode "STAR bullet", LangGraph discovery pass-through, `utils/encryption.py`, the `tests/e2e` copy harness.
- **Hide**: ML career-track classifier (replaced by explicit target roles and graduation year).
- **Rename**: Stress Test → "Practice topics" until the mock interview ships.

## Roadmap

| Phase | Theme | Plan |
|---|---|---|
| 1 | Everything that exists is real or removed; production-grade auth | `docs/superpowers/plans/2026-12-09-plan1-backend-truth-and-security.md` |
| 1 | Monochrome design system and motion | `docs/superpowers/plans/2026-12-09-plan2-monochrome-design-system.md` |
| 2 | Core loop: Fresh Board, capture, pack, follow-ups, weekly review, onboarding | `docs/superpowers/plans/2026-12-09-plan3-core-loop-features.md` |
| 3 | Premium: Proof Graph, mock interview, Offer Desk, Warm Paths, Company Brief, portfolio, billing | outlined in `docs/superpowers/plans/2026-12-09-careerpilot-real-product-master-plan.md` |

Evidence for every decision: `docs/superpowers/council/2026-12-09-*.md`.
