# Plan 2 — Monochrome Design System & Motion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the three competing aesthetics with one calm, Apple-grade, light-first monochrome system (full dark theme), accessible primitives, and purposeful framer-motion — and rebuild every page on it with no fake or decorative content.

**Architecture:** Tailwind 4 `@theme` with the default palette removed (only semantic tokens compile), enforced by a source-scanning guardrail test. framer-motion through `LazyMotion(domMax, strict)` + `m.*` + `MotionConfig reducedMotion="user"`. Accessible behavior from unstyled Radix primitives; toasts from sonner. Pages are split into feature folders under `src/features/<page>/`.

**Tech Stack:** React 19, Vite 7, Tailwind 4, framer-motion (existing), `radix-ui`, `sonner`, `@fontsource-variable/inter`, `lucide-react` (existing), vitest + @testing-library/react + jsdom (dev).

**Spec:** `docs/superpowers/council/2026-12-09-design-motion.md` (§2 tokens, §3 motion, §4 components, §5 pages are normative — copy exact values from there) and the master plan.

## Global Constraints

- Tokens only. Colors, radii, shadows, type sizes come from §2.3/§2.4/§2.7 of the design report. No raw palette classes, no arbitrary hex, no arbitrary px spacing.
- Font: Inter Variable via `@fontsource-variable/inter/opsz.css`; weights 400/500/600 only; minimum text size 12px (`caption`); no `uppercase` except `Kbd`.
- One accent `#0066CC` (dark `#3D9BFF`) only for focus ring, links, selection, and one data highlight per screen.
- Icons: lucide via `<Icon>` only, `strokeWidth 1.5`, sizes 16/18/24. Banned: `Sparkles`, `Wand*`, `Zap`, `Bot`, `Brain`, `Rocket`, all emoji.
- Motion: import `m` (never `motion`) from `framer-motion`; springs/durations from `src/motion/tokens.js` only; no hover scale/lift; no looping animation at rest; every scroll-linked primitive checks `useReducedMotion()`.
- No `outline-none` without `focus-visible:` in the same class string; no `backdrop-blur`, `bg-gradient`, `animate-pulse`.
- Copy blocklist (case-insensitive, rendered strings): `mission|telemetry|studio os|hero \d|truth-guarded|high-conversion|1-click|harvard ats|unshakeable|autopsy|interrogat|x-ray|ai-powered`.
- Never render invented numbers, testimonials, logos, or user counts. Landing demo content is labelled "Example workspace".
- AI-backed surfaces render the backend's `provenance` (`llm:*` → "Drafted by AI", `template` → "Template", `rule:*` → "Rule-based") and the `ai_unavailable` 503 as an `InlineNotice` ("AI drafting is unavailable right now.").
- Do not edit `frontend/src/services/api.js`, `context/AuthContext.jsx`, or `vercel.json` before Plan 1 Task 13 merges.
- Test commands: `cd frontend && npm test` (node tests + vitest), `npm run lint`, `npm run build`.
- Commit after every task, message ending `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Reduced motion** — every primitive renders its end state without transforms. Pinned by `motion.test.jsx` cases per primitive (Task 2).
2. **Keyboard-only use** — dialogs trap and return focus, Esc closes, kanban cards move with `Alt+←/→`, list selection with arrows/Enter. Pinned in Task 4 and Task 6 tests.
3. **Dark theme** — every token resolves in `[data-theme="dark"]`; no hardcoded light colors. Pinned by `tokens.test.js` parity check (Task 1).
4. **Narrow screens (375px)** — board becomes a tabbed single column; sheet becomes a bottom sheet. Pinned in Task 6 (`matchMedia` mock) and the Playwright pass (Task 13).
5. **Backend unavailable / 503 AI** — pages show `InlineNotice`, never empty success states. Pinned by page tests in Tasks 6–10 mocking a rejected API call.

---

### Task 1: Tokens, font, and the guardrail test

**Files:**
- Modify: `frontend/package.json` (add `@fontsource-variable/inter`, `radix-ui`, `sonner`; dev: `vitest`, `@testing-library/react`, `@testing-library/user-event`, `jsdom`; remove `cors`; script `"test": "node --test <existing list> src/app/api-base.test.js src/app/auth-redirect.test.js && vitest run"`), `frontend/vite.config.js` (vitest `environment: 'jsdom'`, `include: ['src/**/*.test.jsx']`), `frontend/src/index.css` (rewrite per design §2.7 with full light/dark values from §2.3; keep legacy classes temporarily at the bottom under `/* LEGACY – removed in Task 13 */`), `frontend/index.html` (preload latin Inter woff2; `<meta name="color-scheme" content="light dark">`), `frontend/public/favicon.svg` (ink notched-circle glyph with internal `prefers-color-scheme`)
- Create: `frontend/src/app/design-guardrails.js`, `frontend/src/app/design-guardrails.test.js`, `frontend/src/app/tokens.test.js`
- Replace: `frontend/src/app/theme.test.js` export checks that require Studio exports (delete those cases)

**Interfaces:**
- `design-guardrails.js` exports `RULES: Array<{id: string, pattern: RegExp, message: string}>` (exactly the §4.3 list plus `ai-powered` in the copy blocklist) and `scanSource(text: string, filename: string) -> Array<{rule: string, line: number}>`; `MIGRATED: string[]` — glob-ish path prefixes scanned strictly. Starts as `['src/components/ui/', 'src/motion/', 'src/features/']`; Task 13 replaces it with `['src/']`.
- `tokens.test.js` parses `index.css` and asserts every custom property defined in `:root` is also defined in `[data-theme="dark"]`.

- [ ] **Step 1: Write failing tests**

```js
test('flags raw palette, hex, emoji, banned icons, motion.', () => {
  const src = `<div className="bg-emerald-500 text-[#123456]">🚀</div>\nimport { Sparkles } from 'lucide-react'\n<motion.div/>`;
  const ids = scanSource(src, 'x.jsx').map(v => v.rule);
  for (const id of ['raw-palette','arbitrary-hex','emoji','banned-icon','motion-namespace']) assert.ok(ids.includes(id), id);
});
test('allows outline-none paired with focus-visible', () =>
  assert.equal(scanSource('className="outline-none focus-visible:outline-2"', 'a.jsx').length, 0));
test('flags blocklisted copy', () =>
  assert.ok(scanSource('<h1>Hero 2 Mission Deck</h1>', 'a.jsx').some(v => v.rule === 'copy-blocklist')));
test('migrated folders are clean', () => { /* walk MIGRATED files, expect [] */ });
test('every light token has a dark value', () => { /* tokens.test.js */ });
```

- [ ] **Step 2:** `npm install`; `npm test`. Expected: guardrail rule tests FAIL (module missing); migrated-folder test passes trivially (folders empty).
- [ ] **Step 3:** Implement `design-guardrails.js`; rewrite `index.css`; font + favicon.
- [ ] **Step 4:** `npm test && npm run build`. Expected: PASS; app still renders (legacy classes retained).
- [ ] **Step 5:** Commit `feat(design): monochrome tokens, Inter, guardrail scanner`.

---

### Task 2: Motion system

**Files:**
- Create: `frontend/src/motion/tokens.js`, `MotionProvider.jsx`, `PageTransition.jsx`, `Reveal.jsx`, `Stagger.jsx`, `Collapse.jsx`, `SwapIcon.jsx`, `NumberTicker.jsx`, `ProgressRing.jsx`, `Meter.jsx`, `ScrollScene.jsx`, `index.js`, `motion.test.jsx`
- Modify: `frontend/src/main.jsx` (wrap app in `MotionProvider`)

**Interfaces:** exact token values and component props from design report §3.2–3.4 (`duration`, `ease`, `spring.{snappy,smooth,gentle,press,scroll}`, `distance`, `stagger`; components and props as tabled). `ProgressRing` renders `role="meter"` with `aria-valuenow/min/max` and a visually hidden label. `NumberTicker` renders the final value as text content immediately for screen readers (`aria-label`) while animating the visible digits.

- [ ] **Step 1: Failing tests** (`vi.mock` `useReducedMotion` to return true/false)

```jsx
it('ProgressRing exposes meter semantics', () => {
  render(<MotionProvider><ProgressRing value={72} label="Must-haves met" /></MotionProvider>);
  const meter = screen.getByRole('meter', { name: 'Must-haves met' });
  expect(meter).toHaveAttribute('aria-valuenow', '72');
});
it('NumberTicker renders final value when reduced motion', () => {
  mockReduced(true); render(<NumberTicker value={12} />); expect(screen.getByText('12')).toBeInTheDocument();
});
it('ScrollScene passes progress=1 under reduced motion', () => { /* child receives MotionValue with get() === 1 */ });
it('strict LazyMotion throws on motion.div', () => { expect(() => render(<MotionProvider><motion.div/></MotionProvider>)).toThrow(); });
```

- [ ] **Step 2:** `npx vitest run src/motion` → FAIL.
- [ ] **Step 3:** Implement per §3.
- [ ] **Step 4:** PASS; `npm run build` — record the framer-motion chunk size in the commit message.
- [ ] **Step 5:** Commit `feat(motion): tokens, LazyMotion provider, reduced-motion-safe primitives`.

---

### Task 3: Static UI primitives

**Files:** Create in `frontend/src/components/ui/`: `Icon.jsx`, `Button.jsx`, `IconButton.jsx`, `Field.jsx`, `Input.jsx`, `Textarea.jsx`, `Select.jsx`, `Card.jsx`, `Badge.jsx`, `InlineNotice.jsx`, `EmptyState.jsx`, `Skeleton.jsx`, `PageHeader.jsx`, `Section.jsx`, `List.jsx` (`List`, `ListRow`), `Stat.jsx`, `Kbd.jsx`, `Avatar.jsx`, `CopyButton.jsx`, `FileDrop.jsx`, `CodeBlock.jsx`, `DiffView.jsx`, `DataTable.jsx`, `ProvenanceBadge.jsx`, `index.js`, `ui.test.jsx`; `frontend/src/lib/download.js` (+ `download.test.js`).

**Interfaces:** variants/props exactly as design report §4 table. Additions:
- `ProvenanceBadge({provenance})` → `llm:*` "Drafted by AI", `template` "Template", `rule:*` "Rule-based", `manual` renders nothing.
- `downloadBlob(blob: Blob, fallbackName: string, contentDisposition?: string) -> void` — filename from `Content-Disposition` when present.
- `IconButton` requires `label` (dev-time `console.error` + test failure if missing).
- `Button` uses `Pressable` behavior (`whileTap scale 0.98`, `spring.press`) and `asChild` via Radix `Slot`.

- [ ] **Step 1: Failing tests:** `Button` primary renders `bg-ink text-on-ink`; `loading` sets `aria-busy` and disables; `asChild` renders an `<a>` without nesting a `<button>`; `IconButton` has accessible name = `label`; `Field` wires `aria-describedby` to hint and `aria-invalid` with error; `FileDrop` is focusable and rejects files over `maxSize` with a visible error; `DiffView` marks removed words with `<del>`; `ProvenanceBadge` mapping; `downloadBlob` parses `filename="careerpilot-export.zip"`.
- [ ] **Step 2–4:** FAIL → implement (each file < 150 lines, tokens only) → PASS; guardrail clean for `components/ui`.
- [ ] **Step 5:** Commit `feat(ui): static primitives`.

---

### Task 4: Overlay & navigation primitives (Radix + sonner)

**Files:** Create in `frontend/src/components/ui/`: `Dialog.jsx`, `AlertDialog.jsx`, `Sheet.jsx`, `DropdownMenu.jsx`, `Tooltip.jsx`, `LayoutTabs.jsx`, `Toaster.jsx` (sonner themed), `overlays.test.jsx`.

**Interfaces:** props as design report §3.4/§4. `Sheet` below 768px renders `side="bottom"` with drag-to-dismiss (offset > 120 or velocity > 500). All overlays use Radix `forceMount` + `AnimatePresence` + `m.*`. `AlertDialog tone="danger"` confirm button uses `danger-solid`. `toast` re-exported from `Toaster.jsx`.

- [ ] **Step 1: Failing tests:** Dialog traps focus (Tab cycles inside), Esc closes, focus returns to trigger; Sheet has `role="dialog"` + `aria-labelledby` title; DropdownMenu opens with Enter/ArrowDown and items are `menuitem`; LayoutTabs arrow keys move selection (`role="tab"`, `aria-selected`); Tooltip appears on focus; AlertDialog requires explicit confirm.
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** Commit `feat(ui): accessible overlays, tabs, menus, toasts`.

---

### Task 5: App shell, theme, error boundary, 404

*Starts after Plan 1 Task 13 is merged.*

**Files:**
- Create: `frontend/src/components/shell/AppShell.jsx`, `Sidebar.jsx`, `MobileTabBar.jsx`, `Topbar.jsx`, `PublicHeader.jsx`, `SkipLink.jsx`, `ErrorBoundary.jsx`, `frontend/src/app/theme.js` (+ `theme-store.test.js`), `frontend/src/pages/NotFound.jsx`, `frontend/src/components/shell/shell.test.jsx`
- Modify: `frontend/src/App.jsx` (ErrorBoundary around routes; `path="*"` → `NotFound`; `PageTransition` keyed by pathname), `frontend/src/components/auth/RequireAuth.jsx` (Skeleton), `frontend/src/app/navigation.js`
- Delete: `frontend/src/components/layout/*` (after migration), `Brand.jsx` replaced by `shell/Wordmark.jsx`

**Interfaces:**
- `theme.js`: `getThemePreference() -> 'system'|'light'|'dark'` (localStorage key `cp-theme`), `setThemePreference(p)`, `applyTheme(p, matchMediaFn)` sets `document.documentElement.dataset.theme` to resolved `light|dark` and listens to system changes when `system`.
- Nav (this plan): Today `/dashboard`, Jobs `/jobs`, Applications `/applications`, Resume `/profile`, Growth `/growth`, Settings `/settings`. (Plan 3 T14 consolidates to 5.) Active indicator: 2px ink bar `m.span layoutId="nav-indicator"` `spring.snappy`.
- Topbar: no breadcrumb; bottom border appears when scrollY > 4.

- [ ] **Step 1: Failing tests:** sidebar marks current route `aria-current="page"`; skip link focuses `#main`; ErrorBoundary renders "Something went wrong" + Reload button when child throws; unknown route renders NotFound with link to `/dashboard`; `applyTheme('system', mm)` follows `prefers-color-scheme: dark`; preference persists.
- [ ] **Step 2–4:** FAIL → implement → PASS; add `src/components/shell/` to `MIGRATED`.
- [ ] **Step 5:** Commit `feat(shell): new app shell, theme switching, error boundary, 404`.

---

### Task 6: Applications (board + list + sheet) — signature moment 4

**Files:**
- Create: `frontend/src/features/applications/` — `ApplicationsPage.jsx`, `Board.jsx`, `BoardColumn.jsx`, `PipelineCard.jsx`, `ApplicationsTable.jsx`, `ApplicationSheet.jsx`, `PlanForm.jsx`, `Timeline.jsx`, `PackDialog.jsx`, `OutreachDrafts.jsx`, `PracticeTopicsSheet.jsx`, `useApplications.js`, `applications.test.jsx`
- Modify: `frontend/src/App.jsx` route → `ApplicationsPage`
- Delete: `frontend/src/pages/Applications.jsx`, `frontend/src/components/studio/ApplicationReviewDrawers.jsx`, `frontend/src/app/application-pipeline.js` UI-only helpers now in feature (keep `canDrop` from Plan 1 T19)

**Interfaces:**
- Consumes Plan 1: `GET /applications/transitions`, `ApplicationResponseModel.job`, `PATCH /applications/{id}/resume`, pack `provenance`/`screening_guidance`, practice `topics`, Fit Report (for the sheet's "Review" section — renamed from Autopsy to "Review").
- Board columns = all statuses that have ≥1 card plus the six primary ones (`Saved, Preparing, Applied, Interview, Offer, Rejected`); others (`Assessment, Ghosted, Withdrawn, Accepted, Declined`) appear as columns only when non-empty. Illegal targets dim during drag and drop is refused client-side via `canDrop`.
- Card move: `LayoutGroup` + `m.li layout layoutId={app.id}` `spring.smooth`; keyboard `Alt+ArrowLeft/Right` moves to previous/next *allowed* status; `aria-live="polite"` announces "Moved {title} at {company} to {status}."
- Under 768px: `LayoutTabs underline` of stages, one column visible.

- [ ] **Step 1: Failing tests** (mock api module): renders cards from API; `Alt+ArrowRight` on a Saved card calls `updateApplicationStatus(id, 'Preparing')` and announces; illegal drop (Saved→Offer) does not call the API; list view row click opens the sheet with `role="dialog"`; pack dialog shows `ProvenanceBadge` "Template"; API failure shows `InlineNotice`; no rendered text matches the copy blocklist.
- [ ] **Step 2–4:** FAIL → implement (no file > 250 lines) → PASS; add `src/features/` to guardrail scan (already in `MIGRATED`).
- [ ] **Step 5:** Commit `feat(applications): rebuilt board, list, and application sheet`.

---

### Task 7: Jobs — list, job sheet, match ring (signature moment 3)

**Files:**
- Create: `frontend/src/features/jobs/` — `JobsPage.jsx`, `SearchBar.jsx`, `JobList.jsx`, `JobRow.jsx`, `JobSheet.jsx`, `FitPanel.jsx`, `PostingChecklist.jsx`, `AddJobDialog.jsx`, `useJobs.js`, `jobs.test.jsx`
- Delete: `frontend/src/pages/SearchJobs.jsx`, `frontend/src/app/job-workspace.js` helpers that moved (keep tests that still apply by moving them)

**Interfaces:** Consumes Plan 1 `checks`-only audit, Fit Report `GET/POST /matches/fit-report`, job `posted_at`, `failed_sources` warning text. Fit panel: "Check fit" secondary button morphs via shared `layoutId="fit-{jobId}"` into `ProgressRing tone="accent"` showing `must_have_met / must_have_total` as a percentage, `NumberTicker` in sync, then `Stagger` of "Evidence found" / "Gaps" lists with each `evidence` line visible. Search uses `AbortController`; label "Searching…". Arrow keys move selection; Enter opens sheet; `j/k` prev/next inside sheet.

- [ ] **Step 1: Failing tests:** search submits role/location/type; aborts the previous request on resubmit; posted date renders as relative ("Posted 3 days ago") from `posted_at`, and nothing when null; fit panel renders evidence lines; `failed_sources` → neutral `InlineNotice` "Some sources were unavailable"; no "Entry level" badge unless `experience_level` is set.
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** Commit `feat(jobs): rebuilt search, job sheet, and fit ring`.

---

### Task 8: Resume & Profile, Resume Studio

**Files:**
- Create: `frontend/src/features/profile/` — `ProfilePage.jsx`, `ResumeList.jsx`, `SkillsList.jsx`, `TargetsForm.jsx`, `profile.test.jsx`; `frontend/src/features/studio/` — `StudioPage.jsx`, `TargetBar.jsx`, `DocumentPane.jsx`, `Inspector.jsx`, `ChecksTab.jsx`, `ChangesTab.jsx`, `ChangeItem.jsx`, `VersionMenu.jsx`, `DownloadMenu.jsx`, `studio.test.jsx`
- Delete: `frontend/src/pages/UploadResume.jsx`, `frontend/src/pages/ResumeStudio.jsx`, `frontend/src/app/resume-proposals.js` (move surviving logic + tests into `features/studio/`)

**Interfaces:** Consumes Plan 1 `POST /resume-studio/tailor` (changes with `jd_requirements`, `source_bullet_ids`, `flags`, `questions`, `status: proposed|blocked`), version `provenance`, `PATCH /profile` targets, Fit Report `resume_checks`. `ChangeItem` shows "Addresses: …" and "Source: …" chips, flagged spans highlighted with `warning-bg`, and inline inputs for `questions`; blocked changes cannot be accepted until edited. Accept/reject collapses the row (`Collapse`), counter ticks, "Approve version" turns primary when all decided. One `DownloadMenu` (PDF/DOCX) disabled with Tooltip until approved. 503 `ai_unavailable` → `InlineNotice`, "Tailor" disabled with reason.

- [ ] **Step 1: Failing tests:** blocked change's Accept is disabled; answering a question enables re-proposal call; approving requires all decided; download disabled before approval; ai_unavailable shows notice; targets form validates graduation year 2015–2035; skills list allows removing a wrong skill (calls API).
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** Commit `feat(resume): rebuilt profile and resume studio around cited changes`.

---

### Task 9: Today

**Files:** Create `frontend/src/features/today/` — `TodayPage.jsx`, `NextStep.jsx`, `UpcomingDates.jsx`, `PipelineStats.jsx`, `today.test.jsx`. Delete `frontend/src/pages/Home.jsx`.

**Interfaces:** Consumes `/today` (existing shape; Plan 3 T12 extends). `PipelineStats` = `Stat` per primary stage with `NumberTicker`, each links to `/applications?status=…`. Upcoming dates include overdue items labelled "Overdue".

- [ ] **Step 1–5:** Tests (renders next step from API; empty state when no applications with CTA to `/jobs`; overdue label; Skeleton while loading; error notice) → FAIL → implement → PASS → commit `feat(today): rebuilt Today`.

---

### Task 10: Growth and Settings

**Files:** Create `frontend/src/features/growth/` — `GrowthPage.jsx`, `PriorityList.jsx`, `BlueprintSheet.jsx`, `growth.test.jsx`; `frontend/src/features/settings/` — `SettingsPage.jsx`, `AppearanceSection.jsx`, `ConnectorsSection.jsx`, `DataSection.jsx`, `AccountSection.jsx`, `UsageSection.jsx`, `settings.test.jsx`. Delete `frontend/src/pages/Growth.jsx`, `frontend/src/pages/Settings.jsx`, `frontend/src/app/github-evidence.js` UI parts (keep pure helpers + tests).

**Interfaces:** Consumes Plan 1 `blueprint_available`, `POST /growth/plan/refresh`, `GET/PUT/POST/DELETE /connectors/...` typed statuses (429 → "GitHub is rate-limited, try again in N min"; 502 → "unavailable"), `GET /auth/me/export` (via `downloadBlob`), `DELETE /auth/me {confirm_email}` (AlertDialog with typed email), `GET /auth/me/usage`, theme preference (Task 5). All links use `/jobs` (fixes `/search-jobs`). Connector rows show "Last synced {relative}" and never "Verified" unless `verified_at`.

- [ ] **Step 1–5:** Tests (blueprint button hidden when unavailable; load error shows error, not empty state; 429 message includes minutes from `Retry-After`; delete requires typing the email; export triggers download with server filename; theme segmented control persists) → FAIL → implement → PASS → commit `feat(growth,settings): rebuilt growth and settings`.

---

### Task 11: Auth pages (+ reset & verify)

**Files:** Create `frontend/src/features/auth/` — `LoginPage.jsx`, `SignupPage.jsx`, `ForgotPasswordPage.jsx`, `ResetPasswordPage.jsx`, `VerifyEmailPage.jsx`, `auth.test.jsx`. Delete `frontend/src/pages/Login.jsx`, `Signup.jsx`, `components/auth/AuthForm.jsx`. Add routes `/forgot-password`, `/reset-password`, `/verify-email`.

**Interfaces:** Consumes Plan 1 T12 routes. Login honours `?next=` (only same-origin paths starting with `/`). Layout per design §5 Login/Signup (centered 400px, no card border, 44px inputs, password reveal IconButton, `InlineNotice role="alert"`).

- [ ] **Step 1–5:** Tests (`next` redirect after login; external `next=https://evil` ignored; forgot shows the same confirmation for any email; reset with expired token shows error and link to request a new one) → FAIL → implement → PASS → commit `feat(auth): rebuilt auth pages with reset and verification`.

---

### Task 12: Landing — signature moments 1 & 2

**Files:** Create `frontend/src/features/landing/` — `LandingPage.jsx`, `Hero.jsx`, `ProductFrame.jsx`, `StepsScene.jsx`, `Principles.jsx`, `ClosingCta.jsx`, `Footer.jsx`, `exampleWorkspace.js`, `landing.test.jsx`. Delete `frontend/src/pages/LandingPage.jsx`.

**Interfaces:** Copy from design report §5 Landing (H1 "A clearer path to your next role."). `ProductFrame` renders the real `Board` component from Task 6 fed by `exampleWorkspace.js` (static fixture, captioned "Example workspace"); scroll-linked `scale 0.92→1`, `rotateX 14°→0°` (6° on mobile), `y 48→0`, `opacity 0.4→1` via `useScroll` + `useSpring(spring.scroll)`. `StepsScene` = `ScrollScene height="300vh"` with threshold-triggered cross-fades at 0.33/0.66. Reduced motion → static stacked sections.

- [ ] **Step 1–5:** Tests (frame caption "Example workspace" present; reduced motion renders three static sections with no `style.transform`; CTA links to `/signup` and `/login`; no numbers rendered outside the example frame) → FAIL → implement → PASS → commit `feat(landing): calm landing with scroll-linked product reveal`.

---

### Task 13: Retire legacy, enforce everywhere, verify in a browser

**Files:**
- Delete: `frontend/src/components/studio/StudioPrimitives.jsx`, the `/* LEGACY */` block of `index.css`, any remaining `src/pages/*` that were replaced
- Modify: `design-guardrails.js` `MIGRATED = ['src/']`

- [ ] **Step 1:** Set `MIGRATED = ['src/']`; `npm test`. Expected: FAIL listing remaining violations.
- [ ] **Step 2:** Fix every violation until `npm test`, `npm run lint`, `npm run build` pass. Record JS bundle sizes vs. Task 1 baseline in the commit body.
- [ ] **Step 3:** Start backend + `npm run dev` via the `run` skill (or `.claude/launch.json` + `preview_start`). With the Playwright MCP or the built-in browser, capture each page at 1440×900 and 375×812 in light and dark, and once with `prefers-reduced-motion: reduce` emulated. Check: no console errors, focus ring visible when tabbing through each page, kanban keyboard move works, sheets open as bottom sheets on mobile. Save screenshots under `docs/superpowers/council/screens/2026-12-09/`.
- [ ] **Step 4:** Commit `chore(design): retire studio legacy; guardrails cover all of src`.
