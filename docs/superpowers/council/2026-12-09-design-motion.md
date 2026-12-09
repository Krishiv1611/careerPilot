# CareerPilot Design & Motion Council Review

- **Date:** 2026-12-09
- **Role:** Design critic (visual system, motion, accessibility, front-end structure)
- **Scope:** Uncommitted working tree on `main` (HEAD `95d23a0`), reviewed as-is. No source files modified.
- **Supersedes:** `docs/superpowers/plans/2026-10-31-careerpilot-premium-saas-studio-redesign.md` (Cyber Obsidian), and refines the color/type sections of `docs/superpowers/specs/2026-08-09-careerpilot-product-completion-modern-minimalist-design.md`.

---

## 0. Verification performed

| Check | Result |
|---|---|
| `vite build` (to a temp outDir, nothing written to the repo) | **Builds.** 2200 modules, 3.99 s. |
| Largest chunks | `index` 279.9 kB (92.8 kB gz), **`StudioPrimitives` 171.3 kB (57.4 kB gz) — that's nearly all framer-motion**, `Applications` 55.5 kB, `ResumeStudio` 40.3 kB, `SearchJobs` 30.4 kB, CSS 53.8 kB (10.7 kB gz) |
| `npm test` (node --test) | 30/30 pass |
| `eslint src` | 4 errors (unused `Icon` destructures in `Home.jsx:104`, `LandingPage.jsx:28,39`; unused `useReducedMotion` import in `UploadResume.jsx:3`) |
| Visual check | Not run. The brief said not to start long-running dev servers, and every product route needs the backend for auth. The critique below comes from reading the source, CSS, and build output. |

### What state is the tree actually in?

The commit history has gone through **three different design directions**, and the working tree is caught halfway through the third:

1. `2026-08-09` spec: "Modern Minimalist", charcoal `#36454f`, no blue, no gradients or glass.
2. Commits `59d2c0c…96a3dce` (plan `2026-10-31`): "Cyber Obsidian". `#080B0F` canvas, neon cyan/emerald, glass, glow, "STUDIO OS", telemetry pills.
3. **Uncommitted WIP** (23 frontend files, +1813 / −6944): a light, blue-tinted "Apple-ish" shell written as hand-rolled CSS classes in `index.css` (`.apple-button`, `.today-*`, `.landing-*`, `.workspace-*`). Pages were mechanically recolored from obsidian to light tokens, but their structure, copy, density, and some hex values were left behind.

So the answer to "does the neon/glass studio aesthetic match the goal?" is **no**. The WIP already backs away from it, but only on the surface. Pages still carry the studio *structure*: mono uppercase micro-labels, colored chips, emoji, "Mission Deck" copy, 6-color stage themes, and a fake code-editor for resumes. And the new shell is **blue-tinted, not monochrome**, with its own second button system and its own radii.

---

## 1. Current-state critique

### 1.1 Generic-AI tells

| Tell | Evidence |
|---|---|
| **Emoji as iconography** | `Applications.jsx:488` "📦 Pack", `:730` "📦 Application Pack", `:1006` ✉️, `:1064` 💼, `:1361` 📦, `:1488` 💼, `:1508` 🎓, `:1528` ✉️; `SearchJobs.jsx:270`, `:354` "📦". |
| **Sci-fi / growth-hacker copy** | `Applications.jsx:285` "Initializing Studio Mission Deck & Telemetry...", `:305` "Hero 2 & 4 Mission Deck" (an internal roadmap label shipped to users), `:309` "Applications Studio", `:388` "mission deck", `:1389` "Generating truth-guarded cover letter…", `:1427` "Truth-Guarded Tailored Cover Letter", `:1466` "High-conversion outreach…", `:486` / `:728` "1-Click Complete Application Pack"; `Growth.jsx:559` "48-Hour Engineering Workbench", `:562` "Evidence-Led Candidate Development", `:566` "Growth Blueprint Studio", `:369` "Autopsy Recovery", `:571` "Build unshakeable evidence…"; `Settings.jsx:170` "LeetCode Public Connector", `:176` "Query problem-solving telemetry directly from public GraphQL endpoints", `:284` "GitHub Public Repository Hub", `:244` "Verified Resume STAR Bullet"; "Harvard ATS" ×7 in `Applications.jsx:242,1323,1328,1330,1404,1417`. |
| **Sparkles / Zap "AI" icons** | `Sparkles` on ordinary actions: `SearchJobs.jsx:148`, `ResumeStudio.jsx:208,1355,1370`, `UploadResume.jsx:227`, `Growth.jsx:577,903`, `Settings.jsx:248,354`, `Applications.jsx:1426`. `Zap` at `Growth.jsx:361`. |
| **Leftover obsidian hex on a light theme** | `divide-[#1F2937]` (near-black dividers) at `ResumeStudio.jsx:105,124,339,787`. Orphan gradient stops (no `bg-gradient-*`, so they do nothing) at `Growth.jsx:356,593`. The `glow` prop and "obsidian" docstring are still in `StudioPrimitives.jsx:10,16,30-35`. `ring-cyan-500/*` ×16, `fill-cyan-400` ×4. |
| **Gradients** | `index.css:89` radial + linear navy gradient on `.landing-workflow` and `.today-feature`; `index.css:144` second gradient on `.today-feature`. |
| **Glass / backdrop blur overuse** | Kanban columns `Applications.jsx:416` (`backdrop-blur-md` on an opaque card, so it does nothing and costs GPU), toast `:643`, modal scrims `:1000,1355`, `SearchJobs.jsx:1002`, `StudioPrimitives.jsx:168,407`, `.studio-glass` `index.css:165`, topbar `:122`, public nav `:70`, mobile nav `:135`. |
| **Pulse / "live" indicators with nothing live behind them** | `Applications.jsx:303` `animate-pulse` dot beside the page eyebrow; `ResumeStudio.jsx:192,394` pulsing emerald "Scoring" dots; `StudioBadge` defaults to `dot` + `pulse` true (`StudioPrimitives.jsx:64-65`). |
| **Badge and chip inflation** | About 50 hand-rolled `rounded-full … px-2.5 py-0.5` pills across pages. Every job card shows a source pill, a Saved pill, a checklist count, and two meta rows (`SearchJobs.jsx:200-250`). Every kanban card carries **five colored action chips plus a "Move:" chip row** (`Applications.jsx:480-555`). |
| **Rainbow semantics** | Six stage colors (slate, amber, blue, purple, emerald, rose) at `Applications.jsx:60-103`. Four score bars in four colors (emerald, primary, blue, teal) for one score at `ResumeStudio.jsx:414-458`. Outreach tabs each get their own hue (`Applications.jsx:1059,1079,1099`). Raw Tailwind palette utilities: 418 occurrences across 40 distinct classes (top: `text-emerald-700` 50, `border-blue-200` 48, `text-rose-700` 47). |
| **Mono uppercase micro-labels** | 43 `uppercase`, 33 `tracking-wider`, 132 `font-mono`, **68 uses of 10–11 px text** (`text-[10px]` ×30, `text-[11px]` ×38). Section titles like "Pipeline History Timeline" (`Applications.jsx:852`) and "Execution Plan & Recruiter Notes" (`:890`) are set as 12 px mono caps. |
| **Fake developer chrome** | A resume editor styled as a code editor, with line-number gutter, mono font, and "lines · words" chip (`ResumeStudio.jsx:139-292`). Its gutter drifts out of alignment as soon as a line wraps, because the gutter uses fixed `h-6` rows. Growth has a macOS "traffic-light" terminal header with a "UTF-8" label (`Growth.jsx:276-283`). |
| **Fake stats on landing** | **None in the WIP.** That's real progress: the WIP removed about 1370 lines of landing "console". The new landing is honest but thin (see §5). |

### 1.2 Inconsistency between pages

- **Two styling systems.** The shell, Home, Landing, and Auth use semantic CSS classes in `index.css` (`.apple-button`, `.today-panel`, `.auth-panel`). The six product pages use inline Tailwind utilities plus `Studio*` primitives. Home never imports a primitive; Applications never uses `.apple-button`.
- **Two button systems.** `.apple-button` (`index.css:75`: 44 px tall, 11 px radius, weight 650) versus `StudioButton` (`StudioPrimitives.jsx:146`: four sizes, `rounded-lg`/`rounded-xl`, hover *scale* 1.01). On top of that, more than 80 hand-rolled `<button className="inline-flex … rounded-xl bg-primary …">`.
- **Ten font weights in CSS** (450, 500, 565, 620, 650, 670, 680, 700, 710, 720, 750, 760). The font is the system stack (`index.css:21`), so on Windows it renders as Segoe UI, which has no 565/620/670/710/720/760 instances. Those weights collapse unpredictably. In JSX, `font-bold` appears **232 times** against 64 `font-semibold`: everything is bold, so nothing stands out.
- **Eleven border radii in CSS** (8, 9, 10, 11, 13, 16, 18, 21, 23, 29 px), plus `rounded-md/lg/xl/2xl/full` in JSX (136 `rounded-xl`, 75 `rounded-lg`, 38 `rounded-2xl`).
- **H1 is different on every page.** Landing 77 px / 750 / −0.072em (`index.css:85`). Today 47 px / 760 / −0.055em (`:142`). Auth 33 px / 720 (`:106`). Product pages use `text-3xl sm:text-4xl font-bold` with either `tracking-tight` (SearchJobs, ResumeStudio) or `tracking-[-0.04em]` (Applications, Upload, Growth, Settings). Page subtitles switch between `text-sm` (SearchJobs, Applications) and **`text-xs`** (Upload `:222`, Growth `:570`, Settings `:157`).
- **Page widths differ.** `max-w-6xl` (Upload), `max-w-5xl` (Growth), `max-w-4xl` (Settings), full 1380 px (Jobs, Applications, ResumeStudio, Today).
- **Tabs are built seven different ways.** `StudioPillTabs` (never used by pages), Applications view switch (`:327-364`), Outreach channel tabs ×2 (`:1047-1107` and `:1471-1530`, duplicated), SearchJobs result tabs (`:819-853`, no tab semantics), SearchJobs filter (`:857-908`, `role="tab"` with no panel), ResumeStudio deck view (`:1381-1418`, `aria-pressed`).
- **Modals are built four different ways.** `StudioMotionDrawer`, `OutreachModal` (`Applications.jsx:1000`, no `role="dialog"`, no Esc, no focus trap), `ApplicationPackModal` (`:1355`, same problems), and the "Add a job" dialog (`SearchJobs.jsx:990`, has role and Esc but no focus trap).
- **Cross-page coupling.** `SearchJobs.jsx:19` imports `ApplicationPackModal` from the `Applications` page, so the Jobs route pulls the entire 55 kB Applications chunk.
- **Broken routes.** `to="/search-jobs"` at `Applications.jsx:394`, `Growth.jsx:581,907`. That path doesn't exist; the catch-all redirects to the landing page.
- **Mechanical find/replace artifacts.** `hover:hover:px-*` replaced the resting horizontal padding on five primary buttons (`ResumeStudio.jsx:227,544,586,728,775`), so they render with **no horizontal padding**. `py-0.2` at `SearchJobs.jsx:898`. `text-foreground text-muted-foreground` on the same input (`SearchJobs.jsx:757,771,1055…`, `ResumeStudio.jsx:266,278`), so typed text may render grey. `p-4.5` ×4. Mojibake "repository?s" at `Growth.jsx:308` (`theme.test.js` doesn't catch `?`).
- **Destructive button contrast.** `Applications.jsx:798` uses `bg-rose-600 text-foreground`, dark ink on red, about 3.8:1 at 12 px bold. That fails WCAG AA.
- **BOM characters** (`U+FEFF`) at the top of `index.css` and every layout/auth/page file touched by the WIP.

### 1.3 Accessibility

| Problem | Evidence |
|---|---|
| **Focus rings removed** | The global `:focus-visible` outline lives in `@layer base` (`index.css:60`), but **31 `outline-none` utilities** win over it from the utilities layer. Affected: `StudioButton` (`StudioPrimitives.jsx:196`), `StudioPillTab` (`:253`), every SearchJobs input and select (`:757,771,782`), the resume textarea (`ResumeStudio.jsx:266`, `outline-none focus:ring-0`, so **no focus indicator at all**), Settings inputs. Replacements like `focus:ring-cyan-500/20` give about 1.3:1 contrast, which is invisible. |
| **Dialogs aren't dialogs** | `OutreachModal` and `ApplicationPackModal` have no `role="dialog"`, no `aria-modal`, no labelled title, no Esc, no focus trap, no focus return, and close buttons without `aria-label` (`Applications.jsx:1015-1021`, `:1375-1381`). `StudioMotionDrawer` has Esc and scroll-lock but no focus trap, no initial focus, no focus return, and no `aria-labelledby` (`StudioPrimitives.jsx:413-418`). |
| **Clickable divs** | `StudioCard` with `onClick` renders a `motion.div` with no role, tabIndex, or key handler (`StudioPrimitives.jsx:41`). Job cards (`SearchJobs.jsx:187`) are only keyboard-reachable through their inner "View job details" button. |
| **Nested interactive elements** | `<Link><StudioButton/></Link>` (a button inside an anchor: invalid HTML, two tab stops, odd screen-reader output) at `Growth.jsx:576,581,902,907` and `UploadResume.jsx:226`. |
| **Drag-only affordances** | The kanban uses HTML5 drag (`Applications.jsx:443`). Keyboard users get the "Move:" chip row, which is good, but HTML5 DnD doesn't work on touch, and the drop target is a `div` with no live announcement. |
| **No live regions** | The Applications toast (`:636-649`) has no `role="status"` or `aria-live`. Copy confirmations only change a label. Only 7 `role="status"` and 0 `aria-live` in the whole frontend. |
| **Tabs without panels** | `role="tab"` with no `tabpanel`, no arrow-key roving, no `aria-controls` (`SearchJobs.jsx:869`, `StudioPrimitives.jsx:248`). |
| **Tiny text** | 68 instances of 10–11 px text, many of them essential (status counts, dates, "Move:" controls at `Applications.jsx:542-552` with ~18 px tap targets). |
| **Icon buttons without names** | Error-dismiss X at `ResumeStudio.jsx:1290`; modal close buttons as above. |
| **Progress bars** | ATS bars (`ResumeStudio.jsx:416-460`) and the Growth bar (`Growth.jsx:603`) have no `role="progressbar"` / `meter`, and no `aria-valuenow`. |
| **Reduced motion: partly handled** | Good: `useReducedMotion` is used in primitives, plus a global CSS media query (`index.css:210`). Gaps: JS-driven `animate-pulse` dots aren't gated, there's no `MotionConfig reducedMotion="user"`, and several `motion` elements ignore it (`Growth.jsx:601` is gated but `SearchJobs.jsx:973` is not). |
| **Skip link** | Product shell only (`Layout.jsx:34`), not in the public shell. `RequireAuth.jsx:9` renders an unstyled `<div>Loading...</div>`. |

### 1.4 Responsive issues

- **Kanban:** `grid … xl:grid-cols-6` with `min-w-[260px]` columns (`Applications.jsx:403,416`). At 1280 px minus the 222 px sidebar and padding, each track is about 165 px but the children need 260 px, so the grid blows out horizontally. Below `md`, six stacked columns each with `min-h-[560px]` add up to about 3.4k px of mostly empty boxes.
- **Header action rows wrap into ragged stacks:** Applications detail with up to seven mixed buttons (`:723-813`), Jobs inspector with six (`SearchJobs.jsx:346-411`).
- **Landing:** a 77 px headline at −0.072em is tighter than any shipping Apple page. At 1150 px it drops to 61 px, but the dark card beside it keeps 26 px link text.
- **Mobile bottom nav** labels are 10 px (`index.css:136`).

### 1.5 Page size and structure

| File | Lines | Components inside | Split into |
|---|---|---|---|
| `Applications.jsx` | **1721** | Applications, ApplicationDetail, ApplicationPlan, OutreachModal, ApplicationPackModal (exported to SearchJobs), StatusBadge, STAGE_THEMES | `features/applications/{ApplicationsPage, PipelineBoard, PipelineCard, ApplicationList, ApplicationDetail, ApplicationPlanForm, StatusBadge}.jsx` and `features/application-pack/{ApplicationPackDialog, OutreachDrafts}.jsx`. **Outreach tabs exist twice; merge them.** |
| `ResumeStudio.jsx` | **1529** | computeDiffLines, EvidenceReview, StudioCodeEditor, LiveDiffPreviewDeck, RequirementsPanel, SuggestionsPanel, GitHubProjectCard, ChangeReview, DiffBlock, page | `features/resume-studio/{ResumeStudioPage, TargetPicker, ResumeEditor, DiffView, ChecksPanel, EvidencePanel, GitHubEvidence, ChangeReview, VersionHistory}.jsx`, with `lib/diff.js` |
| `SearchJobs.jsx` | 1149 | PostingSource, PostingChecklist, MatchSummary, 2 empty states, JobCard, JobInspectorContent, page + Add-job dialog | `features/jobs/{JobsPage, SearchBar, JobCard, JobSheet, MatchSummary, PostingChecklist, AddJobDialog}.jsx` |
| `Growth.jsx` | 919 | SyntaxHighlightedCode (homemade highlighter), BlueprintDrawer, RepositoryCheck, QuickSkillWorkbench, page | `features/growth/*` plus a `CodeBlock` primitive. Drop the homemade tokenizer or keep it plain, without color. |
| `UploadResume.jsx` | 890 | page, ProfilePreferences, ResumeEvidence, CareerTrackRail, SkillGroups, SkillTag | `features/profile/*` |
| `Settings.jsx` | 529 | three near-identical connector cards | `features/settings/{ConnectorCard,…}` |

Target: **no file over 300 lines; pages under 150 lines and made of composition only.**

### 1.6 Duplicated patterns that should be primitives

Copy-to-clipboard with "Copied" swap (8 implementations). Download-blob-as-file (6: `Home.jsx:33`, `Applications.jsx:232,1312,1336`, ResumeStudio ×2). Error banner with Dismiss (7). Dashed empty state (6). Tab or segmented switch (7). Modal shell (4). Status pill (5 variants). Inline field label + input (about 30). Section header with mono uppercase label (about 25). Loading spinner + mono caption (5).

---

## 2. Design system spec

### 2.1 Direction: light-first, monochrome, one accent

**Ship light-first with a fully built dark theme, chosen through `prefers-color-scheme` plus an explicit toggle.**

Why light-first:
1. CareerPilot is **document-centric**: resumes, job descriptions, cover letters, diffs. Long reading and print-faithful previews read best as dark ink on white paper. A resume shown on near-black misrepresents the PDF the user will download.
2. The users are students working in daylight, often on mid-range Windows laptops with low-contrast IPS panels, where dark UIs with grey text lose legibility.
3. The brief asks for Apple-grade restraint. Apple's productivity surfaces (Pages, Numbers, Notes, apple.com product pages) are light-first, with dark as a first-class alternate.
4. The previous dark attempt is exactly where the neon/glow tells came from. Light-first makes restraint the default.

**Color philosophy:** ink and paper. The primary action is **ink** (near-black button, white label; inverted in dark). One accent, **Signal Blue**, is reserved for exactly four jobs: the focus ring, inline text links, text selection, and *one* data highlight per screen (the match ring). Status colors exist only as muted text-plus-tint pairs and never decorate.

### 2.2 Typography

**Font: Inter (variable, with the `opsz` optical-size axis), self-hosted through `@fontsource-variable/inter`.**

- `opsz` gives an SF-style automatic switch between the Text and Display cuts (`font-optical-sizing: auto`). Large headings get tighter spacing and finer detailing, and body text stays open. That's the single biggest reason it reads "Apple" instead of "default Inter".
- It renders the same on Windows, macOS, and Android. The current system stack is Segoe UI on the owner's own Windows machine.
- Features: `font-feature-settings: "cv11", "ss03", "cv05";` (single-storey a off by default; `ss03` round quotes; `cv05` lowercase l with tail, for I/l/1 disambiguation in emails and URLs). Add `tnum` on numbers, dates, counts, and scores.
- Geist was considered and rejected. It's now the default face of v0/shadcn output, which reads as "AI-generated" at a glance, and it has no optical sizes.
- **Monospace:** system only (`ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace`), used **only** for code snippets in Growth and the diff view. Never for labels, counts, dates, or headings.
- **Weights allowed: 400, 500, 600.** No 700 or above anywhere. Emphasis comes from size and color, not bold.

**Type scale (rem at 16 px root):**

| Token | Size | Line height | Tracking | Weight | Use |
|---|---|---|---|---|---|
| `display-xl` | 4rem / 64px (mobile 2.5rem / 40px) | 1.05 | −0.035em | 600 | Landing hero H1 only |
| `display` | 3rem / 48px (mobile 2rem / 32px) | 1.08 | −0.03em | 600 | Landing section titles |
| `title-1` | 2rem / 32px (mobile 1.75rem / 28px) | 1.2 (38px) | −0.022em | 600 | Page H1 (every product page) |
| `title-2` | 1.5rem / 24px | 1.25 (30px) | −0.018em | 600 | Section headings, dialog titles |
| `title-3` | 1.1875rem / 19px | 1.37 (26px) | −0.012em | 600 | Card titles, sheet titles |
| `body-lg` | 1.0625rem / 17px | 1.53 (26px) | −0.008em | 400 | Landing lead, page descriptions, reading panes (JD, cover letter) |
| `body` | 0.9375rem / 15px | 1.47 (22px) | −0.006em | 400 | Default UI text |
| `callout` | 0.875rem / 14px | 1.43 (20px) | −0.004em | 400 / 500 | Buttons, inputs, table cells, nav |
| `footnote` | 0.8125rem / 13px | 1.38 (18px) | 0 | 400 | Metadata, helper text, timestamps |
| `caption` | 0.75rem / 12px | 1.33 (16px) | +0.01em | 500 | Badges, overlines (sentence case), axis labels. **Minimum size in the product.** |

Rules: no `uppercase` except `Kbd`. Overlines use sentence case `caption` in `fg-tertiary`. Measure: reading text is capped at `max-w-[68ch]`. Use `text-wrap: balance` on h1–h3 and `text-wrap: pretty` on paragraphs.

### 2.3 Color tokens

Light (default, `:root`) and dark (`[data-theme="dark"]`, also applied under `prefers-color-scheme: dark` when the theme setting is `system`). Contrast ratios are against `surface` unless noted.

| Semantic token | Light | Dark | Notes |
|---|---|---|---|
| `canvas` | `#F5F5F7` | `#0A0A0B` | App background |
| `surface` | `#FFFFFF` | `#161618` | Cards, panels, sheets |
| `surface-raised` | `#FFFFFF` | `#1D1D20` | Popovers, dialogs (paired with shadow-lg in light) |
| `surface-sunken` | `#F0F0F2` | `#111113` | Wells, inputs, hover rows, segmented-control track |
| `line` | `#E5E5EA` | `#2A2A2E` | Default 1 px borders and dividers |
| `line-strong` | `#D1D1D6` | `#3A3A3F` | Input borders, emphasized dividers |
| `fg` | `#1D1D1F` | `#F5F5F7` | Primary text (16.1:1 / 15.6:1) |
| `fg-secondary` | `#515154` | `#A1A1A6` | Secondary text (7.9:1 / 7.0:1) |
| `fg-tertiary` | `#6E6E73` | `#8E8E93` | Metadata, placeholders (5.1:1 on surface, 4.7:1 on canvas / 5.4:1). **The lowest-contrast token allowed for meaningful text.** |
| `fg-disabled` | `#A1A1A6` | `#5A5A5F` | Disabled labels and decorative only |
| `ink` | `#1D1D1F` | `#F5F5F7` | Primary button fill, selected nav indicator, active tab underline |
| `ink-hover` | `#3A3A3C` | `#D9D9DE` | |
| `on-ink` | `#FFFFFF` | `#0A0A0B` | Text on ink |
| `accent` | `#0066CC` | `#3D9BFF` | Links, focus, selection, one data highlight (5.6:1 / 6.3:1) |
| `accent-hover` | `#0055AA` | `#66B0FF` | |
| `accent-subtle` | `#EAF2FC` | `#0F2238` | Selection background, accent tint |
| `focus` | `#0066CC` | `#3D9BFF` | Focus ring color |
| `success-fg` / `-bg` / `-line` | `#1E6B45` / `#EEF6F1` / `#CFE6D9` | `#5CC795` / `#0F2018` / `#1D3A2B` | "Evidence found", "Offer" |
| `warning-fg` / `-bg` / `-line` | `#7A5200` / `#FBF5E6` / `#EEDDB3` | `#E6B85C` / `#221A0A` / `#3C2F12` | "Gap", "Needs review" |
| `danger-fg` / `-bg` / `-line` | `#B3261E` / `#FCEFEE` / `#F3D3D0` | `#FF7A70` / `#2A1312` / `#4B201D` | Errors, "Rejected" |
| `danger-solid` / `on-danger` | `#C4291C` / `#FFFFFF` | `#E5484D` / `#FFFFFF` | Destructive confirm button only (5.8:1) |
| `scrim` | `rgb(0 0 0 / 0.32)` | `rgb(0 0 0 / 0.6)` | Dialog / sheet overlay. **No backdrop blur.** |

**Pipeline stage colors are removed.** Stages are told apart by position, label, and an ink fill level on a 6-step mini track, not by hue. Only the terminal outcomes get tone: Offer uses `success`, Rejected uses `danger-fg` text only.

### 2.4 Spacing, layout, radii, elevation

- **Spacing:** Tailwind 4's base `--spacing: 0.25rem`. Allowed steps are `0.5, 1, 1.5, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 32` (2–128 px). `0.5` and `1.5` are for inside controls only. Banned: `4.5`, `0.2`, `3.5`, and arbitrary `[…px]` spacing.
- **Rhythm:** 24 px between related blocks inside a section, 48 px between page sections, 96 px (mobile 64) between landing sections. Card padding is 20 px (`p-5`), or 24 px (`p-6`) for primary panels. Default list row height is 52 px.
- **Grid:** the product content column is `max-w-[1200px]` everywhere (one width), with 32 px gutters on desktop, 24 px on tablet, 16 px on mobile. 12-column grid with 24 px gap. Reading-centric pages (Settings, Profile) use 8 columns centered at `max-w-[760px]`. Sidebar is 240 px. Topbar is 56 px.
- **Radii:** `--radius-xs: 4px` (Kbd, tiny chips), `--radius-sm: 6px` (badges, segmented thumb), `--radius-md: 8px` (buttons, inputs, menu items), `--radius-lg: 12px` (cards, popovers, list containers), `--radius-xl: 16px` (dialogs, sheets, landing media frames), `--radius-full` (avatars, switches, status dots only). Nested rule: inner radius = outer radius − padding (never equal).
- **Shadows (light):**
  - `--shadow-xs: 0 1px 2px rgb(0 0 0 / 0.04)`: buttons (secondary), inputs on hover
  - `--shadow-sm: 0 1px 2px rgb(0 0 0 / 0.04), 0 1px 3px rgb(0 0 0 / 0.03)`: interactive cards at rest (optional)
  - `--shadow-md: 0 0 0 1px rgb(0 0 0 / 0.04), 0 4px 12px -2px rgb(0 0 0 / 0.08), 0 2px 4px -2px rgb(0 0 0 / 0.04)`: popovers, menus, tooltips, dragged card
  - `--shadow-lg: 0 0 0 1px rgb(0 0 0 / 0.05), 0 24px 48px -12px rgb(0 0 0 / 0.18)`: dialogs, sheets
  - Dark: the same tokens, but the alpha ring uses `rgb(255 255 255 / 0.06)` and blur shadows are `rgb(0 0 0 / 0.5)`. Raised surfaces also get `inset 0 1px 0 rgb(255 255 255 / 0.04)`.
  - **No colored shadows and no glows, ever.**
- **Focus ring (one rule for everything):** `outline: 2px solid var(--color-focus); outline-offset: 2px;` on `:focus-visible`. Inputs use `outline-offset: 0` plus `border-color: var(--color-focus)`. `outline-none` is banned in source; enforce it with a test (§4.3).

### 2.5 Iconography

- `lucide-react` only, with `strokeWidth={1.5}` and `absoluteStrokeWidth`. Wrap it once as `<Icon as={Search} size="sm|md|lg" />` so the stroke can't drift.
- Sizes: `sm` 16 px (inside 14–15 px text, buttons, rows), `md` 18 px (sidebar nav, icon buttons), `lg` 24 px (empty states only). Nothing larger.
- Color is always `currentColor`, inheriting `fg-secondary` in rows and nav, or the control's text color. Icons are never tinted for decoration; only status icons take `*-fg`.
- **At most one icon per control.** No icons in headings, badges, or section titles. No icon tiles (the 40–66 px tinted squares in `index.css:95-97`, `Settings.jsx:165`, `UploadResume.jsx:263`, `Growth.jsx:360`).
- **Banned icons:** `Sparkles`, `Wand*`, `Zap`, `Bot`, `Brain`, `Rocket`, plus all emoji.
- Canonical map: Today `House`, Jobs `Search`, Resume `FileText`, Applications `Briefcase` (`BriefcaseBusiness`), Growth `ChartNoAxesColumnIncreasing`, Settings `Settings`, External `ArrowUpRight`, Download `ArrowDownToLine`, Copy `Copy` → `Check`, Close `X`, More `Ellipsis`.

### 2.6 Brand mark

Drop the blue rounded-square plus paper-plane favicon (`public/favicon.svg`, `Brand.jsx:7`). Use a **wordmark** ("CareerPilot", Inter 600, −0.02em, 17 px in the sidebar) preceded by a 20 px monochrome glyph: a filled ink circle with a 45° notch (a "heading" mark). The favicon is the same glyph in `ink` on transparent, with a `prefers-color-scheme` media query inside the SVG.

### 2.7 Tailwind 4 implementation (`src/index.css`)

```css
@import "tailwindcss";
@import "@fontsource-variable/inter/opsz.css";

@custom-variant dark (&:where([data-theme="dark"], [data-theme="dark"] *));

/* Kill the default palette so raw emerald-/rose-/cyan- classes cannot compile. */
@theme {
  --color-*: initial;
  --font-*: initial;

  --font-sans: "Inter Variable", ui-sans-serif, system-ui, sans-serif;
  --font-mono: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;

  --text-display-xl: 4rem;     --text-display-xl--line-height: 1.05;  --text-display-xl--letter-spacing: -0.035em; --text-display-xl--font-weight: 600;
  --text-display: 3rem;        --text-display--line-height: 1.08;     --text-display--letter-spacing: -0.03em;     --text-display--font-weight: 600;
  --text-title-1: 2rem;        --text-title-1--line-height: 2.375rem; --text-title-1--letter-spacing: -0.022em;    --text-title-1--font-weight: 600;
  --text-title-2: 1.5rem;      --text-title-2--line-height: 1.875rem; --text-title-2--letter-spacing: -0.018em;    --text-title-2--font-weight: 600;
  --text-title-3: 1.1875rem;   --text-title-3--line-height: 1.625rem; --text-title-3--letter-spacing: -0.012em;    --text-title-3--font-weight: 600;
  --text-body-lg: 1.0625rem;   --text-body-lg--line-height: 1.625rem; --text-body-lg--letter-spacing: -0.008em;
  --text-body: 0.9375rem;      --text-body--line-height: 1.375rem;    --text-body--letter-spacing: -0.006em;
  --text-callout: 0.875rem;    --text-callout--line-height: 1.25rem;  --text-callout--letter-spacing: -0.004em;
  --text-footnote: 0.8125rem;  --text-footnote--line-height: 1.125rem;
  --text-caption: 0.75rem;     --text-caption--line-height: 1rem;     --text-caption--letter-spacing: 0.01em;      --text-caption--font-weight: 500;

  --radius-xs: 4px; --radius-sm: 6px; --radius-md: 8px; --radius-lg: 12px; --radius-xl: 16px;

  --ease-standard: cubic-bezier(0.2, 0, 0, 1);
  --ease-out: cubic-bezier(0.16, 1, 0.3, 1);
  --ease-in: cubic-bezier(0.4, 0, 1, 1);
  --ease-in-out: cubic-bezier(0.65, 0, 0.35, 1);
}

@theme inline {
  --color-canvas: var(--canvas);
  --color-surface: var(--surface);
  --color-surface-raised: var(--surface-raised);
  --color-surface-sunken: var(--surface-sunken);
  --color-line: var(--line);
  --color-line-strong: var(--line-strong);
  --color-fg: var(--fg);
  --color-fg-secondary: var(--fg-secondary);
  --color-fg-tertiary: var(--fg-tertiary);
  --color-fg-disabled: var(--fg-disabled);
  --color-ink: var(--ink);
  --color-ink-hover: var(--ink-hover);
  --color-on-ink: var(--on-ink);
  --color-accent: var(--accent);
  --color-accent-hover: var(--accent-hover);
  --color-accent-subtle: var(--accent-subtle);
  --color-focus: var(--focus);
  --color-success: var(--success-fg);  --color-success-bg: var(--success-bg);  --color-success-line: var(--success-line);
  --color-warning: var(--warning-fg);  --color-warning-bg: var(--warning-bg);  --color-warning-line: var(--warning-line);
  --color-danger: var(--danger-fg);    --color-danger-bg: var(--danger-bg);    --color-danger-line: var(--danger-line);
  --color-danger-solid: var(--danger-solid);
  --color-scrim: var(--scrim);
  --color-transparent: transparent;
  --color-current: currentColor;
  --color-white: #fff;   /* only for on-danger */
  --shadow-xs: var(--sh-xs); --shadow-sm: var(--sh-sm); --shadow-md: var(--sh-md); --shadow-lg: var(--sh-lg);
}

:root { /* light values from §2.3 */ }
[data-theme="dark"] { /* dark values from §2.3 */ }

@layer base {
  html { font-family: var(--font-sans); font-optical-sizing: auto;
         font-feature-settings: "ss03", "cv05"; -webkit-font-smoothing: antialiased;
         background: var(--color-canvas); color: var(--color-fg); }
  :focus-visible { outline: 2px solid var(--color-focus); outline-offset: 2px; }
  ::selection { background: var(--color-accent-subtle); color: var(--color-fg); }
  h1, h2, h3 { text-wrap: balance; }
  p { text-wrap: pretty; }
}
```

Utility names that result: `bg-canvas bg-surface bg-surface-sunken border-line text-fg text-fg-secondary text-fg-tertiary bg-ink text-on-ink text-accent text-success bg-success-bg border-success-line text-title-1 text-callout rounded-lg shadow-md ease-out`. **Delete** every legacy class in `index.css` (`.apple-button`, `.today-*`, `.landing-*`, `.auth-*`, `.workspace-*`, `.studio-*`) once its component replacement exists.

---

## 3. Motion spec (framer-motion)

### 3.1 Principles

1. **Motion explains a change of state or place.** It never decorates. Nothing loops, pulses, or floats at rest.
2. **Fast in, faster out.** Enter 240 ms, exit 160 ms. Exits never block navigation.
3. **Springs for anything spatial** (layout, sheets, indicators). **Tweens for opacity and color.**
4. **Small distances.** Translate 4–16 px; scale 0.96–1.0 (except signature moments).
5. **No hover scale or lift on cards.** Hover changes the border or background color only. Press feedback is `scale: 0.98` on buttons, nothing else.

### 3.2 Tokens (`src/motion/tokens.js`)

```js
export const duration = { instant: 0.1, fast: 0.16, base: 0.24, slow: 0.36, slower: 0.56 };
export const ease = {
  standard: [0.2, 0, 0, 1],      // default for opacity/color tweens
  out:      [0.16, 1, 0.3, 1],   // enters, reveals
  in:       [0.4, 0, 1, 1],      // exits
  inOut:    [0.65, 0, 0.35, 1],  // scroll-linked scrubs
};
export const spring = {
  snappy: { type: 'spring', stiffness: 500, damping: 40, mass: 1 }, // ζ≈0.89 – tab/segmented indicators, toggles
  smooth: { type: 'spring', stiffness: 300, damping: 34, mass: 1 }, // ζ≈0.98 – sheets, dialogs, layout moves (kanban)
  gentle: { type: 'spring', stiffness: 170, damping: 26, mass: 1 }, // ζ≈1.0  – page-level reveals, ring draw, number ticks
  press:  { type: 'spring', stiffness: 700, damping: 45, mass: 1 }, // ζ≈0.85 – whileTap scale
  scroll: { stiffness: 120, damping: 30, restDelta: 0.001 },        // useSpring smoothing for scroll-linked values
};
export const distance = { xs: 4, sm: 8, md: 12, lg: 16 };
export const stagger = { list: 0.035, grid: 0.05, max: 0.3 }; // total stagger capped at 300 ms
```

The CSS mirror for non-framer transitions: `transition: background-color var(--duration-fast) var(--ease-standard)` with `--duration-fast: 160ms; --duration-base: 240ms`.

### 3.3 Global setup and bundle

```jsx
// src/motion/MotionProvider.jsx
import { LazyMotion, MotionConfig, domMax } from 'framer-motion';
export function MotionProvider({ children }) {
  return (
    <LazyMotion features={domMax} strict>
      <MotionConfig reducedMotion="user" transition={spring.smooth}>{children}</MotionConfig>
    </LazyMotion>
  );
}
```

- Use `m.div` everywhere, never `motion.div`. `strict` throws if anyone imports `motion.*`. This should cut the 171 kB `StudioPrimitives` chunk substantially. `domMax` is needed for `layout` / `layoutId`. Measure after the change; the expected range is roughly half the current motion bytes.
- `reducedMotion="user"` turns off transform and layout animation globally and keeps opacity. Scroll-linked `useTransform` values are **not** covered by MotionConfig, so every scroll primitive also checks `useReducedMotion()` and renders the static end state.
- Keep the CSS `prefers-reduced-motion` block but narrow it to `transition-duration` / `animation-duration`. Remove `animate-pulse` and `animate-spin` decoration. Spinners stay, but under reduced motion they become a static "Loading…" label.

### 3.4 Motion primitives (`src/motion/*`)

| Component | Props | Behavior | Reduced motion | Used in |
|---|---|---|---|---|
| `<PageTransition>` | `children` (keyed by `pathname` in `Layout`) | Enter: opacity 0→1, y 8→0, `duration.base`, `ease.out`. **No exit** (no `mode="wait"`), so nav is never delayed. | Opacity only | `Layout` around routes |
| `<Reveal>` | `as='div'`, `y=12`, `delay=0`, `once=true`, `amount=0.3` | `whileInView` opacity 0→1 + y→0, `spring.gentle` | Opacity only | Landing sections, Today panels (first paint) |
| `<Stagger>` / `<Stagger.Item>` | `as='ul'`, `interval=stagger.list`, `delayChildren=0`; Item: `as='li'` | Parent variants orchestrate children (opacity + y 6); total capped at 300 ms | Children appear together | Job results grid, Today lists, match skill rows, checklist |
| `<LayoutTabs>` | `items:[{value,label,count?}]`, `value`, `onValueChange`, `variant='underline'|'segmented'`, `layoutId`, `aria-label`, `size='sm'|'md'` | Radix Tabs. Indicator `m.span layoutId` with `spring.snappy`. Underline: 2 px ink bar. Segmented: `surface` thumb with `shadow-xs` on a `surface-sunken` track | Indicator jumps | Jobs (Results / Saved), Applications (Board / List), ResumeStudio (Edit / Changes / Evidence), Application pack channels, Settings sections |
| `<Sheet>` | `open`, `onOpenChange`, `side='right'|'bottom'`, `size='md'|'lg'|'xl'` (480/640/800 px), `title`, `description`, `footer` | Radix Dialog. Panel x 100%→0 with `spring.smooth`; exit tween `duration.fast` `ease.in`; scrim opacity tween. Bottom sheet below `md` with drag-to-dismiss (`drag="y"`, close if offset > 120 or velocity > 500) | Opacity cross-fade 160 ms | Job detail, application review, interview practice, blueprint |
| `<Dialog>` | `open`, `onOpenChange`, `title`, `description`, `size='sm'|'md'|'lg'` | Radix Dialog. Panel opacity 0→1, scale 0.97→1, y 8→0, `spring.smooth`; exit 140 ms | Opacity only | Add job, Application pack, Delete confirm |
| `<Collapse>` | `open`, `children` | Height `0↔auto` + opacity, `spring.smooth`, `overflow: clip` | Instant | Accordions (interview questions, resume source text), inline errors |
| `<SwapText>` / `<SwapIcon>` | `value` (key) | `AnimatePresence mode="popLayout" initial={false}`: old fades/scales to 0.9, new fades in, 120 ms | Instant swap | Copy → Copied, Save → Saved |
| `<NumberTicker>` | `value`, `format=(n)=>n`, `from=0`, `trigger='inView'|'mount'` | `useSpring(spring.gentle)` → `useTransform` → text; `font-variant-numeric: tabular-nums` | Renders the final value | Match %, Today counts, Growth stats, column counts |
| `<ProgressRing>` | `value` (0–100), `size=72`, `stroke=4`, `label`, `tone='ink'|'accent'` | SVG circle, `pathLength` 0→value/100 with `spring.gentle` when in view; track `line`; `role="meter"` + `aria-valuenow/min/max` + visually hidden label | Static arc | Match score, resume checks overall |
| `<Meter>` | `value`, `max`, `label`, `showValue` | 4 px bar, `scaleX` from origin-left, `spring.gentle`; `role="meter"` | Static | ATS sub-scores (all **ink**, not four colors), Growth progress |
| `<Pressable>` (internal to Button) | none | `whileTap={{ scale: 0.98 }}` with `spring.press`; **no `whileHover` scale** | None | Button, IconButton |
| `<ScrollScene>` | `height='300vh'`, `children(progress: MotionValue)` | Sticky container; `useScroll({ target, offset: ['start start', 'end end'] })` → `useSpring(spring.scroll)` | Passes a static `progress=1` | Landing signature moments only |

**Explicitly rejected:** `MagneticButton`, cursor followers, parallax blobs, tilt cards, typewriter text, shimmer/gradient-sweep skeletons, confetti, animated gradients. They're the opposite of calm.

### 3.5 Signature moments

**1. Landing: product reveal (scroll-linked).**
The hero is centered text (H1 `display-xl`, one-line lead, two buttons). Below it, a `radius-xl` frame holds a **real, static rendering of the Applications board** (built from the actual components with seeded demo data, labeled "Example workspace"). Using `useScroll({ target: frameRef, offset: ['start end', 'start 20%'] })` smoothed through `useSpring(spring.scroll)`:
`scale 0.92→1`, `rotateX 14°→0°` (with `transformPerspective: 1600`), `y 48→0`, `opacity 0.4→1`, and the frame's `shadow-lg` alpha 0→0.18. It settles flat and sharp right as it reaches the reading position, like apple.com product pages. On mobile, rotateX is limited to 6°. Under reduced motion it renders flat with no transforms.

**2. Landing: three-step scrollytelling.**
`<ScrollScene height="300vh">`: a sticky two-column stage. On the left, three steps (Find a role, Tailor your resume, Track every application) in `title-2`; inactive steps sit at `fg-tertiary`, and the active one becomes `fg` with a 2 px ink rail filling beside it (`scaleY` driven by progress). On the right, one frame cross-fades between three real UI states: job sheet with match ring, change review, and pipeline. Each fade is 240 ms with a 4 px y offset and is triggered at progress thresholds 0.33 and 0.66, not scrubbed, so text never sits half-faded. Under reduced motion it becomes three stacked static sections.

**3. Job match: ring draw.**
In the Job sheet, "Check match" is a secondary button. While the request runs, it shows an inline spinner. On success, the button's container shares `layoutId="match-{jobId}"` with the result block, so it morphs (`spring.smooth`) into a 72 px `<ProgressRing tone="accent">`. That's the screen's single accent highlight. The arc draws with `spring.gentle` while `<NumberTicker>` counts to the same value in sync. Then the "Evidence found" and "Gaps" rows `<Stagger>` in at 35 ms intervals. Total under 900 ms. Under reduced motion the final state appears with a 160 ms fade.

**4. Pipeline: shared-layout card move.**
Wrap the board in `<LayoutGroup>`. Each `PipelineCard` is an `m.li` with `layout` and `layoutId={app.id}`, using `transition={spring.smooth}`. Changing status (drag, the card's "Move to…" menu, or keyboard `⌥←/⌥→` on a focused card) updates state, and the card **flies** from its old column into position in the new one while siblings reflow around it. Column counts tick (`NumberTicker`, 300 ms). The dragged card gets `shadow-md` and `scale 1.02` while lifted, released with `spring.smooth`. A polite `aria-live` region announces "Moved Backend Intern at Acme to Interview." Under reduced motion it's an instant reflow plus the announcement.

*(Optional fifth, for ResumeStudio.)* Accepting or rejecting a proposed change in Change Review collapses that row (`<Collapse>`). The "3 of 7 decided" counter ticks, and when all are decided the "Approve version" button changes variant from secondary to primary through a 240 ms color tween. No movement.

---

## 4. Component inventory

All in `src/components/ui/` (folder exists, currently empty). Each component lives in one file, under 150 lines, built on Radix where noted, and uses tokens only.

| Primitive | Variants / props | Replaces |
|---|---|---|
| **Button** | `variant: primary` (ink) `| secondary` (surface + line-strong + shadow-xs) `| ghost | danger` (danger-solid) `| link` (accent text); `size: sm 32px | md 36px | lg 44px`; `leadingIcon`, `trailingIcon`, `loading`, `asChild` (Radix Slot, for Link) | `StudioButton`, `.apple-button*`, `.public-signin`, 80+ hand-rolled buttons, `<Link><StudioButton/></Link>` nesting |
| **IconButton** | `variant: ghost | secondary`; `size: sm 28 | md 32 | lg 36`; **required `label`** (becomes aria-label + Tooltip) | `.workspace-icon-button`, unlabeled close/dismiss X buttons, bookmark toggles |
| **Field** | `label`, `hint`, `error`, `required`, `children` (wires `id`, `aria-describedby`, `aria-invalid`) | About 30 inline `<label><span class="text-xs font-bold">` blocks, `.auth-field` |
| **Input** | `size: md 36 | lg 44`; `leadingIcon`; `type=password` shows a reveal IconButton | `.auth-input-wrap`, SearchJobs inputs (with the `text-muted-foreground` conflict), Settings inputs |
| **Textarea** | `autoGrow`, `rows`, `mono` (off by default) | JD textarea, notes, resume editor (the line gutter is removed) |
| **Select** | Native `<select>` styled (keeps mobile pickers) | All four selects |
| **Card** | `variant: plain | sunken`; `interactive` (renders `as='a'|'button'` with focus ring, hover `border-line-strong`, **no lift**); `padding: md | lg` | `StudioCard`, `.today-panel`, `.studio-panel*`, `.studio-glass`, `.auth-panel` |
| **Badge** | `tone: neutral | success | warning | danger | accent`; `dot` (static 6 px, **never pulses**); `size: sm` only | `StudioBadge`, `StatusBadge`, `PostingSource`, ~50 inline pills, character-count pills |
| **LayoutTabs** | See §3.4 (`underline`, `segmented`) | `StudioPillTabs`, plus the 7 hand-rolled tab sets |
| **Dialog** | See §3.4 | `OutreachModal` shell, `ApplicationPackModal` shell, Add-job modal |
| **AlertDialog** | `title`, `description`, `confirmLabel`, `tone='danger'` | Inline "Cancel / Confirm Delete" (`Applications.jsx:786-812`), resume delete |
| **Sheet** | See §3.4 | `StudioMotionDrawer` |
| **DropdownMenu** | Radix; items with icon + label + shortcut | The five colored action chips on each kanban card, inspector button rows |
| **Tooltip** | Radix; 500 ms delay, `caption` text, `surface-raised` + shadow-md | `title=` attributes (e.g. `SearchJobs.jsx:268,351`) |
| **Toast** (sonner) | `toast.success/error/message`; bottom-center on mobile, bottom-right on desktop; ink surface | `triggerToast` (`Applications.jsx:125`), ad hoc "Copied" states |
| **InlineNotice** | `tone: neutral | warning | danger`, `title`, `action`, `onDismiss` | 7 error banners, the warnings list, `.auth-error` |
| **EmptyState** | `icon` (lg), `title` (title-3), `description` (footnote), `action` | `.today-empty`, 6 dashed empty boxes |
| **Skeleton** | `variant: text | rect | circle`; static `surface-sunken` with a 1.2 s opacity breath (0.6↔1), off under reduced motion | "Initializing Studio Mission Deck…", `PageFallback`, `RequireAuth` "Loading..." |
| **PageHeader** | `title`, `description`, `actions`, `eyebrow?` (caption, sentence case) | 9 inconsistent headers |
| **Section** | `title`, `description`, `actions`, `children` | Mono-uppercase section labels |
| **ListRow** / **List** | `leading`, `title`, `meta`, `trailing`, `href|onClick`; divided list container | `.today-row`, application list buttons, skill rows |
| **DataTable** | Columns, sort, row click, sticky header; a plain `<table>` (no lib) | Applications list view (replaces the left button list) |
| **Stat** | `label`, `value` (NumberTicker), `footnote` | Growth "meters", LeetCode stat tiles, the Applications telemetry pill |
| **ProgressRing / Meter** | See §3.4 | ATS four-color bars, Growth bar |
| **CopyButton** | `value`, `label` | 8 copy implementations |
| **FileDrop** | `accept`, `maxSize`, `onFile`; focusable, with visible focus on the wrapper via `:has(:focus-visible)` | UploadResume dropzone (its `sr-only` input currently has no visible focus) |
| **CodeBlock** | `code`, `language` (label only), copy; mono, `surface-sunken`, **no syntax color, no traffic lights** | `SyntaxHighlightedCode` + terminal chrome in Growth |
| **DiffView** | `before`, `after`; inline word-diff; added uses `success-bg`, removed uses `danger-bg` + strikethrough | `LiveDiffPreviewDeck`, `DiffBlock` |
| **Kbd** | n/a | New (shortcut hints in menus, palette) |
| **Avatar** | `name` → initial | `.workspace-avatar` |
| **CommandPalette** (phase 2) | cmdk in a Dialog; ⌘K / Ctrl K; jump to pages, recent jobs and applications, actions | New |
| **Icon** | `as`, `size: sm | md | lg` (locks strokeWidth 1.5) | Direct lucide usage |
| **Helpers** | `downloadBlob(blob, filename)` in `lib/download.js` | 6 duplicated download routines |

### 4.1 Layout components

`AppShell` (sidebar 240 + topbar 56 + content), `Sidebar` (nav items, active indicator as a 2 px ink bar with `layoutId="nav-indicator"` and `spring.snappy`, account footer), `MobileTabBar` (5 items, 12 px labels, ink active label, no tinted pill), `PublicHeader`.

### 4.2 Retire

`StudioPrimitives.jsx` entirely (`StudioCard`, `StudioBadge`, `StudioButton`, `StudioPillTab(s)`, `StudioMotionDrawer`), the `glow` and `glass` variants, all `.apple-*`, `.today-*`, `.landing-*`, `.auth-*`, `.workspace-*`, `.studio-*` CSS, and `STAGE_THEMES`.

### 4.3 Guardrail tests (replace the export checks in `src/app/theme.test.js`)

`theme.test.js:328-349` currently *requires* the Studio exports. Replace those with tests that fail on:
- Raw palette classes: `/\b(bg|text|border|ring|fill|from|to|divide)-(slate|gray|zinc|emerald|amber|rose|red|green|blue|sky|cyan|indigo|violet|purple|teal|orange|yellow|pink)-\d{2,3}\b/`
- Arbitrary hex: `/\[#[0-9a-f]{3,8}\]/i`
- `text-\[1[01]px\]`, `\buppercase\b` outside `Kbd`, `font-(bold|extrabold|black)`
- `outline-none` (unless the same class string contains `focus-visible:`)
- `backdrop-blur`, `bg-gradient`, `animate-pulse`
- Emoji (`\p{Extended_Pictographic}`)
- Imports of `Sparkles|Zap|Wand|Bot|Brain` from lucide
- `motion\.` (enforce `m.`)
- `to="/search-jobs"`, or any `to=` path not in the route table
- Copy blocklist (case-insensitive): `mission|telemetry|studio os|hero \d|truth-guarded|high-conversion|1-click|harvard ats|unshakeable|autopsy|interrogat|x-ray`
- `?` between letters (`/[a-z]\?[a-z]/`) to catch mojibake

---

## 5. Page-by-page redesign brief

Global rules: one `PageHeader` per page, with a `title-1` H1, an optional `body-lg` description in `fg-secondary` (max 68ch), and **one** primary action at most, top-right. Everything else is secondary or ghost, or lives in a menu. Content width is 1200 px on a 12-column grid.

### Landing (`/`)
- **Hierarchy:** (1) Centered hero: H1 "A clearer path to your next role." (`display-xl`), lead (`body-lg`, 2 lines max), Primary "Create workspace" plus Ghost "Sign in". (2) Signature moment 1, the product frame. (3) Signature moment 2, the three-step scroll scene. (4) Three plain principles in a 3-column row ("Your resume stays yours" / "Every suggestion shows its evidence" / "Nothing is sent without you"), `title-3` + `body`, **no icon tiles**. (5) Closing CTA band on `surface` with one button. (6) Minimal footer (wordmark, Privacy, GitHub).
- **Remove:** the navy gradient workflow card (`index.css:89-94`), the duplicated feature list (workflow is shown twice: `LandingPage.jsx:27-34` and `:37-47`), the 66 px icon tiles, `#`-anchor "links" for logged-out users.
- **Never add:** user counts, testimonials, logos, or "AI-powered" claims, unless they're real and sourced.

### Login / Signup
- A centered 400 px column on `canvas`, **no card border** (Apple ID style): wordmark, `title-2` heading, one-line description, Fields (lg inputs, 44 px), full-width Primary button, footer link. Password reveal through IconButton. Errors in `InlineNotice` with `role="alert"`. Signup shows the password rule as Field `hint` (not a floating `.auth-password-hint` with a −10 px margin).
- **Remove:** `.auth-panel` shadow card and the 23 px radius.

### Today (`/dashboard`)
- **Hierarchy:** PageHeader ("Today", eyebrow = date in `footnote`). Then a single **Next step** row: `Card` with `title-3` + `body` + one Primary button, **no gradient, no icon tile**. Then a two-column grid (7/5): "Upcoming dates" (List of ListRow: date in `tnum` on the left, title + company, chevron; header action is a ghost "Add to calendar" button) and "Pipeline" (5 `Stat`s in one row, Saved → Offer counts, each linking to the filtered board).
- **Remove:** the "Workspace" panel, which duplicates the sidebar (`Home.jsx:101-115`); the navy gradient feature banner (`index.css:144`).
- Loading uses Skeleton rows instead of the "Loading your workspace…" panel.

### Find Jobs (`/jobs`)
- **Hierarchy:** PageHeader ("Find jobs", secondary action "Add a job"). Then a **single-row search bar** (role input with leading Search icon, location input, type select, Primary "Search"), sticky under the topbar on scroll. Then a results toolbar with `LayoutTabs underline` (Results · n / Saved · n) on the left and a filter `DropdownMenu` (All / Has details to clarify) on the right. Then a **list, not a card grid**: each `ListRow` shows title (callout 500), company · location · type (footnote, `fg-tertiary`), and right-aligned the source as text ("Employer site" / "Search result"), a warning count Badge only when > 0, and a Save IconButton. Arrow keys move the selection; Enter opens the sheet.
- **Job Sheet (lg):** header (title-2, company, Save + "Open listing ↗" + More menu with Dismiss), Primary "Add to applications", then sections: Match (signature moment 3), Posting checklist, Description (body-lg reading width). Prev/Next as IconButtons with `j`/`k` shortcuts.
- **Remove:** "📦 Pack" on cards (it moves to the Applications context), the `Sparkles` on "Tailor resume", "Evidence:" and "Gap:" prefixes on chips (use two labeled lists instead), `shadow-md` on primary buttons, the `filter-pill` amber thumb.

### Resume & Profile (`/profile`)
- **Hierarchy:** PageHeader ("Resume & profile", primary "Tailor for a job" → `/profile/tailor`). Section 1 "Resumes": `FileDrop` plus a list of uploaded resumes (name, date, page count, More menu → Delete via AlertDialog). Section 2 "Detected skills": grouped plain lists with a search Input; chips only as neutral Badge. Section 3 "Career tracks": a short list of suggestions with a "Use" ghost button. Section 4 "Job preferences": a form (roles, locations, types) with Save.
- **Remove:** the "Truth Guarantee" card (fold it into one `footnote` line under FileDrop: "Your original file is never changed."), "Candidate Evidence Artifact" copy, mono uppercase headings, the `Sparkles` CTA, emerald/amber dot headers.

### Resume Studio (`/profile/tailor`)
- **Layout:** a 12-column grid. Left 7 columns: the **document**, a white page-like surface (max 720 px, `body-lg`, Inter, not mono, no line numbers) with an inline "Polish this bullet" ghost action that appears beside the focused bullet. Right 5 columns: a sticky inspector with `LayoutTabs segmented` (Checks / Evidence / Changes). Top: a compact target bar (Resume select · Job select or "Paste description" button that opens a Dialog · Primary "Analyze").
- **Checks:** one `ProgressRing` (ink) for overall score plus four ink `Meter`s with labels and values. Suggested checks as a plain list.
- **Changes:** Change review with Accept/Reject per item (optional signature moment 5), then a Primary "Approve version" once everything is decided.
- **Export:** **one** split button "Download" (PDF / DOCX), disabled with a Tooltip until approved. That replaces the current three PDF buttons (`ResumeStudio.jsx:1244,1262` and the editor's `:223`).
- **Version history:** a DropdownMenu in the toolbar ("Version 3 · 9 Dec"), not a footer card of chips.
- **Remove:** the code-editor chrome (gutter, mono, "lines · words" chip), the diff "deck" mode as a peer view (diff becomes the Changes tab), four-color bars, amber "Polish bullet" pill, pulsing "Scoring" dots (replace with a `footnote` "Checking…" plus a Skeleton in the panel).

### Applications (`/applications`)
- **Hierarchy:** PageHeader ("Applications"; right side: `LayoutTabs segmented` Board / List). The summary line under the title is plain `footnote`: "12 applications · 3 interviewing · 1 offer".
- **Board:** 6 columns at fixed 280 px with horizontal scroll and scroll-snap. Column header shows the stage name (callout 500) and count (`tnum`, `fg-tertiary`); no colored dots. Cards (`Card interactive`, p-4): title (callout 500, 2 lines), company (footnote), next action (footnote, `fg-secondary`, 1 line) if present, a due-date Badge if within 7 days, and a More IconButton that opens a DropdownMenu (Open · Move to… · Application pack · Outreach drafts · Interview practice · Review · Download submitted resume · Delete). Signature moment 4. On mobile the board becomes a stage `LayoutTabs underline` with one column visible.
- **List:** a `DataTable` (Role, Company, Stage, Next action, Due, Updated) with row click opening the **application Sheet (xl)**. The Sheet holds a header (title-2, company, stage Badge, "Move to…" segmented next-stage buttons, More menu), then sections: Plan (next action, deadline, follow-up, notes; one Save button), Prepare (three ListRows opening the Pack Dialog, Outreach, Practice Sheet), History (a vertical timeline with a 1 px line and 6 px ink dots, no cyan ring).
- **Remove:** "Hero 2 & 4 Mission Deck", "Applications Studio", every emoji, 6-color `STAGE_THEMES`, 10–11 px mono "Move:" chips, `backdrop-blur` columns, `min-h-[560px]`, "Harvard ATS" wording (call it "ATS-friendly PDF"), "Truth-Guarded", "High-conversion", the duplicated Outreach modal (merge it into one `OutreachDrafts` component used by both the Pack dialog and the Prepare section).

### Growth (`/growth`)
- **Hierarchy:** PageHeader ("Growth", description: "Skills that keep appearing in roles you've targeted."). A three-`Stat` row (Priorities done · Evidence links · Jobs analyzed), each with a footnote. Then a **ranked list** of skill priorities (ListRow: rank number in `tnum`, skill, "Seen in 4 of 6 roles", status Badge, chevron) that opens a Blueprint **Sheet**: summary, steps (numbered list), `CodeBlock` starter, "Document your project" form, repository check result.
- **Remove:** "48-Hour Engineering Workbench", "Growth Blueprint Studio", "Autopsy Recovery", "Evidence-Led Candidate Development", the `Zap` tile, orphan gradient classes, traffic-light terminal chrome, homemade syntax coloring, the nested `Link > Button`, and both broken `/search-jobs` links.

### Settings (`/settings`)
- **Layout:** an 8-column centered (760 px) single column of grouped sections, Apple System Settings style: **Appearance** (Theme: System / Light / Dark as a segmented control; this is the new dark-mode switch), **Connected profiles** (GitHub, LeetCode, LinkedIn text import, each as one row with status text, a Connect/Refresh button, and an expand `Collapse` for results), **Data** (Export workspace), **Account** (name, email, Sign out, Delete account through AlertDialog).
- **Remove:** "Public Connector", "Repository Hub", "Algorithmic Evidence" badges, "telemetry" copy, amber/emerald colored icon tiles, mono uppercase stat labels (use `Stat`), "Verified Resume STAR Bullet" (call it "Suggested resume bullet").

### Shell (`Layout`, `AppSidebar`, `MobileNavigation`, `Navbar`, `Brand`)
- **Sidebar:** `surface` background (not blue-tinted `#e9eff8`), 1 px `line` right border, wordmark, nav items at 36 px height with callout text, `fg-secondary` when inactive and `fg` with a 2 px ink left indicator (`layoutId`) when active, **no filled blue pill**. The Settings and account footer stays.
- **Topbar:** 56 px, `canvas` at 85% with **no blur** (`saturate` only if any), and a bottom `line` that appears only after scroll (`useScroll` > 4 px toggles border opacity). Remove the "Workspace / Page" breadcrumb (the H1 already says it). Put the ⌘K search trigger there in phase 2.
- **Mobile:** a 56 px top bar with the wordmark and avatar menu (holding Settings), and a bottom tab bar with 12 px labels and an ink active state.
- **Public header:** wordmark, then "Sign in" (ghost) and "Create workspace" (primary sm). 64 px tall, `canvas` background, line on scroll.
- Add the skip link to both shells. `RequireAuth` uses Skeleton.

---

## 6. Library recommendations

| Library | Decision | Approx. cost (gzip) | Justification |
|---|---|---|---|
| **`radix-ui`** (unified package; import only `Dialog`, `Tabs`, `DropdownMenu`, `Tooltip`, `AlertDialog`, `Slot`) | **Add** | ~25–35 kB total for these five, sharing internals; tree-shaken | The current dialogs have no focus trap, focus return, `aria-labelledby`, roving tabindex, or portal stacking. Hand-rolling these correctly is about 1500 lines of subtle code. Radix is unstyled, so it doesn't import a look. It composes with framer-motion through `forceMount` + `asChild`. |
| **`sonner`** | **Add** | ~4 kB | Accessible live-region toasts with stacking and swipe-to-dismiss. Replaces three ad hoc toast/copied systems. Style it with tokens (ink surface, `radius-lg`, `shadow-md`). |
| **`@fontsource-variable/inter`** (import `opsz.css`, latin subset) | **Add** | Font file roughly 70–110 kB woff2 for latin wght+opsz (cached, not JS). Verify with the actual build. | Consistent cross-OS rendering and optical sizes. Preload the latin file in `index.html`; `font-display: swap`. If size becomes a concern, fall back to `wght.css` (~50 kB) and accept no optical sizing. |
| **framer-motion** | **Keep**, switch to `LazyMotion` + `m` + `domMax` (§3.3) | Expect a large reduction from the current 57 kB gz chunk; measure | Already a dependency. The problem is bundle strategy, not the library. Optionally rename the import to `motion/react` (same library). |
| **`cmdk`** | **Phase 2** | ~5 kB plus the Radix Dialog it already shares | Worth adding once jobs/applications search across entities exists. Not needed for the redesign itself. |
| `@dnd-kit/core` | **Don't add now** | ~15 kB | Keyboard and menu-based moves plus shared-layout animation give parity. Revisit only if users ask for touch drag on mobile boards. |
| shadcn/ui CLI copies | **Don't** | n/a | It brings the exact look the owner wants to avoid. Build the ~25 primitives above on Radix directly; that's fewer lines than adapting shadcn's defaults. |
| GSAP, Lottie, three.js, react-spring, auto-animate, any Aceternity/Magic-UI style kit | **Don't** | n/a | Duplicate framer-motion or exist for spectacle. |
| `cors` (currently in frontend `dependencies`) | **Remove** | n/a | A Node server package with no browser use in `src/`. |

**Net:** about +35–45 kB gz JS (Radix + sonner), likely offset or exceeded by the framer-motion LazyMotion savings, plus one cached font file.

---

## 7. Suggested sequencing (for the implementation plan)

1. **Tokens and guardrails.** New `index.css` (§2.7), `MotionProvider`, motion tokens, and the guardrail tests (§4.3), which initially fail on purpose. Mark the `2026-10-31` plan superseded.
2. **Primitives.** Button, IconButton, Field/Input/Textarea/Select, Card, Badge, LayoutTabs, Dialog, AlertDialog, Sheet, DropdownMenu, Tooltip, Toast, InlineNotice, EmptyState, Skeleton, PageHeader, Section, ListRow, Stat, Meter, ProgressRing, CopyButton, Icon, plus `lib/download.js`.
3. **Shell.** AppShell, Sidebar, MobileTabBar, PublicHeader, PageTransition, theme toggle.
4. **Pages**, in order of user value and current breakage: Applications (split + board), Jobs, Resume Studio, Today, Profile, Growth, Settings, Auth, Landing (signature moments last, once real components exist to show inside the frame).
5. **Fix immediately**, even before the redesign: the `/search-jobs` links (3), the `hover:hover:px-*` artifacts (5), `divide-[#1F2937]` (4), `outline-none` focus loss on inputs, buttons, and textarea, the `bg-rose-600 text-foreground` contrast failure, unlabeled close buttons, the "Hero 2 & 4 Mission Deck" copy, emoji, and the mojibake at `Growth.jsx:308`.
