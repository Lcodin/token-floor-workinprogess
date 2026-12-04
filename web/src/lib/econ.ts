import type { ScenarioSeries, Scenarios } from "./contract";

/**
 * The single economic identity the browser is allowed to compute (BRAIN.md §3.4).
 * P_sust = (load * C_basket + overhead) / (1 - margin). A feasibility condition, NOT a price forecast.
 * The export script proves this reproduces every engine threshold at default assumptions.
 */
export interface Assumptions {
  load: number; // baskets per subscriber-month (ASSUMED)
  overhead: number; // EUR per subscriber-month (ASSUMED)
  margin: number; // target margin (ASSUMED)
}

export function defaults(s: Scenarios): Assumptions {
  return { load: s.identity.load_baskets_per_subscriber_month, overhead: s.identity.overhead_eur, margin: s.identity.margin };
}

export function sustainable(c: number | null, a: Assumptions): number | null {
  if (c === null || a.margin >= 1) return null;
  return (a.load * c + a.overhead) / (1 - a.margin);
}

export function inferenceCost(c: number | null, a: Assumptions): number | null {
  return c === null ? null : a.load * c;
}

export function feasibleAt(fee: number, c: number | null, cap: number | null, a: Assumptions): boolean | null {
  if (c === null || cap === null) return null;
  const p = sustainable(c, a);
  return p !== null && cap >= a.load && p <= fee + 1e-12;
}

export interface Reach {
  first: number | null; // month index first feasible
  lastInfeasible: number | null;
  spells: Array<[number, number]>; // infeasible spells after first reach (inclusive)
}

/** Feasibility is not monotone (BRAIN §3.11): report first reach, last infeasible month and spells. */
export function reach(series: ScenarioSeries, fee: number, a: Assumptions): Reach {
  let first: number | null = null;
  let lastInfeasible: number | null = null;
  const spells: Array<[number, number]> = [];
  let open: number | null = null;
  const n = series.eur_per_basket.length;
  for (let i = 0; i < n; i++) {
    const ok = feasibleAt(fee, series.eur_per_basket[i], series.capacity_baskets_per_subscriber[i], a) === true;
    if (!ok) lastInfeasible = i;
    if (ok && first === null) first = i;
    if (first !== null && i > first) {
      if (!ok && open === null) open = i;
      if (ok && open !== null) {
        spells.push([open, i - 1]);
        open = null;
      }
    }
  }
  if (open !== null) spells.push([open, n - 1]);
  return { first, lastInfeasible, spells };
}

export function findSeries(s: Scenarios, basis: string, efficiency: string, scenario: string): ScenarioSeries | undefined {
  return s.series.find((x) => x.basis === basis && x.efficiency === efficiency && x.scenario === scenario);
}

export const EFF_ZERO = "No baseline progress (0%/yr)";
export const EFF_30 = "Illustrative baseline 30%/yr";
