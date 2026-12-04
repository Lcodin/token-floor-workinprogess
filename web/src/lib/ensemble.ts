/**
 * Pure helpers over m3_ensemble.json (contract 2.x). Nothing here samples or weights by probability: every figure
 * is a count over the declared grid (setting × electricity analogue), exactly as the bridge enumerates it.
 * Grid points whose trajectories coincide (to €0.001) are drawn once as a distinct trajectory with their summed
 * weight; statistics are always computed over grid points.
 */
import type { M3EnsembleCase, M3FeeKey, M3Measure, M3Setting } from "./contract";
import { monthLabel } from "./format";

export type EnsembleMetric = "sustainable" | "commercial";
export const MEASURE_OF: Record<EnsembleMetric, M3Measure> = { sustainable: "cost_feasible", commercial: "commercial_feasible" };

export interface Filters {
  family: string; // "all" | pricing_regime
  indexation: string; // "all" | anchor_indexation (sticky pricing only)
  resale: string; // "all" | resale_id
  overhead: string; // "all" | String(overhead_multiplier)
}
export const ALL_FILTERS: Filters = { family: "all", indexation: "all", resale: "all", overhead: "all" };

export function activeFilters(f: Filters): number {
  return [f.family, f.indexation, f.resale, f.overhead].filter((x) => x !== "all").length;
}
export function isFiltered(f: Filters): boolean {
  return activeFilters(f) > 0;
}

export function selectSettings(c: M3EnsembleCase, f: Filters): M3Setting[] {
  return c.settings.filter(
    (s) =>
      (f.family === "all" || s.pricing_regime === f.family) &&
      (f.indexation === "all" || s.anchor_indexation === f.indexation) &&
      (f.resale === "all" || s.resale_id === f.resale) &&
      (f.overhead === "all" || String(s.overhead_multiplier) === f.overhead),
  );
}

/** One row per (setting, group of analogues with identical paths): the grid as exported. */
export interface GridRow {
  values: number[]; // per December snapshot
  weight: number; // grid points (analogues) in the group
  setting: M3Setting;
  windows: number[];
}

export function gridRows(settings: M3Setting[], metric: EnsembleMetric): GridRow[] {
  const out: GridRow[] = [];
  for (const s of settings) s.windows.forEach((group, k) => out.push({ values: s[metric][k], weight: group.length, setting: s, windows: group }));
  return out;
}

/** A distinct trajectory: grid points whose December values coincide to €0.001, drawn once with summed weight. */
export interface Trajectory {
  values: number[];
  weight: number;
  isDefault: boolean;
  overheads: number[]; // distinct overhead_eur levels among its grid points
}

export function trajectories(rows: GridRow[], defaultId: string): Trajectory[] {
  const map = new Map<string, Trajectory>();
  for (const r of rows) {
    const key = r.values.map((v) => v.toFixed(3)).join("|");
    let t = map.get(key);
    if (!t) {
      t = { values: r.values, weight: 0, isDefault: false, overheads: [] };
      map.set(key, t);
    }
    t.weight += r.weight;
    if (r.setting.id === defaultId) t.isDefault = true;
    if (!t.overheads.includes(r.setting.overhead_eur)) t.overheads.push(r.setting.overhead_eur);
  }
  return [...map.values()];
}

/** Same rule as m3_bridge._percentile on the expanded (one value per grid point) list. */
export function percentile(sorted: number[], q: number): number | null {
  if (!sorted.length) return null;
  const i = (sorted.length - 1) * q;
  const lo = Math.floor(i);
  const hi = Math.ceil(i);
  return sorted[lo] + (sorted[hi] - sorted[lo]) * (i - lo);
}

export function expandedAt(rows: Array<{ values: number[]; weight: number }>, year: number): number[] {
  const vals: number[] = [];
  for (const p of rows) {
    const v = p.values[year];
    if (v === null || v === undefined) continue;
    for (let k = 0; k < p.weight; k++) vals.push(v);
  }
  return vals.sort((a, b) => a - b);
}

export interface Band {
  min: Array<number | null>;
  p50: Array<number | null>;
  max: Array<number | null>;
}

export function bandOf(rows: Array<{ values: number[]; weight: number }>, nYears: number): Band {
  const b: Band = { min: [], p50: [], max: [] };
  for (let y = 0; y < nYears; y++) {
    const v = expandedAt(rows, y);
    b.min.push(v.length ? v[0] : null);
    b.max.push(v.length ? v[v.length - 1] : null);
    b.p50.push(percentile(v, 0.5));
  }
  return b;
}

export function gridPoints(settings: M3Setting[]): number {
  return settings.reduce((n, s) => n + s.windows.reduce((m, g) => m + g.length, 0), 0);
}

export interface ThresholdCount {
  total: number; // grid points
  feasibleAtEnd: number; // reached and not infeasible in the last month
  reachedOnce: number; // first reached at least once in the horizon
  earliest: string | null; // earliest first-reached month over the selection
}

/** Counts over the engine's monthly threshold histories (full basket required); `end` is the last horizon month. */
export function thresholdCount(settings: M3Setting[], measure: M3Measure, fee: M3FeeKey, end: string): ThresholdCount {
  const r: ThresholdCount = { total: 0, feasibleAtEnd: 0, reachedOnce: 0, earliest: null };
  for (const s of settings) {
    for (const [first, lastInfeasible, n] of s.thresholds[measure][fee] ?? []) {
      r.total += n;
      if (first) {
        r.reachedOnce += n;
        if (lastInfeasible !== end) r.feasibleAtEnd += n;
        if (r.earliest === null || first < r.earliest) r.earliest = first;
      }
    }
  }
  return r;
}

/** The same count split by overhead level, to explain a share from the grid design. */
export function byOverhead(settings: M3Setting[], measure: M3Measure, fee: M3FeeKey, end: string): Array<{ overhead: number; share: number }> {
  const levels = [...new Set(settings.map((s) => s.overhead_eur))].sort((a, b) => a - b);
  return levels.map((o) => {
    const k = thresholdCount(
      settings.filter((s) => s.overhead_eur === o),
      measure,
      fee,
      end,
    );
    return { overhead: o, share: k.total ? k.feasibleAtEnd / k.total : 0 };
  });
}

/** "2 of the 3 declared overhead levels" when every level is all-or-nothing; null otherwise. */
export function overheadExplanation(parts: Array<{ overhead: number; share: number }>): { clear: number[]; of: number } | null {
  if (parts.length < 2 || !parts.every((p) => p.share < 1e-9 || p.share > 1 - 1e-9)) return null;
  return { clear: parts.filter((p) => p.share > 0.5).map((p) => p.overhead), of: parts.length };
}

export interface Separation {
  id: string;
  label: string;
  levels: Array<{ label: string; median: number }>; // ordered by level
  spread: number; // max − min of the per-level medians
}

type Dim = { id: string; label: string; key: (r: GridRow, w: number) => string; name: (k: string, r: GridRow) => string; order: (r: GridRow, w: number) => number };
const DIMS: Dim[] = [
  { id: "overhead", label: "Overhead", key: (r) => String(r.setting.overhead_eur), name: (k) => eurLevel(Number(k)), order: (r) => r.setting.overhead_eur },
  { id: "pricing", label: "Pricing rule", key: (r) => r.setting.pricing_id, name: (k) => PRICING_SHORT[k] ?? k, order: (r) => Object.keys(PRICING_SHORT).indexOf(r.setting.pricing_id) },
  { id: "resale", label: "Resale", key: (r) => r.setting.resale_id, name: (_, r) => resaleLabel(r.setting.resale_id, r.setting), order: (r) => r.setting.resale_discount ?? 9 },
  { id: "analogue", label: "Electricity analogue", key: (_, w) => String(w), name: (k) => k, order: (_, w) => w },
];

/**
 * What separates the paths in one December: for each grid dimension, the median over grid points at each level,
 * and the range of those medians. Computed from the current selection; nothing hard-coded.
 */
export function separation(rows: GridRow[], year: number): Separation[] {
  const out: Separation[] = [];
  for (const d of DIMS) {
    const groups = new Map<string, { vals: number[]; name: string; order: number }>();
    for (const r of rows) {
      for (const w of r.windows) {
        const k = d.key(r, w);
        let g = groups.get(k);
        if (!g) {
          g = { vals: [], name: d.name(k, r), order: d.order(r, w) };
          groups.set(k, g);
        }
        const v = r.values[year];
        if (typeof v === "number" && Number.isFinite(v)) g.vals.push(v); // nulls dropped before any percentile
      }
    }
    for (const [k, g] of groups) if (!g.vals.length) groups.delete(k);
    if (groups.size < 2) continue;
    const levels = [...groups.values()].sort((a, b) => a.order - b.order).map((g) => ({ label: g.name, median: percentile(g.vals.sort((a, b) => a - b), 0.5) as number }));
    const meds = levels.map((l) => l.median);
    out.push({ id: d.id, label: d.label, levels, spread: Math.max(...meds) - Math.min(...meds) });
  }
  return out.sort((a, b) => b.spread - a.spread);
}

/**
 * Grid dimensions that never move the metric in this selection: holding every other dimension fixed, all of its
 * levels give the same trajectory (to €0.001) in every December. This is why distinct trajectories < grid points.
 */
export function inertDimensions(rows: GridRow[]): string[] {
  const keyOf = (r: GridRow, w: number, skip: string) =>
    [skip === "overhead" ? "" : r.setting.overhead_eur, skip === "pricing" ? "" : r.setting.pricing_id, skip === "resale" ? "" : r.setting.resale_id, skip === "analogue" ? "" : w].join("|");
  const out: string[] = [];
  for (const d of DIMS) {
    const levels = new Set<string>();
    const seen = new Map<string, string>();
    let inert = true;
    for (const r of rows) {
      const traj = r.values.map((v) => v.toFixed(3)).join("|");
      for (const w of r.windows) {
        levels.add(d.key(r, w));
        const k = keyOf(r, w, d.id);
        const prev = seen.get(k);
        if (prev === undefined) seen.set(k, traj);
        else if (prev !== traj) inert = false;
      }
      if (!inert) break;
    }
    if (inert && levels.size > 1) out.push(d.id);
  }
  return out;
}

/** First December index at which the series is at or below `fee`. */
export function crossingIndex(values: Array<number | null>, fee: number): number | null {
  for (let i = 0; i < values.length; i++) {
    const v = values[i];
    if (v !== null && v <= fee) return i;
  }
  return null;
}

export const SCENARIO_SHORT: Record<string, string> = { abundance: "Abundance", balanced: "Balanced", scarcity: "Scarcity" };
export const SCENARIO_COLOR: Record<string, string> = { abundance: "#34e0a1", balanced: "#3ee6ff", scarcity: "#ffb547" };
export const TIER_FEES: Record<string, number[]> = { mainstream: [5, 10, 20], premium: [10, 20, 100] };
/**
 * Overhead bundles use one neutral steel-blue ramp (dark → light = low → high overhead). Deliberately none of the
 * fee colours (FEE_COLOR), amber (ASSUMED / adverse), red or emerald, which carry meaning elsewhere.
 */
export const OVERHEAD_RAMP = ["#4f84a3", "#6ea2c0", "#97c6dd", "#c3e0ee"];
export function overheadColor(q: number, n: number): string {
  if (q < 0) return "#aab6c6";
  const i = n <= 1 ? 2 : Math.round((q * (OVERHEAD_RAMP.length - 1)) / (n - 1));
  return OVERHEAD_RAMP[Math.min(OVERHEAD_RAMP.length - 1, i)];
}

export const FAMILY_LABEL: Record<string, string> = { sticky: "Sticky anchor", contestable_low_tier: "Contestable entrant" };
export const INDEXATION_LABEL: Record<string, string> = { nominal_sticky: "Nominal sticky", real_constant: "Real constant", step_reset: "Step reset" };
export const PRICING_SHORT: Record<string, string> = {
  sticky_real: "sticky real",
  sticky_nominal_h2: "sticky nominal 2%",
  sticky_nominal_h3: "sticky nominal 3%",
  sticky_reset_h2: "step reset 2%",
  sticky_reset_h3: "step reset 3%",
  contestable_m20: "entrant +20%",
  contestable_m50: "entrant +50%",
  contestable_m100: "entrant +100%",
};
export function resaleLabel(id: string, s?: M3Setting): string {
  if (id === "market") return "Market resale";
  if (s && s.resale_discount !== null) return `d = ${s.resale_discount}`;
  return id;
}

/** €1, €2.50, €10: whole euros without decimals, otherwise two. */
export function eurLevel(v: number): string {
  return Number.isInteger(v) ? `€${v}` : `€${v.toFixed(2)}`;
}

export function eur(v: number | null | undefined, d = 2): string {
  return v === null || v === undefined || Number.isNaN(v) ? "—" : `€${v.toFixed(d)}`;
}

/** A range of medians: 2 decimals; a non-zero range under €0.01 gets 3 decimals and "(< €0.01)". */
export function eurFine(v: number): string {
  if (!Number.isFinite(v)) return "—";
  const a = Math.abs(v);
  if (a < 1e-9) return "€0.00";
  return a < 0.01 ? `€${v.toFixed(3)} (< €0.01)` : `€${v.toFixed(2)}`;
}

export function share(n: number, total: number): number | null {
  return total > 0 ? n / total : null;
}

/** "Jan 2026", or "not by Dec 2036" with the horizon end taken from the data. */
export function firstLabel(ym: string | null, end: string): string {
  return ym ? monthLabel(ym) : `not by ${monthLabel(end)}`;
}

/** Canvas cannot resolve CSS variables in `font`: read the loaded mono family once per draw. */
export function canvasMono(): string {
  if (typeof window === "undefined") return "monospace";
  const fam = getComputedStyle(document.documentElement).getPropertyValue("--font-geist-mono").trim();
  return fam ? `${fam}, ui-monospace, monospace` : "ui-monospace, monospace";
}
