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
reached, last infeasible month and spells, never as "feasible from".

## 4. Motion system (`web/src/lib/motion.ts`)

| Primitive | Use |
|---|---|
| `ease` (`outExpo`, `outCubic`, `inOutQuart`, `outBack`), `DUR` (`fast 240`, `base 700`, `chart 1600`, `count 1400`, `field 3200` ms) | Single timing vocabulary. |
| `useInView`, `usePageVisible`, `useReducedMotion` | Trigger on viewport entry; pause loops in hidden tabs; respect `prefers-reduced-motion`. |
| `useTween` → `AnimatedNumber` | Counts up on first view, then tweens **from the previous value** when inputs change. An invisible final string reserves width. |
| `useProgress` | A 0→1 clock for chart draw-on, replayable. |
| `useRafLoop` | rAF loop that runs only while its element is visible and the tab is visible. |
| `usePointerGlow`, `useSize` | Micro-interaction light; responsive canvas sizing. |
| motion (`layoutId`) | Nav section indicator and segmented-control thumbs. |

**Reduced motion**
- Counters show final values immediately.
- Charts render complete.
- The map draws one static frame with no loop.
- CSS keyframes (`pulse-ring`, `scan`, `travel`, `blink`) are disabled globally.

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
- **M3 explorer** (`components/m3/M3Explorer.tsx`): scenario, basis, basket and metric controls; one faint line
  per historical electricity analogue, min–max range band and median; Dec 2036 dot strip; "what drives the
  spread" (analogue spread vs scenario spread); non-monotone threshold table; event shocks with mechanism chain
  and per-year paired-difference bars.
- **CausalSection**: SVG network of 13 nodes and 19 edges.
  - Edge kinds: identity (solid), model (dashed) and hypothetical (dotted violet).
  - Selecting a node lights its upstream and downstream paths, with CSS `offset-path` pulses.
  - Keyboard accessible.

## 6. Information architecture

| Route | Content |
|---|---|
| `/` | Hero (map + headline + 5-step transmission strip + data-driven stats), followed by sections 01–07 (table below). |
| `/lab/` | Presets (Abundance / Balanced / Scarcity / Custom); basis, efficiency and regime controls; load, margin and overhead sliders; metrics; trajectory; 24-path engine field; M3 explorer (synced to the preset; empty state if `m3_paths.json` is absent); tornado; "three prices" explainer. |
| `/research/` | Provenance legend, methodology, sources table, event registry, validation (INCONCLUSIVE), limitations, open questions, reproducibility. |

| # | Homepage section | Content |
|---|---|---|
| 01 | Map | Scenario transmission + engine price panel |
| 02 | History | Observed USD prices, validation |
| 03 | Economics | Cost per basket, waterfall, P = max(C_sust, P_clear) |
| 04 | Trajectories | Engine trajectories |
| 05 | Causal | Causal explorer |
| 06 | Commodity | Tiers €5–€100, sustainability curve, feasibility matrix, life × rate heatmap |
| 07 | Method | Link to methodology |

Lab sliders are limited to parameters that enter the feasibility identity linearly (load, margin, overhead).
Hardware, energy, life and demand need the engine; a disclosure in the lab explains why.

## 7. Engineering

- **Stack:** Next.js 16 (App Router, Turbopack), React 19, TypeScript, Tailwind v4, motion, d3-geo / scale /
  shape / array, topojson-client, lucide-react. No UI kit, no chart library, no paid APIs, no credentials.
- **Static export** (`output: "export"`, `trailingSlash: true`): `npm run build` produces `web/out/`, deployable
  to any static host, including Vercel. Not deployed.
- **Plain `<a>` instead of `next/link`.** Next 16 static-export prefetch requests `__next.<route>.__PAGE__.txt`,
  which the export writes as `__next.<route>/__PAGE__.txt`. That causes 404s under simple static servers. Full
  page loads cost nothing for three routes. Revisit if hosted on Vercel.
- **Data loading** (`lib/data.ts`): cached `fetch` per file. `meta.files[x] === null` short-circuits to a
  `missing` state, so absent milestones render empty states without network errors.
- **Performance:**
  - Map base geometry is cached.
  - The fx loop runs only while the map is on screen and the tab is visible.
  - Canvas DPR is capped.
  - The heaviest payload, `scenarios.json`, is about 300 KB and loads once.
  - Charts are SVG with memoised scales.
- **Responsive:** fluid `clamp()` type and map height. `.grid > * { min-width: 0 }` prevents mobile overflow.
  Verified at 390 px with no horizontal scroll.
- **Accessibility:** skip link; landmark nav with `aria-current`-style indicator; `aria-label` with the final value
  on animated numbers; keyboard-operable segmented controls, switches and causal nodes; visible focus rings; text
  contrast on `void` ≥ 4.5:1 for `ink-2` and above.

## 8. Outstanding

- M3 is wired to engine `776d3f2`, which awaits review; re-run the exporter with `--m3` after any engine change.
- Verified geography and capacity data for map nodes (contract, pending §1).
- Visual regression tests; Lighthouse pass; OG images and social cards before any public launch.
- The brief referenced two visual-reference screenshots. They were not attached, so the art direction here is
  original.
