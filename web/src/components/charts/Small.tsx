"use client";

import { scaleLinear } from "d3-scale";
import { arc as d3arc } from "d3-shape";
import { ReactNode, useRef, useState } from "react";
import { DUR, ease, useInView, useProgress, useSize } from "@/lib/motion";

function useChartClock(replay: unknown = 0, duration: number = DUR.chart) {
  const ref = useRef<HTMLDivElement>(null);
  const seen = useInView(ref, { threshold: 0.3 });
  const p = useProgress(seen, duration, replay);
  const { width } = useSize(ref);
  return { ref, p, width };
}

const stagger = (p: number, i: number, n: number, span = 0.55) => {
  const start = (i / Math.max(1, n)) * (1 - span);
  return ease.outExpo(Math.min(1, Math.max(0, (p - start) / span)));
};

/* ------------------------------------------------------------------------------------ Tornado */
export interface TornadoRow {
  label: string;
  low: number | null; // delta vs reference (e.g. months); null = no data, 0 = no shift (shown via note)
  high: number | null;
  lowLabel: string;
  highLabel: string;
  note?: string;
}

export function Tornado({ rows, unit, replay, domain }: { rows: TornadoRow[]; unit: string; replay?: unknown; domain?: [number, number] }) {
  const { ref, p, width } = useChartClock(replay);
  const [hov, setHov] = useState<number | null>(null);
  // Narrow screens stack each row: label line, full-width bar, then end labels (earlier left, later right).
  const stacked = width > 0 && width < 560;
  const L = stacked ? 0 : 150;
  // Reserve gutters wide enough for the longest end label on each side, so labels are never clipped.
  const CH = 6.3; // px per character at 10px tabular figures (conservative)
  const gL = stacked ? 0 : Math.ceil(Math.max(0, ...rows.filter((r) => r.low !== null && r.low < 0).map((r) => r.lowLabel.length)) * CH) + 8;
  const gR = stacked ? 0 : Math.ceil(Math.max(0, ...rows.map((r) => (r.high !== null && r.high > 0 ? r.highLabel.length : r.note && !r.low && !r.high ? r.note.length : 0))) * CH) + 8;
  const iw = Math.max(50, width - L - 4);
  const ext = domain ?? [Math.min(-1, ...rows.flatMap((r) => [r.low ?? 0, r.high ?? 0])), Math.max(1, ...rows.flatMap((r) => [r.low ?? 0, r.high ?? 0]))];
  const m = Math.max(Math.abs(ext[0]), Math.abs(ext[1]));
  const x = scaleLinear().domain([-m, m]).range([gL, Math.max(gL + 40, iw - gR)]);
  const lh = stacked ? 20 : 0; // label line above the bar in stacked mode
  const bh = stacked ? 20 : 30;
  const rh = bh + lh + (stacked ? 16 : 0); // + end-label line below the bar in stacked mode
  return (
    <div ref={ref} className="w-full">
      {width > 0 && (
        <svg width={width} height={rows.length * rh + 30} role="img" aria-label={`Tornado chart of sensitivity in ${unit}`}>
          <g transform={`translate(${L},8)`}>
            <line x1={x(0)} x2={x(0)} y1={-4} y2={rows.length * rh} stroke="#3ee6ff" strokeOpacity={0.5} />
            {rows.map((r, i) => {
              const k = stagger(p, i, rows.length);
              const y = i * rh;
              const by = y + lh;
              const bar = (v: number | null, color: string, lab: string) => {
                if (v === null || v === 0) return null;
                const x0 = x(0);
                const x1 = x0 + (x(v) - x0) * k;
                return (
                  <g>
                    <rect x={Math.min(x0, x1)} y={by + (stacked ? 4 : 6)} width={Math.abs(x1 - x0)} height={bh - (stacked ? 8 : 12)} fill={color} fillOpacity={hov === i ? 0.95 : 0.7} rx={1} />
                    <text
                      x={stacked ? (v >= 0 ? iw : 1) : v >= 0 ? x1 + 5 : x1 - 5}
                      y={stacked ? by + bh + 8 : by + bh / 2}
                      dy="0.32em"
                      textAnchor={stacked ? (v >= 0 ? "end" : "start") : v >= 0 ? "start" : "end"}
                      className="num fill-ink-2 text-[10px]"
                      // Stacked (narrow) layout: end labels sit away from their bar, so they take its colour.
                      style={{ opacity: k, fill: stacked ? color : undefined }}
                    >
                      {lab}
                    </text>
                  </g>
                );
              };
              return (
                <g key={r.label} onPointerEnter={() => setHov(i)} onPointerLeave={() => setHov(null)}>
                  <rect x={-L} y={y} width={L + iw} height={rh} fill={hov === i ? "rgba(62,230,255,0.04)" : "transparent"} />
                  {stacked ? (
                    <text x={0} y={y + 14} className="fill-ink-2 text-[11px]">
                      {r.label}
                    </text>
                  ) : (
                    <text x={-10} y={y + rh / 2} dy="0.32em" textAnchor="end" className="fill-ink-2 text-[11px]">
                      {r.label}
                    </text>
                  )}
                  {bar(r.low, "#34e0a1", r.lowLabel)}
                  {bar(r.high, "#ffb547", r.highLabel)}
                  {!r.low && !r.high && r.note && (
                    <text x={x(0) + 6} y={by + bh / 2} dy="0.32em" className="num fill-mute text-[10px]">
                      {r.note}
                    </text>
                  )}
                </g>
              );
            })}
            <text x={x(-m)} y={rows.length * rh + 16} className="num fill-mute text-[10px]">
              ← earlier
            </text>
            <text x={x(m)} y={rows.length * rh + 16} textAnchor="end" className="num fill-mute text-[10px]">
              later →
            </text>
            <text x={x(0)} y={rows.length * rh + 16} textAnchor="middle" className="num fill-cyan text-[10px]">
              reference
            </text>
          </g>
        </svg>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------------------------ Heatmap */
export function Heatmap({
  rows,
  cols,
  value,
  format,
  colorFor,
  rowLabel,
  colLabel,
  replay,
  selected,
  onSelect,
}: {
  rows: number[];
  cols: number[];
  value: (r: number, c: number) => number | null;
  format: (v: number) => string;
  colorFor: (v: number) => string;
  rowLabel: (r: number) => string;
  colLabel: (c: number) => string;
  replay?: unknown;
  selected?: [number, number];
  onSelect?: (r: number, c: number) => void;
}) {
  const { ref, p } = useChartClock(replay);
  return (
    <div ref={ref} className="w-full overflow-x-auto">
      <table className="w-full border-separate border-spacing-[3px]">
        <thead>
          <tr>
            <th />
            {cols.map((c) => (
              <th key={c} className="num pb-1 text-center text-[10px] font-normal text-mute">
                {colLabel(c)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, ri) => (
            <tr key={r}>
              <th className="num pr-2 text-right text-[10px] font-normal text-mute">{rowLabel(r)}</th>
              {cols.map((c, ci) => {
                const v = value(r, c);
                const k = stagger(p, ri * cols.length + ci, rows.length * cols.length, 0.4);
                const sel = selected && selected[0] === r && selected[1] === c;
                return (
                  <td key={c} className="p-0">
                    <button
                      onClick={() => onSelect?.(r, c)}
                      className={`num relative h-10 w-full rounded-[2px] text-[11px] transition-[box-shadow,transform] duration-300 hover:z-10 hover:scale-[1.04] ${sel ? "ring-1 ring-cyan shadow-[0_0_18px_rgb(62_230_255/0.35)]" : ""}`}
                      style={{ background: v === null ? "transparent" : colorFor(v), opacity: k, transform: `scale(${0.85 + 0.15 * k})` }}
                      aria-label={`${rowLabel(r)}, ${colLabel(c)}: ${v === null ? "n/a" : format(v)}`}
                    >
                      <span className="text-void mix-blend-normal" style={{ color: "#060910", fontWeight: 600 }}>
                        {v === null ? "—" : format(v)}
                      </span>
                    </button>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/* ------------------------------------------------------------------------------------ Waterfall */
export function Waterfall({
  steps,
  total,
  format,
  replay,
  limits = [],
}: {
  steps: Array<{ label: string; value: number; color: string; note?: string }>;
  total: { label: string; color: string };
  format: (v: number) => string;
  replay?: unknown;
  limits?: Array<{ value: number; label: string }>;
}) {
  const { ref, p, width } = useChartClock(replay);
  const H = 240;
  const sum = steps.reduce((a, s) => a + s.value, 0);
  const max = Math.max(sum, ...limits.map((l) => l.value)) * 1.12;
  const y = scaleLinear().domain([0, max]).range([H - 30, 10]);
  const n = steps.length + 1;
  const bw = Math.max(20, (width - 70) / n - 16);
  let acc = 0;
  return (
    <div ref={ref} className="w-full">
      {width > 0 && (
        <svg width={width} height={H} role="img" aria-label="Waterfall decomposition of the sustainable monthly fee">
          <g transform="translate(10,0)">
            {limits.map((l) => (
              <g key={l.label} style={{ opacity: p }}>
                <line x1={0} x2={width - 60} y1={y(l.value)} y2={y(l.value)} stroke="#6f7f95" strokeDasharray="1 3" />
                <text x={width - 56} y={y(l.value)} dy="0.32em" className="num fill-mute text-[10px]">
                  {l.label}
                </text>
              </g>
            ))}
            {steps.map((s, i) => {
              const k = stagger(p, i, n);
              const y0 = y(acc);
              const y1 = y(acc + s.value * k);
              const x = i * (bw + 16);
              acc += s.value;
              return (
                <g key={s.label}>
                  <rect x={x} y={y1} width={bw} height={Math.max(0, y0 - y1)} fill={s.color} fillOpacity={0.85} rx={1} />
                  {i < steps.length && <line x1={x + bw} x2={x + bw + 16} y1={y(acc)} y2={y(acc)} stroke="#45546a" strokeDasharray="2 2" style={{ opacity: k }} />}
                  <text x={x + bw / 2} y={y1 - 6} textAnchor="middle" className="num fill-ink text-[11px]" style={{ opacity: k }}>
                    +{format(s.value)}
                  </text>
                  <text x={x + bw / 2} y={H - 12} textAnchor="middle" className="fill-ink-2 text-[10px]">
                    {s.label}
                  </text>
                </g>
              );
            })}
            {(() => {
              const k = stagger(p, steps.length, n);
              const x = steps.length * (bw + 16);
              return (
                <g>
                  <rect x={x} y={y(sum * k)} width={bw} height={y(0) - y(sum * k)} fill={total.color} fillOpacity={0.95} rx={1} style={{ filter: "drop-shadow(0 0 10px rgb(62 230 255 / .35))" }} />
                  <text x={x + bw / 2} y={y(sum * k) - 6} textAnchor="middle" className="num fill-cyan text-[12px] font-semibold" style={{ opacity: k }}>
                    {format(sum)}
                  </text>
                  <text x={x + bw / 2} y={H - 12} textAnchor="middle" className="fill-ink text-[10px]">
                    {total.label}
                  </text>
                </g>
              );
            })()}
          </g>
        </svg>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------------------------ Histogram */
export function Histogram({
  bins,
  format,
  color = "#3ee6ff",
  markers = [],
  replay,
  height = 160,
}: {
  bins: Array<{ x0: number; x1: number; count: number }>;
  format: (v: number) => string;
  color?: string;
  markers?: Array<{ value: number; label: string; color: string }>;
  replay?: unknown;
  height?: number;
}) {
  const { ref, p, width } = useChartClock(replay, 1400);
  if (!bins.length) return <div ref={ref} />;
  const x = scaleLinear().domain([bins[0].x0, bins[bins.length - 1].x1]).range([0, Math.max(10, width - 20)]);
  const max = Math.max(...bins.map((b) => b.count));
  const y = scaleLinear().domain([0, max]).range([height - 22, 6]);
  return (
    <div ref={ref} className="w-full">
      {width > 0 && (
        <svg width={width} height={height} role="img" aria-label="Histogram">
          <g transform="translate(10,0)">
            {bins.map((b, i) => {
              const k = stagger(p, i, bins.length, 0.35);
              const h = (y(0) - y(b.count)) * k;
              return <rect key={i} x={x(b.x0) + 0.5} width={Math.max(1, x(b.x1) - x(b.x0) - 1)} y={y(0) - h} height={h} fill={color} fillOpacity={0.55 + 0.4 * (b.count / max)} />;
            })}
            <line x1={0} x2={x.range()[1]} y1={y(0)} y2={y(0)} stroke="#26374f" />
            {markers.map((m) => (
              <g key={m.label} style={{ opacity: p }}>
                <line x1={x(m.value)} x2={x(m.value)} y1={4} y2={y(0)} stroke={m.color} strokeDasharray="2 2" />
                <text x={x(m.value) + 3} y={12} className="num text-[9px]" fill={m.color}>
                  {m.label}
                </text>
              </g>
            ))}
            {x.ticks(6).map((t) => (
              <text key={t} x={x(t)} y={height - 6} textAnchor="middle" className="num fill-mute text-[9px]">
                {format(t)}
              </text>
            ))}
          </g>
        </svg>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------------------------ Donut */
export function Donut({
  parts,
  center,
  size = 150,
  replay,
}: {
  parts: Array<{ label: string; value: number; color: string }>;
  center: ReactNode;
  size?: number;
  replay?: unknown;
}) {
  const { ref, p } = useChartClock(replay, 1500);
  const total = parts.reduce((a, b) => a + b.value, 0) || 1;
  const r = size / 2;
  const arcGen = d3arc<{ a0: number; a1: number }>()
    .innerRadius(r - 12)
    .outerRadius(r - 3)
    .cornerRadius(1)
    .startAngle((d) => d.a0)
    .endAngle((d) => d.a1);
  let a = 0;
  const sweep = Math.PI * 2 * ease.inOutQuart(p);
  return (
    <div ref={ref} className="relative" style={{ width: size, height: size }}>
      <svg width={size} height={size} role="img" aria-label={parts.map((x) => `${x.label} ${x.value}`).join(", ")}>
        <g transform={`translate(${r},${r})`}>
          <circle r={r - 7.5} fill="none" stroke="#1c2a3f" strokeWidth={9} />
          {parts.map((pt) => {
            const a0 = a;
            const a1 = a + (pt.value / total) * Math.PI * 2;
            a = a1;
            const e0 = Math.min(a0, sweep);
            const e1 = Math.min(a1 - 0.03, sweep);
            if (e1 <= e0) return null;
            return <path key={pt.label} d={arcGen({ a0: e0, a1: e1 }) ?? ""} fill={pt.color} />;
          })}
        </g>
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">{center}</div>
    </div>
  );
}

/* ------------------------------------------------------------------------------------ Matrix */
export function Matrix({
  rows,
  cols,
  cell,
  replay,
}: {
  rows: string[];
  cols: string[];
  cell: (r: string, c: string) => { text: string; tone: "ok" | "late" | "never" | "spell"; title?: string };
  replay?: unknown;
}) {
  const { ref, p } = useChartClock(replay);
  const tone = {
    ok: "bg-emerald/15 text-emerald border-emerald/30",
    late: "bg-cyan/10 text-cyan border-cyan/25",
    spell: "bg-amber/10 text-amber border-amber/30",
    never: "hatch-demo text-red/80 border-red/25",
  };
  return (
    <div ref={ref} className="w-full overflow-x-auto">
      <table className="w-full min-w-[520px] border-separate border-spacing-[3px] text-[11px]">
        <thead>
          <tr>
            <th />
            {cols.map((c) => (
              <th key={c} className="num pb-1 text-center font-normal text-ink-2">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, ri) => (
            <tr key={r}>
              <th className="pr-3 text-left font-normal text-ink-2">{r}</th>
              {cols.map((c, ci) => {
                const v = cell(r, c);
                const k = stagger(p, ri * cols.length + ci, rows.length * cols.length, 0.35);
                return (
                  <td key={c} title={v.title} className={`num rounded-[2px] border px-2 py-1.5 text-center ${tone[v.tone]}`} style={{ opacity: k, transform: `translateY(${(1 - k) * 6}px)` }}>
                    {v.text}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
