"use client";

import { useMemo, useRef, useState } from "react";
import { EnsembleBlock } from "@/components/m3/Ensemble";
import { Badge, EmptyState, Loading, Panel, Segmented } from "@/components/ui";
import type { M3Paths, M3SensitivityRow } from "@/lib/contract";
import { useDataset } from "@/lib/data";
import { eur, SCENARIO_SHORT } from "@/lib/ensemble";
import { useInView } from "@/lib/motion";

/** Research block: M3 grid dimensions, analogue windows, sensitivity rows and the sampler check (lazy-loaded). */
export function M3Method() {
  const ref = useRef<HTMLDivElement>(null);
  const near = useInView(ref, { threshold: 0, margin: "600px 0px" });
  const st = useDataset("m3_paths", near);
  return (
    <div ref={ref} className="space-y-4">
      {st.status === "ready" ? (
        <Body m3={st.data} />
      ) : st.status === "missing" ? (
        <EmptyState title="M3 outputs not exported">{st.error}</EmptyState>
      ) : (
        <Loading label="Loading M3 outputs" />
      )}
    </div>
  );
}

const DIM_LABEL: Record<string, string> = { pricing: "Pricing rule", resale: "Resale of retired hardware", overhead_multiplier: "Overhead multiplier" };
const PRICING_TEXT: Record<string, string> = {
  sticky_real: "sticky anchor, real constant",
  sticky_nominal_h2: "sticky anchor, nominal, HICP 2%",
  sticky_nominal_h3: "sticky anchor, nominal, HICP 3%",
  sticky_reset_h2: "sticky anchor, step reset, HICP 2%",
  sticky_reset_h3: "sticky anchor, step reset, HICP 3%",
  contestable_m20: "contestable entrant, cost + 20%",
  contestable_m50: "contestable entrant, cost + 50%",
  contestable_m100: "contestable entrant, cost + 100%",
  d0: "discount d = 0",
  d10: "discount d = 0.1",
  d50: "discount d = 0.5",
  market: "market resale value",
};

/** Plain labels for the default-setting keys; the raw key and value stay in the chip tooltip. */
const DEFAULT_LABEL: Record<string, string> = {
  anchor_indexation: "Anchor indexation",
  hicp: "HICP (ASSUMED)",
  step_reset_threshold: "Step-reset threshold",
  pricing_regime: "Pricing regime",
  contestable_markup: "Entrant markup",
  proportional_rho: "Proportional rho",
  resale: "Resale rule",
  resale_discount: "Resale discount",
  fleet_sizing: "Fleet sizing",
  entrant_overhead: "Entrant overhead",
  model_rd_eur: "Model R&D €/month",
  anchor_tax_basis: "Anchor tax basis",
  vat_rate: "VAT rate",
};
const VALUE_LABEL: Record<string, string> = {
  nominal_sticky: "nominal sticky",
  real_constant: "real constant",
  step_reset: "step reset",
  sticky: "sticky",
  discount: "discount",
  right_sized: "right-sized",
  net_of_vat: "net of VAT",
};

function Body({ m3 }: { m3: M3Paths }) {
  const windows = m3.cases[0]?.windows.filter((w): w is number => w !== null) ?? [];
  return (
    <>
      <div className="grid gap-4 lg:grid-cols-2">
        <Panel className="p-5">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="eyebrow">Declared grid dimensions</div>
            <Badge kind="ASSUMED" />
          </div>
          <EnsembleBlock fallbackTitle="Grid dimensions">
            {(ens) => (
              <div className="space-y-3 text-[12.5px] leading-relaxed text-ink-2">
                <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
                  {(
                    [
                      ["settings per case", ens.design.settings_per_case],
                      ["analogues", ens.design.analogues],
                      ["cases", ens.design.cases],
                      ["grid points in total", ens.design.grid_points_total],
                    ] as const
                  ).map(([k, v]) => (
                    <div key={k}>
                      <div className="num text-2xl text-ink">{v.toLocaleString("en-US")}</div>
                      <div className="font-mono text-[10px] uppercase tracking-[0.12em] text-mute">{k}</div>
                    </div>
                  ))}
                </div>
                <ul className="space-y-2">
                  {Object.entries(ens.design.dimensions).map(([dim, opts]) => (
                    <li key={dim}>
                      <span className="text-ink">{DIM_LABEL[dim] ?? dim}</span> ({opts.length}):{" "}
                      <span className="num text-[11.5px] text-ink-2">{opts.map((o) => (typeof o === "string" ? (PRICING_TEXT[o] ?? o) : `×${o}`)).join(" · ")}</span>
                    </li>
                  ))}
                </ul>
                <p className="text-[11.5px] text-mute">{ens.design.design}</p>
                <p className="text-[11.5px] text-amber">Share semantics: {ens.design.share_semantics}. The contestable entrant is a cost-plus rule for an ASSUMED entrant, not market evidence.</p>
              </div>
            )}
          </EnsembleBlock>
        </Panel>

        <Panel className="p-5">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="eyebrow">Historical electricity analogues</div>
            <Badge kind="OBSERVED" />
          </div>
          <div className="mb-3 flex flex-wrap gap-1">
            {windows.map((w) => (
              <span key={w} className="num rounded-sm border border-line bg-void/40 px-1.5 py-0.5 text-[11px] text-ink-2">
                {w}
              </span>
            ))}
          </div>
          <p className="text-[12.5px] leading-relaxed text-ink-2">{m3.sampling_note}</p>
          <div className="mt-3 border-t border-line pt-3 text-[11.5px] text-mute">
            Deflator: {m3.source.deflator ?? "—"}. {m3.price_level}. Weights across analogues are equal and ASSUMED.
          </div>
          <div className="mt-3 border-t border-line pt-3">
            <div className="eyebrow mb-2 text-[9px]!">Default setting (reproduces the panel paths)</div>
            <div className="flex flex-wrap gap-1">
              {Object.entries(m3.default_setting).map(([k, v]) => (
                <span key={k} title={`${k} = ${v === null ? "null" : String(v)}`} className="rounded-sm border border-amber/30 bg-amber/[0.05] px-1.5 py-0.5 text-[11px] text-amber">
                  {DEFAULT_LABEL[k] ?? k}: <span className="num">{v === null ? "—" : (VALUE_LABEL[String(v)] ?? String(v))}</span>
                </span>
              ))}
            </div>
          </div>
        </Panel>
      </div>

      <Sensitivity m3={m3} />

      <Panel>
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-2.5">
          <div className="font-mono text-[11px] uppercase tracking-[0.14em] text-ink-2">{m3.sampler_check_label}</div>
          <Badge kind="CONDITIONAL" />
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-left text-[12px]">
            <thead>
              <tr className="font-mono text-[10px] uppercase tracking-[0.1em] text-mute">
                {["Case", "Year", "Draws n", "Sampled estimate", "Exact mean over library", "Absolute error"].map((h) => (
                  <th key={h} className="px-3 py-2 font-normal">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {m3.sampler_check.map((r, i) => (
                <tr key={i} className="border-t border-line/60">
                  <td className="px-3 py-1.5 text-ink-2">
                    {SCENARIO_SHORT[r.scenario_id] ?? r.scenario_id} · {r.basis} · {r.tier_id}
                  </td>
                  <td className="num px-3 py-1.5 text-ink-2">{r.year}</td>
                  <td className="num px-3 py-1.5 text-ink">{r.n.toLocaleString("en-US")}</td>
                  <td className="num px-3 py-1.5 text-ink-2">{eur(r.estimate, 4)}</td>
                  <td className="num px-3 py-1.5 text-ink-2">{eur(r.exact_finite_mean, 4)}</td>
                  <td className="num px-3 py-1.5 text-ink-2">{r.absolute_error.toExponential(1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="border-t border-line px-4 py-3 text-[11.5px] leading-relaxed text-mute">
          Seeded draws from the {m3.source.library_size}-analogue library converge on the exact mean over that library. This checks the sampler&apos;s arithmetic only: it says nothing about whether the library represents future electricity
          prices. Historical predictive validation: {m3.source.historical_predictive_validation}.
        </p>
      </Panel>

      <ul className="grid gap-2 md:grid-cols-3">
        {m3.limitations.map((t) => (
          <li key={t} className="flex gap-3 rounded-sm border border-line bg-panel/40 p-3.5 text-[12px] leading-relaxed text-ink-2">
            <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-amber" />
            {t}
          </li>
        ))}
      </ul>
    </>
  );
}

const PARAM_TEXT: Record<string, string> = {
  annual_speed_gain: "Efficiency progress / yr",
  pass_through: "Cost pass-through",
  margin: "Commercial margin",
  life_years: "GPU life (years)",
  overhead: "Overhead €/month",
  model_rd_eur: "Model R&D €/month",
  subscribers: "Subscribers",
  eur_per_usd: "FX (EUR per USD)",
  energy_usd_kwh: "Electricity USD/kWh",
  rental_usd_gpu_hour: "Rental USD/GPU-hour",
  anchor: "Price anchor €",
  capital_rate: "Cost of capital",
  resale_discount: "Resale discount",
  resale: "Resale rule",
  "resale_discount+fleet_sizing": "Resale discount + fleet not right-sized",
  "resale+fleet_sizing": "Resale rule + fleet not right-sized",
  hicp: "HICP (nominal)",
  anchor_indexation: "Anchor indexation",
  pricing_regime: "Pricing regime",
};

function Sensitivity({ m3 }: { m3: M3Paths }) {
  const [scenario, setScenario] = useState("balanced");
  const [basis, setBasis] = useState<"Owned" | "Rental">("Owned");
  const [tier, setTier] = useState("mainstream");
  const rows = useMemo(() => m3.sensitivity.filter((r) => r.scenario_id === scenario && r.basis === basis && r.tier_id === tier), [m3, scenario, basis, tier]);
  const d = (r: M3SensitivityRow, k: string) => {
    const a = r.adjusted[k];
    const b = r.baseline[k];
    if (a === null || b === null || a === undefined || b === undefined) return "—";
    const x = a - b;
    return `${x > 0 ? "+" : x < 0 ? "−" : ""}€${Math.abs(x).toFixed(2)}`;
  };
  return (
    <Panel>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-2.5">
        <div className="font-mono text-[11px] uppercase tracking-[0.14em] text-ink-2">One-at-a-time sensitivity rows · Dec {rows[0]?.year ?? "—"}</div>
        <div className="flex gap-1.5">
          <Badge kind="CONDITIONAL" />
          <Badge kind="ASSUMED" />
        </div>
      </div>
      <div className="flex flex-wrap gap-2 border-b border-line px-4 py-2.5">
        <Segmented size="sm" label="Research M3 scenario" value={scenario} onChange={setScenario} options={m3.scenarios.map((s) => ({ value: s.id, label: SCENARIO_SHORT[s.id] ?? s.id }))} />
        <Segmented size="sm" label="Research M3 cost basis" value={basis} onChange={setBasis} options={[{ value: "Owned", label: "Owned" }, { value: "Rental", label: "Rental" }]} />
        <Segmented size="sm" label="Research M3 usage basket" value={tier} onChange={setTier} options={m3.tiers.map((t) => ({ value: t.id, label: t.id === "mainstream" ? "Mainstream" : t.id === "premium" ? "Premium" : t.id }))} />
      </div>
      <div className="max-h-[420px] overflow-auto">
        <table className="w-full min-w-[760px] text-left text-[12px]">
          <thead className="sticky top-0 bg-panel">
            <tr className="font-mono text-[10px] uppercase tracking-[0.1em] text-mute">
              {["Parameter", "ASSUMED value", "Sustainable fee", "Δ", "Posted (real)", "Δ", "Posted (nominal)", "Δ"].map((h, i) => (
                <th key={i} className="px-3 py-2 font-normal">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i} className="border-t border-line/60">
                <td className="px-3 py-1.5 text-ink">{PARAM_TEXT[r.parameter] ?? r.parameter}</td>
                <td className="num px-3 py-1.5 text-amber">{String(r.assumed_value)}</td>
                <td className="num px-3 py-1.5 text-ink-2">
                  {eur(r.baseline.sustainable_fee_eur)} → {eur(r.adjusted.sustainable_fee_eur)}
                </td>
                <td className="num px-3 py-1.5 text-ink-2">{d(r, "sustainable_fee_eur")}</td>
                <td className="num px-3 py-1.5 text-ink-2">
                  {eur(r.baseline.commercial_fee_eur)} → {eur(r.adjusted.commercial_fee_eur)}
                </td>
                <td className="num px-3 py-1.5 text-ink-2">{d(r, "commercial_fee_eur")}</td>
                <td className="num px-3 py-1.5 text-ink-2">
                  {eur(r.baseline.commercial_fee_nominal_eur)} → {eur(r.adjusted.commercial_fee_nominal_eur)}
                </td>
                <td className="num px-3 py-1.5 text-ink-2">{d(r, "commercial_fee_nominal_eur")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="border-t border-line px-4 py-3 text-[11.5px] leading-relaxed text-mute">Control: {rows[0]?.control ?? "—"} Each row changes one ASSUMED input; rows are what-ifs, not estimates of which value is right.</p>
    </Panel>
  );
}
