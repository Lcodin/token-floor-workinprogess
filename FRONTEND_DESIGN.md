# TOKEN-FLOOR · Frontend design system & architecture

The public research site lives in `web/`. Its brief: a premium, motion-rich experience that never outruns the
evidence. Every visual claim maps to a contract file (FRONTEND_DATA_CONTRACT.md) or carries an explicit
ILLUSTRATIVE, SYNTHETIC or UNVERIFIED label.

## 1. Concept

An **instrument panel for the price of intelligence**: a dark observatory with a geographically accurate world
map, survey-grade typography and reticle-cornered panels. Light and motion carry meaning:
- a pulse is a shock entering the system;
- a travelling particle is transmission;
- a drawing line is time passing.

Decoration never stands in for data.

## 2. Tokens (`web/src/app/globals.css`, Tailwind v4 `@theme`)

| Role | Token | Value |
|---|---|---|
| Background / deep / panel | `void` / `deep` / `panel`, `panel-2` | `#060910` / `#0b111c` / `#101927`, `#142033` |
| Hairlines | `line`, `line-2` | `#1c2a3f`, `#26374f` |
| Text | `ink`, `ink-2`, `mute`, `faint` | `#e8edf4`, `#aab6c6`, `#6f7f95`, `#45546a` |
| Primary signal / model output | `cyan` | `#3ee6ff` |
| Owned basis, positive effect, feasible | `emerald` | `#34e0a1` |
| Assumed inputs, energy, warnings | `amber` | `#ffb547` |
| Adverse shock, synthetic demo | `red` | `#ff5c6c` |
| Hypothetical links, dependencies | `violet` | `#9c8cff` |
| Structural accents | `blue`, `blue-deep` | `#2f6bff`, `#16307a` |

**Typography**
- Instrument Serif (`font-display`) for statements.
- Geist (`font-sans`) for prose.
- Geist Mono (`font-mono`) for labels, eyebrows and all numbers. `.num` gives tabular figures, so animated values
  never jitter.

**Surfaces**
- `.panel`: gradient glass with a hairline border.
- `.ticks`: corner reticles.
- `.glow-follow`: a pointer-tracked radial light.
- `.bg-grid`: survey grid.
- `.hatch-demo` (red diagonal hatching): synthetic data.
- `.hatch-illustrative`: illustrative content.

## 3. Provenance system

`Badge` and `ProvenanceLegend` in `components/ui.tsx` render one vocabulary everywhere:

| Badge | Meaning |
|---|---|
| OBSERVED | Dated public evidence from the M2.1 panel. |
| ESTIMATED | Derived from observations. |
| ASSUMED | A named scenario input. |
| CONDITIONAL | Engine output, valid only under the stated assumptions. |
| ILLUSTRATIVE | Explanatory geometry or intensity, not data. |
| SYNTHETIC | Browser-generated demo; always on red hatching with a banner. |
| INCONCLUSIVE | M2.3 validation verdict. |
| UNVERIFIED | Map locations pending dated sources. |

Uncertainty envelopes are labelled "scenario range — not a probability band". Feasibility is reported as first
reached, last infeasible month and spells, never as "feasible from". Wording: "first reached Jan 2026 · no later
infeasible spell", or "first reached X · infeasible again A–B". Missing values render as "—" (or "n/a" inside a
chart) and never as a zero-length bar.

Capacity-short months (capacity per subscriber below the planned load, so no fee is cost-feasible) are drawn on
the chart itself as a red hatched band labelled "capacity short: no fee is cost-feasible" (`TimeChart` `spans`).
When a scenario does not move the fee, the headline reads "Fee unchanged · capacity binds A–B", never "±€0.00".

## 3a. Control vocabulary

One word per concept, everywhere:

| Concept | Options, in this order | Notes |
|---|---|---|
| Cost basis | **Owned \| Rental** | Never "GPU rental", "Owned GPUs" or Rental first. Owned is emerald, Rental cyan. |
| M3 scenario | **Abundance \| Balanced \| Scarcity** | Short ids; the full label appears in the explainer line. |
| M3 usage basket | **Mainstream (N baskets) \| Premium (N baskets)** | N comes from `requested_baskets` in the data. |
| Efficiency | **0%/yr \| 30%/yr** | Exactly this text everywhere (no "progress" suffix). Values are the engine's efficiency case ids. |

Every radiogroup (`Segmented`) has a unique `aria-label` on its page, prefixed by its owner (on `/engine/`: "Drivers …"
and "Frontier …"): "Lab cost basis",
"M3 cost basis", "Sensitivity cost basis", "Map cost basis", "Economics cost basis", "Trajectories cost basis",
"Commodity cost basis"; efficiency toggles are "Trajectories efficiency", "Commodity efficiency",
"Life-sweep efficiency" on `/` and "Lab efficiency" on `/lab`. The life-sweep toggle shares the Commodity section's
state (one efficiency case per section; either toggle moves both). On `/lab` the lab cost basis drives the M3 and
Sensitivity bases: they adopt it on mount, whenever it changes and whenever a preset is chosen; each can still be
changed locally afterwards. A `Segmented` inside a flex column is wrapped in `self-start` so its track sizes to
its content.
Sensitivity parameter ids map to plain labels ("Efficiency progress / yr", "Commercial margin",
"Overhead €/month", "FX (ASSUMED)", "Subscribers", "Cost of capital (Owned)", "Workload rebound"). Tornado rows
with no shift read "same month"; when the reference is Jan 2026 the panel notes "cannot be earlier than Jan 2026".
Tornado end labels get reserved gutters (≥560 px) or a stacked label / bar / end-label layout (<560 px) and are
never clipped. Small M3 spreads print "none" below 1e-6 and "< €0.0001" when positive but below 4 decimals.
USD panels inside EUR sections carry a "USD · … · not converted" chip.

## 4. Motion system (`web/src/lib/motion.ts`)

| Primitive | Use |
|---|---|
| `ease` (`outExpo`, `outCubic`, `inOutQuart`, `outBack`), `DUR` (`fast 240`, `base 700`, `chart 1600`, `count 1400`, `field 3200` ms) | Single timing vocabulary. |
| `useInView`, `usePageVisible`, `useReducedMotion` | Trigger on viewport entry; pause loops in hidden tabs; respect `prefers-reduced-motion`. |
| `useTween` → `AnimatedNumber` | Counts up on first view, then tweens **from the previous value** when inputs change. An invisible final string reserves width. |
| `useProgress` | A 0→1 clock for chart draw-on, replayable. |
| `useRafLoop` | rAF loop that runs only while its element is visible and the tab is visible. |
| `usePointerGlow`, `useSize` | Micro-interaction light; responsive canvas sizing. |
| motion (`layoutId`) | Nav section indicator and segmented-control thumbs. The app is wrapped in `<MotionConfig reducedMotion="user">` (`components/MotionProvider.tsx`), so these jump instantly under reduced motion. |

**Reduced motion**
- Counters show final values immediately.
- Charts render complete.
- The map draws one static frame with no loop.
- CSS keyframes (`pulse-ring`, `scan`, `travel`, `blink`) are disabled globally.
- Use the effect-based `useReducedMotion` from `lib/motion.ts` when the flag changes rendered elements: `motion`'s own
  hook resolves synchronously on the client and caused a hydration mismatch in the hero strip.

## 5. Components

- **WorldMap** (`components/map/WorldMap.tsx`): Canvas 2D, Equal Earth projection rotated −10°, Natural Earth
  1:50m countries.
  - Two layers: a *base* layer repainted only when the view changes, and an *fx* layer animated by rAF.
  - Routes are great circles (`geoInterpolate`) split at the antimeridian, with sprite-based glow particles.
  - A transmission scenario plays in stages: origin pulse ring, hop-by-hop routes (900 ms delay, 1150 ms gap),
    affected countries tinted by polarity (adverse red, positive emerald). `onStage` syncs the side panel.
  - Interaction: hover tooltip with hit testing via bounds prefilter then `geoContains`; pan and zoom by drag,
    pinch, Ctrl+wheel, double-click or buttons. Plain wheel scrolls the page.
- **TimeChart**: SVG time series.
  - Clip-path progressive draw with a glowing pen head and area reveal.
  - `useMorph` tweens series when the scenario changes.
  - Threshold lines, event markers, crosshair tooltip; scatter mode for the price history.
- **Small charts** (`charts/Small.tsx`): Tornado, Heatmap, Waterfall, Histogram, Donut, Matrix, all with
  staggered grow-in.
- **Trajectory** (`components/trajectory.tsx`):
  - `TrajectoryChart` keeps inference cost, sustainable price and the regime's commercial step price apart.
  - `ReachTable` handles non-monotone reach.
  - `PathField` is a canvas density renderer with additive blending, used for the 24 engine paths.
- **M3 explorer** (`components/m3/M3Explorer.tsx`, default setting): scenario, basis, basket and metric (Sustainable,
  Posted, Posted nominal, Unit cost, Capacity) controls; the scenario's ASSUMED capital rate in the explainer; one faint line
  per historical electricity analogue, min–max range band and median; Dec 2036 dot strip; "what drives the
  spread" (analogue spread vs scenario spread); full-service and capacity-short counts (not-full-service is never
  shown as unknown); non-monotone threshold table with three measures (cost-feasible, posted real, posted nominal); event shocks with mechanism chain
  and per-year paired-difference bars.
- **M3 ensemble** (`components/m3/Ensemble.tsx`, helpers in `lib/ensemble.ts`): `EnsembleBlock` lazy-loads
  `m3_ensemble.json` (~2.5 MB) only when the block is within 600 px of the viewport.
  - `PathCloud` (canvas): the Monte Carlo-style sequence. Every distinct trajectory of the selection (grid points
    equal to €0.001 merged, opacity ∝ √weight) appears progressively (fixed-stride draw order, not sampling) → the
    min–max band across the declared grid emerges → the median over grid points draws on → bundles recolour by
    overhead with "overhead €X" pills at the per-level Dec-2036 medians (only when overhead separates those medians
    by ≥ €0.01; otherwise one colour and the caption says so; pills are de-collided). Bundle colours are one neutral
    steel-blue ramp (`OVERHEAD_RAMP`), never a fee colour, amber, red or emerald. Below 640 px the pills give way to an
    HTML key under the canvas (swatch + "overhead €1 · €2 · €4"), fading in with the bundle phase (at once under
    reduced motion) → plan
    crossings mark (one faint dot per trajectory at its first December ≤ plan). A real median crossing gets a ring,
    a leader and a dark pill (void at 85%) above the band; a plan the median already meets gets no ring and the pill
    "median already ≤ €X in Dec 2026" beside the fee label, never "from". Counters (grid points drawn, N distinct
    trajectories, Dec 2036 min / median / max, share of the declared grid feasible in Dec 2036 and reached at least
    once, earliest first reached) start at the matching phase. Replay button; the loop runs only while on screen and
    the tab is visible; reduced motion, a replayed key or leaving mid-sequence draws the final state.
  - Conventions: posted prices are drawn step-after ("December snapshots; a change is drawn at the snapshot where
    it is first observed.") with no diagonals, in the cloud, the bands and `ScenarioCompare`; every ensemble and M3
    chart labels December snapshot positions by year, so the first tick reads 2026 (`TimeChart` `xTicks`). Canvas
    text uses `canvasMono()` (computed `--font-geist-mono`), never a CSS variable string.
  - Separation strip "What separates the paths · Dec 2036" (`separation()` in lib): per dimension (overhead,
    pricing rule, resale, analogue) the median over grid points at each level and the range of those medians,
    sorted by range. The teaser names the top dimension and explains the €5 share from the design when every
    overhead level is all-or-nothing ("67% = 2 of the 3 declared overhead levels clear €5").
  - `EnsembleExplorer` (lab): scenario / basis / basket / metric, plus grid filters Pricing (All · Sticky anchor ·
    Contestable entrant), Anchor indexation (sticky only), Resale, Overhead. Below: `GridHistogram` (Dec 2036,
    bar height = share of the declared grid, rising bars, ▲ marks the default setting) and `ScenarioCompare` (three
    scenarios' bands and medians on one chart with a takeaway sentence giving the gap between medians and each
    within-scenario spread, never a ratio).
  - Mobile lab (< 640 px): the grid filters sit in a disclosure "Filter the grid · n active", closed by default,
    and the enumeration note moves below the canvas.
  - `EnsembleTeaser` (home §05, §04 grammar): eyebrow "Monte Carlo-style ensemble · M3" (same on `/lab/`), badges
    at the right of the SectionHeader, panel title "… · grid points · N distinct", controls inside the panel under
    the title, canvas, then takeaway, then source ("= 16,128 grid points"). Owned / Rental × scenario, sustainable
    fee, Mainstream; €5 / €10 / €20 shares.
  - Copy rules: "deterministic enumeration, not random sampling"; "share of the declared grid", never probability
    or likelihood; "range across the declared grid". Coinciding grid points are drawn once and counted per grid point, and
    the UI says so. Totals are "grid points", never "paths".
- **Engine page** (`app/engine/EnginePage.tsx`, components in `components/engine/`), data `engine.json` only. Title
  row: lede with the five counts beside it (≥ 1024 px), so the map panel starts above the fold at 1440×900.
  - `ModuleMap`: HTML node buttons over an SVG edge layer. Layers come from the data: implemented modules at their
    longest data-flow distance, planned modules continue the roadmap order, rejected modules in a compact lane under
    the planned columns (label to their left; on phones a row with the label above). Status styling: IMPLEMENTED
    solid cyan; PARTIAL dashed cyan; PLANNED dashed amber; REJECTED faint, dotted, struck through, reason in the
    `title`, the `aria-label` and the detail panel. Boxes use a short label ("Dynamic Bayesian Network" for the
    rejected DBN, ≥ 4 px clear of its status line); the panel title and `aria-label` keep the manifest name. Cycles
    (M4a SD loop ⇄ threshold regimes) are found depth-first in manifest order; the closing edge is ignored for
    layering and drawn as a return arc below the boxes (desktop) or up the margin on the target's side (phones). Edges are exactly `manifest.edges` (drawn on with `pathLength`);
    particles (CSS `offset-path`, the `travel` keyframe) run only on edges between implemented modules, only while the
    map is on screen, never under reduced motion. Edges that would cross a node are routed along the boxes' lower edge
    (desktop) or the right margin (mobile). **No roadmap line is drawn inside the map**: the roadmap is the
    `RoadmapStrip` above it (M3 → M3.1 → M4a → M5 ABM · destination): one non-wrapping row from 1024 px (module
    names stack below 1280 px; `overflow-x-auto` fallback), a 2 × 2 grid without arrows below 1024 px, so no arrow
    ever ends a wrapped row. A stage with some built modules reads "partly implemented" (dashed cyan). Below 760 px
    the map turns vertical with at most two boxes per row (a wider layer continues on the next row) and the "N eq."
    count is dropped so status lines never wrap. No dashed rule is drawn above the rejected lane.
  - Module detail: summary, rejection reason, numbered equations (`Equation`: plain text with `^(…)` superscripts and
    ` * ` as ×; no maths library; phones show the first two with "Show all N equations"), inputs with "← module"
    chips from edge evidence, outputs with "feeds →" chips, source files, commits or commit note, data files, tests,
    specified-in, limitations. Planned / rejected modules with nothing specified collapse to one line ("No code,
    inputs, outputs or equations yet (planned)" / "Never built … (rejected)") plus the commit note. Below 760 px the
    provenance fields sit in a "Provenance" disclosure and limitations in a fold.
  - `VarianceBars`: scenario / basis / basket / scope (Sticky anchor · Contestable entrant · Pooled (mixes regimes
    5:3), pooled explained inline in plain words with the engine label in mute). One 100% stacked bar per outcome:
    ASSUMED factors in one cool family (overhead cyan, pricing-type factor violet, resale #5b8cff), the OBSERVED
    electricity history neutral grey-blue #8a9bb4, two-way hatched grey, higher-order #45546a. **No amber fill**:
    amber is the ASSUMED badge colour. Bars grow on entering view (instant under reduced motion). Indicator outcomes
    read "€5 reached by Dec 2036 (cost-feasible at least once)" / "(posted ≤ plan at least once)", never
    "feasible by" (BRAIN §3.11). Overhead levels print as euros ("€1 / €2 / €4 overhead" for Mainstream) from
    `overhead_levels` × tier `overhead_eur`. Zero-variance rows print "No variance: …" in a dashed box.
  - Percentages on the page use one formatter, `share()` in `components/engine/common.tsx`: 1 decimal at or above 1%,
    2 below, "< 0.01%" for tiny positives, "> 99.9%" rather than rounding a below-100% share up.
  - `FrontierExplorer`: scenario / basis / measure / plan / deadline. Left: "Share of the swept space that reached
    the plan by <deadline>" (AnimatedNumber), "Not a probability" chip and verbatim label, deadline bars, scenario ×
    basis table (folded on phones). Right: **sweep replay** for a chosen pair. `engine_points.json` loads lazily
    (600 px before the section); the 1,024 exported points appear in the engine's own Gray-code Sobol order at their
    exported coordinates (`data-i` = engine index), filled emerald if the 0/1 string says reached by the deadline,
    hollow grey-blue if not. Labelled verbatim "deterministic Sobol sweep order, not random draws; share of the swept
    space, not a probability". A counter ("869 reached · 1,024/1,024 replayed = 84.9% · equals the export") counts
    the drawn bits and confirms the final count against both `frontier_sweep.n_feasible` and the set's own count.
    The replay runs once (~5 s, eased) only while the plot is on screen (pauses off screen, resumes), never loops;
    "Replay" restarts it; under reduced motion the final state is shown and Replay is disabled. Changing the
    deadline recolours instantly; changing set or pair replays. Underneath: the 8 equal x slices with a light tint
    and an "n/N" count per slice (every other count below 520 px); "Slice whiskers" (off by default, `aria-pressed`)
    adds the y range of points that reached the plan (≤ 2 points: end ticks only; "range of feasible y in the
    slice, not a feasible region"). Boundary points (ringed) appear after the replay; hovering any dot shows its six
    coordinates. Without points data the slice view with whiskers is shown, with the reason. Below 520 px the y title
    sits above the plot. Minimal box per dimension with swept range; takeaway "… has reached €5 at least once … by
    Dec 2030 …".
  - **§04 `SdLoop`** (`components/engine/SdLoop.tsx`, data `engine_sd.json`, lazy 800 px before the section):
    (a) pattern-check panel: observed five-filer quarterly capex 2019Q1–2026Q3 (ink line and dots, OBSERVED badge),
    the official SD history run (cyan, drawn on), persistence (dashed grey-blue) and trend (dotted violet) over the
    hold-out only (dashed lines fade in: `pathLength` would erase the dash); the hold-out is tinted with the cutoff
    rule labelled "cutoff 2024Q4 · filed ≤ 2025-03-31"; hovering a quarter lists the five filers. Beside it the verdict
    box (FAIL in `--color-red`, "The model did not beat simple baselines on its own pre-declared hold-out."), the
    MAPE / RMSE / direction table and C1–C3 pass/fail. Alternatives and the identification table sit in a closed
    disclosure with their exported "not a test" labels verbatim (amber text). (b) forward runs: scenario and life
    (3–6 yr) controls; quarterly orders on a log axis (nominal USD, undeflated, stated), observed 2025Q1–2026Q3 as dots,
    zero-order quarters drawn at a stated $10bn floor, de-overlapped end labels; the 2026 overlay table (gaps in red)
    and 2036 annual orders bars against the $411.5bn filed in 2025 with the export's unconstrained-orders caveat.
    (c) regime bands per scenario (glut #5b8cff, balanced #45546a, shortage red), "months in each regime" counts, the
    `sd_regimes` persistent-shortage limitation verbatim in a box, the hysteresis rule in a fold. (d) a takeaway built
    from the data and a source line with the bridge's check count. Badges: OBSERVED (capex), ASSUMED (behaviour),
    the manifest status chips PARTIAL / IMPLEMENTED; PARTIAL means "implemented and tested; validation failed or
    incomplete".
    fd7 additions: the section lead opens with a data-built answer (`sdAnswer`: "No. On 7 quarters it never saw
    (2025Q1–2026Q3), the loop missed filed capex by 43.4% … worse than … the last quarter before the cutoff (38.0%) or
    … the calibration trend (39.0%)."). The forward-runs and regime panel headers carry a red "loop FAILED its hold-out
    (see above)" chip whenever the verdict is FAIL. The 2036 tile header reads "unconstrained by financing, energy,
    chips · not a forecast" (amber) directly above the bars. Glosses (`GLOSS`, `<abbr title>` on desktop plus inline
    text): MAPE → "Avg % miss", RMSE → "$ miss", persistence = every hold-out quarter equal to the last pre-cutoff
    quarter (the quant baseline is flat, not a rolling last-quarter), trend = log-linear fit on the calibration
    quarters, z_p = demand pressure, z* = ASSUMED target utilization, hysteresis = different thresholds to enter and
    leave. Thresholds are labelled on z_p with the z_p/z* ratio derived from the exported run parameter
    `target_utilization` (0.75): "shortage entered at z_p ≥ 1.05 (= 1.40 × target z* 0.75)". Runs whose only spell is
    shortage (Steady, Fast) carry "starts in shortage by construction (z0 solved from 2025Q4 capex)". The
    identification table has its own disclosure. Forward log chart: non-finite values break the line, ≤ 0 sit on the
    floor. §03 replay: once it finishes, the minimal-box edges for the plotted pair fade in (dashed cyan, e.g.
    "box ≤ €3.77"; only edges more than 1% inside the swept range).
  - `MobileFold` (common.tsx): reading notes (how links are derived, how the decomposition works, how to read the
    frontier table, sweep design) are inline from 640 px and in closed disclosures on phones. Section header badges
    are hidden on phones (the panels carry the same badges). Phones also: the module detail opens only after a module is
    tapped (a one-line hint before), the frontier minimal box is a disclosure, §04 criteria / notes / units / source
    are folds and its charts are 215 px tall. Height at 390 px: 7,473 (2.1, three sections) → 9,625 with §04 → 9,824
    after fd7 (accepted about 9,600; the mandated chips, glosses, threshold labels and notes add ~200 px; phones skip
    the takeaway's hold-out recap, which the lead now states). Desktop 1440: 7,573 px. Phone map: skip edges run
    orthogonally through the row gaps and down the right margin (outside every box).
- **CausalSection**: SVG network of 13 nodes and 19 edges.
  - Edge kinds: identity (solid cyan), model (solid blue) and hypothetical (dotted violet, round caps; fades in
    rather than drawing on, because `pathLength` would overwrite the dash).
  - Forward edges that would cross another node box are routed along that box's top or bottom edge; opaque
    underlays sit between edges and nodes, so no edge shows through a dimmed node.
  - Selecting a node lights its upstream and downstream paths, with CSS `offset-path` pulses.
  - Keyboard accessible.

## 6. Information architecture

| Route | Content |
|---|---|
| `/` | Hero (map + headline + 5-step transmission strip + data-driven stats), followed by sections 01–08 (table below). Below 640 px the hero stacks headline → map (300 px, own block) → CTAs → stats. |
| `/lab/` | Presets (Abundance / Balanced / Scarcity / Custom); three-column grid with basis, efficiency and regime controls, load / margin / overhead sliders, metrics, trajectory, 24-path engine field, event list and plan viability; then the M3 explorer as a full-width block with its own heading (chart ≈ 70%, stats ≈ 30%; synced to the preset; empty state if `m3_paths.json` is absent); then the M3 scenario ensemble (`#ensemble`, lazy, synced to the preset and lab basis); the tornado's horizon comes from `scenarios.months`; tornado titled from its own state; "three prices" explainer. |
| `/engine/` | "The engine": counts (modules, implemented, planned, rejected, links), then 01 module map + module detail, 02 "What drives the spread" variance bars, 03 frontier explorer. Each section follows the section grammar and ends with a source line naming the quant dataset, engine commit, model and quant contract. Linked from the nav ("Engine", between Lab and Research), the homepage method section and the Research page. |
| `/research/` | Provenance legend, methodology, sources table, event registry, validation (INCONCLUSIVE), M3 ensemble methodology (grid dimensions ASSUMED, analogue windows OBSERVED, default setting, one-at-a-time sensitivity rows, sampler check labelled "not validation evidence", M3 limitations), limitations, open questions, reproducibility. |

| # | Homepage section | Content |
|---|---|---|
| 01 | Map | Scenario transmission + engine price panel |
| 02 | History | Observed USD prices, validation |
| 03 | Economics | Cost per basket, waterfall, P = max(C_sust, P_clear) |
| 04 | Trajectories | Engine trajectories |
| 05 | Ensemble | M3 Monte Carlo-style ensemble teaser: path-cloud sequence, shares of the declared grid, link to `/lab/#ensemble` |
| 06 | Causal | Causal explorer |
| 07 | Commodity | Tiers €5–€100 (three arcs: share of named scenarios reached by Dec 2026 / 2030 / 2036), sustainability curve with cost-ceiling headroom table, feasibility matrix, life × rate heatmap |
| 08 | Method | Link to methodology (`#method`, in the nav) |

Section grammar: eyebrow → statement → visual → controls → takeaway → provenance badge and source line.

Lab sliders are limited to parameters that enter the feasibility identity linearly (load, margin, overhead).
Hardware, energy, life and demand need the engine; a disclosure in the lab explains why.

## 7. Engineering

- **Stack:** Next.js 16 (App Router, Turbopack), React 19, TypeScript, Tailwind v4, motion, d3-geo / scale /
  shape / array, topojson-client, lucide-react. No UI kit, no chart library, no paid APIs, no credentials.
- **Static export** (`output: "export"`, `trailingSlash: true`): `npm run build` produces `web/out/`, deployable
  to any static host, including Vercel. Not deployed.
- **Plain `<a>` instead of `next/link`.** Next 16 static-export prefetch requests `__next.<route>.__PAGE__.txt`,
  which the export writes as `__next.<route>/__PAGE__.txt`. That causes 404s under simple static servers. Full
  page loads cost nothing for four routes. Revisit if hosted on Vercel.
- **Data loading** (`lib/data.ts`): cached `fetch` per file. `meta.files[x] === null` short-circuits to a
  `missing` state, so absent milestones render empty states without network errors.
- **Performance:**
  - Map base geometry is cached.
  - The fx loop runs only while the map is on screen and the tab is visible.
  - Canvas DPR is capped.
  - `engine.json` (~350 KB) loads only on `/engine/`; `engine_points.json` (~120 KB) only when §03 nears the viewport;
    `engine_sd.json` (~36 KB) only when §04 nears it.
    The replay renders memoised `<circle>` elements and slices them per frame (no per-frame re-creation).
  - `scenarios.json` (~300 KB) loads once; `m3_paths.json` (~1 MB) loads on `/lab` and near the research M3
    block; `m3_ensemble.json` (~2.5 MB) loads only when an ensemble block nears the viewport (`useDataset(key, enabled)`).
  - Charts are SVG with memoised scales.
- **Nav:** 11 links (8 home sections, Lab, Engine, Research). The inline list shows from 1200 px (`px-2.5`, `px-3`
  from `2xl`); below 1200 px the menu button lists every page (checked at 1024 / 1100 / 1180). The "Conditional
  scenarios · not forecasts" tagline shows from 1400 px (single line). The footer's Explore list links "The engine".
- **Responsive:** fluid `clamp()` type and map height. `.grid > * { min-width: 0 }` prevents mobile overflow.
  Verified at 390 px with no horizontal scroll.
- **Deployment / base path:** static export works at the root (`npm run build`, served on 3100) and under a subpath
  for a GitHub Pages project site (`npm run build:pages` → base `/token-floor`). `NEXT_PUBLIC_BASE_PATH` sets
  `basePath` and `assetPrefix`; hand-built URLs (data and geo fetches, plain `<a href>` links in Nav, Footer, Hero,
  home cards, Research, Trajectories and the ensemble teaser) go through `withBase()` (`src/lib/paths.ts`);
  `usePathname()` already strips the base, so nav highlighting is unchanged. `public/.nojekyll` lands in `out/`.
  Verified: every page under `/token-floor/` loads all JSON, fonts and chunks with no 404 and a clean console. Details
  in `web/README.md`.
- **Favicon:** `src/app/icon.svg` (the logo mark); Next emits the `<link rel="icon">`.
- **Accessibility:** skip link; landmark nav with `aria-current`-style indicator; `aria-label` with the final value
  on animated numbers; keyboard-operable segmented controls, switches and causal nodes; visible focus rings; text
  contrast on `void` ≥ 4.5:1 for `ink-2` and above.

## 8. Outstanding

- M3, `engine.json`, `engine_points.json` and `engine_sd.json` are wired to quant contract 2.2.0 at `749b312`
  (M3 model 3.2.0, SD model 4a.1.0), exported from quant `dcd4e4d` (the manifest records 749b312 for both M4a
  modules); re-run the exporter with `--m3 …/exports/v2` after any engine change.
- Verified geography and capacity data for map nodes (contract, pending §1).
- Visual regression tests; Lighthouse pass; OG images and social cards before any public launch.
- The brief referenced two visual-reference screenshots. They were not attached, so the art direction here is
  original.
