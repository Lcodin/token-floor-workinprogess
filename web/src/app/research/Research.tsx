"use client";

import { ArrowRight, BookOpen } from "lucide-react";
import { useMemo, useState } from "react";
import { AnimatedNumber, Badge, Loading, Panel, ProvenanceLegend, Reveal, Segmented } from "@/components/ui";
import { PROVIDER_COLOR } from "@/components/sections/HistorySection";
import { M3Method } from "./M3Method";
import { ready, useDataset } from "@/lib/data";
import { withBase } from "@/lib/paths";

const LOGIC = [
  ["Cost and price are different things", "Falling inference cost does not imply a falling subscription price. The observed USD 20 flagship stayed flat; providers adjusted models, allowances and tiers instead."],
  ["Scarcity is rationed by limits", "Allowances are recorded exactly as each page states them. Two allowance points are compared only when unit, reset and bound match."],
  ["A cost/capacity engine, not a price model", "P = max(C_sustainable, P_market_clearing) in the market layer. The engine is not extended into consumer pricing."],
  ["Five objects kept apart", "Production cost; sustainable subscription economics; the nominal commercial price under a named regime; the capability-fixed access price; allowances."],
  ["Two workload classes", "Human-paced sessions and reasoning/agentic jobs. A flat rate for human use is not unlimited agentic compute."],
  ["Unidentifiable inputs are named scenarios", "Proprietary costs, usage, margins, elasticities, FX and fleet allocation are ASSUMED scenario inputs, never distributions."],
  ["Progress enters once", "EfficiencyPath.factor(t) = (1+g)^(t/12) multiplies measured throughput. Event speed gains are declared deviations on top."],
  ["Feasibility is not monotone", "Report first-reached month with the last infeasible month and any spells. Never 'feasible from'."],
];

const LIMITS = [
  "Demand, commercial service equivalence and private production costs are unidentified.",
  "The engine is not spatial: every channel acts on one global supply chain. Map routes are illustrative.",
  "Demand surge equals No events in consumer outputs (demand acts on the market layer only).",
  "The Rental basis ignores energy_shock by construction; residual capacity is assumed sold at sustainable cost.",
  "Cost of capital and accounting life are ASSUMED; accounting life is not economic life.",
  "USD and EUR series are never converted in data; FX appears only as an ASSUMED model input (0.9 EUR/USD).",
  "Passing tests checks arithmetic, schema and traceability, not empirical validity.",
];

const OPEN = [
  "No within-series list-price change is observed, so persistence and trend baselines cannot be discriminated.",
  "Numerical allowances exist only on a few help-page snapshots; realised usage is unknown.",
  "Coverage is thin for Perplexity, xAI and Microsoft.",
  "Costs, margins and elasticities are unidentified, so M3 replays only one observed input (owned-fleet electricity, 14 historical analogues) and enumerates a declared grid of ASSUMED settings. Its ranges and grid shares are not probabilities, and its predictive validation is INCONCLUSIVE.",
  "Map reference locations need dated primary sources before any capacity figure can be attached.",
];

export function Research() {
  const hist = ready(useDataset("history"));
  const scen = ready(useDataset("scenarios"));
  const meta = ready(useDataset("meta"));
  const [prov, setProv] = useState("All");
  const providers = useMemo(() => ["All", ...new Set(hist?.prices.map((p) => p.provider) ?? [])], [hist]);
  if (!hist || !scen || !meta) return <Loading />;
  const rows = hist.prices.filter((p) => prov === "All" || p.provider === prov);
  const v = hist.validation;
  const sources = new Set(hist.prices.map((p) => p.source).filter(Boolean)).size;

  return (
    <div className="mx-auto max-w-[1280px] px-5 pb-10 pt-24 md:px-8">
      <div className="mb-12 max-w-3xl">
        <div className="eyebrow mb-4 flex items-center gap-3">
          <BookOpen size={13} className="text-cyan" /> Research & transparency
        </div>
        <h1 className="font-display text-[clamp(2.4rem,5vw,4.4rem)] leading-[0.95] tracking-[-0.015em]">
          How we know what we <em className="text-cyan">claim</em>.
        </h1>
        <p className="mt-5 text-[15px] leading-relaxed text-ink-2">
          TOKEN-FLOOR separates what was observed from what was assumed, and reports negative and inconclusive results as prominently as positive ones. This page is the audit trail behind every number on the site.
        </p>
      </div>

      <Panel className="mb-10 p-5">
        <div className="eyebrow mb-3">Evidence classes used across the interface</div>
        <ProvenanceLegend kinds={["OBSERVED", "ESTIMATED", "ASSUMED", "CONDITIONAL", "ILLUSTRATIVE", "UNVERIFIED", "INCONCLUSIVE"]} />
      </Panel>

      <a href={withBase("/engine/")} className="group panel mb-10 flex flex-wrap items-center justify-between gap-3 p-5 transition-colors hover:border-cyan/60">
        <div>
          <div className="eyebrow mb-1">The engine</div>
          <div className="text-[14px] text-ink">Every model module, how its outputs feed the others, and the equations it implements, with the grid variance decomposition and the Sobol frontier sweep.</div>
        </div>
        <span className="flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.12em] text-cyan">
          Open /engine <ArrowRight size={14} className="transition-transform group-hover:translate-x-1" />
        </span>
      </a>

      <Block n="01" title="Methodology">
        <div className="grid gap-3 md:grid-cols-2">
          {LOGIC.map(([k, t], i) => (
            <Reveal key={k} delay={i * 0.04}>
              <div className="h-full rounded-sm border border-line bg-panel/40 p-4">
                <div className="num mb-1 text-[10px] text-cyan">§{i + 1}</div>
                <div className="text-[14px] text-ink">{k}</div>
                <div className="mt-1 text-[12.5px] leading-relaxed text-ink-2">{t}</div>
              </div>
            </Reveal>
          ))}
        </div>
      </Block>

      <Block n="02" title="Data sources & historical observations" right={<Badge kind="OBSERVED" />}>
        <div className="mb-4 grid grid-cols-2 gap-4 md:grid-cols-4">
          <Count k="dated list prices" v={hist.prices.length} />
          <Count k="distinct sources" v={sources} />
          <Count k="series" v={v.coverage.series ?? null} />
          <Count k="series with history" v={v.coverage.series_with_history ?? null} />
        </div>
        <Panel>
          <div className="flex flex-wrap items-center gap-2 border-b border-line px-3 py-2">
            <Segmented size="sm" label="Provider" value={prov} onChange={setProv} options={providers.map((p) => ({ value: p, label: p }))} />
          </div>
          <div className="max-h-[420px] overflow-auto">
            <table className="w-full min-w-[720px] text-left text-[12px]">
              <thead className="sticky top-0 bg-panel">
                <tr className="font-mono text-[10px] uppercase tracking-[0.1em] text-mute">
                  {["Date", "Provider", "Plan", "Region", "Price", "Tax", "Source"].map((h) => (
                    <th key={h} className="px-3 py-2 font-normal">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.id} className="border-t border-line/60 hover:bg-panel-2/60">
                    <td className="num px-3 py-1.5 text-ink-2">{r.date}</td>
                    <td className="px-3 py-1.5">
                      <span className="mr-1.5 inline-block h-1.5 w-1.5 rounded-full" style={{ background: PROVIDER_COLOR[r.provider] ?? "#aab6c6" }} />
                      {r.provider}
                    </td>
                    <td className="px-3 py-1.5 text-ink-2">
                      {r.product} {r.tier}
                    </td>
                    <td className="px-3 py-1.5 text-mute">{r.region}</td>
                    <td className="num px-3 py-1.5 text-ink">
                      {r.currency} {r.amount?.toFixed(2) ?? "—"}
                    </td>
                    <td className="px-3 py-1.5 text-mute">{r.tax ?? "unstated"}</td>
                    <td className="num px-3 py-1.5 text-[11px] text-faint">{r.source ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      </Block>

      <Block n="03" title="Parameter registry · event presets" right={<Badge kind="ASSUMED" />}>
        <Panel>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-[12px]">
              <thead>
                <tr className="font-mono text-[10px] uppercase tracking-[0.1em] text-mute">
                  {["Scenario", "Channel = severity", "Start", "Ramp", "Duration", "Recovery", "Persistence"].map((h) => (
                    <th key={h} className="px-3 py-2 font-normal">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {Object.entries(scen.events).flatMap(([name, evs]) =>
                  (evs.length ? evs : [null]).map((e, i) => (
                    <tr key={`${name}${i}`} className="border-t border-line/60">
                      <td className="px-3 py-1.5 text-ink">{i === 0 ? name : ""}</td>
                      <td className="num px-3 py-1.5 text-amber">{e ? Object.entries(e.severity).map(([k, x]) => `${k}=${x}`).join(", ") : "—"}</td>
                      <td className="num whitespace-nowrap px-3 py-1.5 text-ink-2">{e ? scen.months[e.start_month] : "—"}</td>
                      <td className="num px-3 py-1.5 text-ink-2">{e?.ramp_months ?? "—"}</td>
                      <td className="num px-3 py-1.5 text-ink-2">{e ? (e.duration_months ?? "open") : "—"}</td>
                      <td className="num px-3 py-1.5 text-ink-2">{e?.recovery_months ?? "—"}</td>
                      <td className="num px-3 py-1.5 text-ink-2">{e?.persistence ?? "—"}</td>
                    </tr>
                  )),
                )}
              </tbody>
            </table>
          </div>
          <div className="grid gap-4 border-t border-line p-4 text-[12px] text-ink-2 md:grid-cols-3">
            <div>
              <div className="eyebrow mb-1 text-[9px]!">Consumer identity</div>
              load {scen.identity.load_baskets_per_subscriber_month} baskets · overhead €{scen.identity.overhead_eur} · margin {scen.identity.margin * 100}% · FX {scen.identity.eur_per_usd} EUR/USD
            </div>
            <div>
              <div className="eyebrow mb-1 text-[9px]!">Efficiency cases</div>
              {Object.entries(scen.efficiency_cases).map(([k, e]) => (
                <div key={k}>
                  {k}: g = {e.annual_speed_gain}
                </div>
              ))}
            </div>
            <div>
              <div className="eyebrow mb-1 text-[9px]!">Cost-of-capital labels</div>
              {Object.entries(scen.capital_rate_scenarios)
                .filter(([, x]) => typeof x === "number")
                .map(([k, x]) => (
                  <div key={k}>
                    {k}: {((x as number) * 100).toFixed(0)}%
                  </div>
                ))}
            </div>
          </div>
        </Panel>
      </Block>

      <Block n="04" title="Validation results" right={<Badge kind="INCONCLUSIVE" />}>
        <div className="grid gap-4 md:grid-cols-[1fr_1fr]">
          <Panel className="p-5">
            <div className="eyebrow mb-3">Retrospective rolling-origin test · {v.period.from} → {v.period.through}</div>
            <div className="grid grid-cols-3 gap-4">
              <Count k="USD targets" v={v.by_currency.USD?.persistence.targets ?? null} />
              <Count k="persistence MAE ($)" v={v.by_currency.USD?.persistence.mae_native_currency ?? null} digits={2} />
              <Count k="observed changes" v={v.by_currency.USD?.observed_changes ?? null} />
            </div>
            <p className="mt-4 text-[12.5px] leading-relaxed text-ink-2">Zero error because nothing changed: evidence of stickiness in this sample, not of forecasting skill.</p>
          </Panel>
          <Panel className="p-5">
            <div className="eyebrow mb-3">Structural predictive verdict: {v.verdict}</div>
            <ul className="space-y-2 text-[12.5px] leading-relaxed text-ink-2">
              {v.reasons.map((r) => (
                <li key={r} className="flex gap-2">
                  <span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-amber" />
                  {r}
                </li>
              ))}
            </ul>
          </Panel>
        </div>
      </Block>

      <Block n="05" title="M3 scenario ensemble · methodology" right={<div className="flex gap-1.5"><Badge kind="CONDITIONAL" /><Badge kind="ASSUMED" /></div>}>
        <M3Method />
      </Block>

      <Block n="06" title="Model limitations">
        <List items={LIMITS} color="#ffb547" />
      </Block>

      <Block n="07" title="Unresolved research questions">
        <List items={OPEN} color="#3ee6ff" />
      </Block>

      <Block n="08" title="Reproducibility">
        <Panel className="p-5">
          <pre className="num overflow-x-auto text-[12px] leading-relaxed text-ink-2">{`# backend (Python 3.11+, no network needed for the frozen analysis)
python scripts/run_m2_2.py          # deterministic event simulator -> data/processed/m2_2
py scripts/m2_3_life.py             # life x capital-rate sweep     -> data/processed/m2_3/life.json
py scripts/m2_3_validation.py       # historical validation         -> data/processed/m2_3/validation.json
python -m unittest discover -s tests

# frontend contract (reads data/processed, never runs the engine)
python web/scripts/export_frontend_data.py   # asserts browser identity == engine thresholds
cd web && npm install && npm run dev         # http://localhost:3100`}</pre>
          <div className="mt-4 grid gap-1 border-t border-line pt-4 font-mono text-[11px] text-mute md:grid-cols-2">
            <div>Data contract v{meta.contract_version}</div>
            <div>Backend commit {meta.source_commit ?? "—"}</div>
            <div>Exported {meta.generated_at}</div>
            <div>Repository: local research repository; public link pending owner approval (M4).</div>
          </div>
        </Panel>
      </Block>
    </div>
  );
}

function Block({ n, title, right, children }: { n: string; title: string; right?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="mb-14">
      <Reveal>
        <div className="mb-5 flex flex-wrap items-end justify-between gap-x-4 gap-y-2 border-b border-line pb-3">
          <h2 className="flex items-baseline gap-4 font-display text-3xl">
            <span className="num text-sm text-cyan">{n}</span>
            {title}
          </h2>
          {right}
        </div>
      </Reveal>
      {children}
    </section>
  );
}

function Count({ k, v, digits = 0 }: { k: string; v: number | null; digits?: number }) {
  return (
    <div>
      <div className="text-3xl text-ink">
        <AnimatedNumber value={v} format={(x) => x.toFixed(digits)} />
      </div>
      <div className="mt-1 font-mono text-[10px] uppercase tracking-[0.12em] text-mute">{k}</div>
    </div>
  );
}

function List({ items, color }: { items: string[]; color: string }) {
  return (
    <ul className="grid gap-2 md:grid-cols-2">
      {items.map((t, i) => (
        <Reveal key={t} delay={i * 0.04} as="li">
          <div className="flex h-full gap-3 rounded-sm border border-line bg-panel/40 p-3.5 text-[12.5px] leading-relaxed text-ink-2">
            <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full" style={{ background: color, boxShadow: `0 0 6px ${color}` }} />
            {t}
          </div>
        </Reveal>
      ))}
    </ul>
  );
}
