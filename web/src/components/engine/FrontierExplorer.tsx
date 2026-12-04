"use client";

import { RotateCcw } from "lucide-react";
import { motion } from "motion/react";
import { useEffect, useMemo, useRef, useState } from "react";
import { AnimatedNumber, Badge, Disclosure, Panel, Segmented } from "@/components/ui";
import type { Engine, EnginePoints, FrontierDimension, FrontierRow } from "@/lib/contract";
import { ready, useDataset } from "@/lib/data";
import { monthLabel } from "@/lib/format";
import { useInView, useReducedMotion, useSize } from "@/lib/motion";
import { BASIS_OPTIONS, MobileFold, SCENARIO_SHORT, SourceLine, scenarioOptions, share } from "./common";

export const NOT_PROBABILITY = "share of the swept space, uniform design measure; not a probability";
export const REPLAY_LABEL = "deterministic Sobol sweep order, not random draws; share of the swept space, not a probability";
const REPLAY_MS = 5200;

/** The sweep points of one set for the replay: coordinates in engine order and the 0/1 string for the deadline. */
interface Replay {
  pts: EnginePoints;
  xi: number;
  yi: number;
  bits: string;
  nFeasible: number;
}

const DIM: Record<string, { label: string; fmt: (v: number) => string }> = {
  overhead_eur: { label: "Overhead", fmt: (v) => `€${v.toFixed(2)}` },
  resale_discount: { label: "Resale discount", fmt: (v) => `${(v * 100).toFixed(1)}%` },
  contestable_markup: { label: "Entrant markup", fmt: (v) => `${(v * 100).toFixed(0)}%` },
  capital_rate_real: { label: "Real capital rate", fmt: (v) => `${(v * 100).toFixed(1)}%` },
  energy_multiplier: { label: "Electricity × anchor", fmt: (v) => `×${v.toFixed(2)}` },
  workload_scale: { label: "Workload × basket", fmt: (v) => `×${v.toFixed(2)}` },
};
const dimLabel = (id: string) => DIM[id]?.label ?? id;
const dimFmt = (id: string, v: number | null | undefined) => (v === null || v === undefined ? "—" : (DIM[id]?.fmt ?? ((x: number) => x.toPrecision(3)))(v));

const MEASURES = [
  { value: "cost_feasible" as const, label: "Cost-feasible", hint: "capacity ≥ basket and sustainable fee ≤ plan" },
  { value: "commercial_feasible" as const, label: "Posted ≤ plan", hint: "posted (real) ≤ plan with the full basket served" },
];

export function FrontierExplorer({ e }: { e: Engine }) {
  const f = e.frontier;
  const [scen, setScen] = useState("balanced");
  const [basis, setBasis] = useState<"Owned" | "Rental">("Owned");
  const [measure, setMeasure] = useState<"cost_feasible" | "commercial_feasible">("cost_feasible");
  const [fee, setFee] = useState(5);
  const [deadline, setDeadline] = useState(f.design.deadlines[f.design.deadlines.length - 1]);
  const pick = (s: string, b: string, m: string, fe: number, dl: string) =>
    f.rows.find((r) => r.scenario_id === s && r.basis === b && r.measure === m && r.fee_eur === fe && r.deadline === dl) ?? null;
  const row = pick(scen, basis, measure, fee, deadline);
  const [pairKey, setPairKey] = useState<string>("");
  const pairs = row?.pairs ?? [];
  const pair = pairs.find((p) => `${p.x}|${p.y}` === pairKey) ?? pairs[0] ?? null;
  useEffect(() => {
    if (pairs.length && !pairs.some((p) => `${p.x}|${p.y}` === pairKey)) setPairKey(`${pairs[0].x}|${pairs[0].y}`);
  }, [pairs, pairKey]);
  const dims = useMemo(() => Object.fromEntries(f.design.dimensions.map((d) => [d.id, d])), [f]);
  // point-level replay: engine_points.json (~120 KB) is fetched only when the section nears the viewport
  const root = useRef<HTMLDivElement>(null);
  const near = useInView(root, { threshold: 0, margin: "600px" });
  const ptsState = useDataset("engine_points", near);
  const pts = ready(ptsState);
  const set = pts?.sets.find((s) => s.scenario_id === scen && s.basis === basis && s.measure === measure && s.fee_eur === fee) ?? null;
  const replay: Replay | null =
    pts && set && pair && set.feasible[deadline] !== undefined && pts.dimensions.includes(pair.x) && pts.dimensions.includes(pair.y)
      ? { pts, xi: pts.dimensions.indexOf(pair.x), yi: pts.dimensions.indexOf(pair.y), bits: set.feasible[deadline], nFeasible: set.n_feasible[deadline] }
      : null;
  const pointsNote = ptsState.status === "missing" ? `Point replay unavailable (${ptsState.error}); slice summary only.` : null;

  return (
    <div ref={root} className="space-y-3">
      <Panel
        ticks
        title={`Frontier explorer · ${f.design.n_points.toLocaleString("en-US")} Sobol points per set · ${f.design.tier_id} basket`}
        meta={
          <>
            <Badge kind="CONDITIONAL" />
            <Badge kind="ASSUMED" />
          </>
        }
      >
        <div className="flex flex-wrap items-center gap-2 border-b border-line px-4 py-3">
          <Segmented label="Frontier scenario" size="sm" options={scenarioOptions(e)} value={scen} onChange={setScen} />
          <Segmented label="Frontier cost basis" size="sm" options={BASIS_OPTIONS} value={basis} onChange={setBasis} />
          <Segmented label="Frontier measure" size="sm" options={MEASURES} value={measure} onChange={setMeasure} />
          <Segmented
            label="Frontier plan"
            size="sm"
            options={f.design.thresholds_eur.map((t) => ({ value: String(t), label: `€${t}` }))}
            value={String(fee)}
            onChange={(v) => setFee(Number(v))}
          />
          <Segmented label="Frontier deadline" size="sm" options={f.design.deadlines.map((d) => ({ value: d, label: `by ${monthLabel(d)}` }))} value={deadline} onChange={setDeadline} />
        </div>
        <div className="grid gap-0 lg:grid-cols-[340px_1fr]">
          <div className="space-y-5 border-b border-line p-4 lg:border-b-0 lg:border-r">
            <div>
              <div className="eyebrow mb-2 text-[10px]!">Share of the swept space that reached the plan by {monthLabel(deadline)}</div>
              <div className="text-[clamp(2.2rem,3.6vw,3rem)] leading-none text-emerald">
                <AnimatedNumber value={row ? row.share * 100 : null} format={(v) => `${v.toFixed(v < 1 ? 2 : 1)}%`} />
              </div>
              <div className="num mt-1.5 text-[11px] text-ink-2">
                {row ? `${row.n_feasible.toLocaleString("en-US")} of ${row.n_points.toLocaleString("en-US")} points` : "—"}
                {row && row.unknown_months > 0 ? ` · ${row.unknown_months} with unknown months` : ""}
              </div>
              <div className="mt-2 inline-block rounded-sm border border-amber/40 px-1.5 py-[2px] font-mono text-[10px] uppercase tracking-[0.1em] text-amber">Not a probability</div>
              <p className="mt-1.5 text-[11px] leading-snug text-mute">{NOT_PROBABILITY}.</p>
            </div>
            <DeadlineBars e={e} rowFor={(dl) => pick(scen, basis, measure, fee, dl)} current={deadline} onPick={setDeadline} />
            <MobileFold title="All scenarios · same plan and deadline">
              <Overview e={e} measure={measure} fee={fee} deadline={deadline} scen={scen} basis={basis} onPick={(s, b) => (setScen(s), setBasis(b as "Owned" | "Rental"))} />
            </MobileFold>
          </div>
          <div className="p-4">
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <label htmlFor="frontier-pair" className="eyebrow text-[10px]!">
                Input pair
              </label>
              <select
                id="frontier-pair"
                value={pair ? `${pair.x}|${pair.y}` : ""}
                onChange={(ev) => setPairKey(ev.target.value)}
                className="rounded-sm border border-line-2 bg-void px-2 py-1 font-mono text-[11px] text-ink focus:border-cyan focus:outline-none"
              >
                {pairs.map((p) => (
                  <option key={`${p.x}|${p.y}`} value={`${p.x}|${p.y}`}>
                    {dimLabel(p.x)} × {dimLabel(p.y)}
                  </option>
                ))}
              </select>
              <span className="hidden text-[11px] text-mute sm:inline">{pairs.length} pairs of active inputs</span>
            </div>
            {row && pair ? (
              <FrontierTable row={row} x={dims[pair.x]} y={dims[pair.y]} bins={pair.bins} replay={replay} deadline={deadline} pointsNote={pointsNote} />
            ) : (
              <div className="flex h-60 items-center justify-center text-[12px] text-mute">—</div>
            )}
<MobileFold title="How to read the frontier table">
            <p className="mt-2 text-[11px] leading-snug text-mute">
              Each small dot is one of the {f.design.n_points.toLocaleString("en-US")} sweep points, drawn at its exported coordinates in the engine&apos;s own Sobol order (deterministic, not random draws): filled if it
              reached the plan by the deadline, hollow if not. It is a projection: the other swept inputs differ from dot to dot, so filled and hollow dots can sit side by side. The x input&apos;s range is
              also cut into {f.design.bins_per_pair} equal slices; each column&apos;s tint and n/N count give the slice&apos;s points that reached the plan, and the optional whisker spans their lowest to highest y (a
              range, not a feasible region). Ringed dots are boundary points (bisection between a feasible and an infeasible sweep point, {f.design.bisection_steps} steps).
            </p>
</MobileFold>
          </div>
        </div>
        {row && (
          <>
            <div className="hidden sm:block">
              <BoxText row={row} dims={dims} />
            </div>
            <div className="border-t border-line px-4 sm:hidden">
              <Disclosure title={<span className="eyebrow text-[10px]!">Minimal box of the points that reached the plan</span>}>
                <BoxText row={row} dims={dims} />
              </Disclosure>
            </div>
          </>
        )}
      </Panel>
      {row && <p className="max-w-4xl text-[14px] leading-relaxed text-ink">{takeaway(e, row, dims, (dl) => pick(scen, basis, measure, fee, dl))}</p>}
<MobileFold title="Sweep design">
      <p className="max-w-4xl text-[12px] leading-relaxed text-mute">
        Sweep design: {f.design.sequence}; pricing {f.design.pricing_regime}; electricity {f.design.electricity}. Six continuous ASSUMED inputs are swept uniformly over declared ranges; &quot;reached by&quot; means the first
        witnessed crossing is at or before the deadline (at least once), not that the plan stays feasible in every later month. Scenario discovery, never forecasting.
      </p>
</MobileFold>
      <SourceLine e={e} dataset="frontier_sweep.json" extra={`; shares, bin counts and box ranges checked by the bridge`} />
      {pts && (
        <MobileFold title="Point replay source">
        <p className="-mt-2 font-mono text-[10.5px] leading-relaxed text-mute">
          Points: engine_points.json ← {pts.source.datasets.join(" + ")}, quant contract {pts.contract_version}; {pts.source.integrity_checks} bridge checks: every set&apos;s count per deadline equals frontier_sweep
          n_feasible, and each slice&apos;s counts and feasible y range recomputed from these coordinates equal the slice summary. {pts.note}
        </p>
        </MobileFold>
      )}
    </div>
  );
}

function DeadlineBars({ e, rowFor, current, onPick }: { e: Engine; rowFor: (dl: string) => FrontierRow | null; current: string; onPick: (dl: string) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  const seen = useInView(ref, { threshold: 0.3 });
  const reduced = useReducedMotion();
  return (
    <div ref={ref}>
      <div className="eyebrow mb-2 text-[10px]!">By deadline</div>
      <div className="space-y-1.5">
        {e.frontier.design.deadlines.map((dl, i) => {
          const r = rowFor(dl);
          return (
            <button key={dl} type="button" onClick={() => onPick(dl)} className={`grid w-full grid-cols-[78px_1fr_54px] items-center gap-2 text-left ${dl === current ? "text-ink" : "text-ink-2 hover:text-ink"}`}>
              <span className="font-mono text-[10.5px]">{monthLabel(dl)}</span>
              <span className="h-2 overflow-hidden rounded-[1px] bg-void ring-1 ring-line">
                <motion.span
                  className="block h-full bg-emerald"
                  style={{ opacity: dl === current ? 0.95 : 0.5 }}
                  initial={{ width: reduced ? `${(r?.share ?? 0) * 100}%` : "0%" }}
                  animate={seen ? { width: `${(r?.share ?? 0) * 100}%` } : {}}
                  transition={{ duration: reduced ? 0 : 1, delay: reduced ? 0 : 0.1 + i * 0.1, ease: [0.16, 1, 0.3, 1] }}
                />
              </span>
              <span className="num text-right text-[11px]">{r ? share(r.share) : "—"}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}

function Overview({ e, measure, fee, deadline, scen, basis, onPick }: { e: Engine; measure: string; fee: number; deadline: string; scen: string; basis: string; onPick: (s: string, b: string) => void }) {
  const bases = ["Owned", "Rental"];
  return (
    <div>
      <div className="eyebrow mb-2 text-[10px]!">All scenarios · same plan and deadline</div>
      <table className="w-full border-separate border-spacing-1 text-[11px]">
        <thead>
          <tr>
            <th />
            {bases.map((b) => (
              <th key={b} className="text-left font-mono text-[9.5px] font-normal uppercase tracking-[0.1em] text-mute">
                {b}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {e.scenarios.map((s) => (
            <tr key={s.id}>
              <td className="pr-1 text-ink-2">{SCENARIO_SHORT[s.id] ?? s.id}</td>
              {bases.map((b) => {
                const r = e.frontier.rows.find((x) => x.scenario_id === s.id && x.basis === b && x.measure === measure && x.fee_eur === fee && x.deadline === deadline);
                const on = s.id === scen && b === basis;
                return (
                  <td key={b}>
                    <button
                      type="button"
                      onClick={() => onPick(s.id, b)}
                      aria-pressed={on}
                      className={`num w-full rounded-[2px] px-1.5 py-1 text-left transition-colors ${on ? "ring-1 ring-emerald" : "hover:ring-1 hover:ring-line-2"}`}
                      style={{ background: r ? `rgba(52,224,161,${0.06 + 0.32 * r.share})` : undefined }}
                    >
                      {r ? share(r.share) : "—"}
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

function FrontierTable({
  row,
  x,
  y,
  bins,
  replay,
  deadline,
  pointsNote,
}: {
  row: FrontierRow;
  x: FrontierDimension;
  y: FrontierDimension;
  bins: Array<[number, number, number | null, number | null]>;
  replay: Replay | null;
  deadline: string;
  pointsNote: string | null;
}) {
  const wrap = useRef<HTMLDivElement>(null);
  const { width } = useSize(wrap);
  const seen = useInView(wrap, { threshold: 0.25 });
  const visible = useInView(wrap, { once: false, threshold: 0.15 });
  const reduced = useReducedMotion();
  const [hov, setHov] = useState<number | null>(null);
  const [hovPt, setHovPt] = useState<number | null>(null);
  const [whiskers, setWhiskers] = useState(false);
  const showWhiskers = whiskers || !replay;
  const W = Math.max(280, width);
  const narrow = W < 520;
  const H = Math.round(Math.min(380, Math.max(narrow ? 236 : 260, W * 0.52)));
  // below 520 px the y title sits above the plot (horizontal), so the left margin only holds tick labels
  const m = narrow ? { l: 46, r: 10, t: 40, b: 38 } : { l: 62, r: 14, t: 24, b: 38 };
  const iw = W - m.l - m.r;
  const ih = H - m.t - m.b;
  const sx = (v: number) => m.l + ((v - x.low) / (x.high - x.low)) * iw;
  const sy = (v: number) => m.t + ih - ((v - y.low) / (y.high - y.low)) * ih;
  const n = bins.length;
  const colW = iw / n;
  const ticks = (d: FrontierDimension) => [d.low, (d.low + d.high) / 2, d.high];
  const key = `${row.scenario_id}${row.basis}${row.measure}${row.fee_eur}${row.deadline}${x.id}${y.id}`;
  const bp = hov !== null ? row.boundary[hov] : null;

  // ---- replay: the sweep points appear in the engine's order; a deadline change only recolours them
  const N = replay?.pts.points.length ?? 0;
  const replayKey = replay ? `${row.scenario_id}${row.basis}${row.measure}${row.fee_eur}${x.id}${y.id}` : "";
  const [shown, setShown] = useState(0);
  const [nonce, setNonce] = useState(0);
  const elapsed = useRef(0);
  useEffect(() => {
    elapsed.current = reduced ? REPLAY_MS : 0;
    setShown(reduced ? N : 0);
  }, [replayKey, nonce, reduced, N]);
  useEffect(() => {
    // runs only while the plot is on screen; never under reduced motion; never loops
    if (!replayKey || reduced || !visible || elapsed.current >= REPLAY_MS) return;
    let raf = 0;
    let last = performance.now();
    const tick = (now: number) => {
      elapsed.current = Math.min(REPLAY_MS, elapsed.current + (now - last));
      last = now;
      const t = elapsed.current / REPLAY_MS;
      setShown(t >= 1 ? N : Math.floor(N * Math.pow(t, 1.8)));
      if (t < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [replayKey, nonce, reduced, visible, N]);
  const dots = useMemo(() => {
    if (!replay || width <= 0) return [];
    const r = narrow ? 1.7 : 2.2;
    return replay.pts.points.map((p, i) =>
      replay.bits[i] === "1" ? (
        <circle key={i} data-i={i} data-ok="1" cx={sx(p[replay.xi])} cy={sy(p[replay.yi])} r={r} fill="#34e0a1" fillOpacity={0.85} />
      ) : (
        <circle key={i} data-i={i} data-ok="0" cx={sx(p[replay.xi])} cy={sy(p[replay.yi])} r={r - 0.3} fill="none" stroke="#7d8da6" strokeOpacity={0.75} strokeWidth={0.9} />
      ),
    );
    // sx / sy depend only on the values below
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [replay?.pts, replay?.bits, replay?.xi, replay?.yi, width, H, narrow, x, y]);
  const reached = useMemo(() => {
    if (!replay) return 0;
    let c = 0;
    for (let i = 0; i < shown && i < replay.bits.length; i++) if (replay.bits[i] === "1") c++;
    return c;
  }, [replay, shown]);
  const done = !!replay && shown >= N;
  const matches = done && reached === row.n_feasible && reached === replay!.nFeasible;
  const last = replay && shown > 0 && shown < N ? replay.pts.points[shown - 1] : null;
  const onMove = (ev: React.PointerEvent<SVGSVGElement>) => {
    if (!replay || !done) return;
    const box = ev.currentTarget.getBoundingClientRect();
    const px = ev.clientX - box.left;
    const py = ev.clientY - box.top;
    let best = -1;
    let bd = 64; // within 8 px
    replay.pts.points.forEach((p, i) => {
      const d = (sx(p[replay.xi]) - px) ** 2 + (sy(p[replay.yi]) - py) ** 2;
      if (d < bd) (bd = d), (best = i);
    });
    setHovPt(best >= 0 ? best : null);
  };
  const hp = replay && hovPt !== null ? replay.pts.points[hovPt] : null;
  const tint = replay ? 0.07 : 0.22;

  return (
    <div ref={wrap} className="relative">
      {replay && (
        <div className="mb-2 flex flex-wrap items-center gap-x-3 gap-y-1.5">
          <div className="num text-[12px] text-ink" aria-live="off">
            <span className="text-emerald">{reached.toLocaleString("en-US")}</span> reached<span className="hidden sm:inline"> the plan by {monthLabel(deadline)}</span> ·{" "}
            <span className="text-ink-2">
              {shown.toLocaleString("en-US")}/{N.toLocaleString("en-US")}<span className="hidden sm:inline"> points</span> replayed
            </span>
            {done && (
              <span className={matches ? "text-emerald" : "text-amber"}>
                {" "}
                = {share(reached / N)} {matches ? "· equals the export" : `· export says ${row.n_feasible}`}
              </span>
            )}
          </div>
          <div className="ml-auto flex items-center gap-1.5">
            <button
              type="button"
              aria-pressed={whiskers}
              onClick={() => setWhiskers((w) => !w)}
              className={`rounded-sm border px-2 py-0.5 font-mono text-[10.5px] ${whiskers ? "border-emerald/60 text-emerald" : "border-line-2 text-ink-2 hover:text-ink"}`}
            >
              Slice whiskers
            </button>
            <button
              type="button"
              onClick={() => setNonce((k) => k + 1)}
              disabled={reduced}
              title={reduced ? "Reduced motion: the final state is shown" : "Replay the sweep in the engine's order"}
              className="flex items-center gap-1 rounded-sm border border-line-2 px-2 py-0.5 font-mono text-[10.5px] text-ink-2 hover:text-ink disabled:opacity-40"
            >
              <RotateCcw size={11} aria-hidden /> Replay
            </button>
          </div>
          <p className="w-full text-[10.5px] leading-snug text-mute">{replay.pts.label}</p>
        </div>
      )}
      {width > 0 && (
        <svg
          width={W}
          height={H}
          className="block"
          role="img"
          aria-label={`Sweep points and frontier table of ${dimLabel(x.id)} against ${dimLabel(y.id)}${replay ? `: ${replay.nFeasible} of ${N} points reached the plan by ${monthLabel(deadline)}` : ""}`}
          onPointerMove={onMove}
          onPointerLeave={() => setHovPt(null)}
        >
          {bins.map(([np, nf, y0, y1], i) => {
            const frac = np > 0 ? nf / np : 0;
            const cx = m.l + (i + 0.5) * colW;
            const cap = Math.min(10, colW * 0.3);
            const op = 0.3 + 0.7 * frac;
            const sparse = nf <= 2;
            return (
              <g key={i}>
                <motion.rect
                  key={`${key}-c${i}`}
                  x={m.l + i * colW + 1}
                  y={m.t}
                  width={colW - 2}
                  height={ih}
                  fill="#34e0a1"
                  initial={{ opacity: reduced ? 0.03 + tint * frac : 0 }}
                  animate={seen ? { opacity: 0.03 + tint * frac } : {}}
                  transition={{ duration: reduced ? 0 : 0.6, delay: reduced ? 0 : i * 0.05 }}
                >
                  <title>{`${dimLabel(x.id)} ${dimFmt(x.id, x.low + (i * (x.high - x.low)) / n)}–${dimFmt(x.id, x.low + ((i + 1) * (x.high - x.low)) / n)}: ${nf} of ${np} sweep points reached the plan (${share(frac)}); their ${dimLabel(y.id)} ranges ${dimFmt(y.id, y0)}–${dimFmt(y.id, y1)}`}</title>
                </motion.rect>
                {(!narrow || i % 2 === 0) && (
                  <text x={cx} y={m.t - 7} textAnchor="middle" className="num fill-ink-2 text-[9.5px]">
                    {nf}/{np}
                  </text>
                )}
                {showWhiskers && y0 !== null && y1 !== null && (
                  <motion.g
                    key={`${key}-w${i}`}
                    stroke={replay ? "#e8edf4" : "#34e0a1"}
                    strokeWidth={1.6}
                    strokeLinecap="round"
                    initial={{ opacity: reduced ? op : 0 }}
                    animate={seen ? { opacity: replay ? 0.25 + 0.5 * frac : op } : {}}
                    transition={{ duration: reduced ? 0 : 0.7, delay: reduced || replay ? 0 : 0.25 + i * 0.06 }}
                    style={{ pointerEvents: "none" }}
                  >
                    {/* whisker with end caps; with 2 or fewer points only the endpoint ticks are drawn */}
                    {!sparse && <line x1={cx} x2={cx} y1={sy(y1)} y2={sy(y0)} />}
                    <line x1={cx - cap} x2={cx + cap} y1={sy(y1)} y2={sy(y1)} />
                    {sy(y0) - sy(y1) > 0.5 && <line x1={cx - cap} x2={cx + cap} y1={sy(y0)} y2={sy(y0)} />}
                  </motion.g>
                )}
              </g>
            );
          })}
          {/* sweep points, in engine order */}
          {replay && <g style={{ pointerEvents: "none" }}>{dots.slice(0, shown)}</g>}
          {last && replay && <circle cx={sx(last[replay.xi])} cy={sy(last[replay.yi])} r={5} fill="none" stroke="#3ee6ff" strokeWidth={1.2} style={{ pointerEvents: "none" }} />}
          {hp && replay && <circle cx={sx(hp[replay.xi])} cy={sy(hp[replay.yi])} r={5} fill="none" stroke="#e8edf4" strokeWidth={1.2} style={{ pointerEvents: "none" }} />}
          {/* axes */}
          <line x1={m.l} x2={m.l + iw} y1={m.t + ih} y2={m.t + ih} stroke="#26374f" />
          <line x1={m.l} x2={m.l} y1={m.t} y2={m.t + ih} stroke="#26374f" />
          {ticks(x).map((v, k) => (
            <text key={`x${v}`} x={sx(v)} y={m.t + ih + 14} textAnchor={k === 0 ? "start" : k === 2 ? "end" : "middle"} className="num fill-mute text-[10px]">
              {dimFmt(x.id, v)}
            </text>
          ))}
          <text x={m.l + iw / 2} y={H - 4} textAnchor="middle" className="fill-ink-2 font-mono text-[10px] uppercase tracking-[0.1em]">
            {dimLabel(x.id)} →
          </text>
          {ticks(y).map((v) => (
            <text key={`y${v}`} x={m.l - 6} y={sy(v) + 3} textAnchor="end" className="num fill-mute text-[10px]">
              {dimFmt(y.id, v)}
            </text>
          ))}
          {narrow ? (
            <text x={4} y={12} className="fill-ink-2 font-mono text-[10px] uppercase tracking-[0.1em]">
              ↑ {dimLabel(y.id)}
            </text>
          ) : (
            <text x={12} y={m.t + ih / 2} textAnchor="middle" transform={`rotate(-90 12 ${m.t + ih / 2})`} className="fill-ink-2 font-mono text-[10px] uppercase tracking-[0.1em]">
              {dimLabel(y.id)} →
            </text>
          )}
          {/* minimal-box edges for this pair, from the export; faded in once the replay has finished.
              Only edges that cut into the swept range (more than 1% from its end) are drawn. */}
          {replay && done && row.box && (
            <motion.g
              key={`${key}-box`}
              initial={{ opacity: reduced ? 1 : 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: reduced ? 0 : 0.8, delay: reduced ? 0 : 0.2 }}
              style={{ pointerEvents: "none" }}
              data-box-edges=""
            >
              {(
                [
                  [x, row.box[x.id], "x"],
                  [y, row.box[y.id], "y"],
                ] as const
              ).flatMap(([d, ab, axis]) => {
                if (!ab || !Number.isFinite(ab[0]) || !Number.isFinite(ab[1])) return [];
                const tol = 0.01 * (d.high - d.low);
                const edges: Array<[number, string]> = [];
                if (ab[0] - d.low > tol) edges.push([ab[0], "≥"]);
                if (d.high - ab[1] > tol) edges.push([ab[1], "≤"]);
                return edges.map(([v, op]) => {
                  const label = `box ${op} ${dimFmt(d.id, v)}`;
                  if (axis === "x") {
                    const px = sx(v);
                    return (
                      <g key={`bx${op}`}>
                        <line x1={px} x2={px} y1={m.t} y2={m.t + ih} stroke="#3ee6ff" strokeWidth={1.2} strokeDasharray="4 3" />
                        <text x={op === "≤" ? px - 4 : px + 4} y={m.t + 11} textAnchor={op === "≤" ? "end" : "start"} className="num fill-cyan text-[10px]" stroke="#060910" strokeWidth={3} paintOrder="stroke">
                          {label}
                        </text>
                      </g>
                    );
                  }
                  const py = sy(v);
                  return (
                    <g key={`by${op}`}>
                      <line x1={m.l} x2={m.l + iw} y1={py} y2={py} stroke="#3ee6ff" strokeWidth={1.2} strokeDasharray="4 3" />
                      <text x={m.l + iw - 4} y={op === "≤" ? py + 12 : py - 5} textAnchor="end" className="num fill-cyan text-[10px]" stroke="#060910" strokeWidth={3} paintOrder="stroke">
                        {label}
                      </text>
                    </g>
                  );
                });
              })}
            </motion.g>
          )}
          {/* boundary points (shown once the replay has finished, so they never pre-empt it) */}
          {(!replay || done) &&
            row.boundary.map((b, i) => {
              const bx = b.f[x.id];
              const by = b.f[y.id];
              if (bx === undefined || by === undefined) return null;
              return (
                <g key={`${key}-p${i}`} onPointerEnter={() => setHov(i)} onPointerLeave={() => setHov(null)} className="cursor-default">
                  <circle cx={sx(bx)} cy={sy(by)} r={10} fill="transparent" />
                  <motion.circle
                    cx={sx(bx)}
                    cy={sy(by)}
                    r={4}
                    fill="#060910"
                    stroke="#e8edf4"
                    strokeWidth={1.6}
                    initial={{ opacity: reduced ? 1 : 0 }}
                    animate={seen ? { opacity: 1 } : {}}
                    transition={{ duration: 0.4, delay: reduced || replay ? 0 : 0.9 + i * 0.08 }}
                  />
                </g>
              );
            })}
        </svg>
      )}
      <div className="num mt-1 text-[10.5px] leading-snug text-ink-2 sm:min-h-[30px]">
        {bp ? (
          <>
            Boundary point {hov! + 1}: feasible side{" "}
            {Object.entries(bp.f)
              .map(([k, v]) => `${dimLabel(k)} ${dimFmt(k, v)}`)
              .join(" · ")}{" "}
            · normalized gap {bp.gap.toExponential(1)}
          </>
        ) : hp && replay && hovPt !== null ? (
          <>
            Sweep point #{hovPt} (engine order): {replay.pts.dimensions.map((d, k) => `${dimLabel(d)} ${dimFmt(d, hp[k])}`).join(" · ")} ·{" "}
            <span className={replay.bits[hovPt] === "1" ? "text-emerald" : "text-ink-2"}>{replay.bits[hovPt] === "1" ? "reached" : "not reached"} by {monthLabel(deadline)}</span>
          </>
        ) : (
          <span className={pointsNote ? "text-mute" : "hidden text-mute sm:inline"}>
            {pointsNote ? `${pointsNote} ` : ""}
            {row.boundary.length} boundary point{row.boundary.length === 1 ? "" : "s"} in this set
            {row.boundary.length ? ` · hover a ${replay ? "dot" : "ringed dot"} for its coordinates` : row.share === 1 ? " (every sweep point reached the plan: no crossing to bisect)" : ""}
          </span>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[10.5px] text-mute">
        {replay && (
          <>
            <span className="flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-emerald/85" /> reached by {monthLabel(deadline)}
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full border border-[#7d8da6]" /> not reached
            </span>
          </>
        )}
        <span className={`items-center gap-1.5 ${replay ? "hidden sm:flex" : "flex"}`}>
          <span className="h-2.5 w-3 rounded-[1px] bg-emerald/30" /> <span className="sm:hidden">tint, n/N: reached the plan</span><span className="hidden sm:inline">column tint and n/N: sweep points in the slice that reached the plan</span>
        </span>
        {showWhiskers && (
          <span className="flex items-center gap-1.5">
            <svg width="12" height="12" aria-hidden>
              <path d="M3,1.5 H9 M6,1.5 V10.5 M3,10.5 H9" stroke={replay ? "#e8edf4" : "#34e0a1"} strokeWidth="1.4" fill="none" />
            </svg>
            <span className="sm:hidden">range of feasible y, not a region</span><span className="hidden sm:inline">range of feasible y in the slice, not a feasible region (≤ 2 points: end ticks only)</span>
          </span>
        )}
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full border-[1.5px] border-ink bg-void" /> boundary point
        </span>
        {replay && done && row.box && (
          <span className="flex items-center gap-1.5">
            <svg width="14" height="6" aria-hidden>
              <line x1="1" x2="13" y1="3" y2="3" stroke="#3ee6ff" strokeWidth="1.2" strokeDasharray="4 3" />
            </svg>
            minimal-box edge (after the replay)
          </span>
        )}
      </div>
    </div>
  );
}

function BoxText({ row, dims }: { row: FrontierRow; dims: Record<string, FrontierDimension> }) {
  return (
    <div className="border-t border-line px-4 py-3">
      <div className="eyebrow mb-1.5 text-[10px]!">Minimal box · smallest box holding every sweep point that reached the plan</div>
      {row.box ? (
        <div className="grid gap-x-6 gap-y-1 text-[12px] sm:grid-cols-2 xl:grid-cols-3">
          {Object.entries(row.box).map(([k, [a, b]]) => {
            const d = dims[k];
            // within 1% of both ends of the swept range (the sweep's 1,024 points never touch the upper edge exactly)
            const full = d && a - d.low <= 0.01 * (d.high - d.low) && d.high - b <= 0.01 * (d.high - d.low);
            return (
              <div key={k} className="num flex flex-wrap gap-x-2 text-ink-2">
                <span className="text-ink">{dimLabel(k)}</span>
                <span>
                  {dimFmt(k, a)} – {dimFmt(k, b)}
                </span>
                <span className="text-faint">
                  {d ? `swept ${dimFmt(k, d.low)} – ${dimFmt(k, d.high)}` : ""}
                  {full ? " · whole range" : ""}
                </span>
              </div>
            );
          })}
        </div>
      ) : (
        <p className="text-[12px] text-mute">— no sweep point reached the plan, so no box.</p>
      )}
      {row.inert.length > 0 && <p className="mt-1.5 text-[11.5px] text-mute">Inert in this set (listed by the sweep as inert dimensions): {row.inert.map(dimLabel).join(", ")}.</p>}
    </div>
  );
}

function takeaway(e: Engine, row: FrontierRow, dims: Record<string, FrontierDimension>, rowFor: (dl: string) => FrontierRow | null): string {
  const scen = SCENARIO_SHORT[row.scenario_id] ?? row.scenario_id;
  const what = row.measure === "cost_feasible" ? `has reached €${row.fee_eur} at least once (cost-feasible)` : `has reached €${row.fee_eur} at least once (posted ≤ €${row.fee_eur} with full service)`;
  const dls = e.frontier.design.deadlines;
  const first = rowFor(dls[0]);
  const last = rowFor(dls[dls.length - 1]);
  let s = `${scen} · ${row.basis}: ${share(first?.share)} of the swept space ${what} by ${monthLabel(dls[0])} and ${share(last?.share)} by ${monthLabel(dls[dls.length - 1])}.`;
  if (row.box && row.share < 1) {
    // the tightest declared input: the box edge that cuts most of its swept range
    let best: { k: string; frac: number; a: number; b: number } | null = null;
    for (const [k, [a, b]] of Object.entries(row.box)) {
      const d = dims[k];
      if (!d) continue;
      const frac = (b - a) / (d.high - d.low);
      if (!best || frac < best.frac) best = { k, frac, a, b };
    }
    if (best && best.frac < 0.98) {
      const d = dims[best.k];
      const cutHigh = d.high - best.b > best.a - d.low;
      s += ` By ${monthLabel(row.deadline)}, every point that has reached it has ${dimLabel(best.k).toLowerCase()} ${cutHigh ? `≤ ${dimFmt(best.k, best.b)}` : `≥ ${dimFmt(best.k, best.a)}`} (swept ${dimFmt(best.k, d.low)}–${dimFmt(best.k, d.high)}).`;
    }
  } else if (row.share === 1) {
    s += ` By ${monthLabel(row.deadline)} every point of the swept box has reached it.`;
  } else if (row.n_feasible === 0) {
    s += ` By ${monthLabel(row.deadline)} no point of the swept box has reached it.`;
  }
  return s + " A share of the swept space, not a probability.";
}
