# EVALON — Design System

**Version:** 3.2 · Source of truth for every frontend phase (10–14). **Binding** — Claude Code reads it before writing a single component and does not substitute its own visual judgement for it.

**Amendment history:**
- **3.0 → 3.1:** the operator requested a more colorful, gradient-driven, playful frontend, starting with the home page. §1's blanket rejection of gradients was revised — gradients became part of the identity, but scoped: decorative/marketing surfaces only, never on anything that encodes a measurement.
- **3.1 → 3.2:** the operator extended the request app-wide — "the Admin page, Participant page, everything... modern and playful... quirky vibes." The same scoped gradient/motion layer from 3.1 is now applied across every admin and participant page and their supporting components (`AdminRail`, dashboard cards, `LeaderboardRow`, `AgentResultCard`, `EvidencePopover`, degradation components, etc.), plus a new `AuroraBackdrop` variant (`"subtle"` — a single, barely-there blob) for page headers on data-dense screens that shouldn't get the fuller `hero`/`ambient` treatment.

The binding core this document exists to protect — the Verdict signature, the confidence-legend color semantics, the degradation matrix, the accessibility floor, the voice rules, the build order — is unchanged across both amendments. This remains an amendment, not a rewrite.

---

## 1. Direction

### The one-line brief
> Evalon is a **measuring instrument**, not a dashboard. It reads code and returns a reading with its working shown.

### What that rules out — and what it doesn't (revised, v3.1)
Not a SaaS analytics product. Not a leaderboard app. The reference points are **oscilloscope readouts, lab notebooks, and code review diffs** — surfaces where a number is never allowed to appear without the measurement that produced it.

Gradients and glow are no longer rejected outright — they're scoped, and as of v3.2 that scope is app-wide, not just the home page. They belong on **decorative and chrome surfaces**: hero/page-header backdrops (`AuroraBackdrop`, in `hero`/`ambient`/`subtle` intensities depending on how data-dense the page is), gradient text-clip moments, the primary button's fill, ambient glow halos behind cards, hover-lift and entrance motion on cards/rows/lists, a sliding active-tab indicator. They are never allowed anywhere a measurement is encoded: no gradient or accent color ever touches a score number, evidence text, a `Verdict`, a radar chart's `--signal`/`--warn` strokes, or any degradation component's functional color (`DegradedBanner`, `AgentAbstainedBadge`, `ModelQueueIndicator`, `ProgressStream`'s stage-state colors) — those stay exactly as flat and binary as before, everywhere they appear across admin and participant pages alike. The confidence-legend palette in §1 below and the Verdict anatomy in §4 remain the actual epistemology of the product; the new gradient/motion layer sits outside that system entirely, dressing the surfaces that were always allowed to be inviting without touching the surfaces that have to be trustworthy.

### The signature: **The Verdict**
The one thing this product will be remembered by. A score in Evalon is **never rendered alone**. Every score — hero, criterion row, radar axis, leaderboard cell, comparison column — is bound to a *rule* whose fill length encodes the value, and to the **two findings that drove it**, set directly beneath in mono. The number and its evidence are one component. You cannot render one without the other, because the component API does not let you.

This is the product thesis expressed as a constraint in code. Judges will notice within ten seconds that something is different, without being told why.

### The typographic move: mono as the display voice
The brief specifies Inter and JetBrains Mono. Most products use mono for code blocks and nothing else. Evalon inverts it:

- **JetBrains Mono is the machine's voice** — scores, ranks, percentiles, stage names, criterion labels, timestamps, metric values, eyebrow labels. Everything Evalon *measured*.
- **Inter is the human voice** — narrative assessment, evidence prose, recommendations, chat, marketing copy. Everything Evalon *said*.

You can tell at a glance whether you're reading a measurement or an interpretation. That's the whole epistemology of the product, rendered in type.

### The color idea: the palette is a confidence legend
Color does not decorate. It encodes how a number was derived.

| Color | Means | Where |
|---|---|---|
| **Signal blue** | AI-derived, evidence-backed, full confidence | Scores from completed agents, radar primary overlay |
| **Amber** | Deterministic fallback, degraded, or waiting | Abstained agents, degraded banner, model queue, pool-average overlay |
| **Red** | Hard failure only | Failed evaluations. Nothing else. If red is common, the design has failed. |
| **Graphite** | No data yet | Empty comparative card, pending stages |
| **Mint** | Verified complete | Pipeline stage checkmarks only. Never a score color. |

Put this legend on screen, once, on the evaluation page. It converts a color choice into an explainability feature.

### Restraint
Boldness is spent entirely on The Verdict and the progress stream's commit animation. Everything else is quiet: hairlines, tight radii, no drop shadows, no gradients except one 1px top highlight on raised surfaces. Chanel's rule applies — if a component has an icon *and* a colored border *and* a badge, remove one.

---

## 2. Tokens

```css
:root {
  /* ── Surfaces: cool near-black, four steps ────────────────── */
  --ink-000: #07080a;   /* page */
  --ink-050: #0e1013;   /* surface / card */
  --ink-100: #14171c;   /* raised: popovers, active rows */
  --ink-200: #1b1f26;   /* overlay: modals, tooltips */

  /* ── Rules: structure is hairlines, not shadows ───────────── */
  --rule:        #23282f;
  --rule-strong: #333a44;
  --rule-signal: rgba(59,130,246,.35);

  /* ── Text ─────────────────────────────────────────────────── */
  --text-hi:  #e8eaed;
  --text-mid: #9aa3ae;
  --text-lo:  #646c78;
  --text-inv: #0e1013;

  /* ── Signal blue: AI-derived, evidence-backed ─────────────── */
  --signal:      #3b82f6;
  --signal-dim:  #2563eb;
  --signal-wash: rgba(59,130,246,.12);
  --signal-glow: rgba(59,130,246,.28);

  /* ── Amber: fallback, degraded, waiting ───────────────────── */
  --warn:      #f59e0b;
  --warn-dim:  #b45309;
  --warn-wash: rgba(245,158,11,.10);

  /* ── Red: hard failure only ───────────────────────────────── */
  --fail:      #ef4444;
  --fail-wash: rgba(239,68,68,.10);

  /* ── Mint: stage verified ─────────────────────────────────── */
  --ok:      #34d399;
  --ok-wash: rgba(52,211,153,.10);

  /* ── Violet + Cyan: decorative accent, added v3.1 — hero/marketing
     surfaces only. Never on score numbers, evidence text, or degradation
     states; the confidence-legend colors above remain the only
     score-encoding palette. ────────────────────────────────────────────── */
  --violet-400: #a78bfa;  /* lighter stop — used only inside --gradient-cta, for text-on-fill contrast headroom */
  --violet:     #8b5cf6;
  --violet-dim: #7c3aed;
  --violet-wash: rgba(139,92,246,.12);
  --violet-glow: rgba(139,92,246,.28);

  --cyan:      #22d3ee;
  --cyan-dim:  #06b6d4;
  --cyan-wash: rgba(34,211,238,.12);
  --cyan-glow: rgba(34,211,238,.28);

  /* ── Gradients: decoration only — hero backdrop, headline text-clip,
     primary button fill, ambient card halos. ───────────────────────────── */
  --gradient-aurora: linear-gradient(135deg, var(--signal) 0%, var(--violet) 50%, var(--cyan) 100%);
  --gradient-cta:    linear-gradient(135deg, var(--signal) 0%, var(--violet-400) 100%);

  /* ── Type ─────────────────────────────────────────────────── */
  --font-data: "JetBrains Mono", ui-monospace, SFMono-Regular, monospace;
  --font-prose: "Inter", ui-sans-serif, system-ui, sans-serif;

  /* ── Space: 4px base ──────────────────────────────────────── */
  --s1: 4px;  --s2: 8px;  --s3: 12px; --s4: 16px;
  --s5: 24px; --s6: 32px; --s7: 48px; --s8: 64px; --s9: 96px;

  /* ── Radius: tight. Instrument, not toy. ──────────────────── */
  --r-chip: 2px;  --r-card: 6px;  --r-modal: 10px;

  /* ── Motion ───────────────────────────────────────────────── */
  --ease: cubic-bezier(.2,.8,.2,1);
  --t-fast: 120ms; --t-base: 200ms; --t-slow: 400ms;
}
```

**Elevation without shadows.** On near-black, drop shadows read as smudge. Depth comes from: surface step up + 1px `--rule` border + a 1px inset top highlight (`inset 0 1px 0 rgba(255,255,255,.03)`). Popovers get one exception: `0 8px 24px rgba(0,0,0,.6)`.

### Tailwind mapping

```js
// tailwind.config.js — theme.extend
colors: {
  ink:    { 0:'var(--ink-000)', 50:'var(--ink-050)', 100:'var(--ink-100)', 200:'var(--ink-200)' },
  rule:   { DEFAULT:'var(--rule)', strong:'var(--rule-strong)', signal:'var(--rule-signal)' },
  txt:    { hi:'var(--text-hi)', mid:'var(--text-mid)', lo:'var(--text-lo)' },
  signal: { DEFAULT:'var(--signal)', dim:'var(--signal-dim)', wash:'var(--signal-wash)' },
  warn:   { DEFAULT:'var(--warn)', dim:'var(--warn-dim)', wash:'var(--warn-wash)' },
  fail:   { DEFAULT:'var(--fail)', wash:'var(--fail-wash)' },
  ok:     { DEFAULT:'var(--ok)', wash:'var(--ok-wash)' },
  violet: { DEFAULT:'var(--violet)', dim:'var(--violet-dim)', wash:'var(--violet-wash)' },
  cyan:   { DEFAULT:'var(--cyan)', dim:'var(--cyan-dim)', wash:'var(--cyan-wash)' },
},
backgroundImage: { aurora: 'var(--gradient-aurora)', cta: 'var(--gradient-cta)' },
fontFamily: { data:['var(--font-data)'], prose:['var(--font-prose)'] },
borderRadius: { chip:'2px', card:'6px', modal:'10px' },
```

---

## 3. Typography

| Role | Family | Size / LH | Weight | Tracking | Notes |
|---|---|---|---|---|---|
| `score-hero` | Mono | 72 / 0.9 | 500 | −0.03em | Tabular. Overall score only. |
| `score-lg` | Mono | 40 / 1 | 500 | −0.02em | Criterion + comparison scores. |
| `score-sm` | Mono | 20 / 1 | 500 | −0.01em | Table cells, agent cards. |
| `display` | Mono | 28 / 1.2 | 500 | −0.02em | Page titles, hackathon names. |
| `h1` | Inter | 24 / 1.3 | 600 | −0.01em | Section headings. |
| `h2` | Inter | 18 / 1.4 | 600 | 0 | Card headings. |
| `body` | Inter | 15 / 1.6 | 400 | 0 | Narrative, evidence prose. Max 68ch. |
| `body-sm` | Inter | 13 / 1.55 | 400 | 0 | Secondary. |
| `label` | Mono | 11 / 1 | 500 | **0.14em** | UPPERCASE. Eyebrows, column heads, stage names. |
| `data` | Mono | 13 / 1.4 | 400 | 0 | Tabular. Metrics, timestamps, file refs. |
| `code` | Mono | 13 / 1.5 | 400 | 0 | Snippets, file paths. |

**Every numeral is tabular.** `font-variant-numeric: tabular-nums;` globally on `--font-data`. Non-negotiable: proportional figures make a counting-up score jitter horizontally, which looks broken during the exact moment you want to look precise.

**`label` is the structural workhorse.** Uppercase mono with wide tracking above a hairline is how sections announce themselves. It replaces heavier headings entirely and it's what makes the whole thing read as an instrument.

---

## 4. The Verdict — signature component

The component that makes the thesis physical. Everything else in the design supports it.

```
┌──────────────────────────────────────────────────────────┐
│  CODE QUALITY                              ← label       │
│                                                          │
│  78.3                                      ← score-lg    │
│  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━░░░░░░  ← the rule    │
│                                                          │
│  · 12 functions exceed cyclomatic complexity 10          │
│  · 0% docstring coverage in core modules                 │
│                                          ← evidence, mono│
└──────────────────────────────────────────────────────────┘
```

**Anatomy**
- **Label** — `label` style, `--text-mid`, above a 1px `--rule` that spans the card.
- **Score** — `score-lg` (or `score-hero` at the top of the page), colored by derivation: `--signal` when the agent completed, `--warn` when `fallback_used`.
- **The rule** — 2px tall, full card width. Filled portion `= score%`, in `--signal` or `--warn`. Unfilled portion `--rule`. No rounded caps. It reads as a measurement scale, not a progress bar. This is the detail people remember.
- **Evidence** — exactly 2 items, `data` style, `--text-mid`, each prefixed with a middot. Truncated at 2 lines with `title` attribute for the full string.
- **Whole card is the popover trigger** — see §5.

**API contract that enforces the thesis:**

```tsx
interface VerdictProps {
  label: string;
  score: number;
  evidence: [string, string];   // tuple — the type system requires exactly two
  derivation: 'ai' | 'fallback';
  onExpand?: () => void;
}
```

Because `evidence` is a required 2-tuple, **you physically cannot render a score without evidence.** If the API returns fewer than two items, the aggregator is at fault and must synthesise the missing one from static analysis — the fix belongs in the backend, never in the component.

**Sizes:** `hero` (72px score, 3px rule, evidence at `body-sm`) for the page-top overall score · `default` (40px) for criterion cards · `compact` (20px, 1px rule, evidence hidden behind popover) for table rows and comparison columns.

---

## 5. Component specifications

### EvidencePopover *(shadcn `Popover`)*
Trigger: hover after 200ms on desktop, tap on touch. Content: `--ink-200`, 1px `--rule-strong`, `--r-modal`, 320px, popover shadow.

```
CODE QUALITY                                 label
78.3 / 100                                   score-sm
────────────────────────────────────────     rule
TOP FINDINGS                                 label, --text-lo
· 12 functions exceed cyclomatic complexity 10
· 0% docstring coverage in core modules      data
────────────────────────────────────────
View full analysis →                         body-sm, --signal
```

When `fallback_used`: header gains an amber `AgentAbstainedBadge` and the findings section reads `MEASURED SIGNALS` instead of `TOP FINDINGS` — honest labelling of a different derivation.

Attached to: every radar axis label, every criterion row, every leaderboard score cell, every comparison cell. **One popover component, five mount points.**

### ScoreRadarChart
```tsx
<PolarGrid stroke="var(--rule)" strokeDasharray="0" />
<PolarAngleAxis dataKey="criterion"
  tick={{ fill:'var(--text-mid)', fontSize:11, fontFamily:'var(--font-data)',
          letterSpacing:'0.08em', textTransform:'uppercase' }} />
<PolarRadiusAxis angle={30} domain={[0,100]}
  tick={{ fill:'var(--text-lo)', fontSize:10, fontFamily:'var(--font-data)' }}
  axisLine={false} />
<Radar name="This submission" dataKey="score"
  stroke="var(--signal)" fill="var(--signal)" fillOpacity={0.22} strokeWidth={2} />
<Radar name="Field average" dataKey="average"
  stroke="var(--warn)" fill="var(--warn)" fillOpacity={0.06}
  strokeWidth={1} strokeDasharray="3 3" />
```
Legend is custom, not Recharts' default: two hairline swatches with `label` type. Axis labels are clickable and open the popover. 600px max on desktop, full-width and 320px tall on mobile with axis labels abbreviated to 3 characters. Animates once on mount (800ms); never re-animates on data refresh.

### ProgressStream
The pipeline genuinely is an ordered sequence, so numbered markers carry real information here — and, as of v3.1, in exactly one other place: the home page's "How it works" section numbers the same real sequence (clone → analyze → explain) at marketing altitude, using the numeral convention only, not ProgressStream's live-status chrome (rail, pulsing dot, checkmark) — that chrome specifically encodes *live* per-run state and would misrepresent a static list. Nowhere else gets numbered markers.

```
01  ✓  CLONE REPOSITORY              2.1s     ← done: mint check, --text-mid
02  ✓  ANALYSE FILE STRUCTURE        0.8s
03  ✓  STATIC ANALYSIS               4.2s
04  ⟳  REPOSITORY UNDERSTANDING      running  ← active: signal, pulsing
05  ·  CODE QUALITY                           ← pending: --text-lo
06  ·  INNOVATION
```

Rail: 1px vertical `--rule` behind the markers. Active row gets `--signal-wash` background and a 2px left border in `--signal`. On `model_waiting`, the active row turns amber and the label becomes `WAITING FOR MODEL — YOU'RE NEXT IN QUEUE`. Completed stages show elapsed time in `data`, right-aligned and tabular.

**The commit animation:** each stage completing slides 4px up and fades in over 160ms. Sequential completions stagger by 60ms. It reads like a build log committing, which is exactly right for the subject. This is the second and last place motion is spent.

After completion the whole stream collapses to one line: `EVALUATED IN 2m 34s · 6 STAGES · 0 DEGRADED` with a disclosure caret.

### DegradedBanner
Full-width, `--warn-wash`, 1px `--warn-dim` border, `--r-card`, no icon (the color is the icon).

> **Partial evaluation.** Two of three AI agents were unavailable, so Code Quality and Innovation were scored from static analysis alone. Those scores are measured, not interpreted — they'll be less nuanced but they're not guesses. *[What this means →]*

Names the affected agents. Explains the consequence. Offers a next step. Does not apologize.

### AgentAbstainedBadge
`label` type, amber, 1px amber border, `--r-chip`, 4px/8px padding: `STATIC ANALYSIS ONLY`. Sits inline with the agent's score, never floating.

### ModelQueueIndicator
Persistent, bottom-right, 220px. `--ink-100`, hairline border. A 6px dot plus `label` text:

| State | Dot | Text |
|---|---|---|
| Idle | `--text-lo` | `MODEL IDLE` |
| Loading | `--signal`, pulsing | `LOADING QWEN2.5-CODER` |
| In use | `--signal`, steady | `EVALUATING · 1 QUEUED` |
| Queued | `--warn`, pulsing | `QUEUED · ~45S` |
| Unreachable | `--fail`, steady | `MODEL HOST UNREACHABLE` |

Keep this visible during the demo. It makes the resource management architecture — the hardest engineering in the project — visible to judges who would otherwise never see it.

### StatCard *(dashboard)*
```
SUBMISSIONS          label, --text-lo
34                   score-lg, --text-hi, tabular
▲ 3 in last 5m       data, --text-mid
```
Value changes animate as a 400ms count-up. Tabular figures mean zero width jitter. No icons — five icons across five cards is decoration, and the labels already say what they are.

### AgentResultCard
Header row: agent name (`h2`) · Verdict in `compact` · `AgentAbstainedBadge` if applicable. Body: `STRENGTHS` and `WEAKNESSES` as two hairline-separated columns of `body-sm`. Then `EVIDENCE` as a list — each item is `finding` in `body-sm` with an `impact` chip and a `file_ref` in `code` style, `--text-lo`. Footer: `FULL REASONING` disclosure, collapsed by default, opening into `body` prose at max 68ch.

### LeaderboardRow
`rank` in `score-sm` mono, fixed 48px column · project name in `h2` · score as `compact` Verdict · percentile as a `label` chip. Current user's row: `--signal-wash` background, 2px `--signal` left border. Alternating rows are separated by hairlines only — no zebra striping.

### Empty and failure states
Never a bare "No data." Every one names the state and offers the next action:

- No submissions yet → `NO SUBMISSIONS YET` / "Share the hackathon link and they'll appear here as teams submit." / *Copy link*
- Comparative unavailable → `COMPARISON UNAVAILABLE` / "Comparative analysis couldn't be generated for this evaluation." (`comparative` agent failure only — every completed submission gets a comparison card regardless of pool size, refreshed as peers join; see `app/agents/comparative.py::recompute_pool`.)
- Mentor not ready → `MENTOR PREPARING` / "Your mentor is indexing your repository. This takes about a minute."
- Evaluation failed → `EVALUATION FAILED` / the human-readable reason / *Retry* (admin only)

---

## 6. Graceful degradation matrix

Every row is a state the demo may hit. Every row has a defined visual. **Nothing is left to a default.**

| Condition | Color | Component | Copy |
|---|---|---|---|
| Evaluation queued | Graphite | ProgressStream, all pending | `QUEUED · POSITION 2` |
| Cloning / analysing | Signal | ProgressStream active | Stage name |
| Model loading | Signal pulse | ModelLoadingState | `Loading the model — first run takes about 40 seconds.` |
| Model busy (queued) | Amber | ProgressStream + indicator | `AI is finishing another evaluation. You're next.` |
| Agent timed out | Amber | AgentAbstainedBadge | `Timed out after 90s. Scored from static analysis.` |
| Model unreachable | Amber | DegradedBanner | `The model host is unreachable. Scored from static analysis.` |
| Some agents abstained | Amber | DegradedBanner + badges | Names the agents. |
| All agents abstained | Red | Failure state + retry | `Full evaluation couldn't complete. An organizer can retry.` |
| Embeddings missing | Graphite | MentorUnavailableState | `Your mentor is being prepared.` |
| Chat queued | Amber | Composer disabled + spinner | `Mentor is waiting for the model. Answering shortly.` |
| Pool < 3 | Graphite | Comparative empty card | `Comparison unlocks at three evaluations.` |
| Rankings not finalized | Graphite | Locked leaderboard | `Rankings publish when the organizer finalizes.` |
| SSE dropped | Amber | Inline strip | `Reconnecting…` — auto-retry, no user action |

**Rules that override everything:** no HTTP status codes in the UI · no stack traces · no `undefined` · no `NaN` · no empty chart axes · every failure names what happened and what to do next · errors do not apologize.

---

## 7. Layout

**Grid.** 12 columns, 1280px max, 24px gutters, 32px page padding (16px on mobile).

**App shell.** 56px top bar: `EVALON` wordmark in mono 500 with 0.18em tracking, left-aligned; hackathon context centered as a `label`; user menu right. One hairline under it. No sidebar on participant routes. Admin routes get a 200px left rail of `label`-styled links with a `--signal` left border on the active item.

**Evaluation page** — the most important page in the product:
```
┌─────────────────────────────────────────────────────────────┐
│ [DegradedBanner — conditional]                              │
├─────────────────────────────────────────────────────────────┤
│  EVALUATION                                    [Print] [PDF]│
│  repo-name · submitted 14:32                                │
│                                                             │
│         84.2          ← Verdict, hero                       │
│         ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━░░░░░           │
│         · Clean modular structure across 14 packages        │
│         · Comprehensive error handling in all API routes    │
├──────────────────────────────┬──────────────────────────────┤
│  RADAR (2 overlays)          │  HOW YOU COMPARE             │
│  axes clickable → popover    │  #11 / 47 · Top 23% · +13.1  │
│                              │  tech stack diff             │
├──────────────────────────────┴──────────────────────────────┤
│  ▸ EVALUATED IN 2m 34s · 6 STAGES · 0 DEGRADED              │
├─────────────────────────────────────────────────────────────┤
│  OVERVIEW │ CODE QUALITY │ INNOVATION │ UNDERSTANDING │ NEXT │
│  [AgentResultCard]                                          │
└─────────────────────────────────────────────────────────────┘
```

**Mobile.** Single column. Radar drops to 320px with 3-char axis labels. Popovers become bottom sheets. Comparison view scrolls horizontally with sticky column headers. The score hero stays 72px — it's the point.

---

## 8. Motion

| Moment | Animation | Duration |
|---|---|---|
| Stage commits | translateY(4px) + fade, 60ms stagger | 160ms |
| Score reveal | count-up 0 → value, ease-out | 900ms |
| Verdict rule fill | width 0 → score%, 100ms delay | 700ms |
| Radar draw | Recharts, once on mount | 800ms |
| Popover | fade + 2px lift | 120ms |
| Stat card change | count-up | 400ms |
| Route change | fade only | 150ms |
| Hero entrance stagger *(v3.1)* | fade + 12px rise, 0.12s stagger — framer-motion | 500ms/item |
| How-it-works reveal *(v3.1)* | fade + rise on scroll into view, once — framer-motion | 500ms/item |

Everything else is instant. `@media (prefers-reduced-motion: reduce)` sets all durations to 1ms and replaces count-ups with final values — no exceptions, including the score reveal. The two v3.1 rows are the only framer-motion-driven entries in this table; every other row stays CSS `@keyframes` as before. Because framer-motion's animations are invisible to the CSS-only `prefers-reduced-motion` override above, both rows are wrapped in framer-motion's own `<MotionConfig reducedMotion="user">` so they honor the same preference through a second, necessary mechanism.

---

## 9. Print theme

Triggered by `document.body.classList.add('printing')` then `window.print()`.

Invert to paper: `#ffffff` page, `#111` text, `#1d4ed8` signal, `#b45309` amber — the darker variants survive print. Hairlines become `#d4d8dd`.

**Hide:** top bar, admin rail, model queue indicator, chat launcher, all buttons, the progress stream, disclosure carets.
**Force open:** every collapsed reasoning section, every tab panel (tabs become stacked sections with `h1` headings).
**Add:** a header rule with `EVALON` wordmark, repo name, participant, hackathon, ISO timestamp; a footer with page numbers and `Generated by Evalon — every score traces to evidence in the repository.`
**Page breaks:** `break-before: page` on each agent section; `break-inside: avoid` on Verdict cards and evidence lists.
**Radar:** set `isAnimationActive={false}` when `printing` is set, or Recharts prints mid-animation as a blank SVG. This is the single most common print bug with Recharts.

---

## 10. Accessibility floor

Build to this quietly; don't announce it.

- Contrast ≥ 4.5:1 for body, ≥ 3:1 for `label` and large scores. `--text-lo` on `--ink-000` is 4.6:1 — do not go lighter.
- Visible focus: 2px `--signal` ring at 2px offset. Never `outline: none` without a replacement.
- Tap targets ≥ 44px. Popover triggers on mobile are the whole row, not the number.
- **Color is never the only channel.** Degraded state carries an amber color *and* the words "static analysis only" *and* a distinct label. A judge with deuteranopia must reach the same conclusion.
- SSE progress region is `aria-live="polite"`; completion is `aria-live="assertive"`.
- Radar has a visually-hidden `<table>` twin with the same numbers.
- Full keyboard path through submit → progress → report → popover → mentor.

---

## 11. Voice and copy

Words are design material. The rules:

- **Plain verbs, sentence case, no filler.** "Submit repository," not "Submit Your Repository Now."
- **Name things by what people control.** "Judging criteria," not "criterion entities." "Model is busy," not "lock contention."
- **The same action keeps its name end to end.** The button says *Finalize rankings* → the toast says *Rankings finalized* → the badge says *Finalized*.
- **Errors explain and direct. They never apologize and are never vague.** ✗ "Sorry, something went wrong." ✓ "That repository is private or doesn't exist. Evalon can only read public repositories."
- **Degradation is stated as fact, not as failure.** ✗ "Error: AI evaluation failed." ✓ "Scored from static analysis — the AI layer was unavailable."
- **Never expose internals.** No "ARQ," "pgvector," "P3 priority," "ModelQueueManager," or HTTP codes in user-facing text. Those belong in the README, where they're an asset.

Strings to get right, because they appear in the demo:

| Where | String |
|---|---|
| Landing hero | `Every score traces to evidence in the repository.` |
| Landing sub | `Evalon reads every hackathon submission the way a senior engineer would — and shows its working.` |
| Submit CTA | `Submit repository` |
| Empty dashboard | `No submissions yet. They'll appear here the moment teams submit.` |
| Model waiting | `AI is finishing another evaluation. You're next in queue.` |
| Degraded | `Scored from static analysis — the AI layer was unavailable for part of this evaluation.` |
| Finalize | `Finalize rankings` → `Rankings finalized` |
| Mentor placeholder | `Ask about your score, your code, or what to fix first.` |

---

## 12. Build order for frontend phases

1. `globals.css` with tokens + Tailwind config + fonts + `prefers-reduced-motion` block.
2. **`Verdict`** — before any page. Every page consumes it. Getting it right once propagates everywhere.
3. `EvidencePopover`.
4. Degradation set: `DegradedBanner`, `AgentAbstainedBadge`, `ModelQueueIndicator`, empty states.
5. App shell + auth pages.
6. `ProgressStream` + `useEvaluationStream`.
7. Evaluation page: hero Verdict → radar → comparative → tabs.
8. Admin dashboard: `StatCard`, histogram, tech bars, top-5.
9. Leaderboard, comparison, mentor.
10. Print stylesheet, last.

**Do not scaffold pages before the Verdict exists.** If pages come first, each one invents its own score rendering and the thesis dissolves into inconsistency you won't have time to fix.
