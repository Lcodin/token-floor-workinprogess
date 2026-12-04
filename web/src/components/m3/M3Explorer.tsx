"use client";

import { motion } from "motion/react";
import { ArrowRight, Layers3 } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { type LineSeries, TimeChart } from "@/components/charts/TimeChart";
import { FEE_COLOR } from "@/components/trajectory";
import { AnimatedNumber, Badge, Panel, Segmented } from "@/components/ui";
import type { M3Case, M3Event, M3History, M3Measure, M3Paths } from "@/lib/contract";
import { monthLabel } from "@/lib/format";
import { useInView, useReducedMotion } from "@/lib/motion";

type Metric = "sustainable" | "commercial" | "commercial_nominal" | "unit_cost" | "capacity";
type Basis = "Owned" | "Rental";

const METRIC: Record<Metric, { label: string; short: string; color: string; fmt: (v: number) => string }> = {
  sustainable: { label: "Sustainable subscription fee", short: "Sustainable", color: "#3ee6ff", fmt: (v) => `€${v.toFixed(2)}` },
  commercial: { label: "Conditional posted price (real 2026 EUR)", short: "Posted", color: "#e8edf4", fmt: (v) => `€${v.toFixed(2)}` },
  commercial_nominal: { label: "Conditional posted price (nominal EUR)", short: "Posted nominal", color: "#c9b8ff", fmt: (v) => `€${v.toFixed(2)}` },
  unit_cost: { label: "Inference cost per basket", short: "Unit cost", color: "#34e0a1", fmt: (v) => `€${v.toFixed(3)}` },
  capacity: { label: "Capacity per subscriber", short: "Capacity", color: "#ffb547", fmt: (v) => `${v.toFixed(1)} bk` },
};
/** Small differences need more decimals than levels: never print a real spread as €0.00. */
function fine(metric: Metric, v: number): string {
  if (Math.abs(v) < 1e-6) return "none";
  if (Math.abs(v) < 0.00005) return metric === "capacity" ? "< 0.0001 bk" : "< €0.0001";
  const d = Math.abs(v) >= 0.1 ? 2 : Math.abs(v) >= 0.001 ? 3 : 4;
  return metric === "capacity" ? `${v.toFixed(Math.max(1, d))} bk` : `€${v.toFixed(d)}`;
}
const TIER_FEES: Record<string, number[]> = { mainstream: [5, 10, 20], premium: [10, 20, 100] };
const ALL_FEES = [5, 10, 20, 100];

/** Fee lines far above the data would flatten the band: keep those within reach plus the nearest one above. */
function visibleFees(fees: number[], max: Array<number | null>): number[] {
  const top = Math.max(0, ...max.filter((v): v is number => v !== null));
  const above = fees.filter((f) => f >= top);
  return fees.filter((f) => f <= top * 1.5 || f === Math.min(...above));
}

/** "Mainstream (2 baskets)": basket count from the case's requested baskets, not hardcoded. */
function tierLabel(m3: M3Paths, id: string): string {
  const name = id === "mainstream" ? "Mainstream" : id === "premium" ? "Premium" : (m3.tiers.find((t) => t.id === id)?.label ?? id);
  const n = m3.cases.find((c) => c.tier_id === id)?.requested_baskets;
  return n === undefined ? name : `${name} (${n} baskets)`;
}

/** Month index after Jan 2026 → "Jan 2027". */
function monthFromIndex(i: number): string {
  return monthLabel(`${2026 + Math.floor(i / 12)}-${String((i % 12) + 1).padStart(2, "0")}`);
}

const SCENARIO_SHORT: Record<string, string> = { abundance: "Abundance", balanced: "Balanced", scarcity: "Scarcity" };

/** `basis` + `syncKey`: the lab's basis is adopted on mount, whenever the lab basis changes and whenever a lab preset is
 * chosen (syncKey changes). The local toggle can still override it afterwards. */
export function M3Explorer({ m3, scenarioId, basis: labBasis, syncKey }: { m3: M3Paths; scenarioId?: string; basis?: Basis; syncKey?: number }) {
  const [scenario, setScenario] = useState(scenarioId ?? "balanced");
  const [basis, setBasis] = useState<Basis>(labBasis ?? "Owned");
  useEffect(() => {
    if (labBasis) setBasis(labBasis);
  }, [labBasis, syncKey]);
  const [tier, setTier] = useState("mainstream");
  const [metric, setMetric] = useState<Metric>("sustainable");
  useEffect(() => {
    if (scenarioId) setScenario(scenarioId);
  }, [scenarioId]);

  const find = (s: string) => m3.cases.find((c) => c.scenario_id === s && c.basis === basis && c.tier_id === tier)!;
  const c = find(scenario);
  const last = m3.years.length - 1;
  const meta = METRIC[metric];
  const scen = m3.scenarios.find((s) => s.id === scenario);
  const x = useMemo(() => m3.years.map((y) => new Date(Date.UTC(y, 11, 1))), [m3.years]);

  const series: LineSeries[] = useMemo(
    () => [
      ...c.series[metric].map((values, i) => ({
        id: `w${c.windows[i]}`,
        label: `Analogue ${c.windows[i]}`,
        color: meta.color,
        values,
        width: 1,
        opacity: 0.32,
        quiet: true,
      })),
      { id: "p50", label: "Median of analogues", color: meta.color, values: c.stats[metric].p50, width: 2.4, glow: true, format: meta.fmt },
    ],
    [c, metric, meta],
  );
  const thresholds =
    metric === "capacity"
      ? [{ value: c.requested_baskets, label: `${c.requested_baskets} bk requested`, color: "#ff5c6c" }]
      : metric === "unit_cost"
        ? []
        : visibleFees(TIER_FEES[tier] ?? [], c.stats[metric].max).map((f) => ({ value: f, label: `€${f}`, color: FEE_COLOR[f] }));

  // How much does electricity history move the 2036 value, versus the choice of scenario?
  const analogueSpread = (c.stats[metric].max[last] ?? 0) - (c.stats[metric].min[last] ?? 0);
  const p50s = m3.scenarios.map((s) => find(s.id).stats[metric].p50[last]).filter((v): v is number => v !== null);
  const scenarioSpread = Math.max(...p50s) - Math.min(...p50s);
  const final = c.series[metric].map((v) => v[last]).filter((v): v is number => v !== null);
  const fullService = c.full_service.filter((f) => f[last] === true).length;
  const n = c.windows.length;
  const tightFinal = final.length > 0 && Math.max(...final) - Math.min(...final) < 0.05;
  const stripFmt = tightFinal ? (v: number) => (metric === "capacity" ? `${v.toFixed(2)} bk` : `€${v.toFixed(3)}`) : meta.fmt;

  return (
    <Panel
      ticks
      title={
        <span className="flex items-center gap-2">
          <Layers3 size={12} /> M3 · default setting · {c.windows.length} analogues
        </span>
      }
      meta={
        <div className="flex items-center gap-1.5">
          <Badge kind="CONDITIONAL" />
          <Badge kind="INCONCLUSIVE" />
        </div>
      }
    >
      <div className="flex flex-wrap items-center gap-2 border-b border-line px-4 py-3">
        <Segmented size="sm" label="M3 scenario" value={scenario} onChange={setScenario} options={m3.scenarios.map((s) => ({ value: s.id, label: SCENARIO_SHORT[s.id] ?? s.label }))} />
        <Segmented size="sm" label="M3 cost basis" value={basis} onChange={setBasis} options={[{ value: "Owned", label: "Owned" }, { value: "Rental", label: "Rental" }]} />
        <Segmented size="sm" label="M3 usage basket" value={tier} onChange={setTier} options={m3.tiers.map((t) => ({ value: t.id, label: tierLabel(m3, t.id) }))} />
        <Segmented size="sm" label="M3 metric" value={metric} onChange={setMetric} options={(Object.keys(METRIC) as Metric[]).map((k) => ({ value: k, label: METRIC[k].short }))} />
      </div>

      <div className="border-b border-line bg-cyan/[0.03] px-4 py-2 text-[11px] leading-relaxed text-ink-2">
        <span className="text-cyan">{n} historical electricity analogues</span>, each replayed once under the <span className="text-ink">{scen?.label}</span> assumptions at the
        default setting
        {typeof scen?.capital_rate === "number" ? (
          <>
            {" "}
            (cost of capital <span className="num text-amber">{(scen.capital_rate * 100).toFixed(0)}%</span>, ASSUMED)
          </>
        ) : null}
        . The band is their range, not a probability interval. {m3.price_level}.
      </div>

      <div className="grid lg:grid-cols-[minmax(0,7fr)_minmax(0,3fr)]">
        <div className="min-w-0 p-3">
          <TimeChart
            ariaLabel={`${meta.label}, ${n} analogues, 2026 to 2036`}
            x={x}
            xTicks={x}
            series={series}
            bands={[{ id: "range", label: "Range across analogues", lower: c.stats[metric].min, upper: c.stats[metric].max, color: meta.color, opacity: 0.16 }]}
            thresholds={thresholds}
            yFormat={metric === "capacity" ? (v) => v.toFixed(0) : metric === "unit_cost" ? (v) => `€${v.toFixed(2)}` : (v) => `€${v.toFixed(0)}`}
            height={340}
            replay={`${scenario}${basis}${tier}${metric}`}
            tooltipExtra={(i) => (
              <div className="mt-1 flex justify-between gap-4 border-t border-line pt-1 text-[11px] text-mute">
                <span>range</span>
                <span className="num text-ink-2">
                  {c.stats[metric].min[i] === null ? "n/a" : `${meta.fmt(c.stats[metric].min[i]!)} – ${meta.fmt(c.stats[metric].max[i]!)}`}
                </span>
              </div>
            )}
          />
          <p className="px-11 pt-1 text-[11px] text-mute">
            Faint lines: one per analogue (EIA Oregon industrial electricity, start years {c.windows[0]}–{c.windows[n - 1]}). Bright line: their median. December of each year.
          </p>
        </div>

        <div className="space-y-5 border-t border-line p-4 lg:border-l lg:border-t-0">
          <div>
            <div className="eyebrow mb-2 text-[9px]!">{meta.short} · Dec 2036</div>
            <div className="grid grid-cols-3 gap-2">
              {(["min", "p50", "max"] as const).map((k) => (
                <div key={k}>
                  <div className="font-mono text-[9px] uppercase tracking-[0.12em] text-mute">{k === "p50" ? "median" : k}</div>
                  <div className="text-[17px] text-ink">
                    <AnimatedNumber value={c.stats[metric][k][last]} format={meta.fmt} duration={800} />
                  </div>
                </div>
              ))}
            </div>
          </div>

          <AnalogueStrip values={final} windows={c.windows} fmt={stripFmt} color={meta.color} fees={metric === "sustainable" || metric === "commercial" || metric === "commercial_nominal" ? TIER_FEES[tier] ?? [] : []} replay={`${scenario}${basis}${tier}${metric}`} />

          <div className="rounded-sm border border-line bg-void/40 p-3 text-[11.5px] leading-relaxed text-ink-2">
            <div className="eyebrow mb-1 text-[9px]!">What drives the spread</div>
            {analogueSpread < 1e-6 && <div>Electricity history does not move this value{basis === "Rental" ? " (rental quotes already include power)" : ""}.</div>}
            <div className="text-mute">Spread of the Dec 2036 value:</div>
            <div className="num mt-1 flex flex-wrap gap-x-3 text-ink">
              <span>
                <span className="text-mute">electricity history:</span> {fine(metric, analogueSpread)}
              </span>
              <span>
                <span className="text-mute">scenario choice:</span> <span className="text-amber">{fine(metric, scenarioSpread)}</span>
              </span>
            </div>
            <div className="mt-1">{scenarioSpread >= analogueSpread ? "Assumptions, not data, dominate." : "Here electricity history moves the value more than the scenario choice."}</div>
          </div>

          <div className="space-y-1 text-[11px]">
            <div className="flex justify-between gap-3">
              <span className="text-mute">Full basket served, Dec 2036</span>
              <span className="num text-ink-2">
                {fullService}/{n}
              </span>
            </div>
            <div className="flex justify-between gap-3">
              <span className="text-mute">Capacity short (not full service), Dec 2036</span>
              <span className={`num ${c.not_full_service[last] ? "text-red" : "text-ink-2"}`}>
                {c.not_full_service[last] ?? "—"}/{n}
              </span>
            </div>
            {c.not_full_service.some((k) => k > 0) && (
              <div className="text-[10.5px] leading-snug text-mute">
                Capacity short in the December snapshots of {m3.years.filter((_, i) => c.not_full_service[i] > 0).join(", ")}. Those months count as not full service, not as unknown.
              </div>
            )}
            {(["10", "20", "30"] as const).map((b) => (
              <div key={b} className="flex justify-between gap-3">
                <span className="text-mute">Posted within {b}% of the sustainable fee (full service), Dec 2036</span>
                <span className="num text-ink-2">
                  {c.cost_proximity[b][last]}/{n}
                  {c.cost_proximity_unknown[last] ? ` · ${c.cost_proximity_unknown[last]} unknown` : ""}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <ThresholdTable c={c} n={n} />
      <EventImpacts m3={m3} basis={basis} tier={tier} />

      <div className="border-t border-line px-4 py-3 text-[10.5px] leading-relaxed text-faint">
        {m3.sampling_note} Source: quantitative engine {m3.source.commit ?? "—"}
        {m3.source.uncommitted_changes ? " (with uncommitted changes)" : ""}, model {m3.source.model_version}, data contract {m3.contract_version}, baseline {m3.source.baseline_commit}, mode {m3.source.mode};{" "}
        {m3.source.statistics_recomputed.toLocaleString("en-US")} statistics and {m3.source.ensemble_checks.toLocaleString("en-US")} ensemble checks recomputed at export; {m3.source.shared_inputs_verified.length} shared M2
        inputs verified byte-identical. Historical predictive validation: {m3.source.historical_predictive_validation}.
      </div>
    </Panel>
  );
}

/* --------------------------------------------------------------------------- 2036 dot strip, one dot per analogue */
function AnalogueStrip({ values, windows, fmt, color, fees, replay }: { values: number[]; windows: Array<number | null>; fmt: (v: number) => string; color: string; fees: number[]; replay: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const seen = useInView(ref, { threshold: 0.3 });
  const reduced = useReducedMotion();
  const lo = Math.min(...values);
  const hi = Math.max(...values);
  const tight = hi - lo < 1e-6 * Math.max(1, Math.abs(hi));
  const W = 268;
  const pad = 10;
  const dom: [number, number] = tight ? [lo - 1, hi + 1] : [lo - (hi - lo) * 0.15, hi + (hi - lo) * 0.15];
  const sx = (v: number) => pad + ((v - dom[0]) / (dom[1] - dom[0])) * (W - 2 * pad);
  const visibleFees = fees.filter((f) => f >= dom[0] && f <= dom[1]);
  return (
    <div ref={ref}>
      <div className="eyebrow mb-1 text-[9px]!">Each analogue · Dec 2036</div>
      <svg width="100%" viewBox={`0 0 ${W} 46`} className="overflow-visible" role="img" aria-label={`2036 values of ${values.length} analogues from ${fmt(lo)} to ${fmt(hi)}`}>
        <line x1={pad} x2={W - pad} y1={22} y2={22} stroke="#26374f" />
        {visibleFees.map((f) => (
          <g key={f}>
            <line x1={sx(f)} x2={sx(f)} y1={8} y2={36} stroke={FEE_COLOR[f]} strokeDasharray="2 3" strokeOpacity={0.7} />
            <text x={sx(f)} y={6} textAnchor="middle" className="fill-current font-mono text-[8px]" style={{ color: FEE_COLOR[f] }}>
              €{f}
            </text>
          </g>
        ))}
        {values.map((v, i) => (
          <motion.circle
            key={`${replay}${i}`}
            cx={sx(v)}
            cy={22 + ((i % 3) - 1) * 5}
            fill={color}
            fillOpacity={0.85}
            initial={reduced ? false : { r: 0, opacity: 0 }}
            animate={seen ? { r: 3.4, opacity: 1 } : {}}
            transition={{ delay: reduced ? 0 : 0.05 * i, type: "spring", stiffness: 320, damping: 18 }}
          >
            <title>
              Analogue {windows[i]}: {fmt(v)}
            </title>
          </motion.circle>
        ))}
        <text x={pad} y={45} className="fill-current font-mono text-[8px] text-mute">
          {fmt(lo)}
        </text>
        <text x={W - pad} y={45} textAnchor="end" className="fill-current font-mono text-[8px] text-mute">
          {fmt(hi)}
        </text>
      </svg>
      {tight && <div className="text-[10.5px] text-mute">All {values.length} analogues give the same value.</div>}
    </div>
  );
}

/* --------------------------------------------------------------------------- first-reached table (non-monotone) */
function describe(hs: M3History[], n: number) {
  return hs.map((h, i) => {
    const first = h.first_reached ? monthLabel(h.first_reached) : "Not by Dec 2036";
    const spells = h.infeasible_spells?.length ? ` · infeasible again ${h.infeasible_spells.map(([a, b]) => `${monthLabel(a)}–${monthLabel(b)}`).join(", ")}` : "";
    const unknown = h.unknown_months.length ? ` · ${h.unknown_months.length} months unknown` : "";
    return (
      <div key={i} className={h.first_reached ? "text-ink" : "text-mute"}>
        {first}
        <span className="text-mute">
          {spells}
          {unknown}
        </span>
        {hs.length > 1 && (
          <span className="num ml-1 text-[10px] text-amber">
            ({h.draws}/{n})
          </span>
        )}
      </div>
    );
  });
}

const MEASURES: Array<{ id: M3Measure; label: string }> = [
  { id: "cost_feasible", label: "Cost-feasible (full basket, sustainable fee ≤ plan)" },
  { id: "commercial_feasible", label: "Posted ≤ plan · real 2026 EUR · full basket" },
  { id: "commercial_feasible_nominal", label: "Posted ≤ plan · nominal EUR · full basket" },
];

function ThresholdTable({ c, n }: { c: M3Case; n: number }) {
  const get = (measure: string, fee: number) => c.thresholds.find((t) => t.measure === measure && t.fee_eur === fee);
  return (
    <div className="overflow-x-auto border-t border-line px-4 py-3">
      <div className="eyebrow mb-2 text-[9px]!">First month a plan works · monthly, non-monotone · three measures</div>
      <table className="w-full min-w-[760px] text-[12px]">
        <thead>
          <tr className="text-left font-mono text-[9.5px] uppercase tracking-[0.12em] text-mute">
            <th className="py-1.5 pr-3 font-normal">Plan</th>
            {MEASURES.map((m) => (
              <th key={m.id} className="py-1.5 pr-3 font-normal">
                {m.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {ALL_FEES.map((f) => (
            <tr key={f} className="border-t border-line/70 align-top">
              <td className="py-2 pr-3">
                <span className="num" style={{ color: FEE_COLOR[f] }}>
                  €{f}
                </span>
              </td>
              {MEASURES.map((m) => {
                const t = get(m.id, f);
                return (
                  <td key={m.id} className="py-2 pr-3">
                    {t ? describe(t.histories, n) : "—"}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-1 text-[10.5px] text-mute">
        Where analogues disagree, the number of analogues sharing each history is shown in amber. A plan can work and then fail again; spells are listed. Months where the basket is not fully served never count as
        feasible; months the engine marks unknown are listed separately. The nominal measure applies the ASSUMED HICP path to the real posted price.
      </p>
    </div>
  );
}

/* --------------------------------------------------------------------------- event shocks: paired differences */
type ImpactMetric = "sustainable" | "commercial" | "capacity";
const IMPACT_LABEL: Record<ImpactMetric, string> = { sustainable: "sustainable fee", commercial: "posted price", capacity: "capacity per subscriber" };
function EventImpacts({ m3, basis, tier }: { m3: M3Paths; basis: Basis; tier: string }) {
  const [id, setId] = useState(m3.events[0]?.id ?? "");
  const [metric, setMetric] = useState<ImpactMetric>("commercial");
  const ev = m3.events.find((e) => e.id === id) ?? m3.events[0];
  const cell = ev?.impacts[`${basis}|${tier}`];
  const values = cell?.[metric] ?? [];
  const IMPACT_METRICS = ["sustainable", "commercial", "capacity"] as const;
  const moves = (e: M3Event | undefined, m: ImpactMetric) => (e?.impacts[`${basis}|${tier}`]?.[m] ?? []).some((v) => v !== null && Math.abs(v) > 1e-9);
  const moved = IMPACT_METRICS.filter((m) => moves(ev, m));
  const pick = (e: M3Event) => {
    setId(e.id);
    if (!moves(e, metric)) {
      const first = IMPACT_METRICS.find((m) => moves(e, m));
      if (first) setMetric(first);
    }
  };
  const reason =
    moved.length > 0
      ? `It moves the ${moved.map((m) => IMPACT_LABEL[m]).join(" and ")} instead.`
      : ev?.id === "compute_demand"
        ? "No consumer effect, by design: residual capacity is assumed sold at sustainable cost (BRAIN #11)."
        : basis === "Rental" && ev?.id === "electricity"
          ? "Rental quotes already include power, so an electricity shock does not reach Rental costs."
          : "No effect on any consumer metric for this basis and basket.";
  return (
    <div className="border-t border-line px-4 py-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="eyebrow text-[9px]!">Event shocks · {m3.scenarios.find((s) => s.id === m3.impacts_scenario)?.label} + one event · same analogue, with minus without</div>
        <Segmented size="sm" label="M3 impact metric" value={metric} onChange={setMetric} options={[{ value: "sustainable", label: "Sustainable" }, { value: "commercial", label: "Posted" }, { value: "capacity", label: "Capacity" }]} />
      </div>
      <div className="mb-3 flex flex-wrap gap-1.5">
        {m3.events.map((e) => (
          <button
            key={e.id}
            onClick={() => pick(e)}
            aria-pressed={e.id === id}
            className={`rounded-sm border px-2 py-1 text-[11px] transition-colors ${e.id === id ? "border-cyan/60 bg-cyan/10 text-cyan" : "border-line text-ink-2 hover:border-line-2 hover:text-ink"}`}
          >
            {e.label}
          </button>
        ))}
      </div>
      {ev && (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)]">
          <EventMechanism ev={ev} />
          <DeltaBars years={m3.years} values={values} metric={metric} replay={`${id}${basis}${tier}${metric}`} empty={`This event does not change the ${IMPACT_LABEL[metric]}. ${reason}`} />
        </div>
      )}
    </div>
  );
}

function EventMechanism({ ev }: { ev: M3Event }) {
  const reduced = useReducedMotion();
  const end = ev.duration_months === null ? "held to 2036" : `${ev.duration_months} months at peak, ${ev.recovery_months} months recovery`;
  return (
    <div>
      <div className="mb-2 text-[11.5px] text-ink-2">
        Starts <span className="text-ink">{monthFromIndex(ev.start_month)}</span>, ramps over {ev.ramp_months} months, {end}
        {ev.persistence ? `, ${Math.round(ev.persistence * 100)}% persists` : ""}.
      </div>
      <div className="mb-2 flex flex-wrap gap-1">
        {Object.entries(ev.severity).map(([k, v]) => (
          <span key={k} className="rounded-sm border border-amber/30 bg-amber/[0.06] px-1.5 py-0.5 font-mono text-[10px] text-amber">
            {k} {v}
          </span>
        ))}
        <Badge kind="ASSUMED" />
      </div>
      <ol className="space-y-1">
        {ev.mechanism.map((stage, i) => (
          <motion.li
            key={`${ev.id}${i}`}
            initial={reduced ? false : { opacity: 0, x: -8 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: reduced ? 0 : 0.12 * i }}
            className="flex items-center gap-2 text-[12px] text-ink-2"
          >
            <span className="num w-4 text-[10px] text-cyan">{i + 1}</span>
            {i > 0 && <ArrowRight size={10} className="text-mute" />}
            {stage}
          </motion.li>
        ))}
      </ol>
      <p className="mt-2 text-[10.5px] leading-relaxed text-mute">Mechanism stages are the engine&apos;s configured channels. Timing and severity are ASSUMED; no causal coefficient or event probability is estimated.</p>
    </div>
  );
}

function DeltaBars({ years, values, metric, replay, empty }: { years: number[]; values: Array<number | null>; metric: ImpactMetric; replay: string; empty: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const seen = useInView(ref, { threshold: 0.3 });
  const reduced = useReducedMotion();
  // Missing stays missing: null years get no bar and an "n/a" tick, never a zero.
  const known = values.filter((v): v is number => v !== null);
  const maxAbs = known.length ? Math.max(...known.map(Math.abs)) : 0;
  // Sized for the full-width M3 block (≈700 px), so viewBox scaling keeps labels near their nominal 10 px.
  const W = 680;
  const H = 170;
  const mid = H / 2;
  const G = 64; // label gutter
  const bw = (W - G - 6) / years.length;
  const sign = (v: number) => (v > 0 ? "+" : v < 0 ? "−" : "");
  const fmt =
    metric === "capacity"
      ? (v: number) => `${sign(v)}${Math.abs(v).toFixed(2)} bk`
      : (v: number) => `${sign(v)}€${Math.abs(v).toFixed(Math.abs(v) >= 0.1 || v === 0 ? 2 : 3)}`;
  // Costs up = adverse (red); capacity up = favourable (green).
  const tone = (v: number) => ((metric === "capacity" ? v > 0 : v < 0) ? "#34e0a1" : "#ff5c6c");
  if (maxAbs < 1e-9) {
    return (
      <div ref={ref} className="flex min-h-[170px] items-center justify-center rounded-sm border border-dashed border-line-2 p-4 text-center text-[12px] text-mute">
        {known.length ? empty : "n/a: no data for this event, basis and basket."}
      </div>
    );
  }
  return (
    <div ref={ref}>
      <svg width="100%" viewBox={`0 0 ${W} ${H + 18}`} role="img" aria-label={`Yearly change in ${IMPACT_LABEL[metric]}, from ${fmt(-maxAbs)} to ${fmt(maxAbs)}`}>
        <line x1={G - 4} x2={W - 6} y1={mid} y2={mid} stroke="#26374f" />
        <line x1={G - 4} x2={G - 4} y1={8} y2={H - 8} stroke="#1c2a3f" />
        <text x={G - 8} y={8} dy="0.32em" textAnchor="end" className="num fill-current text-[10px] text-mute">
          {fmt(maxAbs)}
        </text>
        <text x={G - 8} y={mid} dy="0.32em" textAnchor="end" className="num fill-current text-[10px] text-ink-2">
          0
        </text>
        <text x={G - 8} y={H - 8} dy="0.32em" textAnchor="end" className="num fill-current text-[10px] text-mute">
          {fmt(-maxAbs)}
        </text>
        {values.map((v, i) => {
          const xPos = G + i * bw;
          return (
            <g key={`${replay}${i}`}>
              {v === null ? (
                <text x={xPos + (bw - 6) / 2} y={mid - 4} textAnchor="middle" className="num fill-current text-[9px] text-faint">
                  n/a
                </text>
              ) : (
                <motion.rect
                  x={xPos}
                  width={bw - 6}
                  rx={1}
                  fill={tone(v)}
                  fillOpacity={0.8}
                  initial={reduced ? false : { y: mid, height: 0 }}
                  animate={seen ? { y: v >= 0 ? mid - (Math.abs(v) / maxAbs) * (mid - 8) : mid, height: (Math.abs(v) / maxAbs) * (mid - 8) } : {}}
                  transition={{ delay: reduced ? 0 : 0.04 * i, duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
                >
                  <title>
                    {years[i]}: {fmt(v)}
                  </title>
                </motion.rect>
              )}
              <text x={xPos + (bw - 6) / 2} y={H + 14} textAnchor="middle" className="num fill-current text-[10px] text-mute">
                {String(years[i]).slice(2)}
              </text>
            </g>
          );
        })}
      </svg>
      <p className="text-[10.5px] text-mute">Mean over analogues of (with event − without), December of each year. Red: adverse for subscribers; green: favourable. n/a: no data.</p>
    </div>
  );
}
