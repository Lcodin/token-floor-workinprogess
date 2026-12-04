"use client";

import { scaleLinear, scaleLog, scaleUtc } from "d3-scale";
import { area as d3area, curveMonotoneX, curveStepAfter, line as d3line } from "d3-shape";
import { ReactNode, useEffect, useId, useMemo, useRef, useState } from "react";
import { DUR, ease, useInView, useProgress, useReducedMotion, useSize } from "@/lib/motion";

export interface LineSeries {
  id: string;
  label: string;
  color: string;
  values: Array<number | null>; // aligned with `x`
  width?: number;
  dash?: string;
  area?: boolean;
  glow?: boolean;
  step?: boolean;
  opacity?: number;
  format?: (v: number) => string;
  /** Drawn, but omitted from the crosshair and tooltip (e.g. one of many sample paths). */
  quiet?: boolean;
}

export interface Band {
  id: string;
  label: string;
  lower: Array<number | null>;
  upper: Array<number | null>;
  color: string;
  opacity?: number;
  /** Hold each value until the next point (e.g. December snapshots of a step-reset price). */
  step?: boolean;
}

export interface ScatterPoint {
  date: Date;
  value: number;
  color: string;
  r?: number;
  label: string;
  sub?: string;
}

export interface Threshold {
  value: number;
  label: string;
  color?: string;
}

/** A hatched span over the x-axis, e.g. months where no fee is cost-feasible. `to` is exclusive. */
export interface Span {
  from: Date;
  to: Date;
  label: string;
  color?: string;
}

export interface Marker {
  date: Date;
  label: string;
  color?: string;
  until?: Date;
}

interface Props {
  x: Date[];
  series?: LineSeries[];
  bands?: Band[];
  points?: ScatterPoint[];
  thresholds?: Threshold[];
  markers?: Marker[];
  spans?: Span[];
  yDomain?: [number, number];
  yLog?: boolean;
  yTicks?: number[];
  yFormat?: (v: number) => string;
  xDomain?: [Date, Date];
  /** Explicit x tick positions, labelled by their UTC year (e.g. December snapshots: first tick under the first point). */
  xTicks?: Date[];
  height?: number;
  replay?: unknown;
  duration?: number;
  margin?: { t: number; r: number; b: number; l: number };
  tooltipExtra?: (i: number) => ReactNode;
  className?: string;
  ariaLabel: string;
}

/** Tween arrays between data updates so slider changes morph rather than restart. */
function useMorph(target: Array<Array<number | null>>, dur = 520) {
  const reduced = useReducedMotion();
  const [cur, setCur] = useState(target);
  const prev = useRef(target);
  const key = JSON.stringify(target.map((a) => a.length));
  useEffect(() => {
    const from = prev.current;
    const sameShape = from.length === target.length && from.every((a, i) => a.length === target[i].length);
    if (reduced || !sameShape) {
      prev.current = target;
      setCur(target);
      return;
    }
    let raf = 0;
    const t0 = performance.now();
    const step = (now: number) => {
      const t = ease.outCubic(Math.min(1, (now - t0) / dur));
      const next = target.map((arr, i) =>
        arr.map((v, j) => {
          const a = from[i][j];
          if (v === null || a === null) return v;
          return a + (v - a) * t;
        }),
      );
      prev.current = next;
      setCur(next);
      if (t < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [target, key, reduced]);
  return cur;
}

export function TimeChart({
  x,
  series = [],
  bands = [],
  points = [],
  thresholds = [],
  markers = [],
  spans = [],
  yDomain,
  yLog = false,
  yTicks,
  yFormat = (v) => v.toFixed(0),
  xDomain,
  xTicks,
  height = 320,
  replay = 0,
  duration = DUR.chart,
  margin = { t: 16, r: 64, b: 28, l: 44 },
  tooltipExtra,
  className = "",
  ariaLabel,
}: Props) {
  const wrap = useRef<HTMLDivElement>(null);
  const { width } = useSize(wrap);
  const seen = useInView(wrap, { threshold: 0.25 });
  const p = useProgress(seen && width > 0, duration, replay);
  const pBand = ease.outCubic(Math.min(1, Math.max(0, (p - 0.35) / 0.65)));
  const clipId = useId().replace(/:/g, "");
  const [hi, setHi] = useState<number | null>(null);
  const [hp, setHp] = useState<ScatterPoint | null>(null);

  const morphTarget = useMemo(() => [...series.map((s) => s.values), ...bands.flatMap((b) => [b.lower, b.upper])], [series, bands]);
  const morphed = useMorph(morphTarget);

  const iw = Math.max(10, width - margin.l - margin.r);
  const ih = height - margin.t - margin.b;

  const xs = useMemo(() => scaleUtc().domain(xDomain ?? [x[0], x[x.length - 1]]).range([0, iw]), [x, xDomain, iw]);
  const ys = useMemo(() => {
    let dom = yDomain;
    if (!dom) {
      const all = [...series.flatMap((s) => s.values), ...bands.flatMap((b) => [...b.lower, ...b.upper]), ...points.map((q) => q.value), ...thresholds.map((t) => t.value)].filter(
        (v): v is number => v !== null && Number.isFinite(v),
      );
      const lo = Math.min(...all);
      const hiV = Math.max(...all);
      dom = yLog ? [lo * 0.8, hiV * 1.25] : [Math.min(0, lo), hiV * 1.12];
    }
    return (yLog ? scaleLog().domain(dom) : scaleLinear().domain(dom)).range([ih, 0]).clamp(true);
  }, [series, bands, points, thresholds, yDomain, yLog, ih]);

  const ticks = yTicks ?? (ys.ticks as (n: number) => number[])(5);
  const xticks = xTicks ? xTicks.filter((_, i) => width >= 520 || i % 2 === 0) : xs.ticks(width < 520 ? 4 : 8);
  const clipW = iw * ease.inOutQuart(p);
  const headX = clipW;

  const onMove = (e: React.PointerEvent) => {
    const r = (e.currentTarget as SVGElement).getBoundingClientRect();
    const px = e.clientX - r.left - margin.l;
    const py = e.clientY - r.top - margin.t;
    if (points.length && !series.length) {
      let best: ScatterPoint | null = null;
      let bd = 18;
      for (const q of points) {
        const d = Math.hypot(xs(q.date) - px, ys(q.value) - py);
        if (d < bd) {
          bd = d;
          best = q;
        }
      }
      setHp(best);
      return;
    }
    if (!x.length) return;
    const t = xs.invert(px).getTime();
    let best = 0;
    let bd = Infinity;
    for (let i = 0; i < x.length; i++) {
      const d = Math.abs(x[i].getTime() - t);
      if (d < bd) {
        bd = d;
        best = i;
      }
    }
    setHi(px >= 0 && px <= iw ? best : null);
  };

  const sLine = (vals: Array<number | null>, step?: boolean) =>
    d3line<number | null>()
      .defined((v) => v !== null && Number.isFinite(v))
      .x((_, i) => xs(x[i]))
      .y((v) => ys(v as number))
      .curve(step ? curveStepAfter : curveMonotoneX)(vals) ?? "";

  const sArea = (vals: Array<number | null>, step?: boolean) =>
    d3area<number | null>()
      .defined((v) => v !== null && Number.isFinite(v))
      .x((_, i) => xs(x[i]))
      .y0(ih)
      .y1((v) => ys(v as number))
      .curve(step ? curveStepAfter : curveMonotoneX)(vals) ?? "";

  const bandPath = (lo: Array<number | null>, up: Array<number | null>, step?: boolean) => {
    const mid = lo.map((l, i) => (l === null || up[i] === null ? null : ((l as number) + (up[i] as number)) / 2));
    const L = lo.map((l, i) => (l === null || mid[i] === null ? null : (mid[i] as number) - ((mid[i] as number) - l) * pBand));
    const U = up.map((u, i) => (u === null || mid[i] === null ? null : (mid[i] as number) + (u - (mid[i] as number)) * pBand));
    return (
      d3area<number>()
        .defined((_, i) => L[i] !== null && U[i] !== null)
        .x((_, i) => xs(x[i]))
        .y0((_, i) => ys(L[i] as number))
        .y1((_, i) => ys(U[i] as number))
        .curve(step ? curveStepAfter : curveMonotoneX)(L as number[]) ?? ""
    );
  };

  const sv = morphed.slice(0, series.length);
  const bv = morphed.slice(series.length);

  return (
    <div ref={wrap} className={`relative w-full ${className}`} style={{ height }}>
      {width > 0 && (
        <svg width={width} height={height} role="img" aria-label={ariaLabel} onPointerMove={onMove} onPointerLeave={() => (setHi(null), setHp(null))} className="overflow-visible">
          <defs>
            <clipPath id={`c${clipId}`}>
              <rect x={-4} y={-margin.t} width={clipW + 4} height={height} />
            </clipPath>
            {series
              .filter((s) => s.area)
              .map((s) => (
                <linearGradient key={s.id} id={`g${clipId}${s.id}`} x1="0" x2="0" y1="0" y2="1">
                  <stop offset="0%" stopColor={s.color} stopOpacity={0.26} />
                  <stop offset="100%" stopColor={s.color} stopOpacity={0} />
                </linearGradient>
              ))}
            <filter id={`glow${clipId}`} x="-20%" y="-20%" width="140%" height="140%">
              <feGaussianBlur stdDeviation="3" result="b" />
              <feMerge>
                <feMergeNode in="b" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
          </defs>
          <g transform={`translate(${margin.l},${margin.t})`}>
            {/* grid + axes */}
            <g style={{ opacity: Math.min(1, p * 3), transition: "opacity 300ms" }}>
              {ticks.map((t) => (
                <g key={t} transform={`translate(0,${ys(t)})`}>
                  <line x1={0} x2={iw} stroke="#1c2a3f" strokeDasharray="2 4" />
                  <text x={-8} dy="0.32em" textAnchor="end" className="num fill-mute text-[10px]">
                    {yFormat(t)}
                  </text>
                </g>
              ))}
              {xticks.map((t) => (
                <g key={+t} transform={`translate(${xs(t)},${ih})`}>
                  <line y1={0} y2={4} stroke="#26374f" />
                  <text y={16} textAnchor="middle" className="num fill-mute text-[10px]">
                    {t.getUTCFullYear()}
                  </text>
                </g>
              ))}
              <line x1={0} x2={iw} y1={ih} y2={ih} stroke="#26374f" />
            </g>

            {/* hatched spans (e.g. capacity short) */}
            {spans.length > 0 && (
              <defs>
                {spans.map((sp, i) => (
                  <pattern key={i} id={`h${clipId}${i}`} width={7} height={7} patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
                    <rect width={7} height={7} fill={sp.color ?? "#ff5c6c"} fillOpacity={0.05} />
                    <line x1={0} x2={0} y1={0} y2={7} stroke={sp.color ?? "#ff5c6c"} strokeOpacity={0.4} strokeWidth={2} />
                  </pattern>
                ))}
              </defs>
            )}
            {spans.map((sp, i) => {
              const x0 = Math.max(0, xs(sp.from));
              const x1 = Math.min(iw, xs(sp.to));
              if (x1 <= x0) return null;
              const col = sp.color ?? "#ff5c6c";
              return (
                <g key={`sp${i}`} style={{ opacity: Math.min(1, p * 2) }} aria-hidden>
                  <rect x={x0} width={x1 - x0} y={0} height={ih} fill={`url(#h${clipId}${i})`} />
                  <line x1={x0} x2={x0} y1={0} y2={ih} stroke={col} strokeOpacity={0.7} />
                  <line x1={x1} x2={x1} y1={0} y2={ih} stroke={col} strokeOpacity={0.7} />
                  <text x={(x0 + x1) / 2} y={ih - 8} textAnchor="middle" className="font-mono text-[9.5px] uppercase tracking-wider" fill={col} style={{ paintOrder: "stroke", stroke: "#060910", strokeWidth: 3 }}>
                    {x1 - x0 > 230 ? sp.label : sp.label.split(":")[0]}
                  </text>
                </g>
              );
            })}

            {/* event markers (spans) */}
            {markers.map((m, i) => (
              <g key={i} style={{ opacity: pBand }}>
                {m.until && <rect x={xs(m.date)} width={Math.max(1, xs(m.until) - xs(m.date))} y={0} height={ih} fill={m.color ?? "#ffb547"} opacity={0.06} />}
                <line x1={xs(m.date)} x2={xs(m.date)} y1={0} y2={ih} stroke={m.color ?? "#ffb547"} strokeOpacity={0.5} strokeDasharray="3 3" />
                <text x={xs(m.date) + 4} y={10} className="fill-ink-2 font-mono text-[9px] uppercase tracking-wider">
                  {m.label}
                </text>
              </g>
            ))}

            {/* thresholds */}
            {thresholds.map((t) => {
              const yy = ys(t.value);
              if (yy <= 0 || yy >= ih) return null;
              return (
                <g key={t.label} style={{ opacity: Math.min(1, p * 2) }}>
                  <line x1={0} x2={iw} y1={yy} y2={yy} stroke={t.color ?? "#6f7f95"} strokeOpacity={0.55} strokeDasharray="1 3" />
                  <text x={iw + 6} y={yy} dy="0.32em" className="num text-[10px]" fill={t.color ?? "#6f7f95"}>
                    {t.label}
                  </text>
                </g>
              );
            })}

            <g clipPath={`url(#c${clipId})`}>
              {bands.map((b, i) => (
                <path key={b.id} d={bandPath(bv[i * 2] ?? b.lower, bv[i * 2 + 1] ?? b.upper, b.step)} fill={b.color} opacity={(b.opacity ?? 0.14) * pBand} />
              ))}
              {series.map((s, i) =>
                s.area ? <path key={`a${s.id}`} d={sArea(sv[i] ?? s.values, s.step)} fill={`url(#g${clipId}${s.id})`} style={{ opacity: pBand }} /> : null,
              )}
              {series.map((s, i) => (
                <path
                  key={s.id}
                  d={sLine(sv[i] ?? s.values, s.step)}
                  fill="none"
                  stroke={s.color}
                  strokeWidth={s.width ?? 1.6}
                  strokeDasharray={s.dash}
                  strokeOpacity={s.opacity ?? 1}
                  filter={s.glow ? `url(#glow${clipId})` : undefined}
                  strokeLinejoin="round"
                />
              ))}
            </g>

            {/* pen head */}
            {p > 0 && p < 1 && <line x1={headX} x2={headX} y1={0} y2={ih} stroke="#3ee6ff" strokeOpacity={0.35} />}

            {/* scatter points */}
            {points.map((q, i) => {
              const px = xs(q.date);
              const shown = px <= clipW + 1;
              return (
                <g key={i} transform={`translate(${px},${ys(q.value)})`} style={{ opacity: shown ? 1 : 0, transition: "opacity 400ms" }}>
                  <circle r={(q.r ?? 3.5) * (shown ? 1 : 0.2)} fill={q.color} fillOpacity={0.9} style={{ transition: "r 500ms cubic-bezier(.34,1.56,.64,1)" }} />
                  <circle r={(q.r ?? 3.5) + 3} fill="none" stroke={q.color} strokeOpacity={hp === q ? 0.9 : 0.2} />
                </g>
              );
            })}

            {/* crosshair */}
            {hi !== null && (
              <g pointerEvents="none">
                <line x1={xs(x[hi])} x2={xs(x[hi])} y1={0} y2={ih} stroke="#e8edf4" strokeOpacity={0.25} />
                {series.map((s, i) => {
                  const v = (sv[i] ?? s.values)[hi];
                  return s.quiet || v === null || v === undefined ? null : <circle key={s.id} cx={xs(x[hi])} cy={ys(v)} r={3.5} fill="#060910" stroke={s.color} strokeWidth={1.5} />;
                })}
              </g>
            )}
          </g>
        </svg>
      )}

      {hi !== null && series.length > 0 && (
        <div
          className="pointer-events-none absolute z-10 min-w-[180px] rounded-sm border border-line-2 bg-void/92 px-3 py-2 shadow-xl backdrop-blur-md"
          style={{ left: Math.min(margin.l + xs(x[hi]) + 14, width - 200), top: margin.t + 4 }}
        >
          <div className="num mb-1.5 text-[10px] uppercase tracking-[0.12em] text-mute">
            {x[hi].toLocaleDateString("en-GB", { month: "short", year: "numeric", timeZone: "UTC" })}
          </div>
          {series.map((s, i) => {
            const v = (sv[i] ?? s.values)[hi];
            if (s.quiet) return null;
            return (
              <div key={s.id} className="flex items-center justify-between gap-4 text-[11px]">
                <span className="flex items-center gap-1.5 text-ink-2">
                  <span className="h-[2px] w-3" style={{ background: s.color }} />
                  {s.label}
                </span>
                <span className="num text-ink">{v === null || v === undefined ? "n/a" : (s.format ?? yFormat)(v)}</span>
              </div>
            );
          })}
          {tooltipExtra?.(hi)}
        </div>
      )}
      {hp && (
        <div
          className="pointer-events-none absolute z-10 rounded-sm border border-line-2 bg-void/92 px-3 py-2 shadow-xl backdrop-blur-md"
          style={{ left: Math.min(margin.l + xs(hp.date) + 12, width - 200), top: margin.t + ys(hp.value) - 10 }}
        >
          <div className="text-[12px] text-ink">{hp.label}</div>
          {hp.sub && <div className="num mt-0.5 text-[10px] text-mute">{hp.sub}</div>}
        </div>
      )}
    </div>
  );
}
