"use client";

import { motion } from "motion/react";
import { useMemo, useRef, useState } from "react";
import { Badge, Disclosure, Panel, Segmented } from "@/components/ui";
import type { EngineSd, SdRegime, SdRun } from "@/lib/contract";
import { monthLabel } from "@/lib/format";
import { useInView, useReducedMotion, useSize } from "@/lib/motion";
import { MobileFold, StatusChip, share } from "./common";

/** M4a §04: pattern check on SEC capex, forward SD runs, threshold regimes. Everything is read from engine_sd.json. */

export const usd = (v: number | null | undefined, d = 1) =>
  v === null || v === undefined ? "—" : Math.abs(v) >= 1e12 ? `$${(v / 1e12).toFixed(2)}tn` : `$${(v / 1e9).toFixed(d)}bn`;
const pct = (v: number | null | undefined) => (v === null || v === undefined ? "—" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v * 100).toFixed(0)}%`);

const SCEN_ORDER = ["slow", "steady", "fast", "pause", "bust"];
const SCEN_COLOR: Record<string, string> = { slow: "#5b8cff", steady: "#3ee6ff", fast: "#c08cff", pause: "#7fd6c2", bust: "#e79bc0" };
const SCEN_SHORT: Record<string, string> = { slow: "Slow", steady: "Steady", fast: "Fast", pause: "Pause", bust: "Bust" };
/** glut and shortage use the site's cool / scarcity hues; balanced is neutral. */
export const REGIME_COLOR: Record<SdRegime, string> = { glut: "#5b8cff", balanced: "#45546a", shortage: "#ff5c6c" };
const OBS = "#e8edf4";
const SD = "#3ee6ff";
const PERSIST = "#8a9bb4";
const TREND = "#9c8cff";

/** Plain-language glosses; `title` gives the hover version, the inline lines give the touch version. */
export const GLOSS = {
  MAPE: "average % miss per quarter (mean absolute percentage error)",
  RMSE: "typical dollar miss per quarter (root mean square error)",
  persistence: "every hold-out quarter set equal to the last quarter before the cutoff",
  trend: "a constant-growth line fitted on the calibration quarters, extended",
  zp: "demand pressure: perceived (smoothed) demand relative to capital in service",
  zstar: "the target utilization the loop steers toward (ASSUMED)",
  hysteresis: "different thresholds to enter and to leave a regime",
};

export function Gloss({ term, children }: { term: string; children: React.ReactNode }) {
  return (
    <abbr title={term} className="cursor-help no-underline decoration-mute/60 decoration-dotted underline-offset-2 sm:underline">
      {children}
    </abbr>
  );
}

/** Data-built one-sentence answer to the §04 question; first sentence of the section lead. */
export function sdAnswer(sd: EngineSd): string {
  const v = sd.validation;
  const h = v.holdout;
  const hold = v.quarters.filter((q) => q[1] === "holdout");
  const span = hold.length ? `${hold[0][0]}–${hold[hold.length - 1][0]}` : "";
  const beats = h.sd.mape < Math.min(h.persistence.mape, h.trend.mape);
  const lead = v.verdict === "FAIL" ? "No." : v.verdict === "PASS" ? "On its own hold-out, yes." : `Verdict ${v.verdict}.`;
  return (
    `${lead} On ${v.n_holdout} quarters it never saw (${span}), the loop missed filed capex by ${share(h.sd.mape)} per quarter on average, ` +
    `${beats ? "better" : "worse"} than simply repeating the last quarter before the cutoff (${share(h.persistence.mape)}) or extending the calibration trend (${share(h.trend.mape)}).`
  );
}

function FailChip({ sd }: { sd: EngineSd }) {
  if (sd.validation.verdict !== "FAIL") return null;
  return (
    <span className="inline-flex items-center whitespace-nowrap rounded-sm border border-red/60 bg-red/10 px-1.5 py-[1px] font-mono text-[9.5px] uppercase tracking-[0.08em] text-red">
      loop FAILED its hold-out (see above)
    </span>
  );
}

export function SdLoop({ sd }: { sd: EngineSd }) {
  const [life, setLife] = useState(4);
  const [scen, setScen] = useState("steady");
  const lives = useMemo(() => [...new Set(sd.paths.runs.map((r) => r.life))].sort(), [sd]);
  const runs = SCEN_ORDER.map((s) => sd.paths.runs.find((r) => r.scenario === s && r.life === life)).filter(Boolean) as SdRun[];
  const run = runs.find((r) => r.scenario === scen) ?? runs[0];
  return (
    <div className="space-y-4">
      <Validation sd={sd} />
      <Panel
        ticks
        title={
          <>
            Forward runs 2026–2036<span className="hidden sm:inline"> · {runs.length} demand scenarios · economic life {life} years</span>
          </>
        }
        meta={
          <>
            <FailChip sd={sd} />
            <Badge kind="CONDITIONAL" />
            <Badge kind="ASSUMED" />
          </>
        }
      >
        <div className="flex flex-wrap items-center gap-2 border-b border-line px-4 py-3">
          <Segmented label="Demand scenario" size="sm" options={runs.map((r) => ({ value: r.scenario, label: SCEN_SHORT[r.scenario] ?? r.scenario, hint: r.label }))} value={scen} onChange={setScen} />
          <Segmented label="Economic life (years)" size="sm" options={lives.map((l) => ({ value: String(l), label: `${l} yr` }))} value={String(life)} onChange={(v) => setLife(Number(v))} />
        </div>
        <div className="grid gap-0 lg:grid-cols-[1fr_340px]">
          <div className="p-4 lg:border-r lg:border-line">
            <ForwardChart sd={sd} runs={runs} sel={run.scenario} onPick={setScen} />
          </div>
          <div className="space-y-4 border-t border-line p-4 lg:border-t-0">
            <Overlay run={run} />
            <Orders2036 sd={sd} runs={runs} sel={run.scenario} />
          </div>
        </div>
        <div className="border-t border-line px-4 py-3 text-[11.5px] leading-snug text-mute">
          <span className="sm:hidden">Nominal USD, undeflated. </span>
          <MobileFold title="Units and inputs">
          Units: {sd.paths.units}. {sd.paths.limitations[2]?.split(". ")[0]}. Scenario inputs are ASSUMED demand paths; behavioural parameters are ASSUMED (none moved by calibration).
          </MobileFold>
        </div>
      </Panel>
      <Regimes sd={sd} runs={runs} sel={run.scenario} life={life} />
      <p className="max-w-4xl text-[14px] leading-relaxed text-ink">
        {/* the hold-out recap repeats the section lead, so phones skip it */}
        <span className="hidden sm:inline">{takeaway(sd, run)[0]} </span>
        {takeaway(sd, run)[1]}
      </p>
      <MobileFold title="Source and checks">
      <p className="font-mono text-[10.5px] leading-relaxed text-mute">
        Source: engine_sd.json ← {sd.source.datasets.join(" + ")}, quantitative engine {sd.source.commit ?? "—"}
        {sd.source.uncommitted_changes ? " (with uncommitted changes)" : ""}, family {sd.family}, model {sd.model_version}, quant contract {sd.contract_version}; {sd.source.integrity_checks} bridge checks
        (filers sum to each quarter, cutoff split, every MAPE and the verdict recomputed, 2026 overlay and 2036 orders re-summed, regime spells and switches re-checked against the thresholds). {sd.paths.sensitivity_runs} sensitivity runs are not drawn.
      </p>
      </MobileFold>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ (a) pattern check
function Validation({ sd }: { sd: EngineSd }) {
  const v = sd.validation;
  const h = v.holdout;
  const fail = v.verdict === "FAIL";
  const crit: Array<[string, boolean, string]> = [
    ["C1", v.criteria.C1_sd_holdout_mape_at_most_25pct, `loop hold-out average miss (MAPE) ≤ 25% (${share(h.sd.mape)})`],
    ["C2", v.criteria.C2_sd_beats_both_baselines, `loop MAPE below both baselines (${share(h.sd.mape)} vs ${share(h.persistence.mape)} and ${share(h.trend.mape)})`],
    ["C3", v.criteria.C3_direction_agreement_at_least_80pct, `quarter-on-quarter direction agreement ≥ 80% (${share(v.direction_agreement)}; uninformative, see note)`],
  ];
  return (
    <Panel
      ticks
      title={
        <>
          Pattern check<span className="hidden sm:inline"> · five-company capex vs the investment loop</span> · {v.label}
        </>
      }
      meta={
        <>
          <Badge kind="OBSERVED" />
          <Badge kind="CONDITIONAL" />
          {sd.status.m4a_system_dynamics && <StatusChip status={sd.status.m4a_system_dynamics} />}
        </>
      }
    >
      <div className="grid gap-0 lg:grid-cols-[1fr_360px]">
        <div className="p-4 lg:border-r lg:border-line">
          <ValidationChart sd={sd} />
        </div>
        <div className="space-y-4 border-t border-line p-4 lg:border-t-0">
          <div className={`rounded-sm border p-3 ${fail ? "border-red/50 bg-red/[0.06]" : "border-emerald/50 bg-emerald/[0.06]"}`}>
            <div className="flex items-baseline gap-3">
              <span className={`font-mono text-[26px] leading-none tracking-[0.08em] ${fail ? "text-red" : "text-emerald"}`}>{v.verdict}</span>
              <span className="font-mono text-[10px] uppercase tracking-[0.12em] text-mute">official verdict · pre-declared hold-out</span>
            </div>
            {fail && <p className="mt-2 text-[13px] leading-snug text-ink">The model did not beat simple baselines on its own pre-declared hold-out.</p>}
          </div>
          <table className="w-full text-[12px]">
            <thead>
              <tr className="text-left font-mono text-[9.5px] uppercase tracking-[0.1em] text-mute">
                <th className="pb-1 font-normal">Hold-out {v.n_holdout} q</th>
                <th className="pb-1 pl-2 text-right font-normal">
                  <Gloss term={GLOSS.MAPE}>Avg % miss</Gloss>
                </th>
                <th className="pb-1 pl-2 text-right font-normal">
                  <Gloss term={GLOSS.RMSE}>$ miss</Gloss>
                </th>
                <th className="pb-1 pl-2 text-right font-normal">
                  <Gloss term="share of hold-out quarters whose quarter-on-quarter change has the observed sign">Direction</Gloss>
                </th>
              </tr>
            </thead>
            <tbody className="num">
              {(
                [
                  ["Investment loop (official)", h.sd, v.direction_agreement, SD, null],
                  ["Persistence", h.persistence, v.baseline_direction_agreement.persistence, PERSIST, GLOSS.persistence],
                  [`Trend (${(v.trend_growth * 100).toFixed(1)}%/yr)`, h.trend, v.baseline_direction_agreement.trend, TREND, GLOSS.trend],
                ] as const
              ).map(([name, m, dir, c, g]) => (
                <tr key={name} className="border-t border-line">
                  <td className="py-1.5 pr-2 font-sans text-ink-2">
                    <span className="mr-1.5 inline-block h-[2px] w-3 align-middle" style={{ background: c }} />
                    {g ? <Gloss term={g}>{name}</Gloss> : name}
                  </td>
                  <td className={`py-1.5 pl-2 text-right ${g ? "text-ink-2" : "text-ink"}`}>{share(m.mape)}</td>
                  <td className="py-1.5 pl-2 text-right text-ink-2">{usd(m.rmse_usd)}</td>
                  <td className="py-1.5 pl-2 text-right text-ink-2">{share(dir)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="hidden text-[11px] leading-snug text-mute sm:block">
            Avg % miss (MAPE): {GLOSS.MAPE.split(" (")[0]}. Persistence: {GLOSS.persistence} ({v.cutoff_quarter}). Trend: {GLOSS.trend.replace("the calibration quarters", `the ${v.n_calibration} calibration quarters`)}.
          </p>
          <MobileFold title="Criteria C1–C3 and notes">
          <ul className="space-y-1 text-[11.5px] leading-snug">
            {crit.map(([k, ok, t]) => (
              <li key={k} className="flex gap-2">
                <span className={`shrink-0 whitespace-nowrap font-mono ${ok ? "text-emerald" : "text-red"}`}>
                  {k} {ok ? "pass" : "fail"}
                </span>
                <span className="text-ink-2">{t}</span>
              </li>
            ))}
          </ul>
            <p className="mt-3 text-[11.5px] leading-snug text-mute">
              Calibration MAPE {share(v.calibration_mape)} over {v.n_calibration} quarters (fitted demand growth {(v.fitted_growth * 100).toFixed(1)}%/yr). Over the hold-out, observed capex grew{" "}
              {(v.growth_path.observed_annualised_growth_holdout * 100).toFixed(0)}%/yr and the SD run {(v.growth_path.sd_annualised_growth_holdout * 100).toFixed(0)}%/yr. {v.c3_note} {v.limitations[2]}
            </p>
          </MobileFold>
        </div>
      </div>
      <div className="border-t border-line px-4">
        <Disclosure title={<span className="eyebrow text-[10px]!">Alternative specifications · declared after or post-hoc · not tests</span>}>
          <p className="text-[12px] text-mute">{v.limitations[3]}</p>
          <div className="mt-2 overflow-x-auto">
            <table className="w-full min-w-[520px] text-[12px]">
              <thead>
                <tr className="text-left font-mono text-[9.5px] uppercase tracking-[0.1em] text-mute">
                  <th className="pb-1 font-normal">Specification (label as exported)</th>
                  <th className="pb-1 text-right font-normal">Avg % miss</th>
                  <th className="pb-1 text-right font-normal">$ miss</th>
                  <th className="pb-1 text-right font-normal">Direction</th>
                </tr>
              </thead>
              <tbody className="num">
                {v.alternatives.map((a) => (
                  <tr key={a.id} className="border-t border-line align-top">
                    <td className="py-1.5 pr-3 font-sans">
                      <div className="text-ink-2">{a.id.replace(/_/g, " ")}</div>
                      <div className="text-[11px] text-amber/90">{a.label}</div>
                      <div className="text-[10.5px] text-mute">
                        supply line {a.supply_line_form}; growth from {a.growth_source}
                      </div>
                    </td>
                    <td className="py-1.5 text-right text-ink-2">{share(a.mape)}</td>
                    <td className="py-1.5 text-right text-ink-2">{usd(a.rmse_usd)}</td>
                    <td className="py-1.5 text-right text-ink-2">{share(a.direction)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Disclosure>
        <Disclosure title={<span className="eyebrow text-[10px]!">Identification · re-fit across each ASSUMED parameter range</span>}>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[520px] text-[12px]">
              <tbody className="num">
                {v.identification.map((r) => (
                  <tr key={r.parameter} className="border-t border-line">
                    <td className="py-1 pr-2 font-sans text-ink-2">{r.parameter.replace(/_/g, " ")}</td>
                    <td className="py-1 pr-2 text-mute">
                      {r.range[0]}–{r.range[1]} {r.unit === "fraction" ? "" : r.unit}
                    </td>
                    <td className="py-1 pr-2 text-mute">
                      <Gloss term="spread of the calibration sum of squared errors across the range">fit-error spread</Gloss> {share(r.sse_spread)}
                    </td>
                    <td className="py-1 pr-2 text-mute">
                      hold-out avg miss {share(r.holdout_mape[0])}–{share(r.holdout_mape[1])}
                    </td>
                    <td className="py-1 font-sans text-[11px] text-ink-2">{r.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Disclosure>
      </div>
    </Panel>
  );
}

function ValidationChart({ sd }: { sd: EngineSd }) {
  const v = sd.validation;
  const wrap = useRef<HTMLDivElement>(null);
  const { width } = useSize(wrap);
  const seen = useInView(wrap, { threshold: 0.25 });
  const reduced = useReducedMotion();
  const [hov, setHov] = useState<number | null>(null);
  const W = Math.max(280, width);
  const narrow = W < 520;
  const H = narrow ? 215 : 320;
  const m = { l: narrow ? 44 : 54, r: 10, t: 30, b: 30 };
  const iw = W - m.l - m.r;
  const ih = H - m.t - m.b;
  const n = v.quarters.length;
  const yMax = Math.max(...v.quarters.flatMap((q) => [q[2], q[3], q[4] ?? 0, q[5] ?? 0])) * 1.06;
  const x = (i: number) => m.l + ((i + 0.5) / n) * iw;
  const y = (val: number) => m.t + ih - (val / yMax) * ih;
  const cut = v.quarters.findIndex((q) => q[1] === "holdout");
  const xCut = m.l + (cut / n) * iw;
  const line = (vals: Array<number | null>, from = 0) =>
    vals
      .map((val, i) => (val === null || !Number.isFinite(val) || i < from ? null : `${x(i).toFixed(1)},${y(val).toFixed(1)}`))
      .filter(Boolean)
      .map((p, k) => `${k ? "L" : "M"}${p}`)
      .join("");
  const step = (Math.ceil(yMax / 1e9 / 4 / 50) * 50) * 1e9;
  const yt = Array.from({ length: Math.floor(yMax / step) + 1 }, (_, k) => k * step);
  const draw = (delay: number) => ({
    initial: { pathLength: reduced ? 1 : 0 },
    animate: seen ? { pathLength: 1 } : {},
    transition: { duration: reduced ? 0 : 1.4, delay: reduced ? 0 : delay, ease: [0.16, 1, 0.3, 1] as const },
  });
  // dashed lines fade in: animating pathLength would overwrite their dash pattern
  const fade = (delay: number) => ({
    initial: { opacity: reduced ? 1 : 0 },
    animate: seen ? { opacity: 1 } : {},
    transition: { duration: reduced ? 0 : 0.6, delay: reduced ? 0 : delay },
  });
  const q = hov !== null ? v.quarters[hov] : null;
  return (
    <div ref={wrap}>
      {width > 0 && (
        <svg
          width={W}
          height={H}
          className="block"
          role="img"
          aria-label={`Five-company quarterly capex ${v.quarters[0][0]} to ${v.quarters[n - 1][0]} with the SD history run and two baselines over the hold-out; verdict ${v.verdict}`}
          onPointerMove={(ev) => {
            const r = ev.currentTarget.getBoundingClientRect();
            const i = Math.floor(((ev.clientX - r.left - m.l) / iw) * n);
            setHov(i >= 0 && i < n ? i : null);
          }}
          onPointerLeave={() => setHov(null)}
        >
          <rect x={xCut} y={m.t} width={m.l + iw - xCut} height={ih} fill="#e8edf4" opacity={0.035} />
          <text x={m.l + 4} y={m.t - 10} className="fill-mute font-mono text-[9.5px] uppercase tracking-[0.1em]">
            Calibration · {v.n_calibration} q
          </text>
          <text x={m.l + iw} y={m.t - 10} textAnchor="end" className="fill-ink-2 font-mono text-[9.5px] uppercase tracking-[0.1em]">
            Hold-out · {v.n_holdout} q
          </text>
          <line x1={xCut} x2={xCut} y1={m.t - 4} y2={m.t + ih} stroke="#aab6c6" strokeDasharray="3 3" />
          <text x={xCut - 5} y={m.t + 12} textAnchor="end" className="fill-ink-2 font-mono text-[9.5px]">
            cutoff {v.cutoff_quarter}
          </text>
          <text x={xCut - 5} y={m.t + 24} textAnchor="end" className="fill-mute font-mono text-[9.5px]">
            filed ≤ {v.cutoff_filed}
          </text>
          {yt.map((t) => (
            <g key={t}>
              <line x1={m.l} x2={m.l + iw} y1={y(t)} y2={y(t)} stroke="#1c2a3f" />
              <text x={m.l - 6} y={y(t) + 3} textAnchor="end" className="num fill-mute text-[10px]">
                {t === 0 ? "0" : `$${t / 1e9}bn`}
              </text>
            </g>
          ))}
          {v.quarters.map(([qq], i) =>
            qq.endsWith("Q1") && (!narrow || Number(qq.slice(2, 4)) % 2 === 1) ? (
              <text key={qq} x={x(i)} y={H - 10} textAnchor="middle" className="num fill-mute text-[10px]">
                {qq.slice(0, 4)}
              </text>
            ) : null,
          )}
          <motion.path d={line(v.quarters.map((q) => q[3]))} fill="none" stroke={SD} strokeWidth={1.8} {...draw(0.3)} />
          <motion.path d={line(v.quarters.map((q) => q[4]), cut)} fill="none" stroke={PERSIST} strokeWidth={1.5} strokeDasharray="5 4" {...fade(1.1)} />
          <motion.path d={line(v.quarters.map((q) => q[5]), cut)} fill="none" stroke={TREND} strokeWidth={1.5} strokeDasharray="1.5 3" strokeLinecap="round" {...fade(1.2)} />
          <motion.path d={line(v.quarters.map((q) => q[2]))} fill="none" stroke={OBS} strokeWidth={2} {...draw(0)} />
          {v.quarters.map((q, i) => (
            <circle key={q[0]} cx={x(i)} cy={y(q[2])} r={hov === i ? 3.6 : 2.2} fill={OBS} />
          ))}
          {hov !== null && <line x1={x(hov)} x2={x(hov)} y1={m.t} y2={m.t + ih} stroke="#e8edf4" strokeOpacity={0.25} />}
        </svg>
      )}
      <div className="num mt-1 text-[10.5px] leading-snug text-ink-2 sm:min-h-[30px]">
        {q ? (
          <>
            {q[0]} ({q[1]}, last filing {q[6]}): observed {usd(q[2])} = {v.tickers.map((t, k) => `${t} ${usd(q[7][k])}`).join(" + ")} · loop {usd(q[3])}
            {q[4] !== null ? ` · persistence ${usd(q[4])} · trend ${usd(q[5])}` : ""}
          </>
        ) : (
          <span className="hidden text-mute sm:inline">Hover a quarter for the five filers&apos; values and the model rows.</span>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[10.5px] text-mute">
        <Key c={OBS} w={2}>
          observed capex, 5 filers (OBSERVED)
        </Key>
        <Key c={SD}>loop history run (official)</Key>
        <Key c={PERSIST} dash="5 4">
          persistence (last pre-cutoff quarter)
        </Key>
        <Key c={TREND} dash="1.5 3">
          trend (calibration fit)
        </Key>
      </div>
      <MobileFold title="About the observed series">
        <p className="mt-2 text-[11px] leading-snug text-mute">
          {v.observed_source}. {v.limitations[1]}
        </p>
      </MobileFold>
    </div>
  );
}

function Key({ c, w = 1.6, dash, children }: { c: string; w?: number; dash?: string; children: React.ReactNode }) {
  return (
    <span className="flex items-center gap-1.5">
      <svg width="16" height="6" aria-hidden>
        <line x1="1" x2="15" y1="3" y2="3" stroke={c} strokeWidth={w} strokeDasharray={dash} />
      </svg>
      {children}
    </span>
  );
}

// ------------------------------------------------------------------------------------------------ (b) forward runs
const FWD_Q = Array.from({ length: 44 }, (_, i) => `${2026 + Math.floor(i / 4)}Q${(i % 4) + 1}`);

function ForwardChart({ sd, runs, sel, onPick }: { sd: EngineSd; runs: SdRun[]; sel: string; onPick: (s: string) => void }) {
  const wrap = useRef<HTMLDivElement>(null);
  const { width } = useSize(wrap);
  const seen = useInView(wrap, { threshold: 0.25 });
  const reduced = useReducedMotion();
  const W = Math.max(280, width);
  const narrow = W < 520;
  const H = narrow ? 215 : 320;
  const m = { l: narrow ? 46 : 56, r: 10, t: 14, b: 30 };
  const iw = W - m.l - m.r;
  const ih = H - m.t - m.b;
  // observed 2025Q1..2026Q3 shown before and over the runs
  const obs = sd.validation.quarters.filter((q) => q[0] >= "2025Q1");
  const axisQ = [...obs.filter((q) => q[0] < "2026Q1").map((q) => q[0]), ...FWD_Q];
  const n = axisQ.length;
  // log axis: quarters with zero orders (the loop stops ordering in a deep glut) sit on a $10bn floor, said below
  const FLOOR = 1e10;
  const ok = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
  const zeros = runs.map((r) => [r.scenario, r.orders_q.filter((v) => ok(v) && v <= 0).length] as const).filter(([, k]) => k > 0);
  // guard: non-finite values are dropped (gap in the line), ≤ 0 sit on the floor, so log10 never sees 0 or undefined
  const all = [...runs.flatMap((r) => r.orders_q.filter(ok).map((v) => Math.max(v, FLOOR))), ...obs.map((q) => q[2]).filter(ok).map((v) => Math.max(v, FLOOR))];
  const lo = Math.log10((all.length ? Math.min(...all) : FLOOR) * 0.8);
  const hi = Math.max(lo + 1, Math.log10((all.length ? Math.max(...all) : FLOOR * 10) * 1.15));
  const x = (qq: string) => m.l + ((axisQ.indexOf(qq) + 0.5) / n) * iw;
  const y = (v: number) => m.t + ih - ((Math.log10(Math.max(v, FLOOR)) - lo) / (hi - lo)) * ih;
  const ticks = [1e10, 3e10, 1e11, 3e11, 1e12, 3e12].filter((t) => Math.log10(t) >= lo && Math.log10(t) <= hi);
  const path = (vals: number[]) => {
    let pen = false;
    return vals
      .map((v, i) => {
        if (!ok(v) || i >= FWD_Q.length) return ((pen = false), "");
        const seg = `${pen ? "L" : "M"}${x(FWD_Q[i]).toFixed(1)},${y(v).toFixed(1)}`;
        pen = true;
        return seg;
      })
      .join("");
  };
  const endY = (r: SdRun) => {
    const last = [...r.orders_q].reverse().find(ok);
    return last === undefined ? m.t + ih : y(last) - 4;
  };
  return (
    <div ref={wrap}>
      <div className="eyebrow mb-2 text-[10px]!">Orders per quarter · nominal USD, undeflated · log scale</div>
      {width > 0 && (
        <svg width={W} height={H} className="block" role="img" aria-label="Quarterly orders per SD scenario 2026–2036 on a log scale, with observed capex 2025Q1–2026Q3">
          {ticks.map((t) => (
            <g key={t}>
              <line x1={m.l} x2={m.l + iw} y1={y(t)} y2={y(t)} stroke="#1c2a3f" />
              <text x={m.l - 6} y={y(t) + 3} textAnchor="end" className="num fill-mute text-[10px]">
                {usd(t, 0).replace(".00", "")}
              </text>
            </g>
          ))}
          {axisQ.map((qq) =>
            qq.endsWith("Q1") && (!narrow || Number(qq.slice(2, 4)) % 2 === 0) ? (
              <text key={qq} x={x(qq)} y={H - 10} textAnchor="middle" className="num fill-mute text-[10px]">
                {qq.slice(0, 4)}
              </text>
            ) : null,
          )}
          {runs.map((r, k) => {
            const on = r.scenario === sel;
            return (
              <motion.path
                key={`${r.run_id}`}
                d={path(r.orders_q)}
                fill="none"
                stroke={SCEN_COLOR[r.scenario] ?? "#aab6c6"}
                strokeWidth={on ? 2.2 : 1.1}
                strokeOpacity={on ? 1 : 0.45}
                style={{ cursor: "pointer" }}
                onClick={() => onPick(r.scenario)}
                initial={{ pathLength: reduced ? 1 : 0 }}
                animate={seen ? { pathLength: 1 } : {}}
                transition={{ duration: reduced ? 0 : 1.4, delay: reduced ? 0 : 0.1 * k, ease: [0.16, 1, 0.3, 1] }}
              />
            );
          })}
          {labelYs(runs.map(endY), 11, m.t + 8, m.t + ih).map((ly, k) => (
            <text key={`l${runs[k].scenario}`} x={m.l + iw - 2} y={ly} textAnchor="end" className="font-mono text-[9.5px]" fill={SCEN_COLOR[runs[k].scenario]}>
              {SCEN_SHORT[runs[k].scenario]}
            </text>
          ))}
          {obs.filter((q) => ok(q[2])).map((q) => (
            <circle key={q[0]} cx={x(q[0])} cy={y(q[2])} r={3} fill={OBS}>
              <title>{`${q[0]} observed ${usd(q[2])}`}</title>
            </circle>
          ))}
        </svg>
      )}
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[10.5px] text-mute">
        <span className="flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-ink" /> observed capex 2025Q1–2026Q3<span className="hidden sm:inline"> (not used by any run)</span>
        </span>
        <span className="hidden sm:inline">runs start 2026Q1 from a spin-up on observed capex to 2025Q4</span>
        {zeros.length > 0 && (
          <span>
            zero orders, drawn at the $10bn floor: {zeros.map(([sc, k]) => `${SCEN_SHORT[sc]} ${k} quarter${k === 1 ? "" : "s"}`).join(", ")}
          </span>
        )}
      </div>
    </div>
  );
}

/** End labels: keep the order of the line ends, push apart to at least `gap` px, stay inside [top, bottom]. */
function labelYs(ys: number[], gap: number, top: number, bottom: number): number[] {
  const order = ys.map((v, i) => [v, i] as const).sort((a, b) => a[0] - b[0]);
  const out = new Array<number>(ys.length);
  let prev = -Infinity;
  for (const [v, i] of order) {
    prev = Math.max(v, prev + gap, top);
    out[i] = prev;
  }
  const over = Math.max(0, prev - bottom);
  return out.map((v) => v - over);
}

function Overlay({ run }: { run: SdRun }) {
  return (
    <div>
      <div className="eyebrow mb-1.5 text-[10px]!">{SCEN_SHORT[run.scenario]} run vs filed capex, 2026</div>
      <table className="w-full text-[12px]">
        <thead>
          <tr className="text-left font-mono text-[9.5px] uppercase tracking-[0.1em] text-mute">
            <th className="pb-1 font-normal">Quarter</th>
            <th className="pb-1 text-right font-normal">Observed</th>
            <th className="pb-1 text-right font-normal">Run</th>
            <th className="pb-1 text-right font-normal">Gap</th>
          </tr>
        </thead>
        <tbody className="num">
          {run.overlay_2026.map(([qq, o, s, g]) => (
            <tr key={qq} className="border-t border-line">
              <td className="py-1 text-ink-2">{qq}</td>
              <td className="py-1 text-right text-ink">{usd(o)}</td>
              <td className="py-1 text-right text-ink-2">{usd(s)}</td>
              <td className="py-1 text-right text-red">{pct(g)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Orders2036({ sd, runs, sel }: { sd: EngineSd; runs: SdRun[]; sel: string }) {
  const base = sd.paths.observed_calendar_2025_usd;
  const max = Math.max(base, ...runs.map((r) => r.orders_2036));
  return (
    <div>
      <div className="mb-1.5">
        <div className="eyebrow text-[10px]!">2036 annual orders vs observed 2025 capex</div>
        <div className="mt-0.5 font-mono text-[10px] uppercase tracking-[0.08em] text-amber">unconstrained by financing, energy, chips · not a forecast</div>
      </div>
      <div className="space-y-1">
        <Bar label="Observed 2025" v={base} max={max} c={OBS} strong />
        {runs.map((r) => (
          <Bar key={r.run_id} label={`${SCEN_SHORT[r.scenario]} 2036`} v={r.orders_2036} max={max} c={SCEN_COLOR[r.scenario]} strong={r.scenario === sel} ratio={r.orders_2036 / base} />
        ))}
      </div>
      <p className="mt-2 text-[11px] leading-snug text-mute">{sd.paths.limitations[1]?.split(". ")[0]}.</p>
    </div>
  );
}

function Bar({ label, v, max, c, strong, ratio }: { label: string; v: number; max: number; c: string; strong?: boolean; ratio?: number }) {
  return (
    <div className={`grid grid-cols-[92px_1fr_92px] items-center gap-2 text-[11px] ${strong ? "text-ink" : "text-ink-2"}`}>
      <span>{label}</span>
      <span className="h-2 overflow-hidden rounded-[1px] bg-void ring-1 ring-line">
        <span className="block h-full" style={{ width: `${Math.max(0.5, (v / max) * 100)}%`, background: c, opacity: strong ? 0.95 : 0.55 }} />
      </span>
      <span className="num text-right">
        {usd(v)}
        {ratio !== undefined && <span className="text-mute"> ×{ratio.toFixed(1)}</span>}
      </span>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ (c) regimes
function Regimes({ sd, runs, sel, life }: { sd: EngineSd; runs: SdRun[]; sel: string; life: number }) {
  const rule = sd.regimes.rule;
  const wrap = useRef<HTMLDivElement>(null);
  const seen = useInView(wrap, { threshold: 0.25 });
  const reduced = useReducedMotion();
  const idx = (ym: string) => (Number(ym.slice(0, 4)) - 2026) * 12 + Number(ym.slice(5, 7)) - 1;
  // z* is a run parameter; ratios are shown only when every drawn run shares one value
  const zset = [...new Set(runs.map((r) => r.target_utilization).filter((z) => typeof z === "number" && z > 0))];
  const zs = zset.length === 1 ? zset[0] : null;
  const ratio = (t: number) => (zs ? (t / zs).toFixed(2) : "—");
  return (
    <Panel
      ticks
      title={
        <>
          Regime timeline<span className="hidden sm:inline"> 2026–2036 · {life}-yr life</span> · months in each regime
        </>
      }
      meta={
        <>
          <FailChip sd={sd} />
          <Badge kind="CONDITIONAL" />
          <Badge kind="ASSUMED" />
          {sd.status.threshold_regimes && <StatusChip status={sd.status.threshold_regimes} />}
        </>
      }
    >
      <div ref={wrap} className="space-y-2 p-4">
        <div className="grid grid-cols-[52px_1fr] gap-2 sm:grid-cols-[64px_1fr_150px]">
          <span />
          <div className="relative h-3 font-mono text-[9.5px] text-mute">
            {[2026, 2028, 2030, 2032, 2034, 2036].map((yr) => (
              <span key={yr} className="absolute -translate-x-1/2" style={{ left: `${((yr - 2026) * 12 / 132) * 100}%` }}>
                {yr}
              </span>
            ))}
          </div>
          <span className="hidden font-mono text-[9.5px] uppercase tracking-[0.1em] text-mute sm:block">glut / bal. / short.</span>
          <span className="col-span-2 font-mono text-[9.5px] uppercase tracking-[0.1em] text-mute sm:hidden">under each band: months glut / balanced / shortage</span>
        </div>
        {runs.map((r, k) => (
          <div key={r.run_id} className="grid grid-cols-[52px_1fr] items-center gap-2 sm:grid-cols-[64px_1fr_150px]">
            <span className={`text-[12px] ${r.scenario === sel ? "text-ink" : "text-ink-2"}`}>{SCEN_SHORT[r.scenario]}</span>
            <div className="relative h-5 overflow-hidden rounded-[2px] bg-void ring-1 ring-line" role="img" aria-label={`${r.label}: ${r.spells.map(([g, a, b, mo]) => `${g} ${monthLabel(a)} to ${monthLabel(b)} (${mo} months)`).join("; ")}`}>
              {r.spells.map(([g, a, , mo], i) => (
                <motion.span
                  key={`${a}${g}`}
                  title={`${g}: ${monthLabel(a)} – ${monthLabel(r.spells[i][2])}, ${mo} months`}
                  className="absolute inset-y-0 origin-left"
                  style={{ left: `${(idx(a) / 132) * 100}%`, width: `${(mo / 132) * 100}%`, background: REGIME_COLOR[g], opacity: g === "balanced" ? 0.9 : 0.75 }}
                  initial={{ scaleX: reduced ? 1 : 0 }}
                  animate={seen ? { scaleX: 1 } : {}}
                  transition={{ duration: reduced ? 0 : 0.6, delay: reduced ? 0 : 0.1 * k + 0.05 * i, ease: [0.16, 1, 0.3, 1] }}
                />
              ))}
            </div>
            <span className="num col-span-2 -mt-1 text-[11px] text-ink-2 sm:col-span-1 sm:mt-0">
              {r.months_in_regime.glut} / {r.months_in_regime.balanced} / {r.months_in_regime.shortage}
              <span className="hidden sm:inline"> months</span>
            </span>
            {r.spells.length === 1 && r.spells[0][0] === "shortage" && (
              <span className="col-span-2 -mt-1.5 text-[10.5px] leading-snug text-amber/90 sm:col-start-2 sm:col-span-2 sm:-mt-1">
                starts in shortage by construction (z0 solved from 2025Q4 capex)<span className="hidden sm:inline"> and never leaves it under this ASSUMED rule</span>
              </span>
            )}
          </div>
        ))}
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 pt-1 text-[10.5px] text-mute">
          {(["glut", "balanced", "shortage"] as const).map((g) => (
            <span key={g} className="flex items-center gap-1.5">
              <span className="h-2.5 w-3 rounded-[1px]" style={{ background: REGIME_COLOR[g] }} /> {g}
            </span>
          ))}
        </div>
        <p className="text-[11.5px] leading-snug text-ink-2">
          Regimes switch on <Gloss term={GLOSS.zp}>demand pressure z_p</Gloss>
          <span className="hidden sm:inline"> ({GLOSS.zp.split(": ")[1]})</span>:{" "}
          {zs !== null ? (
            <>
              shortage entered at z_p ≥ {rule.shortage_enter} (= {ratio(rule.shortage_enter)} × target z* {zs}), glut at z_p ≤ {rule.glut_enter} (= {ratio(rule.glut_enter)} × z*)<span className="hidden sm:inline">; z* is {GLOSS.zstar}</span>.
            </>
          ) : (
            <>
              shortage entered at z_p ≥ {rule.shortage_enter}, glut at z_p ≤ {rule.glut_enter}.
            </>
          )}
        </p>
        <p className="rounded-sm border border-line-2 bg-void/50 p-2.5 text-[12px] leading-snug text-ink-2">{sd.regimes.limitations[0]}</p>
        <MobileFold title="Regime rule">
          <p className="text-[11px] leading-snug text-mute">
            {zs !== null ? (
              <>
                Thresholds are on demand pressure z_p; the caveat&apos;s ratios are z_p / z*, with z* = {zs} the ASSUMED default target utilization (run parameter). Shortage entered at z_p ≥ {rule.shortage_enter} (= {ratio(rule.shortage_enter)} × z*), left below{" "}
                {rule.shortage_exit} (= {ratio(rule.shortage_exit)} × z*); glut entered at z_p ≤ {rule.glut_enter} (= {ratio(rule.glut_enter)} × z*), left above {rule.glut_exit} (= {ratio(rule.glut_exit)} × z*).
              </>
            ) : (
              <>
                Shortage entered at z_p ≥ {rule.shortage_enter}, left below {rule.shortage_exit}; glut entered at z_p ≤ {rule.glut_enter}, left above {rule.glut_exit}.
              </>
            )}{" "}
            Hysteresis ({GLOSS.hysteresis}): inside a band the previous regime is kept. Rental multiplier{" "}
            {rule.rental_multiplier.glut} / {rule.rental_multiplier.balanced} / {rule.rental_multiplier.shortage} (glut / balanced / shortage), no feedback into the loop. {sd.regimes.limitations[1]}
          </p>
        </MobileFold>
      </div>
    </Panel>
  );
}

function takeaway(sd: EngineSd, run: SdRun): [string, string] {
  const v = sd.validation;
  const q = v.quarters;
  const last = q[q.length - 1];
  const h = v.holdout;
  const gaps = run.overlay_2026.map((o) => pct(o[3])).join(" / ");
  const sh = run.months_in_regime;
  return [
    `Filed five-company capex rose from ${usd(q[0][2])} in ${q[0][0]} to ${usd(last[2])} in ${last[0]}; over the hold-out it grew ${(v.growth_path.observed_annualised_growth_holdout * 100).toFixed(0)}%/yr while the official loop run grew ` +
    `${(v.growth_path.sd_annualised_growth_holdout * 100).toFixed(0)}%/yr, for a hold-out MAPE of ${share(h.sd.mape)} against ${share(h.persistence.mape)} (persistence) and ${share(h.trend.mape)} (trend): verdict ${v.verdict}.`,
    `Forward, the ${run.label.toLowerCase()} run (${run.life}-yr life) already sits ${gaps} below the filings in 2026Q1–Q3, yet reaches ${usd(run.orders_2036)} of orders in 2036, ` +
    `${(run.orders_2036 / sd.paths.observed_calendar_2025_usd).toFixed(1)}× the ${usd(sd.paths.observed_calendar_2025_usd)} filed in 2025, unconstrained by financing, energy or chips. ` +
    `It spends ${sh.shortage} of 132 months in shortage, ${sh.balanced} balanced and ${sh.glut} in glut: months under one ASSUMED scenario, not a probability.`,
  ];
}
