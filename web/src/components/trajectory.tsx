"use client";

import { scaleLinear } from "d3-scale";
import { useEffect, useMemo, useRef, useState } from "react";
import { TimeChart } from "@/components/charts/TimeChart";
import { eventWindow } from "@/components/sections/MapSection";
import type { Scenarios, ScenarioSeries } from "@/lib/contract";
import { type Assumptions, findSeries, inferenceCost, reach, sustainable } from "@/lib/econ";
import { monthIndexLabel, monthLabel, ymToDate } from "@/lib/format";
import { useInView, usePageVisible, useReducedMotion, useSize } from "@/lib/motion";

export const SCENARIO_GROUPS: Array<{ group: string; items: string[] }> = [
  { group: "Baseline", items: ["No events"] },
  { group: "Hardware cost", items: ["GPU tariff shock", "GPU rental discount 10%", "GPU rental discount 75%"] },
  { group: "Energy prices", items: ["Energy crisis"] },
  { group: "Infrastructure growth", items: ["Grid connection delays", "Semiconductor export restrictions", "Credit tightening (ASSUMED mapping to grid_delay)"] },
  { group: "Technology", items: ["Efficiency breakthrough"] },
  { group: "Demand", items: ["Demand surge"] },
  { group: "Compound", items: ["Combined adverse scenario", "Overlapping supply disruptions (clipping demo)"] },
];

export const FEES = [5, 10, 20, 100];
export const FEE_COLOR: Record<number, string> = { 5: "#34e0a1", 10: "#3ee6ff", 20: "#e8edf4", 100: "#9c8cff" };

export function TrajectoryChart({
  scen,
  series,
  scenarioName,
  regime,
  a,
  envelope,
  height = 360,
  replay,
}: {
  scen: Scenarios;
  series: ScenarioSeries;
  scenarioName: string;
  regime: string;
  a: Assumptions;
  envelope: ScenarioSeries[];
  height?: number;
  replay?: unknown;
}) {
  const x = useMemo(() => scen.months.map(ymToDate), [scen.months]);
  const inf = series.eur_per_basket.map((c) => inferenceCost(c, a));
  const sus = series.eur_per_basket.map((c) => sustainable(c, a));
  const com = series.regime_fee_eur[regime] ?? [];
  const env = envelope.map((s) => s.eur_per_basket.map((c) => sustainable(c, a)));
  const lower = scen.months.map((_, i) => {
    const v = env.map((e) => e[i]).filter((q): q is number => q !== null);
    return v.length ? Math.min(...v) : null;
  });
  const upper = scen.months.map((_, i) => {
    const v = env.map((e) => e[i]).filter((q): q is number => q !== null);
    return v.length ? Math.max(...v) : null;
  });
  const win = eventWindow(scen.events[scenarioName], scen.months);
  const maxY = Math.max(24, ...(sus.filter((v) => v !== null) as number[]), ...(com.filter((v) => v !== null) as number[])) * 1.08;
  const binds = series.capacity_baskets_per_subscriber.map((c) => c !== null && c < a.load);

  return (
    <TimeChart
      ariaLabel={`Conditional monthly price trajectories 2026 to 2036 under ${scenarioName}`}
      x={x}
      height={height}
      replay={replay}
      yDomain={[0, Math.min(maxY, 140)]}
      yFormat={(v) => `€${v.toFixed(0)}`}
      bands={[{ id: "env", label: "Scenario range", lower, upper, color: "#2f6bff", opacity: 0.16 }]}
      series={[
        { id: "com", label: `Commercial · ${regime}`, color: "#e8edf4", values: com, width: 1.4, dash: "5 3", opacity: 0.85, step: true },
        { id: "sus", label: "Sustainable price", color: "#3ee6ff", values: sus, width: 2.2, area: true, glow: true },
        { id: "inf", label: "Inference cost", color: "#34e0a1", values: inf, width: 1.6 },
      ]}
      thresholds={FEES.filter((f) => f < Math.min(maxY, 140)).map((f) => ({ value: f, label: `€${f}`, color: FEE_COLOR[f] }))}
      markers={win ? [{ date: ymToDate(win.start), until: ymToDate(win.end), label: "event (ASSUMED)", color: "#ffb547" }] : []}
      tooltipExtra={(i) => (
        <div className="mt-1.5 border-t border-line pt-1.5 text-[10px] text-mute">
          capacity {series.capacity_baskets_per_subscriber[i]?.toFixed(2) ?? "n/a"} / load {a.load.toFixed(2)}
          {binds[i] && <span className="ml-1 text-red">· binds</span>}
          {series.clipped_months[scen.months[i]] && <div className="text-amber">clipped: {series.clipped_months[scen.months[i]]}</div>}
        </div>
      )}
    />
  );
}

export function ReachTable({ scen, series, a }: { scen: Scenarios; series: ScenarioSeries; a: Assumptions }) {
  return (
    <div className="divide-y divide-line">
      {FEES.map((f) => {
        const r = reach(series, f, a);
        const tone = r.first === null ? "text-red" : r.spells.length ? "text-amber" : r.first === 0 ? "text-emerald" : "text-cyan";
        return (
          <div key={f} className="grid grid-cols-[52px_1fr] items-baseline gap-3 py-2.5">
            <span className="num text-[15px]" style={{ color: FEE_COLOR[f] }}>
              €{f}
            </span>
            <div>
              <div className={`num text-[13px] ${tone}`}>{r.first === null ? "Not reached by Dec 2036" : r.first === 0 ? "Feasible from Jan 2026" : `First reached ${monthIndexLabel(scen.months, r.first)}`}</div>
              {r.first !== null && (
                <div className="num text-[10px] text-mute">
                  {r.spells.length ? `${r.spells.length} infeasible spell${r.spells.length > 1 ? "s" : ""} after: ${r.spells.map(([s, e]) => `${monthLabel(scen.months[s])}–${monthLabel(scen.months[e])}`).join(", ")}` : r.lastInfeasible === null ? "never infeasible in horizon" : `last infeasible ${monthIndexLabel(scen.months, r.lastInfeasible)}`}
                </div>
              )}
            </div>
          </div>
        );
      })}
      <p className="pt-2 text-[10px] leading-relaxed text-mute">Feasibility is not monotone: a tier can become feasible and then fail again. We never say &quot;feasible from&quot; without the spells.</p>
    </div>
  );
}

export function envelopeFor(scen: Scenarios, basis: string, efficiency: string) {
  return scen.series.filter((s) => s.basis === basis && s.efficiency === efficiency);
}

export { findSeries };

/* ------------------------------------------------------------------------------------------ PathField */
/**
 * Canvas renderer for many trajectories (up to a few thousand). Paths appear progressively in batches,
 * accumulate with additive blending into a density field, then quantile lines and the highlighted path fade in.
 */
export function PathField({
  months,
  paths,
  highlight = [],
  quantiles,
  thresholds = [],
  yMax,
  replay,
  synthetic = false,
  color = "62,230,255",
  onProgress,
  height = 340,
}: {
  months: string[];
  paths: Array<Array<number | null>>;
  highlight?: Array<{ values: Array<number | null>; color: string; label: string }>;
  quantiles?: { p10: number[]; p50: number[]; p90: number[] };
  thresholds?: number[];
  yMax: number;
  replay?: unknown;
  synthetic?: boolean;
  color?: string;
  onProgress?: (drawn: number) => void;
  height?: number;
}) {
  const wrap = useRef<HTMLDivElement>(null);
  const cv = useRef<HTMLCanvasElement>(null);
  const { width } = useSize(wrap);
  const seen = useInView(wrap, { threshold: 0.2 });
  const pageVisible = usePageVisible();
  const reduced = useReducedMotion();
  const [done, setDone] = useState(false);
  const M = { t: 14, r: 52, b: 24, l: 44 };

  useEffect(() => {
    const c = cv.current;
    if (!c || !width || !seen) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    c.width = width * dpr;
    c.height = height * dpr;
    const g = c.getContext("2d")!;
    const iw = width - M.l - M.r;
    const ih = height - M.t - M.b;
    const xs = scaleLinear().domain([0, months.length - 1]).range([M.l, M.l + iw]);
    const ys = scaleLinear().domain([0, yMax]).range([M.t + ih, M.t]).clamp(true);
    const n = paths.length;
    const alpha = Math.max(0.025, Math.min(0.5, 6 / Math.sqrt(n) / 1.6));
    const frame = (count: number, qAlpha: number) => {
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      g.clearRect(0, 0, width, height);
      // grid
      g.font = "10px var(--font-geist-mono), monospace";
      g.fillStyle = "#6f7f95";
      g.strokeStyle = "#1c2a3f";
      g.setLineDash([2, 4]);
      for (const t of ys.ticks(5)) {
        g.beginPath();
        g.moveTo(M.l, ys(t));
        g.lineTo(M.l + iw, ys(t));
        g.stroke();
        g.textAlign = "right";
        g.fillText(`€${t}`, M.l - 8, ys(t) + 3);
      }
      g.setLineDash([]);
      g.textAlign = "center";
      for (let i = 0; i < months.length; i += 24) g.fillText(months[i].slice(0, 4), xs(i), M.t + ih + 16);
      for (const th of thresholds) {
        if (th >= yMax) continue;
        g.strokeStyle = FEE_COLOR[th] ?? "#6f7f95";
        g.globalAlpha = 0.6;
        g.setLineDash([1, 3]);
        g.beginPath();
        g.moveTo(M.l, ys(th));
        g.lineTo(M.l + iw, ys(th));
        g.stroke();
        g.setLineDash([]);
        g.globalAlpha = 1;
        g.fillStyle = FEE_COLOR[th] ?? "#6f7f95";
        g.textAlign = "left";
        g.fillText(`€${th}`, M.l + iw + 6, ys(th) + 3);
      }
      // density
      g.globalCompositeOperation = "lighter";
      g.lineWidth = n > 200 ? 0.7 : 1.1;
      g.strokeStyle = `rgba(${color},${alpha})`;
      for (let p = 0; p < count; p++) {
        const vals = paths[p];
        g.beginPath();
        let started = false;
        for (let i = 0; i < vals.length; i++) {
          const v = vals[i];
          if (v === null) {
            started = false;
            continue;
          }
          if (!started) {
            g.moveTo(xs(i), ys(v));
            started = true;
          } else g.lineTo(xs(i), ys(v));
        }
        g.stroke();
      }
      g.globalCompositeOperation = "source-over";
      if (quantiles && qAlpha > 0) {
        g.globalAlpha = qAlpha;
        // band p10-p90
        g.fillStyle = "rgba(47,107,255,0.18)";
        g.beginPath();
        quantiles.p90.forEach((v, i) => (i ? g.lineTo(xs(i), ys(v)) : g.moveTo(xs(i), ys(v))));
        for (let i = quantiles.p10.length - 1; i >= 0; i--) g.lineTo(xs(i), ys(quantiles.p10[i]));
        g.closePath();
        g.fill();
        for (const [k, w, col] of [
          ["p10", 1, "#8fb0ff"],
          ["p90", 1, "#8fb0ff"],
          ["p50", 2.4, "#e8edf4"],
        ] as const) {
          g.strokeStyle = col;
          g.lineWidth = w;
          g.setLineDash(k === "p50" ? [] : [4, 3]);
          g.beginPath();
          quantiles[k].forEach((v, i) => (i ? g.lineTo(xs(i), ys(v)) : g.moveTo(xs(i), ys(v))));
          g.stroke();
        }
        g.setLineDash([]);
        // median threshold crossings
        for (const th of thresholds) {
          const i = quantiles.p50.findIndex((v) => v <= th);
          if (i > 0) {
            g.fillStyle = FEE_COLOR[th];
            g.beginPath();
            g.arc(xs(i), ys(th), 4, 0, Math.PI * 2);
            g.fill();
            g.strokeStyle = FEE_COLOR[th];
            g.beginPath();
            g.arc(xs(i), ys(th), 9, 0, Math.PI * 2);
            g.stroke();
          }
        }
        g.globalAlpha = 1;
      }
      for (const h of highlight) {
        g.globalAlpha = qAlpha || (count === n ? 1 : 0);
        g.strokeStyle = h.color;
        g.lineWidth = 2.4;
        g.shadowColor = h.color;
        g.shadowBlur = 12;
        g.beginPath();
        let st = false;
        h.values.forEach((v, i) => {
          if (v === null) return;
          if (!st) {
            g.moveTo(xs(i), ys(v));
            st = true;
          } else g.lineTo(xs(i), ys(v));
        });
        g.stroke();
        g.shadowBlur = 0;
        g.globalAlpha = 1;
      }
      if (synthetic) {
        g.save();
        g.translate(M.l + iw / 2, M.t + ih / 2);
        g.rotate(-0.18);
        g.font = "600 30px var(--font-geist-mono), monospace";
        g.textAlign = "center";
        g.fillStyle = "rgba(255,92,108,0.16)";
        g.fillText("SYNTHETIC — NOT MODEL OUTPUT", 0, 0);
        g.restore();
      }
    };
    if (reduced || !pageVisible) {
      frame(n, 1);
      onProgress?.(n);
      setDone(true);
      return;
    }
    setDone(false);
    let raf = 0;
    const t0 = performance.now();
    const drawDur = Math.min(3200, 600 + n * 2.2);
    const step = (now: number) => {
      const t = (now - t0) / drawDur;
      const count = Math.min(n, Math.ceil(n * Math.min(1, t) ** 1.4));
      const q = Math.max(0, Math.min(1, (t - 1) / 0.35));
      frame(count, q);
      onProgress?.(count);
      if (t < 1.35) raf = requestAnimationFrame(step);
      else setDone(true);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [width, seen, paths, highlight, quantiles, yMax, replay, synthetic, reduced, height]);

  return (
    <div ref={wrap} className="relative w-full" style={{ height }}>
      <canvas ref={cv} className="absolute inset-0 h-full w-full" role="img" aria-label={`${paths.length} ${synthetic ? "synthetic" : "engine"} price trajectories`} />
      {!done && <div className="pointer-events-none absolute right-14 top-2 h-full w-px animate-pulse bg-cyan/10" />}
    </div>
  );
}
