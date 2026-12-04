"use client";

import { AnimatePresence, motion } from "motion/react";
import { FlaskConical, Layers3, Sparkles } from "lucide-react";
import { useMemo, useRef, useState } from "react";
import { Histogram, Tornado, type TornadoRow } from "@/components/charts/Small";
import { AnimatedNumber, Badge, Disclosure, EmptyState, Loading, Panel, ReplayButton, Segmented, Slider, Switch } from "@/components/ui";
import { envelopeFor, FEE_COLOR, PathField, ReachTable, SCENARIO_GROUPS, TrajectoryChart } from "@/components/trajectory";
import type { Scenarios, Sensitivity } from "@/lib/contract";
import { ready, useDataset } from "@/lib/data";
import { type Assumptions, defaults, EFF_30, EFF_ZERO, findSeries, inferenceCost, reach, sustainable } from "@/lib/econ";
import { monthsBetween } from "@/lib/format";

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
  return <LabBody scen={scen} sens={sens} m3Available={m3.status === "ready"} />;
}

function LabBody({ scen, sens, m3Available }: { scen: Scenarios; sens: Sensitivity; m3Available: boolean }) {
  const def = defaults(scen);
  const [st, setSt] = useState<LabState>(PRESETS[1].state);
  const [preset, setPreset] = useState<string>("balanced");
  const [a, setA] = useState<Assumptions>(def);
  const [replay, setReplay] = useState(0);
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
            Every path below is an engine output from the deterministic M2.2 simulator. Your sliders change only the documented feasibility identity applied to those outputs. Probability distributions arrive with M3.
          </p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          <Badge kind="CONDITIONAL" />
          <Badge kind="ASSUMED" />
          <Badge kind="SYNTHETIC" />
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
              <Segmented label="Cost basis" value={st.basis} onChange={(v) => set({ basis: v })} options={[{ value: "Rental", label: "GPU rental" }, { value: "Owned", label: "Owned" }]} />
            </div>
            <div className="space-y-2">
              <div className="eyebrow text-[9px]!">Technological efficiency</div>
              <Segmented label="Efficiency" value={st.eff} onChange={(v) => set({ eff: v })} options={[{ value: EFF_ZERO, label: "0%/yr" }, { value: EFF_30, label: "30%/yr" }]} />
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
              Those inputs change the engine&apos;s own simulation, which only the Python backend may run. The browser selects among precomputed engine scenarios instead (event list), and the GPU-life and cost-of-capital sweep is shown from the M2.3 outputs in the Commodity section. Continuous
              versions require M3 outputs (FRONTEND_DATA_CONTRACT.md §M3).
            </Disclosure>
          </div>
        </Panel>

        {/* main */}
        <div className="flex min-w-0 flex-col gap-4">
          <Panel ticks title={`${st.scenario} · ${st.basis} · ${st.eff.includes("30") ? "30%/yr" : "0%/yr"}`} meta={<ReplayButton onClick={() => setReplay((r) => r + 1)} />}>
            <div className="grid grid-cols-2 gap-4 border-b border-line px-4 py-4 md:grid-cols-4">
              <Metric label="Sustainable fee · Jan 2026" v={f0} tone="text-cyan" />
              <Metric label="Sustainable fee · Dec 2036" v={f1} tone="text-cyan" />
              <Metric label="Inference cost · Dec 2036" v={i1} tone="text-emerald" />
              <Metric label="Unit-cost change 2026→36" v={red === null ? null : -red * 100} fmt={(x) => `${x > 0 ? "+" : ""}${x.toFixed(0)}%`} tone={red && red > 0 ? "text-emerald" : "text-amber"} />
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
          <M3Panel scen={scen} series={s.eur_per_basket.map((c) => sustainable(c, a))} available={m3Available} />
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

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Panel ticks title="Parameter sensitivity · €5 on GPU rental · No events" meta={<Badge kind="CONDITIONAL" />}>
          <TornadoPanel sens={sens} />
        </Panel>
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

/* ------------------------------------------------------------------ M3 panel (pending) + synthetic preview */
function mulberry32(a: number) {
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function M3Panel({ scen, series, available }: { scen: Scenarios; series: Array<number | null>; available: boolean }) {
  const [demo, setDemo] = useState(false);
  const [seed, setSeed] = useState(7);
  const counter = useRef<HTMLSpanElement>(null);
  const N = 1500;
  const synth = useMemo(() => {
    if (!demo) return null;
    // Purely visual: multiplicative random walk around the selected engine path. NOT a model.
    const rnd = mulberry32(seed);
    const gauss = () => Math.sqrt(-2 * Math.log(rnd() + 1e-12)) * Math.cos(2 * Math.PI * rnd());
    const T = series.length;
    const paths: number[][] = [];
    for (let p = 0; p < N; p++) {
      let z = 0;
      const row: number[] = [];
      for (let t = 0; t < T; t++) {
        z += gauss() * 0.035;
        const base = series[t] ?? series[0] ?? 0;
        row.push(base * Math.exp(z - 0.5 * 0.035 * 0.035 * t));
      }
      paths.push(row);
    }
    const q = (k: number) => Array.from({ length: T }, (_, t) => {
      const col = paths.map((r) => r[t]).sort((x, y) => x - y);
      return col[Math.floor(k * (col.length - 1))];
    });
    const last = paths.map((r) => r[T - 1]);
    const lo = Math.min(...last);
    const hi = Math.max(...last);
    const B = 36;
    const bins = Array.from({ length: B }, (_, i) => ({ x0: lo + ((hi - lo) * i) / B, x1: lo + ((hi - lo) * (i + 1)) / B, count: 0 }));
    for (const v of last) bins[Math.min(B - 1, Math.floor(((v - lo) / (hi - lo || 1)) * B))].count++;
    const share = (f: number) => last.filter((v) => v <= f).length / N;
    return { paths, quantiles: { p10: q(0.1), p50: q(0.5), p90: q(0.9) }, bins, share };
  }, [demo, seed, series]);

  return (
    <Panel
      title={
        <span className="flex items-center gap-2">
          <Layers3 size={12} /> Monte Carlo distribution · M3
        </span>
      }
      meta={
        <div className="flex items-center gap-3">
          {demo && <ReplayButton onClick={() => setSeed((s) => s + 1)} label="Resample" />}
          <Switch checked={demo} onChange={setDemo} label="Synthetic preview" />
        </div>
      }
    >
      <AnimatePresence mode="wait">
        {!demo ? (
          <motion.div key="empty" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="p-4">
            <EmptyState title={available ? "M3 outputs detected" : "Awaiting M3 constrained Monte Carlo"}>
              {available
                ? "m3_paths.json is present. Rendering of validated M3 outputs is wired to the contract in FRONTEND_DATA_CONTRACT.md."
                : "The backend has not produced sampled paths. AGENTS.md requires a defensible source for every sampling distribution and scenario-conditional quantiles only. Toggle the synthetic preview to see how the visualisation will behave; it is not data."}
            </EmptyState>
          </motion.div>
        ) : (
          synth && (
            <motion.div key="demo" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="hatch-demo">
              <div className="flex items-center gap-2 border-b border-red/30 bg-red/[0.06] px-4 py-2 text-[11px] text-red">
                <Sparkles size={12} /> SYNTHETIC PREVIEW — random noise around the selected engine path, generated in your browser (seed {seed}). Not a model, not a probability.
              </div>
              <div className="grid gap-0 lg:grid-cols-[minmax(0,1fr)_280px]">
                <div className="p-3">
                  <PathField
                    months={scen.months}
                    paths={synth.paths}
                    quantiles={synth.quantiles}
                    thresholds={[5, 10, 20]}
                    yMax={Math.max(14, ...synth.quantiles.p90) * 1.15}
                    synthetic
                    color="255,140,150"
                    replay={seed}
                    height={300}
                    onProgress={(k) => {
                      if (counter.current) counter.current.textContent = k.toLocaleString("en-US");
                    }}
                  />
                </div>
                <div className="space-y-4 border-t border-line p-4 lg:border-l lg:border-t-0">
                  <div>
                    <div className="eyebrow text-[9px]!">Paths drawn</div>
                    <div className="num text-2xl text-ink">
                      <span ref={counter}>0</span>
                      <span className="text-sm text-mute"> / {N.toLocaleString("en-US")}</span>
                    </div>
                  </div>
                  <div className="grid grid-cols-3 gap-2">
                    {(["p10", "p50", "p90"] as const).map((k) => (
                      <div key={k}>
                        <div className="eyebrow text-[9px]!">{k.toUpperCase()} 2036</div>
                        <div className="text-[15px] text-ink">
                          <AnimatedNumber value={synth.quantiles[k][synth.quantiles[k].length - 1]} format={(x) => `€${x.toFixed(2)}`} />
                        </div>
                      </div>
                    ))}
                  </div>
                  <div>
                    <div className="eyebrow mb-1 text-[9px]!">Final-month histogram</div>
                    <Histogram bins={synth.bins} format={(x) => `€${x.toFixed(0)}`} color="#ff8c96" replay={seed} height={120} markers={[5, 10].map((f) => ({ value: f, label: `€${f}`, color: FEE_COLOR[f] }))} />
                  </div>
                  <div className="space-y-1">
                    {[5, 10, 20].map((f) => (
                      <div key={f} className="flex items-center justify-between text-[11px]">
                        <span style={{ color: FEE_COLOR[f] }}>≤ €{f} in Dec 2036</span>
                        <span className="num text-ink-2">
                          <AnimatedNumber value={synth.share(f) * 100} format={(x) => `${x.toFixed(0)}% of demo paths`} />
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </motion.div>
          )
        )}
      </AnimatePresence>
    </Panel>
  );
}

/* ------------------------------------------------------------------ tornado from M2.2 sensitivity.csv */
function TornadoPanel({ sens }: { sens: Sensitivity }) {
  const [basis, setBasis] = useState<"Rental" | "Owned">("Rental");
  const [fee, setFee] = useState(5);
  const rows = sens.rows.filter((r) => r.basis === basis && r.fee_eur === fee);
  const ref = rows.find((r) => r.parameter === "reference");
  const horizonEnd = "2037-01";
  const delta = (fr: string | null) => {
    if (!ref?.first_reached) return null;
    const m = fr && !fr.startsWith("not") ? fr : horizonEnd;
    return monthsBetween(ref.first_reached, m);
  };
  const params = [...new Set(rows.filter((r) => r.parameter !== "reference").map((r) => r.parameter))];
  const tRows: TornadoRow[] = params.map((p) => {
    const rs = rows.filter((r) => r.parameter === p).map((r) => ({ r, d: delta(r.first_reached) ?? 0 }));
    const lo = rs.reduce((m, x) => (x.d < m.d ? x : m), rs[0]);
    const hi = rs.reduce((m, x) => (x.d > m.d ? x : m), rs[0]);
    const lab = (x: typeof lo) => `${x.r.value} → ${x.r.first_reached?.startsWith("not") ? "never" : x.r.first_reached}`;
    return { label: p, low: lo.d < 0 ? lo.d : 0, high: hi.d > 0 ? hi.d : 0, lowLabel: lo.d < 0 ? lab(lo) : "", highLabel: hi.d > 0 ? lab(hi) : "" };
  });
  const allZero = tRows.every((r) => !r.low && !r.high);
  return (
    <div className="p-4">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Segmented size="sm" label="Basis" value={basis} onChange={setBasis} options={[{ value: "Rental", label: "Rental" }, { value: "Owned", label: "Owned" }]} />
        <Segmented size="sm" label="Tier" value={String(fee)} onChange={(v) => setFee(Number(v))} options={[{ value: "5", label: "€5" }, { value: "10", label: "€10" }]} />
        <span className="num text-[11px] text-mute">reference first reached: {ref?.first_reached ?? "—"}</span>
      </div>
      {allZero ? (
        <EmptyState title="No movement">Every one-at-a-time variation leaves this tier feasible from the reference month.</EmptyState>
      ) : (
        <Tornado rows={tRows} unit="months" replay={`${basis}${fee}`} />
      )}
      <p className="mt-2 text-[11px] leading-relaxed text-mute">Months earlier (green) or later (amber) than the reference when one ASSUMED input changes. &quot;never&quot; is drawn to the end of the horizon.</p>
    </div>
  );
}
