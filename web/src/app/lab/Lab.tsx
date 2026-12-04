"use client";

import { FlaskConical } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Tornado, type TornadoRow } from "@/components/charts/Small";
import { AnimatedNumber, Badge, Disclosure, EmptyState, Loading, Panel, ReplayButton, Segmented, Slider, Switch } from "@/components/ui";
import { ENSEMBLE_EYEBROW, EnsembleBlock, EnsembleExplorer } from "@/components/m3/Ensemble";
import { M3Explorer } from "@/components/m3/M3Explorer";
import { envelopeFor, PathField, ReachTable, SCENARIO_GROUPS, TrajectoryChart } from "@/components/trajectory";
import type { M3Paths, Scenarios, Sensitivity } from "@/lib/contract";
import { ready, useDataset } from "@/lib/data";
import { type Assumptions, defaults, EFF_30, EFF_ZERO, findSeries, inferenceCost, reach, sustainable } from "@/lib/econ";
import { monthLabel, monthsBetween } from "@/lib/format";

type Basis = "Owned" | "Rental";
interface LabState {
  scenario: string;
  basis: Basis;
  eff: string;
  regime: string;
}

const PRESETS: Array<{ id: string; label: string; desc: string; state: LabState }> = [
  { id: "abundance", label: "Infrastructure Abundance", desc: "GPU rental discount 75% · 30%/yr efficiency · competitive pass-through", state: { scenario: "GPU rental discount 75%", basis: "Rental", eff: EFF_30, regime: "Competitive pass-through" } },
  { id: "balanced", label: "Balanced Growth", desc: "No events · 30%/yr efficiency · sticky pricing", state: { scenario: "No events", basis: "Rental", eff: EFF_30, regime: "Sticky pricing" } },
  { id: "scarcity", label: "Infrastructure Scarcity", desc: "Combined adverse scenario · no efficiency progress · scarcity rationing", state: { scenario: "Combined adverse scenario", basis: "Rental", eff: EFF_ZERO, regime: "Scarcity and rationing" } },
];

export function Lab() {
  const scen = ready(useDataset("scenarios"));
  const sens = ready(useDataset("sensitivity"));
  const m3 = useDataset("m3_paths");
  if (!scen || !sens) return <Loading />;
  return <LabBody scen={scen} sens={sens} m3={m3.status === "ready" ? m3.data : null} />;
}

function LabBody({ scen, sens, m3 }: { scen: Scenarios; sens: Sensitivity; m3: M3Paths | null }) {
  const def = defaults(scen);
  const [st, setSt] = useState<LabState>(PRESETS[1].state);
  const [preset, setPreset] = useState<string>("balanced");
  const [a, setA] = useState<Assumptions>(def);
  const [replay, setReplay] = useState(0);
  const [presetNonce, setPresetNonce] = useState(0);
  const set = (p: Partial<LabState>) => {
    setSt((s) => ({ ...s, ...p }));
    setPreset("custom");
  };
  const setAs = (p: Partial<Assumptions>) => {
    setA((s) => ({ ...s, ...p }));
    setPreset("custom");
  };
  const s = findSeries(scen, st.basis, st.eff, st.scenario)!;
  const isDefault = a.load === def.load && a.overhead === def.overhead && a.margin === def.margin;

  const n = scen.months.length;
  const f0 = sustainable(s.eur_per_basket[0], a);
  const f1 = sustainable(s.eur_per_basket[n - 1], a);
  const i1 = inferenceCost(s.eur_per_basket[n - 1], a);
  const c0 = s.eur_per_basket[0];
  const c1 = s.eur_per_basket[n - 1];
  const red = c0 && c1 !== null ? 1 - c1 / c0 : null;

  return (
    <div className="mx-auto max-w-[1480px] px-5 pb-10 pt-24 md:px-8">
      {/* header */}
      <div className="mb-8 grid gap-6 lg:grid-cols-[1fr_auto] lg:items-end">
        <div>
          <div className="eyebrow mb-4 flex items-center gap-3">
            <FlaskConical size={13} className="text-cyan" /> Scenario laboratory
          </div>
          <h1 className="font-display text-[clamp(2.4rem,5vw,4.4rem)] leading-[0.95] tracking-[-0.015em]">
            Stress-test the price of a <em className="text-cyan">subscription</em>.
          </h1>
          <p className="mt-4 max-w-2xl text-[15px] leading-relaxed text-ink-2">
            Every path below is an engine output from the deterministic M2.2 simulator. Your sliders change only the documented feasibility identity applied to those outputs. Below them, M3 replays historical electricity analogues through each scenario and enumerates a declared grid of settings: ranges and shares of that grid, never probabilities.
          </p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          <Badge kind="CONDITIONAL" />
          <Badge kind="ASSUMED" />
          <Badge kind="INCONCLUSIVE" />
        </div>
      </div>

      {/* presets */}
      <div className="mb-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
        {PRESETS.map((p) => (
          <button
            key={p.id}
            onClick={() => {
              setSt(p.state);
              setA(def);
              setPreset(p.id);
              setReplay((r) => r + 1);
              setPresetNonce((k) => k + 1);
            }}
            aria-pressed={preset === p.id}
            className={`group relative overflow-hidden rounded-[4px] border px-4 py-3 text-left transition-all ${preset === p.id ? "border-cyan/60 bg-cyan/[0.06] shadow-[0_0_30px_-10px_rgb(62_230_255/0.6)]" : "border-line bg-panel/50 hover:border-line-2"}`}
          >
            <div className={`text-[13px] ${preset === p.id ? "text-cyan" : "text-ink"}`}>{p.label}</div>
            <div className="mt-0.5 text-[11px] leading-snug text-mute">{p.desc}</div>
          </button>
        ))}
        <div className={`rounded-[4px] border px-4 py-3 ${preset === "custom" ? "border-amber/50 bg-amber/[0.05]" : "border-dashed border-line"}`}>
          <div className={`text-[13px] ${preset === "custom" ? "text-amber" : "text-ink-2"}`}>Custom Scenario</div>
          <div className="mt-0.5 text-[11px] leading-snug text-mute">Presets are named combinations of existing ASSUMED engine scenarios, not estimates.</div>
        </div>
      </div>

      <div className="grid gap-4 xl:grid-cols-[300px_minmax(0,1fr)_320px]">
        {/* controls */}
        <Panel title="Assumptions" meta={<button className="font-mono text-[10px] uppercase tracking-[0.12em] text-mute hover:text-cyan" onClick={() => setAs(def)}>reset</button>}>
          <div className="space-y-5 p-4">
            <div className="space-y-2">
              <div className="eyebrow text-[9px]!">Cost basis</div>
              <Segmented label="Lab cost basis" value={st.basis} onChange={(v) => set({ basis: v })} options={[{ value: "Owned", label: "Owned" }, { value: "Rental", label: "Rental" }]} />
            </div>
            <div className="space-y-2">
              <div className="eyebrow text-[9px]!">Technological efficiency</div>
              <Segmented label="Lab efficiency" value={st.eff} onChange={(v) => set({ eff: v })} options={[{ value: EFF_ZERO, label: "0%/yr" }, { value: EFF_30, label: "30%/yr" }]} />
            </div>
            <div className="space-y-2">
              <div className="eyebrow text-[9px]!">Competitive intensity → commercial regime</div>
              <select
                aria-label="Commercial regime"
                value={st.regime}
                onChange={(e) => set({ regime: e.target.value })}
                className="w-full rounded-sm border border-line bg-void px-2 py-1.5 text-[12px] text-ink-2"
              >
                {scen.regimes.map((r) => (
                  <option key={r}>{r}</option>
                ))}
              </select>
            </div>
            <div className="space-y-4 border-t border-line pt-4">
              <Slider label="Consumption per subscriber" value={a.load} min={0.5} max={6} step={0.1} onChange={(v) => setAs({ load: v })} format={(v) => `${v.toFixed(1)} baskets`} hint="Baskets of work per subscriber-month. Default 2 = 100 sessions + 5 agent jobs." />
              <Slider label="Commercial margin" value={a.margin} min={0} max={0.6} step={0.01} onChange={(v) => setAs({ margin: v })} format={(v) => `${Math.round(v * 100)}%`} />
              <Slider label="Non-inference overhead" value={a.overhead} min={0} max={6} step={0.1} onChange={(v) => setAs({ overhead: v })} format={(v) => `€${v.toFixed(2)}`} hint="Payments, support, storage, R&D allocation per subscriber-month." />
            </div>
            <Disclosure title={<span className="text-[12px]">Why no sliders for hardware, energy, demand, life?</span>}>
              Those inputs change the engine&apos;s own simulation, which only the Python backend may run. The browser selects among precomputed engine scenarios instead (event list), and the GPU-life and cost-of-capital sweep is shown from the M2.3 outputs in the Commodity section. The M3 panels
              replay observed electricity history and enumerate a declared grid of ASSUMED settings; every other input stays a named scenario assumption.
            </Disclosure>
          </div>
        </Panel>

        {/* main */}
        <div className="flex min-w-0 flex-col gap-4">
          <Panel ticks title={`${st.scenario} · ${st.basis} · ${st.eff.includes("30") ? "30%/yr" : "0%/yr"}`} meta={<ReplayButton onClick={() => setReplay((r) => r + 1)} />}>
            <div className="grid grid-cols-2 gap-4 border-b border-line px-4 py-4 md:grid-cols-4">
              <Metric label={`Sustainable fee · ${monthLabel(scen.months[0])}`} v={f0} tone="text-cyan" />
              <Metric label={`Sustainable fee · ${monthLabel(scen.months[n - 1])}`} v={f1} tone="text-cyan" />
              <Metric label={`Inference cost · ${monthLabel(scen.months[n - 1])}`} v={i1} tone="text-emerald" />
              <Metric label={`Unit-cost change ${scen.months[0].slice(0, 4)}→${scen.months[n - 1].slice(2, 4)}`} v={red === null ? null : -red * 100} fmt={(x) => `${x > 0 ? "+" : ""}${x.toFixed(0)}%`} tone={red && red > 0 ? "text-emerald" : "text-amber"} />
            </div>
            <div className="p-3">
              <TrajectoryChart scen={scen} series={s} scenarioName={st.scenario} regime={st.regime} a={a} envelope={envelopeFor(scen, st.basis, st.eff)} height={380} replay={`${replay}${st.scenario}${st.basis}${st.eff}`} />
            </div>
            {!isDefault && (
              <div className="border-t border-line px-4 py-2 text-[11px] text-amber">
                Custom identity inputs. Engine thresholds were computed at load {def.load}, overhead €{def.overhead}, margin {def.margin * 100}%. The commercial regime line is engine output at defaults.
              </div>
            )}
          </Panel>

          <FieldPanel scen={scen} basis={st.basis} eff={st.eff} selected={st.scenario} a={a} replay={replay} />
        </div>

        {/* right */}
        <div className="flex flex-col gap-4">
          <Panel title="Event scenario">
            <div className="max-h-[360px] overflow-y-auto p-2">
              {SCENARIO_GROUPS.map((g) => (
                <div key={g.group} className="mb-1">
                  <div className="eyebrow px-2 py-1 text-[9px]!">{g.group}</div>
                  {g.items.map((it) => (
                    <button
                      key={it}
                      onClick={() => set({ scenario: it })}
                      aria-pressed={it === st.scenario}
                      className={`flex w-full items-center justify-between rounded-sm px-2 py-1.5 text-left text-[12px] transition-colors ${it === st.scenario ? "bg-cyan/10 text-cyan" : "text-ink-2 hover:bg-panel-2 hover:text-ink"}`}
                    >
                      {it.replace(" (ASSUMED mapping to grid_delay)", " †").replace(" (clipping demo)", " ‡")}
                    </button>
                  ))}
                </div>
              ))}
              <p className="px-2 pt-1 text-[10px] leading-relaxed text-faint">† ASSUMED mapping of credit conditions to grid_delay. ‡ demonstrates clipping of overlapping events to registry bounds.</p>
            </div>
          </Panel>
          <Panel title="Viability of €100 · €20 · €10 · €5 plans" meta={<Badge kind="CONDITIONAL" />}>
            <div className="px-4 pb-3">
              <ReachTable scen={scen} series={s} a={a} />
            </div>
          </Panel>
        </div>
      </div>

      {/* M3: full-width block */}
      <section aria-labelledby="m3-heading" className="mt-14">
        <div className="mb-5">
          <div className="eyebrow mb-3 flex items-center gap-3">
            <span className="text-cyan">M3</span> · Range across history · default setting
          </div>
          <h2 id="m3-heading" className="font-display text-[clamp(1.8rem,3.4vw,2.9rem)] leading-[1]">
            {m3 ? m3.cases[0]?.windows.length : "Historical"} electricity analogues, <em className="text-cyan">enumerated exactly</em>
          </h2>
          <p className="mt-3 max-w-3xl text-[13.5px] leading-relaxed text-ink-2">
            Each observed electricity history is replayed once through the selected scenario at the default setting. The spread shows what history alone moves; the scenario is a named assumption. Money is real 2026 EUR, net of VAT. Ranges,
            never probabilities.
          </p>
        </div>
        {m3 ? (
          <M3Explorer m3={m3} scenarioId={preset === "custom" ? undefined : preset} basis={st.basis} syncKey={presetNonce} />
        ) : (
          <Panel title="M3 · default setting">
            <div className="p-4">
              <EmptyState title="M3 outputs not exported">
                m3_paths.json is absent. Run python web/scripts/export_frontend_data.py --m3 PATH/TO/exports/v2 to add the conditional M3 panel.
              </EmptyState>
            </div>
          </Panel>
        )}
      </section>

      <section id="ensemble" aria-labelledby="ensemble-heading" className="mt-14 scroll-mt-20">
        <div className="mb-5">
          <div className="eyebrow mb-3 flex items-center gap-3">
            {ENSEMBLE_EYEBROW}
          </div>
          <h2 id="ensemble-heading" className="font-display text-[clamp(1.8rem,3.4vw,2.9rem)] leading-[1]">
            Every declared setting × every analogue, <em className="text-cyan">enumerated</em>
          </h2>
          <p className="mt-3 max-w-3xl text-[13.5px] leading-relaxed text-ink-2">
            It looks like a Monte Carlo cloud, but nothing is drawn at random: each faint line is a distinct engine trajectory; grid points that coincide are drawn once, brighter. The grid crosses declared ASSUMED settings (pricing rule, anchor indexation, resale, overhead) with the historical electricity analogues.
            Shares are shares of that grid, not probabilities, and they change if the grid changes.
          </p>
        </div>
        <EnsembleBlock>{(ens) => <EnsembleExplorer ens={ens} scenarioId={preset === "custom" ? undefined : preset} basis={st.basis} syncKey={presetNonce} />}</EnsembleBlock>
      </section>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <TornadoPanel sens={sens} months={scen.months} labBasis={st.basis} syncKey={presetNonce} />
        <Panel ticks title="Three prices, kept apart">
          <div className="space-y-4 p-5 text-[13px] leading-relaxed text-ink-2">
            <Def c="#34e0a1" k="Inference cost" v="Load × engine cost per basket. What serving the subscriber's work costs the provider in compute." />
            <Def c="#3ee6ff" k="Sustainable subscription price" v="(Inference + overhead) / (1 − margin). The lowest fee that covers costs at the target margin. A feasibility condition, not a forecast." />
            <Def c="#e8edf4" k="Conditional commercial price" v="The fee a named regime would post (sticky, competitive pass-through, scarcity rationing, premium). An ASSUMED regime applied to engine costs." />
            <p className="border-t border-line pt-3 text-[11.5px] text-mute">
              Observed: the USD 20 flagship has not changed price. Providers adjust allowances, models and tiers instead, which these three lines do not capture.
            </p>
          </div>
        </Panel>
      </div>
    </div>
  );
}

function Def({ c, k, v }: { c: string; k: string; v: string }) {
  return (
    <div className="flex gap-3">
      <span className="mt-2 h-0.5 w-5 shrink-0" style={{ background: c, boxShadow: `0 0 8px ${c}` }} />
      <div>
        <div className="text-ink">{k}</div>
        <div className="text-[12px]">{v}</div>
      </div>
    </div>
  );
}

function Metric({ label, v, tone, fmt = (x) => `€${x.toFixed(2)}` }: { label: string; v: number | null; tone: string; fmt?: (x: number) => string }) {
  return (
    <div>
      <div className="eyebrow mb-1 text-[9px]!">{label}</div>
      <div className={`text-[26px] leading-none ${tone}`}>
        <AnimatedNumber value={v} format={fmt} duration={900} />
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ deterministic field: all real engine paths */
function FieldPanel({ scen, basis, eff, selected, a, replay }: { scen: Scenarios; basis: string; eff: string; selected: string; a: Assumptions; replay: number }) {
  const counter = useRef<HTMLSpanElement>(null);
  const [both, setBoth] = useState(true);
  const paths = useMemo(
    () => scen.series.filter((s) => s.basis === basis && (both || s.efficiency === eff)).map((s) => s.eur_per_basket.map((c) => sustainable(c, a))),
    [scen, basis, eff, both, a],
  );
  const sel = findSeries(scen, basis, eff, selected)!;
  const highlight = useMemo(() => [{ values: sel.eur_per_basket.map((c) => sustainable(c, a)), color: "#3ee6ff", label: selected }], [sel, a, selected]);
  const yMax = Math.min(40, Math.max(14, ...paths.flat().filter((v): v is number => v !== null)) * 1.1);
  return (
    <Panel
      title="Deterministic scenario field"
      meta={
        <div className="flex items-center gap-3">
          <Switch checked={both} onChange={setBoth} label="both efficiency cases" />
          <span className="num text-[10px] text-mute">
            <span ref={counter}>0</span>/{paths.length} engine paths
          </span>
        </div>
      }
    >
      <div className="p-3">
        <PathField
          months={scen.months}
          paths={paths}
          highlight={highlight}
          thresholds={[5, 10, 20]}
          yMax={yMax}
          replay={`${replay}${basis}${eff}${both}`}
          onProgress={(k) => {
            if (counter.current) counter.current.textContent = String(k);
          }}
          height={300}
        />
        <p className="px-11 pt-1 text-[11px] text-mute">
          Each faint line is the sustainable fee under one named scenario, computed from engine unit costs. Overlap brightens. Highlighted: the selected scenario. This is a set of deterministic what-ifs, not a sample from a distribution.
        </p>
      </div>
    </Panel>
  );
}

/* ------------------------------------------------------------------ tornado from M2.2 sensitivity.csv */
const PARAM_LABEL: Record<string, string> = {
  "baseline efficiency g": "Efficiency progress / yr",
  margin: "Commercial margin",
  "overhead EUR": "Overhead €/month",
  "EUR per USD": "FX (ASSUMED)",
  subscribers: "Subscribers",
  "capital_rate (Owned only)": "Cost of capital (Owned)",
  workload_rebound: "Workload rebound",
};
const PARAM_VALUE: Record<string, (v: number) => string> = {
  "baseline efficiency g": (v) => `${Math.round(v * 100)}%`,
  margin: (v) => `${Math.round(v * 100)}%`,
  "overhead EUR": (v) => `€${v.toFixed(2)}`,
  "EUR per USD": (v) => `${v.toFixed(2)} €/$`,
  subscribers: (v) => (v >= 1e6 ? `${v / 1e6}M` : `${v / 1e3}k`),
  "capital_rate (Owned only)": (v) => `${Math.round(v * 100)}%`,
};

/** Follows the lab cost basis (on change and on every preset); the local toggle can still override it afterwards. */
function TornadoPanel({ sens, months, labBasis, syncKey }: { sens: Sensitivity; months: string[]; labBasis: Basis; syncKey: number }) {
  const [basis, setBasis] = useState<Basis>(labBasis);
  useEffect(() => setBasis(labBasis), [labBasis, syncKey]);
  const [fee, setFee] = useState(5);
  const rows = sens.rows.filter((r) => r.basis === basis && r.fee_eur === fee);
  const ref = rows.find((r) => r.parameter === "reference");
  // Horizon from the dataset: "not reached" is drawn to the month after the last simulated month.
  const scenStart = months[0];
  const lastMonth = months[months.length - 1];
  const [ly, lm] = lastMonth.split("-").map(Number);
  const horizonEnd = lm === 12 ? `${ly + 1}-01` : `${ly}-${String(lm + 1).padStart(2, "0")}`;
  // Missing data stays missing: a null first-reached yields no bar. "not reached" is drawn to the end of the horizon.
  const delta = (fr: string | null): number | null => {
    if (!ref?.first_reached || fr === null) return null;
    const m = fr.startsWith("not") ? horizonEnd : fr;
    return monthsBetween(ref.first_reached, m);
  };
  const params = [...new Set(rows.filter((r) => r.parameter !== "reference").map((r) => r.parameter))];
  const tRows: TornadoRow[] = params.map((p) => {
    const label = PARAM_LABEL[p] ?? p;
    const rs = rows
      .filter((r) => r.parameter === p)
      .flatMap((r) => {
        const d = delta(r.first_reached);
        return d === null ? [] : [{ r, d }];
      });
    if (!rs.length) return { label, low: null, high: null, lowLabel: "", highLabel: "", note: "—" };
    const lo = rs.reduce((m, x) => (x.d < m.d ? x : m), rs[0]);
    const hi = rs.reduce((m, x) => (x.d > m.d ? x : m), rs[0]);
    const val = (x: typeof lo) => (x.r.value === null ? "—" : (PARAM_VALUE[p] ?? String)(x.r.value));
    const lab = (x: typeof lo) => `${val(x)} → ${x.r.first_reached?.startsWith("not") ? "never" : monthLabel(x.r.first_reached)}`;
    const same = lo.d >= 0 && hi.d <= 0;
    return { label, low: lo.d < 0 ? lo.d : 0, high: hi.d > 0 ? hi.d : 0, lowLabel: lo.d < 0 ? lab(lo) : "", highLabel: hi.d > 0 ? lab(hi) : "", note: same ? "same month" : undefined };
  });
  const allZero = tRows.every((r) => !r.low && !r.high);
  const refFirst = ref?.first_reached ? (ref.first_reached.startsWith("not") ? `not by ${monthLabel(lastMonth)}` : monthLabel(ref.first_reached)) : "—";
  // The horizon starts in Jan 2026, so a reference already reached then cannot move earlier.
  const atStart = ref?.first_reached === scenStart;
  const spellRows = rows.filter((r) => r.feasible_every_month_from && r.first_reached && !r.first_reached.startsWith("not") && r.feasible_every_month_from !== r.first_reached);
  return (
    <Panel ticks title={`Parameter sensitivity · €${fee} · ${basis} · No events`} meta={<Badge kind="CONDITIONAL" />}>
      <div className="p-4">
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <Segmented size="sm" label="Sensitivity cost basis" value={basis} onChange={setBasis} options={[{ value: "Owned", label: "Owned" }, { value: "Rental", label: "Rental" }]} />
          <Segmented size="sm" label="Sensitivity tier" value={String(fee)} onChange={(v) => setFee(Number(v))} options={[{ value: "5", label: "€5" }, { value: "10", label: "€10" }]} />
          <span className="num text-[11px] text-mute">
            reference first reached: {refFirst}
            {atStart && ` · cannot be earlier than ${monthLabel(scenStart)}`}
          </span>
        </div>
        {allZero ? (
          <EmptyState title="No movement">
            Every one-at-a-time variation leaves this tier first reached {refFirst}
            {spellRows.length
              ? ` · infeasible again in ${spellRows.length} variation${spellRows.length > 1 ? "s" : ""} before it holds every month`
              : " · no later infeasible spell"}
            .
          </EmptyState>
        ) : (
          <Tornado rows={tRows} unit="months" replay={`${basis}${fee}`} />
        )}
        <p className="mt-2 text-[11px] leading-relaxed text-mute">
          Months earlier (green) or later (amber) than the reference when one ASSUMED input changes. &quot;never&quot; is drawn to the end of the horizon; &quot;—&quot; means no data.
        </p>
      </div>
    </Panel>
  );
}
