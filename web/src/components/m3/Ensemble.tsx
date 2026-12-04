"use client";

/**
 * M3 scenario ensemble (m3_ensemble.json, contract 2.x).
 *
 * A Monte Carlo-style picture of an exhaustive, deterministic enumeration: every declared setting crossed with
 * every historical electricity analogue. Every line drawn is a real engine trajectory (grid points that coincide to
 * €0.001 are drawn once, weighted); nothing is sampled at random, and every share is a share of the declared grid,
 * never a probability.
 */
import { scaleLinear } from "d3-scale";
import { ArrowRight, Sigma } from "lucide-react";
import { motion } from "motion/react";
import { type ReactNode, useEffect, useMemo, useRef, useState } from "react";
import { TimeChart } from "@/components/charts/TimeChart";
import { FEE_COLOR } from "@/components/trajectory";
import { Disclosure, EmptyState, Loading, Panel, ReplayButton, Segmented, Badge } from "@/components/ui";
import type { M3Ensemble, M3EnsembleCase, M3FeeKey } from "@/lib/contract";
import { useDataset } from "@/lib/data";
import {
  activeFilters,
  ALL_FILTERS,
  type Band,
  bandOf,
  byOverhead,
  canvasMono,
  crossingIndex,
  type EnsembleMetric,
  eur,
  eurFine,
  eurLevel,
  expandedAt,
  FAMILY_LABEL,
  type Filters,
  firstLabel,
  gridPoints,
  gridRows,
  INDEXATION_LABEL,
  inertDimensions,
  isFiltered,
  MEASURE_OF,
  overheadColor,
  overheadExplanation,
  resaleLabel,
  SCENARIO_COLOR,
  SCENARIO_SHORT,
  selectSettings,
  type Separation,
  separation,
  share,
  thresholdCount,
  TIER_FEES,
  type Trajectory,
  trajectories,
} from "@/lib/ensemble";
import { monthLabel, pct } from "@/lib/format";
import { useInView, usePageVisible, useReducedMotion, useSize, useTween } from "@/lib/motion";
import { withBase } from "@/lib/paths";

type Basis = "Owned" | "Rental";

const METRIC_LABEL: Record<EnsembleMetric, { label: string; short: string; color: string; rgb: string; median: string; step: boolean }> = {
  sustainable: { label: "Sustainable subscription fee", short: "Sustainable", color: "#3ee6ff", rgb: "62,230,255", median: "#ffffff", step: false },
  // Posted prices change by step resets: draw them step-after (hold each December, jump at the next).
  commercial: { label: "Conditional posted price", short: "Posted", color: "#e8edf4", rgb: "200,214,232", median: "#3ee6ff", step: true },
};
const MEASURE_TEXT: Record<EnsembleMetric, string> = {
  sustainable: "cost-feasible (full basket, sustainable fee ≤ plan)",
  commercial: "posted price ≤ plan (real 2026 EUR, full basket)",
};
const DIM_TEXT: Record<string, string> = { overhead: "the overhead level", pricing: "the pricing rule", resale: "the resale rule", analogue: "the electricity analogue" };
const STEP_CAPTION = "December snapshots; a change is drawn at the snapshot where it is first observed.";
export const ENSEMBLE_EYEBROW = "Monte Carlo-style ensemble · M3";

/** Below 640 px. Effect-based, so hydration markup is the same on server and client. */
function useNarrow(): boolean {
  const [n, setN] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia("(max-width: 639px)");
    const on = () => setN(mq.matches);
    on();
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);
  return n;
}

/* ============================================================================================ lazy loader */
/** Loads the 2.5 MB ensemble only once this block is within ~600 px of the viewport. */
export function EnsembleBlock({ children, fallbackTitle = "M3 scenario ensemble" }: { children: (ens: M3Ensemble) => ReactNode; fallbackTitle?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const near = useInView(ref, { threshold: 0, margin: "600px 0px" });
  const st = useDataset("m3_ensemble", near);
  return (
    <div ref={ref}>
      {st.status === "ready" ? (
        children(st.data)
      ) : st.status === "missing" ? (
        <Panel title={fallbackTitle}>
          <div className="p-4">
            <EmptyState title="Ensemble not available">{st.error}. Run python web/scripts/export_frontend_data.py --m3 PATH/TO/exports/v2 to add it.</EmptyState>
          </div>
        </Panel>
      ) : (
        <Panel title={fallbackTitle}>
          <div className="min-h-[320px]">
            <Loading label="Loading the scenario ensemble" />
          </div>
        </Panel>
      )}
    </div>
  );
}

/* ============================================================================================ shared derivation */
function findCase(ens: M3Ensemble, scenario: string, basis: Basis, tier: string): M3EnsembleCase | undefined {
  return ens.cases.find((c) => c.scenario_id === scenario && c.basis === basis && c.tier_id === tier);
}

function useEnsembleView(ens: M3Ensemble, c: M3EnsembleCase, metric: EnsembleMetric, filters: Filters) {
  return useMemo(() => {
    const last = ens.years.length - 1;
    const settings = selectSettings(c, filters);
    const rows = gridRows(settings, metric);
    const traj = trajectories(rows, c.default_setting_id);
    const band = bandOf(rows, ens.years.length);
    const grid = gridPoints(settings);
    const end = `${ens.years[last]}-12`;
    const fees = TIER_FEES[c.tier_id] ?? [5, 10, 20];
    const counts = fees.map((f) => ({
      fee: f,
      ...thresholdCount(settings, MEASURE_OF[metric], String(f) as M3FeeKey, end),
      byOverhead: byOverhead(settings, MEASURE_OF[metric], String(f) as M3FeeKey, end),
    }));
    const overheads = [...new Set(settings.map((s) => s.overhead_eur))].sort((a, b) => a - b);
    const sep = separation(rows, last);
    // Bundles are coloured by overhead only where overhead actually separates the Dec-2036 medians (≥ €0.01);
    // otherwise (e.g. capped posted prices) colouring would suggest a structure the selection does not have.
    const ohSpread = sep.find((d) => d.id === "overhead")?.spread ?? 0;
    const bundles = overheads.length > 1 && ohSpread >= 0.01 ? overheads : [];
    // Label positions = the same per-overhead Dec-2036 medians the separation strip prints.
    const bundleMedians = sep.find((d) => d.id === "overhead")?.levels.map((l) => l.median) ?? [];
    return { settings, rows, traj, band, grid, end, fees, counts, overheads, bundles, bundleMedians, sep, inert: inertDimensions(rows) };
  }, [ens, c, metric, filters]);
}

function niceMax(v: number): number {
  if (!(v > 0)) return 1;
  const m = Math.pow(10, Math.floor(Math.log10(v)));
  for (const k of [1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10]) if (k * m >= v) return k * m;
  return 10 * m;
}

/** "126 distinct trajectories from 1,344 grid points: the pricing rule never moves the sustainable fee …" */
function distinctNote(n: number, grid: number, inert: string[], metric: EnsembleMetric, basis: Basis): string {
  if (n >= grid) return `${n.toLocaleString("en-US")} distinct trajectories, one per grid point.`;
  const why = inert.map((d) => (d === "analogue" && basis === "Rental" ? "the electricity analogue (rental quotes include power)" : DIM_TEXT[d] ?? d));
  const list = why.length > 1 ? `${why.slice(0, -1).join(", ")} and ${why[why.length - 1]}` : why[0];
  const head = `${n.toLocaleString("en-US")} distinct trajectories from ${grid.toLocaleString("en-US")} grid points`;
  return why.length
    ? `${head}: in this selection ${list} never move${why.length > 1 ? "" : "s"} the ${METRIC_LABEL[metric].short.toLowerCase()} ${metric === "sustainable" ? "fee" : "price"}, and the remaining coincidences agree to €0.001. Coinciding grid points are drawn once, brighter.`
    : `${head}: some grid points coincide to €0.001 and are drawn once, brighter.`;
}

/* ============================================================================================ path cloud (canvas) */
const PHASE = { idle: 0, paths: 1, band: 2, median: 3, bundles: 4, crossings: 5, done: 6 } as const;

type Pt = [number, number];
/** Polyline points of a December series; step = hold each value until the next snapshot. */
function polyline(vals: Array<number | null>, xs: (i: number) => number, ys: (v: number) => number, step: boolean): Pt[] {
  const pts: Pt[] = [];
  for (let i = 0; i < vals.length; i++) {
    const v = vals[i];
    if (v === null) continue;
    if (step && pts.length) pts.push([xs(i), pts[pts.length - 1][1]]);
    pts.push([xs(i), ys(v)]);
  }
  return pts;
}

/**
 * Canvas sequence: distinct real trajectories appear progressively → the min–max range band emerges → the median
 * draws on → bundles take their overhead colour → plan crossings mark. Runs only while on screen and the tab is
 * visible; reduced motion (or leaving the viewport mid-sequence) renders the final state. A new `replay` key runs
 * the sequence again.
 */
export function PathCloud({
  years,
  traj,
  band,
  fees,
  rgb,
  medianColor = "#ffffff",
  step = false,
  overheads,
  bundleMedians,
  replay,
  height = 360,
  onPhase,
  onProgress,
  ariaLabel,
}: {
  years: number[];
  traj: Trajectory[];
  band: Band;
  fees: number[];
  rgb: string;
  medianColor?: string;
  step?: boolean;
  overheads: number[];
  /** Per-overhead Dec-2036 medians over grid points (label positions), same order as `overheads`. */
  bundleMedians?: number[];
  replay: string;
  height?: number;
  onPhase?: (phase: number) => void;
  onProgress?: (drawn: number) => void;
  ariaLabel: string;
}) {
  const wrap = useRef<HTMLDivElement>(null);
  const cv = useRef<HTMLCanvasElement>(null);
  const { width } = useSize(wrap);
  const visible = useInView(wrap, { once: false, threshold: 0.2 });
  const pageVisible = usePageVisible();
  const reduced = useReducedMotion();
  const played = useRef<string | null>(null);
  const phaseCb = useRef(onPhase);
  phaseCb.current = onPhase;
  // Below 640 px the canvas pills are hidden; an HTML key under the canvas names the bundle colours instead.
  const narrowVp = useNarrow();
  const [bundlesOn, setBundlesOn] = useState(false);
  const progCb = useRef(onProgress);
  progCb.current = onProgress;

  useEffect(() => {
    const c = cv.current;
    if (!c || !width) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    c.width = width * dpr;
    c.height = height * dpr;
    const g = c.getContext("2d");
    if (!g) return;
    const mono = canvasMono();
    const narrow = width < 520;
    const M = { t: 16, r: narrow ? 40 : 56, b: 24, l: narrow ? 36 : 46 };
    const iw = width - M.l - M.r;
    const ih = height - M.t - M.b;
    const dataMax = Math.max(0, ...band.max.map((v) => v ?? 0));
    const yMax = niceMax(Math.max(dataMax, ...fees.filter((f) => f <= dataMax * 1.6)) * 1.06);
    const xs = scaleLinear().domain([0, years.length - 1]).range([M.l, M.l + iw]);
    const ys = scaleLinear().domain([0, yMax]).range([M.t + ih, M.t]).clamp(true);
    const n = traj.length;
    const weightTotal = traj.reduce((s, p) => s + p.weight, 0);
    const maxW = Math.max(1, ...traj.map((p) => p.weight));
    // Deterministic interleaved draw order (a fixed stride) so the cloud fills evenly; this is not sampling.
    const stride = [7919, 1009, 13, 7].find((p) => n % p !== 0) ?? 1;
    const order = Array.from({ length: n }, (_, i) => (i * stride) % n);
    const lines = traj.map((p) => polyline(p.values, xs, ys, step));
    // Stroke opacity ∝ √weight: a trajectory shared by many grid points is brighter.
    const alphaOf = (w: number) => Math.max(0.05, Math.min(0.85, (0.85 * Math.sqrt(w)) / Math.sqrt(maxW)));
    const showBundles = overheads.length > 1;
    const ohColor = (p: Trajectory) => (p.overheads.length === 1 ? overheadColor(overheads.indexOf(p.overheads[0]), overheads.length) : "#aab6c6");
    const bundleY: Array<number | null> = overheads.map((_, q) => bundleMedians?.[q] ?? null);
    const visibleFees = fees.filter((f) => f <= yMax);
    const medianCross = visibleFees.map((f) => {
      const already = band.p50[0] !== null && band.p50[0] <= f;
      return { f, already, i: already ? null : crossingIndex(band.p50, f) };
    });
    const pathCross = visibleFees.map((f) => ({
      f,
      pts: traj.flatMap((p) => {
        if (p.values[0] <= f) return [];
        const i = crossingIndex(p.values, f);
        return i === null ? [] : [i];
      }),
    }));

    const T_PATHS = Math.min(2400, 800 + n * 6);
    const T_BAND = 650;
    const T_MED = 750;
    const T_BUN = showBundles ? 800 : 0;
    const T_CROSS = 700;
    const TOTAL = T_PATHS + T_BAND + T_MED + T_BUN + T_CROSS;

    const stroke = (pts: Pt[], upto = Infinity) => {
      g.beginPath();
      pts.forEach(([x, y], k) => {
        if (k === 0) return g.moveTo(x, y);
        const [px, py] = pts[k - 1];
        if (x <= upto) return g.lineTo(x, y);
        if (px < upto) g.lineTo(upto, py + ((y - py) * (upto - px)) / (x - px || 1));
      });
      g.stroke();
    };
    const pill = (text: string, x: number, y: number, align: CanvasTextAlign, color: string) => {
      g.font = `10px ${mono}`;
      const w = g.measureText(text).width + 10;
      const x0 = align === "right" ? x - w : align === "center" ? x - w / 2 : x;
      g.fillStyle = "rgba(6,9,16,0.85)";
      g.beginPath();
      g.roundRect(x0, y - 8, w, 16, 3);
      g.fill();
      g.fillStyle = color;
      g.textAlign = "left";
      g.fillText(text, x0 + 5, y + 3.5);
    };

    let lastPhase = -1;
    const draw = (el: number) => {
      let t = el;
      const k = (dur: number) => {
        const v = dur <= 0 ? 1 : Math.max(0, Math.min(1, t / dur));
        t -= dur;
        return v;
      };
      const kPaths = k(T_PATHS);
      const kBand = k(T_BAND);
      const kMed = k(T_MED);
      const kBun = showBundles ? k(T_BUN) : (k(0), 0);
      const kCross = k(T_CROSS);
      const phase = el <= 0 ? PHASE.idle : kPaths < 1 ? PHASE.paths : kBand < 1 ? PHASE.band : kMed < 1 ? PHASE.median : showBundles && kBun < 1 ? PHASE.bundles : kCross < 1 ? PHASE.crossings : PHASE.done;
      const count = Math.min(n, Math.ceil(n * (1 - Math.pow(1 - kPaths, 2.2))));

      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      g.clearRect(0, 0, width, height);
      g.font = `10px ${mono}`;
      g.fillStyle = "#6f7f95";
      g.strokeStyle = "#1c2a3f";
      g.lineWidth = 1;
      g.setLineDash([2, 4]);
      g.textAlign = "right";
      for (const tk of ys.ticks(5)) {
        g.beginPath();
        g.moveTo(M.l, ys(tk));
        g.lineTo(M.l + iw, ys(tk));
        g.stroke();
        g.fillText(`€${tk}`, M.l - 8, ys(tk) + 3);
      }
      g.setLineDash([]);
      g.textAlign = "center";
      // December snapshots, labelled by their year under each point.
      for (let i = 0; i < years.length; i += narrow ? 5 : 2) g.fillText(String(years[i]), xs(i), M.t + ih + 16);
      for (const f of visibleFees) {
        const col = FEE_COLOR[f] ?? "#6f7f95";
        g.strokeStyle = col;
        g.globalAlpha = 0.55;
        g.setLineDash([1, 3]);
        g.beginPath();
        g.moveTo(M.l, ys(f));
        g.lineTo(M.l + iw, ys(f));
        g.stroke();
        g.setLineDash([]);
        g.globalAlpha = 1;
        g.fillStyle = col;
        g.textAlign = "left";
        g.fillText(`€${f}`, M.l + iw + 6, ys(f) + 3);
      }
      // 1. distinct trajectories (2→4: fade while the band appears, recolour by overhead bundle)
      g.lineWidth = 1;
      g.lineJoin = "round";
      for (let q = 0; q < count; q++) {
        const p = traj[order[q]];
        g.globalAlpha = alphaOf(p.weight) * (1 - 0.3 * kBand);
        g.strokeStyle = kBun > 0 ? ohColor(p) : `rgb(${rgb})`;
        if (kBun > 0 && kBun < 1) g.globalAlpha *= 0.4 + 0.6 * kBun;
        stroke(lines[order[q]]);
      }
      g.globalAlpha = 1;
      // 2. band
      if (kBand > 0) {
        const up = polyline(band.max, xs, ys, step);
        const lo = polyline(band.min, xs, ys, step);
        g.globalAlpha = kBand;
        g.fillStyle = `rgba(${rgb},0.08)`;
        g.beginPath();
        up.forEach(([x, y], q) => (q ? g.lineTo(x, y) : g.moveTo(x, y)));
        for (let q = lo.length - 1; q >= 0; q--) g.lineTo(lo[q][0], lo[q][1]);
        g.closePath();
        g.fill();
        g.strokeStyle = `rgba(${rgb},0.7)`;
        g.setLineDash([4, 3]);
        stroke(up);
        stroke(lo);
        g.setLineDash([]);
        g.globalAlpha = 1;
      }
      // 3. median
      if (kMed > 0) {
        g.strokeStyle = medianColor;
        g.lineWidth = 2.4;
        g.shadowColor = medianColor;
        g.shadowBlur = 10;
        stroke(polyline(band.p50, xs, ys, step), M.l + iw * kMed);
        g.shadowBlur = 0;
        g.lineWidth = 1;
      }
      // 4. bundle labels (overhead level), inside the plot at the right edge
      if (kBun > 0 && !narrow && !narrowVp) {
        g.globalAlpha = kBun;
        const placed = overheads
          .map((o, q) => ({ o, q, y: bundleY[q] === null ? null : Math.max(M.t + 8, ys(bundleY[q] as number) - 11) }))
          .filter((b): b is { o: number; q: number; y: number } => b.y !== null)
          .sort((a, b) => a.y - b.y);
        for (let q = 1; q < placed.length; q++) placed[q].y = Math.max(placed[q].y, placed[q - 1].y + 18);
        for (const b of placed) pill(`overhead ${eurLevel(b.o)}`, M.l + iw - 4, b.y, "right", overheadColor(b.q, overheads.length));
        g.globalAlpha = 1;
      }
      // 5. plan crossings: a faint dot per trajectory at its first December ≤ plan, a ring + pill for the median
      if (kCross > 0) {
        for (const { f, pts } of pathCross) {
          g.fillStyle = FEE_COLOR[f] ?? "#aab6c6";
          g.globalAlpha = Math.min(0.6, 0.1 + 6 / Math.max(1, pts.length)) * kCross;
          for (const i of pts) {
            g.beginPath();
            g.arc(xs(i), ys(f), 2.2, 0, Math.PI * 2);
            g.fill();
          }
        }
        g.globalAlpha = kCross;
        for (const { f, i, already } of medianCross) {
          const col = FEE_COLOR[f] ?? "#aab6c6";
          if (already) {
            // No ring at the first point: the median meets this plan from the first snapshot.
            if (!narrow) pill(`median already ≤ €${f} in Dec ${years[0]}`, M.l + iw - 4, ys(f) + 12, "right", col);
            continue;
          }
          if (i === null) continue;
          const x = xs(i);
          g.strokeStyle = col;
          g.fillStyle = col;
          g.beginPath();
          g.arc(x, ys(f), 3.4, 0, Math.PI * 2);
          g.fill();
          g.beginPath();
          g.arc(x, ys(f), 4 + 5 * kCross, 0, Math.PI * 2);
          g.stroke();
          if (!narrow) {
            const top = band.max[i];
            const py = Math.max(M.t + 9, (top === null ? ys(f) : ys(top)) - 14);
            g.globalAlpha = 0.5 * kCross;
            g.beginPath();
            g.moveTo(x, ys(f) - 6);
            g.lineTo(x, py + 8);
            g.stroke();
            g.globalAlpha = kCross;
            pill(`median ≤ €${f} · Dec ${years[i]}`, Math.min(Math.max(x, M.l + 70), M.l + iw - 70), py, "center", col);
          }
        }
        g.globalAlpha = 1;
      }
      if (phase !== lastPhase) {
        lastPhase = phase;
        phaseCb.current?.(phase);
        setBundlesOn(phase >= PHASE.bundles);
      }
      let drawnW = 0;
      for (let q = 0; q < count; q++) drawnW += traj[order[q]].weight;
      progCb.current?.(drawnW === weightTotal ? weightTotal : drawnW);
    };

    if (reduced || played.current === replay) {
      draw(TOTAL + 1);
      return;
    }
    if (!visible || !pageVisible) {
      draw(0);
      return;
    }
    played.current = replay;
    let raf = 0;
    const t0 = performance.now();
    const tick = (now: number) => {
      const el = now - t0;
      draw(el);
      if (el <= TOTAL) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    // Leaving the viewport mid-sequence cancels the loop; the next render shows the final state.
    return () => cancelAnimationFrame(raf);
  }, [width, height, traj, band, fees, rgb, medianColor, step, overheads, bundleMedians, replay, visible, pageVisible, reduced, years, narrowVp]);

  const showKey = narrowVp && overheads.length > 1;
  return (
    <div className="w-full">
      <div ref={wrap} className="relative w-full" style={{ height }}>
        <canvas ref={cv} className="absolute inset-0 h-full w-full" role="img" aria-label={ariaLabel} />
      </div>
      {showKey && (
        <div
          className="flex flex-wrap items-center gap-x-1.5 gap-y-1 px-2 pt-1.5 font-mono text-[10.5px] text-ink-2"
          style={{ opacity: bundlesOn ? 1 : 0, transition: reduced ? "none" : "opacity 500ms ease" }}
          aria-hidden={!bundlesOn}
        >
          <span className="text-mute">overhead</span>
          {overheads.map((o, q) => (
            <span key={o} className="inline-flex items-center gap-1">
              {q > 0 && <span className="text-mute">·</span>}
              <span className="inline-block h-[3px] w-3 rounded-full" style={{ background: overheadColor(q, overheads.length) }} />
              <span style={{ color: overheadColor(q, overheads.length) }}>{eurLevel(o)}</span>
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

/* ============================================================================================ counters */
function Counter({ value, on, format, className = "" }: { value: number | null; on: boolean; format: (v: number) => string; className?: string }) {
  const v = useTween(value === null ? null : on ? value : 0, { duration: 900 });
  const final = value === null ? "—" : format(value);
  return (
    <span className={`num relative inline-block whitespace-nowrap ${className}`} aria-label={final}>
      <span className="invisible" aria-hidden>
        {final}
      </span>
      <span className="absolute inset-0 text-right" aria-hidden>
        {v === null ? "—" : format(v)}
      </span>
    </span>
  );
}

/* ============================================================================================ filters */
function FilterBar({ c, filters, setFilters, prefix }: { c: M3EnsembleCase; filters: Filters; setFilters: (f: Filters) => void; prefix: string }) {
  const families = [...new Set(c.settings.map((s) => s.pricing_regime))];
  const indexations = [...new Set(c.settings.map((s) => s.anchor_indexation).filter((x): x is string => !!x))];
  const resales = [...new Map(c.settings.map((s) => [s.resale_id, s])).values()];
  const overheads = [...new Map(c.settings.map((s) => [String(s.overhead_multiplier), s])).values()].sort((a, b) => a.overhead_multiplier - b.overhead_multiplier);
  const set = (p: Partial<Filters>) => setFilters({ ...filters, ...p });
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
      <Field label="Pricing">
        <Segmented
          size="sm"
          label={`${prefix} pricing rule`}
          value={filters.family}
          onChange={(v) => set({ family: v, indexation: v === "sticky" || v === "all" ? filters.indexation : "all" })}
          options={[{ value: "all", label: "All" }, ...families.map((f) => ({ value: f, label: FAMILY_LABEL[f] ?? f }))]}
        />
      </Field>
      <Field label="Anchor indexation">
        <Segmented
          size="sm"
          label={`${prefix} anchor indexation`}
          value={filters.indexation}
          onChange={(v) => set({ indexation: v, family: v === "all" ? filters.family : "sticky" })}
          options={[{ value: "all", label: "All" }, ...indexations.map((x) => ({ value: x, label: INDEXATION_LABEL[x] ?? x, disabled: filters.family !== "all" && filters.family !== "sticky" }))]}
        />
      </Field>
      <Field label="Resale">
        <Segmented size="sm" label={`${prefix} resale`} value={filters.resale} onChange={(v) => set({ resale: v })} options={[{ value: "all", label: "All" }, ...resales.map((s) => ({ value: s.resale_id, label: resaleLabel(s.resale_id, s) }))]} />
      </Field>
      <Field label="Overhead">
        <Segmented
          size="sm"
          label={`${prefix} overhead`}
          value={filters.overhead}
          onChange={(v) => set({ overhead: v })}
          options={[{ value: "all", label: "All" }, ...overheads.map((s) => ({ value: String(s.overhead_multiplier), label: eurLevel(s.overhead_eur) }))]}
        />
      </Field>
      {isFiltered(filters) && (
        <button onClick={() => setFilters(ALL_FILTERS)} className="font-mono text-[10px] uppercase tracking-[0.12em] text-mute hover:text-cyan">
          clear filters
        </button>
      )}
    </div>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1">
      <span className="font-mono text-[9px] uppercase tracking-[0.14em] text-mute">{label}</span>
      <div className="self-start">{children}</div>
    </div>
  );
}

/* ============================================================================================ what separates the paths */
function SeparationStrip({ sep, year }: { sep: Separation[]; year: number }) {
  return (
    <div className="border-t border-line px-4 py-3">
      <div className="eyebrow mb-2 text-[9px]!">What separates the paths · Dec {year} · median at each level of one dimension</div>
      <div className="grid gap-2 md:grid-cols-2 xl:grid-cols-4">
        {sep.map((d) => {
          const many = d.levels.length > 4;
          const meds = d.levels.map((l) => l.median);
          return (
            <div key={d.id} className="rounded-sm border border-line bg-void/40 px-3 py-2">
              <div className="flex items-baseline justify-between gap-2">
                <span className="text-[12px] text-ink">{d.label}</span>
                <span className="num text-[11px] text-amber">{eurFine(d.spread)}</span>
              </div>
              <div className="num mt-1 text-[10.5px] leading-snug text-ink-2">
                {many
                  ? `${d.levels.length} levels · medians ${eur(Math.min(...meds), d.spread > 1e-9 && d.spread < 0.01 ? 3 : 2)} – ${eur(Math.max(...meds), d.spread > 1e-9 && d.spread < 0.01 ? 3 : 2)}${d.spread > 1e-9 && d.spread < 0.01 ? " (< €0.01)" : ""}`
                  : d.levels.map((l, i) => (
                      <span key={l.label}>
                        {i > 0 && <span className="text-mute"> → </span>}
                        <span className="text-mute">{l.label}</span> {eur(l.median)}
                      </span>
                    ))}
              </div>
            </div>
          );
        })}
      </div>
      <p className="mt-1.5 text-[10.5px] text-mute">Amber: range of the per-level medians across that dimension, over the current selection. A small range means the dimension barely separates the paths.</p>
    </div>
  );
}

/* ============================================================================================ lab explorer */
export function EnsembleExplorer({ ens, scenarioId, basis: labBasis, syncKey }: { ens: M3Ensemble; scenarioId?: string; basis?: Basis; syncKey?: number }) {
  const scenarios = [...new Set(ens.cases.map((c) => c.scenario_id))];
  const tiers = [...new Set(ens.cases.map((c) => c.tier_id))];
  const [scenario, setScenario] = useState(scenarioId ?? "balanced");
  const [basis, setBasis] = useState<Basis>(labBasis ?? "Owned");
  const [tier, setTier] = useState(tiers[0] ?? "mainstream");
  const [metric, setMetric] = useState<EnsembleMetric>("sustainable");
  const [filters, setFilters] = useState<Filters>(ALL_FILTERS);
  const [replay, setReplay] = useState(0);
  const narrow = useNarrow();
  useEffect(() => {
    if (scenarioId) setScenario(scenarioId);
  }, [scenarioId, syncKey]);
  useEffect(() => {
    if (labBasis) setBasis(labBasis);
  }, [labBasis, syncKey]);

  const c = findCase(ens, scenario, basis, tier) ?? ens.cases[0];
  const view = useEnsembleView(ens, c, metric, filters);
  const [phase, setPhase] = useState(0);
  const drawnRef = useRef<HTMLSpanElement>(null);
  const last = ens.years.length - 1;
  const meta = METRIC_LABEL[metric];
  const caseGrid = gridPoints(c.settings);
  const nActive = activeFilters(filters);
  const enumeration = (
    <div className="bg-cyan/[0.03] px-4 py-2 text-[11px] leading-relaxed text-ink-2">
      <span className="text-cyan">Deterministic enumeration, not random sampling.</span> {c.settings.length} declared settings × {ens.design.analogues} electricity analogues = {caseGrid.toLocaleString("en-US")} grid points for this case
      {isFiltered(filters) ? `; the filters keep ${view.grid.toLocaleString("en-US")}` : ""}. {distinctNote(view.traj.length, view.grid, view.inert, metric, basis)} Shares below are shares of the declared grid; they change if the grid changes and are not
      probabilities. {ens.price_level}.
    </div>
  );
  const filterBar = <FilterBar c={c} filters={filters} setFilters={setFilters} prefix="Ensemble" />;

  return (
    <Panel
      ticks
      title={
        <span className="flex items-center gap-2">
          <Sigma size={12} /> M3 scenario ensemble · {caseGrid.toLocaleString("en-US")} of {ens.design.grid_points_total.toLocaleString("en-US")} grid points
        </span>
      }
      meta={
        <div className="flex items-center gap-1.5">
          <Badge kind="CONDITIONAL" />
          <Badge kind="ASSUMED" />
          <ReplayButton onClick={() => setReplay((r) => r + 1)} />
        </div>
      }
    >
      <div className="flex flex-wrap items-center gap-2 border-b border-line px-4 py-3">
        <Segmented size="sm" label="Ensemble scenario" value={scenario} onChange={setScenario} options={scenarios.map((s) => ({ value: s, label: SCENARIO_SHORT[s] ?? s }))} />
        <Segmented size="sm" label="Ensemble cost basis" value={basis} onChange={setBasis} options={[{ value: "Owned", label: "Owned" }, { value: "Rental", label: "Rental" }]} />
        <Segmented size="sm" label="Ensemble usage basket" value={tier} onChange={setTier} options={tiers.map((t) => ({ value: t, label: t === "mainstream" ? "Mainstream" : t === "premium" ? "Premium" : t }))} />
        <Segmented size="sm" label="Ensemble metric" value={metric} onChange={setMetric} options={(Object.keys(METRIC_LABEL) as EnsembleMetric[]).map((k) => ({ value: k, label: METRIC_LABEL[k].short }))} />
      </div>
      {narrow ? (
        <div className="px-4">
          <Disclosure title={<span className="font-mono text-[11px] uppercase tracking-[0.12em]">Filter the grid · {nActive} active</span>}>{filterBar}</Disclosure>
        </div>
      ) : (
        <>
          <div className="border-b border-line px-4 py-3">{filterBar}</div>
          <div className="border-b border-line">{enumeration}</div>
        </>
      )}

      <div className="grid border-t border-line lg:grid-cols-[minmax(0,7fr)_minmax(0,3fr)] sm:border-t-0">
        <div className="min-w-0 p-3">
          <PathCloud
            years={ens.years}
            traj={view.traj}
            band={view.band}
            fees={view.fees}
            rgb={meta.rgb}
            medianColor={meta.median}
            step={meta.step}
            overheads={view.bundles}
            bundleMedians={view.bundleMedians}
            replay={`${scenario}|${basis}|${tier}|${metric}|${replay}`}
            height={narrow ? 300 : 360}
            onPhase={setPhase}
            onProgress={(k) => {
              if (drawnRef.current) drawnRef.current.textContent = k.toLocaleString("en-US");
            }}
            ariaLabel={`${view.traj.length} distinct trajectories from ${view.grid} grid points of the ${meta.label.toLowerCase()}, December ${ens.years[0]} to ${ens.years[last]}. Range across the declared grid in Dec ${ens.years[last]}: ${eur(view.band.min[last])} to ${eur(view.band.max[last])}, median ${eur(view.band.p50[last])}.`}
          />
          <p className="px-2 pt-1 text-[11px] leading-relaxed text-mute sm:px-10">
            Faint lines: every distinct trajectory in the selection, brighter where more grid points coincide. Dashed band: range across the declared grid. {metric === "sustainable" ? "White" : "Cyan"} line: median over grid points.
            {view.bundles.length > 1 ? " Colours: overhead level." : view.overheads.length > 1 ? " Overhead does not separate this selection, so the lines keep one colour." : ""} Dots on a plan line: the first December each trajectory is at or below that plan. {meta.step ? STEP_CAPTION : "December snapshots."}
          </p>
          {narrow && <div className="mt-2 border-t border-line">{enumeration}</div>}
        </div>

        <div className="space-y-4 border-t border-line p-4 lg:border-l lg:border-t-0">
          <div>
            <div className="eyebrow mb-1 text-[9px]!">Grid points drawn</div>
            <div className="num text-[22px] leading-none text-ink">
              <span ref={drawnRef}>0</span>
              <span className="text-[13px] text-mute"> / {view.grid.toLocaleString("en-US")}</span>
            </div>
            <div className="mt-1 text-[10.5px] text-mute">{view.traj.length.toLocaleString("en-US")} distinct trajectories</div>
          </div>
          <div>
            <div className="eyebrow mb-2 text-[9px]!">
              {meta.short} · Dec {ens.years[last]} · range across the declared grid
            </div>
            <div className="grid grid-cols-3 gap-2">
              {(["min", "p50", "max"] as const).map((k) => (
                <div key={k}>
                  <div className="font-mono text-[9px] uppercase tracking-[0.12em] text-mute">{k === "p50" ? "median" : k}</div>
                  <div className={`text-[17px] ${k === "p50" ? "text-ink" : "text-ink-2"}`}>
                    <Counter value={view.band[k][last]} on={phase >= (k === "p50" ? PHASE.median : PHASE.band)} format={(v) => eur(v)} />
                  </div>
                </div>
              ))}
            </div>
          </div>
          <div>
            <div className="eyebrow mb-1 text-[9px]!">Plans · share of the declared grid</div>
            <div className="mb-2 text-[10.5px] leading-snug text-mute">Monthly measure: {MEASURE_TEXT[metric]}.</div>
            <div className="space-y-2.5">
              {view.counts.map((k) => {
                const ex = overheadExplanation(k.byOverhead);
                return (
                  <div key={k.fee} className="rounded-sm border border-line bg-void/40 px-3 py-2">
                    <div className="flex items-baseline justify-between gap-2">
                      <span className="num text-[13px]" style={{ color: FEE_COLOR[k.fee] }}>
                        €{k.fee}
                      </span>
                      <span className="text-[11px] text-mute">
                        feasible in Dec {ens.years[last]}{" "}
                        <span className="text-[15px] text-ink">
                          <Counter value={share(k.feasibleAtEnd, k.total)} on={phase >= PHASE.crossings} format={(v) => pct(v)} />
                        </span>
                      </span>
                    </div>
                    <div className="mt-1 flex flex-wrap justify-between gap-x-3 text-[10.5px] text-mute">
                      <span>
                        reached at least once <Counter className="text-ink-2" value={share(k.reachedOnce, k.total)} on={phase >= PHASE.crossings} format={(v) => pct(v)} />
                      </span>
                      <motion.span initial={false} animate={{ opacity: phase >= PHASE.crossings ? 1 : 0.25 }}>
                        earliest first reached <span className="num text-ink-2">{firstLabel(k.earliest, view.end)}</span>
                      </motion.span>
                    </div>
                    {ex && ex.clear.length > 0 && ex.clear.length < ex.of && (
                      <div className="mt-1 text-[10.5px] text-ink-2">
                        = {ex.clear.length} of the {ex.of} declared overhead levels ({ex.clear.map(eurLevel).join(", ")})
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </div>

      <SeparationStrip sep={view.sep} year={ens.years[last]} />

      <div className="grid border-t border-line lg:grid-cols-2">
        <div className="min-w-0 border-b border-line p-4 lg:border-b-0 lg:border-r">
          <GridHistogram ens={ens} c={c} metric={metric} filters={filters} />
        </div>
        <div className="min-w-0 p-4">
          <ScenarioCompare ens={ens} basis={basis} tier={tier} metric={metric} filters={filters} />
        </div>
      </div>

      <SourceLine ens={ens} />
    </Panel>
  );
}

export function SourceLine({ ens }: { ens: M3Ensemble }) {
  return (
    <div className="border-t border-line px-4 py-3 text-[10.5px] leading-relaxed text-faint">
      {ens.design.design} Source: m3_ensemble.json, quantitative engine {ens.source.commit ?? "—"}
      {ens.source.uncommitted_changes ? " (with uncommitted changes)" : ""}, model {ens.source.model_version}, data contract {ens.contract_version}; {ens.source.ensemble_checks.toLocaleString("en-US")} grid shares and ranges recomputed
      at export. Historical predictive validation: {ens.source.historical_predictive_validation}.
    </div>
  );
}

/* ============================================================================================ histogram */
export function GridHistogram({ ens, c, metric, filters }: { ens: M3Ensemble; c: M3EnsembleCase; metric: EnsembleMetric; filters: Filters }) {
  const ref = useRef<HTMLDivElement>(null);
  const seen = useInView(ref, { threshold: 0.3 });
  const reduced = useReducedMotion();
  const { width } = useSize(ref);
  const last = ens.years.length - 1;
  const { bins, total, defaults, defPoints, lo, hi } = useMemo(() => {
    const rows = gridRows(selectSettings(c, filters), metric);
    const vals = expandedAt(rows, last);
    const defRows = rows.filter((r) => r.setting.id === c.default_setting_id);
    const defaults = [...new Set(defRows.map((r) => r.values[last]))];
    const defPoints = defRows.reduce((s, r) => s + r.weight, 0);
    if (!vals.length) return { bins: [], total: 0, defaults, defPoints, lo: 0, hi: 0 };
    let lo = vals[0];
    let hi = vals[vals.length - 1];
    if (hi - lo < 1e-9) {
      lo -= 0.5;
      hi += 0.5;
    }
    const nb = 24;
    const w = (hi - lo) / nb;
    const bins = Array.from({ length: nb }, (_, i) => ({ x0: lo + i * w, x1: lo + (i + 1) * w, n: 0 }));
    for (const v of vals) bins[Math.min(nb - 1, Math.floor((v - lo) / w))].n++;
    return { bins, total: vals.length, defaults, defPoints, lo, hi };
  }, [c, metric, filters, last]);
  const W = Math.max(280, width);
  const H = 200;
  const M = { l: 40, r: 30, t: 16, b: 34 };
  const x = scaleLinear().domain([lo, hi]).range([M.l, W - M.r]);
  const maxShare = Math.max(0.0001, ...bins.map((b) => b.n / Math.max(1, total)));
  const y = scaleLinear().domain([0, niceMax(maxShare)]).range([H - M.b, M.t]);
  const fees = (TIER_FEES[c.tier_id] ?? []).filter((f) => f >= lo && f <= hi);
  const fmt = (v: number) => (hi - lo < 0.5 ? `€${v.toFixed(3)}` : `€${v.toFixed(hi - lo < 5 ? 2 : hi - lo < 50 ? 1 : 0)}`);
  const key = `${c.scenario_id}${c.basis}${c.tier_id}${metric}${JSON.stringify(filters)}`;
  const xt = x.ticks(W < 400 ? 4 : 6);
  return (
    <div ref={ref}>
      <div className="mb-1 flex flex-wrap items-baseline justify-between gap-2">
        <div className="eyebrow text-[9px]!">
          {METRIC_LABEL[metric].short} · Dec {ens.years[last]} · share of the declared grid
        </div>
        <span className="num text-[10px] text-mute">{total.toLocaleString("en-US")} grid points</span>
      </div>
      {width > 0 && total > 0 && (
        <svg width={W} height={H} role="img" aria-label={`Histogram of the ${METRIC_LABEL[metric].label.toLowerCase()} in December ${ens.years[last]} across ${total} grid points, from ${fmt(lo)} to ${fmt(hi)}. Bar height is the share of the declared grid.`}>
          {y.ticks(4).map((t) => (
            <g key={t}>
              <line x1={M.l} x2={W - M.r} y1={y(t)} y2={y(t)} stroke="#1c2a3f" strokeDasharray="2 4" />
              <text x={M.l - 6} y={y(t)} dy="0.32em" textAnchor="end" className="num fill-mute text-[9px]">
                {Math.round(t * 100)}%
              </text>
            </g>
          ))}
          {bins.map((b, i) => {
            const h = y(0) - y(b.n / total);
            return (
              <motion.rect
                key={`${key}${i}`}
                x={x(b.x0) + 0.5}
                width={Math.max(1, x(b.x1) - x(b.x0) - 1)}
                fill={METRIC_LABEL[metric].color}
                fillOpacity={b.n ? 0.4 + 0.5 * (b.n / total / maxShare) : 0}
                initial={reduced ? false : { y: y(0), height: 0 }}
                animate={seen ? { y: y(0) - h, height: h } : {}}
                transition={{ delay: reduced ? 0 : 0.025 * i, duration: 0.7, ease: [0.16, 1, 0.3, 1] }}
              >
                <title>
                  {fmt(b.x0)}–{fmt(b.x1)}: {b.n} grid points, {pct(b.n / total, 1)} of the declared grid
                </title>
              </motion.rect>
            );
          })}
          <line x1={M.l} x2={W - M.r} y1={y(0)} y2={y(0)} stroke="#26374f" />
          {fees.map((f) => (
            <g key={f}>
              <line x1={x(f)} x2={x(f)} y1={M.t - 4} y2={y(0)} stroke={FEE_COLOR[f]} strokeDasharray="2 3" />
              <text x={x(f) + (x(f) > W - M.r - 30 ? -3 : 3)} y={M.t + 4} textAnchor={x(f) > W - M.r - 30 ? "end" : "start"} className="num text-[9px]" fill={FEE_COLOR[f]}>
                €{f}
              </text>
            </g>
          ))}
          {defaults.map((v, i) => (
            <path key={i} d={`M${x(v)},${y(0) + 3} l-4,7 h8 z`} fill="#ffb547">
              <title>Default setting: {fmt(v)}</title>
            </path>
          ))}
          {xt.map((t, i) => (
            <text key={t} x={x(t)} y={H - 6} textAnchor={i === xt.length - 1 && x(t) > W - M.r - 20 ? "end" : i === 0 && x(t) < M.l + 20 ? "start" : "middle"} className="num fill-mute text-[9px]">
              {fmt(t)}
            </text>
          ))}
        </svg>
      )}
      <p className="mt-1 text-[10.5px] leading-relaxed text-mute">
        Bar height: share of the declared grid (each setting × analogue counts once), not a probability. <span className="text-amber">▲</span> default setting
        {defPoints ? ` (${defPoints} grid points, ${defaults.length} distinct value${defaults.length > 1 ? "s" : ""})` : " (excluded by the filters)"}.
      </p>
    </div>
  );
}

/* ============================================================================================ scenario compare */
export function ScenarioCompare({ ens, basis, tier, metric, filters }: { ens: M3Ensemble; basis: Basis; tier: string; metric: EnsembleMetric; filters: Filters }) {
  const last = ens.years.length - 1;
  const x = useMemo(() => ens.years.map((y) => new Date(Date.UTC(y, 11, 1))), [ens.years]);
  const step = METRIC_LABEL[metric].step;
  const rows = useMemo(
    () =>
      [...new Set(ens.cases.map((c) => c.scenario_id))].flatMap((s) => {
        const c = findCase(ens, s, basis, tier);
        if (!c) return [];
        return [{ id: s, band: bandOf(gridRows(selectSettings(c, filters), metric), ens.years.length) }];
      }),
    [ens, basis, tier, metric, filters],
  );
  const known = rows.filter((r) => r.band.p50[last] !== null && r.band.min[last] !== null && r.band.max[last] !== null);
  const meds = known.map((r) => ({ id: r.id, v: r.band.p50[last] as number }));
  const lowM = meds.length ? meds.reduce((a, b) => (b.v < a.v ? b : a)) : null;
  const highM = meds.length ? meds.reduce((a, b) => (b.v > a.v ? b : a)) : null;
  const spreads = known.map((r) => ({ id: r.id, v: (r.band.max[last] as number) - (r.band.min[last] as number) }));
  const widest = spreads.length ? spreads.reduce((a, b) => (b.v > a.v ? b : a)) : null;
  const gap = highM && lowM ? highM.v - lowM.v : null;
  const fees = (TIER_FEES[tier] ?? []).filter((f) => f <= Math.max(0, ...known.map((r) => r.band.max[last] as number)) * 1.5);
  return (
    <div>
      <div className="eyebrow mb-1 text-[9px]!">
        Three scenarios · bands and medians · {basis} · {METRIC_LABEL[metric].short}
      </div>
      <TimeChart
        ariaLabel={`Range across the declared grid and median of the ${METRIC_LABEL[metric].label.toLowerCase()} for each scenario, ${basis}`}
        x={x}
        xTicks={x}
        bands={rows.map((r) => ({ id: r.id, label: `${SCENARIO_SHORT[r.id] ?? r.id}: range across the declared grid`, lower: r.band.min, upper: r.band.max, color: SCENARIO_COLOR[r.id] ?? "#aab6c6", opacity: 0.12, step }))}
        series={rows.map((r) => ({ id: r.id, label: `${SCENARIO_SHORT[r.id] ?? r.id} median`, color: SCENARIO_COLOR[r.id] ?? "#aab6c6", values: r.band.p50, width: 2, step, format: (v) => eur(v) }))}
        thresholds={fees.map((f) => ({ value: f, label: `€${f}`, color: FEE_COLOR[f] }))}
        yFormat={(v) => `€${v.toFixed(0)}`}
        height={230}
        replay={`${basis}${tier}${metric}${JSON.stringify(filters)}`}
      />
      <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 px-2 text-[10.5px] text-ink-2">
        {rows.map((r) => (
          <span key={r.id} className="flex items-center gap-1.5">
            <span className="h-2 w-3 rounded-[1px]" style={{ background: SCENARIO_COLOR[r.id], opacity: 0.5 }} />
            {SCENARIO_SHORT[r.id] ?? r.id}
          </span>
        ))}
        <span className="text-mute">{step ? STEP_CAPTION : "December snapshots."}</span>
      </div>
      {gap !== null && lowM && highM && widest && (
        <p className="mt-2 rounded-sm border border-line bg-void/40 p-3 text-[12px] leading-relaxed text-ink-2">
          In Dec {ens.years[last]} the scenario medians run from <span className="num text-ink">{eur(lowM.v)}</span> ({SCENARIO_SHORT[lowM.id]}) to <span className="num text-ink">{eur(highM.v)}</span> ({SCENARIO_SHORT[highM.id]}), a gap of{" "}
          <span className="num text-amber">{eur(gap)}</span> between scenarios. Within each scenario the range across the declared grid spans{" "}
          {spreads.map((s, i) => (
            <span key={s.id}>
              <span className="num text-ink">{eur(s.v)}</span> ({SCENARIO_SHORT[s.id]}){i < spreads.length - 2 ? ", " : i === spreads.length - 2 ? " and " : ""}
            </span>
          ))}
          . {widest.v > gap ? "The declared settings move the value more than the scenario choice does." : "The scenario choice moves the median more than the widest within-scenario grid range."}
        </p>
      )}
    </div>
  );
}

/* ============================================================================================ homepage teaser */
export function EnsembleTeaser({ ens }: { ens: M3Ensemble }) {
  const scenarios = [...new Set(ens.cases.map((c) => c.scenario_id))];
  const [scenario, setScenario] = useState(scenarios.includes("balanced") ? "balanced" : scenarios[0]);
  const [basis, setBasis] = useState<Basis>("Owned");
  const [replay, setReplay] = useState(0);
  const [phase, setPhase] = useState(0);
  const drawnRef = useRef<HTMLSpanElement>(null);
  const c = findCase(ens, scenario, basis, "mainstream") ?? ens.cases[0];
  const view = useEnsembleView(ens, c, "sustainable", ALL_FILTERS);
  const last = ens.years.length - 1;
  const five = view.counts.find((k) => k.fee === 5);
  const ex5 = five ? overheadExplanation(five.byOverhead) : null;
  const top = view.sep[0];
  const scenLabel = SCENARIO_SHORT[scenario] ?? scenario;
  return (
    <div className="space-y-4">
      <Panel
        ticks
        title={
          <span className="flex items-center gap-2">
            <Sigma size={12} /> Sustainable fee · Mainstream · {basis} · {scenLabel}
          </span>
        }
        meta={
          <div className="flex items-center gap-3">
            <span className="num text-[10px] text-mute">
              <span ref={drawnRef}>0</span>/{view.grid.toLocaleString("en-US")} grid points · {view.traj.length} distinct
            </span>
            <ReplayButton onClick={() => setReplay((r) => r + 1)} />
          </div>
        }
      >
        <div className="flex flex-wrap items-center gap-2 border-b border-line px-4 py-2.5">
          <Segmented size="sm" label="Ensemble teaser scenario" value={scenario} onChange={setScenario} options={scenarios.map((s) => ({ value: s, label: SCENARIO_SHORT[s] ?? s }))} />
          <Segmented size="sm" label="Ensemble teaser cost basis" value={basis} onChange={setBasis} options={[{ value: "Owned", label: "Owned" }, { value: "Rental", label: "Rental" }]} />
        </div>
        <div className="grid lg:grid-cols-[minmax(0,1fr)_300px]">
          <div className="min-w-0 p-3">
            <PathCloud
              years={ens.years}
              traj={view.traj}
              band={view.band}
              fees={view.fees}
              rgb={METRIC_LABEL.sustainable.rgb}
              medianColor={METRIC_LABEL.sustainable.median}
              overheads={view.bundles}
            bundleMedians={view.bundleMedians}
              replay={`${scenario}${basis}${replay}`}
              height={320}
              onPhase={setPhase}
              onProgress={(k) => {
                if (drawnRef.current) drawnRef.current.textContent = k.toLocaleString("en-US");
              }}
              ariaLabel={`${view.traj.length} distinct trajectories from ${view.grid} grid points of the sustainable fee, ${scenLabel}, ${basis}. Range across the declared grid in Dec ${ens.years[last]}: ${eur(view.band.min[last])} to ${eur(view.band.max[last])}, median ${eur(view.band.p50[last])}.`}
            />
          </div>
          <div className="grid grid-cols-3 gap-3 border-t border-line p-4 lg:grid-cols-1 lg:content-center lg:border-l lg:border-t-0">
            {view.counts.map((k) => (
              <div key={k.fee}>
                <div className="font-mono text-[10px] uppercase tracking-[0.12em]" style={{ color: FEE_COLOR[k.fee] }}>
                  €{k.fee} · Dec {ens.years[last]}
                </div>
                <div className="text-[clamp(1.3rem,2.4vw,1.9rem)] leading-tight text-ink">
                  <Counter value={share(k.feasibleAtEnd, k.total)} on={phase >= PHASE.crossings} format={(v) => pct(v)} />
                </div>
                <div className="text-[10.5px] leading-snug text-mute">of the declared grid cost-feasible</div>
              </div>
            ))}
          </div>
        </div>
        <div className="border-t border-line px-4 py-3">
          <p className="max-w-4xl text-[14px] leading-relaxed text-ink-2">
            Under <span className="text-ink">{scenLabel}</span> ({basis}), the sustainable fee in Dec {ens.years[last]} ranges from <span className="num text-ink">{eur(view.band.min[last])}</span> to{" "}
            <span className="num text-ink">{eur(view.band.max[last])}</span> across the declared grid.
            {top ? (
              <>
                {" "}
                {top.label} separates the paths most: its levels give medians of {top.levels.length > 4 ? `${eur(Math.min(...top.levels.map((l) => l.median)))} to ${eur(Math.max(...top.levels.map((l) => l.median)))}` : top.levels.map((l) => eur(l.median)).join(" → ")}.
              </>
            ) : null}
            {five ? (
              <>
                {" "}
                A €5 plan is cost-feasible in <span className="num text-emerald">{pct(share(five.feasibleAtEnd, five.total))}</span> of the grid that month
                {ex5 && ex5.clear.length > 0 && ex5.clear.length < ex5.of ? (
                  <>
                    : {ex5.clear.length} of the {ex5.of} declared overhead levels ({ex5.clear.map(eurLevel).join(", ")}) clear €5 in every setting and analogue
                  </>
                ) : null}
                . That is a share of the settings we chose to enumerate, not a probability.
              </>
            ) : null}
          </p>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-4 py-3">
          <span className="text-[10.5px] leading-relaxed text-faint">
            Source: m3_ensemble.json · engine {ens.source.commit ?? "—"} · model {ens.source.model_version} · {ens.design.settings_per_case} settings × {ens.design.analogues} analogues × {ens.design.cases} cases ={" "}
            {ens.design.grid_points_total.toLocaleString("en-US")} grid points · {monthLabel(`${ens.years[0]}-12`)}–{monthLabel(`${ens.years[last]}-12`)} snapshots
          </span>
          <a href={withBase("/lab/#ensemble")} className="group flex items-center gap-2 rounded-sm border border-line-2 px-3 py-2 text-[12px] text-ink transition-colors hover:border-cyan/60 hover:text-cyan">
            Filter every grid dimension in the laboratory <ArrowRight size={13} className="transition-transform group-hover:translate-x-1" />
          </a>
        </div>
      </Panel>
    </div>
  );
}
