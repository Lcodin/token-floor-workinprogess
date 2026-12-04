"use client";

import { ArrowRight } from "lucide-react";
import { useState } from "react";
import { Badge, Loading, Panel, SectionHeader, Segmented } from "@/components/ui";
import { envelopeFor, ReachTable, SCENARIO_GROUPS, TrajectoryChart } from "@/components/trajectory";
import type { Scenarios } from "@/lib/contract";
import { ready, useDataset } from "@/lib/data";
import { defaults, EFF_30, EFF_ZERO, findSeries } from "@/lib/econ";
import { withBase } from "@/lib/paths";

export function TrajectoriesSection() {
  const scen = ready(useDataset("scenarios"));
  return (
    <section id="trajectories" className="relative mx-auto max-w-[1480px] scroll-mt-16 px-5 pt-32 md:px-8">
      <SectionHeader
        index="04"
        eyebrow="Conditional trajectories 2026 → 2036"
        title={
          <>
            Three prices, <em className="text-cyan">one</em> decade.
          </>
        }
        lede="Inference cost, the sustainable fee it implies, and the fee a named commercial regime would charge. Each line is a deterministic engine path under one named scenario. The shaded range spans all scenarios; it is not a probability band."
        right={
          <div className="flex gap-1.5">
            <Badge kind="CONDITIONAL" />
            <Badge kind="ASSUMED" />
          </div>
        }
      />
      {!scen ? <Loading /> : <Body scen={scen} />}
    </section>
  );
}

function Body({ scen }: { scen: Scenarios }) {
  const [scenario, setScenario] = useState("GPU rental discount 75%");
  const [basis, setBasis] = useState<"Owned" | "Rental">("Rental");
  const [eff, setEff] = useState(EFF_30);
  const [regime, setRegime] = useState("Competitive pass-through");
  const a = defaults(scen);
  const s = findSeries(scen, basis, eff, scenario);
  if (!s) return null;
  return (
    <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
      <Panel ticks title="Price trajectory · EUR per subscriber-month" meta={<span className="num text-[10px] text-mute">{scen.months[0]} → {scen.months[scen.months.length - 1]}</span>}>
        <div className="flex flex-wrap items-center gap-2 border-b border-line px-3 py-2.5">
          <Segmented size="sm" label="Trajectories cost basis" value={basis} onChange={setBasis} options={[{ value: "Owned", label: "Owned" }, { value: "Rental", label: "Rental" }]} />
          <Segmented size="sm" label="Trajectories efficiency" value={eff} onChange={setEff} options={[{ value: EFF_ZERO, label: "0%/yr" }, { value: EFF_30, label: "30%/yr" }]} />
          <select
            aria-label="Commercial regime"
            value={regime}
            onChange={(e) => setRegime(e.target.value)}
            className="rounded-sm border border-line bg-void px-2 py-1 font-mono text-[10px] uppercase tracking-[0.08em] text-ink-2"
          >
            {scen.regimes.map((r) => (
              <option key={r}>{r}</option>
            ))}
          </select>
        </div>
        <div className="p-3">
          <TrajectoryChart scen={scen} series={s} scenarioName={scenario} regime={regime} a={a} envelope={envelopeFor(scen, basis, eff)} replay={`${scenario}${basis}${eff}`} height={430} />
          <div className="flex flex-wrap gap-x-5 gap-y-1 px-11 pt-1 text-[11px] text-ink-2">
            <Key c="#34e0a1" l="Inference cost (2 baskets)" />
            <Key c="#3ee6ff" l="Sustainable price" />
            <Key c="#e8edf4" l="Commercial price (regime)" dash />
            <Key c="#2f6bff" l="Range across 12 scenarios" block />
          </div>
        </div>
      </Panel>
      <div className="flex flex-col gap-4">
        <Panel title="Named scenario">
          <div className="max-h-[310px] overflow-y-auto p-2">
            {SCENARIO_GROUPS.map((g) => (
              <div key={g.group} className="mb-1.5">
                <div className="eyebrow px-2 py-1 text-[9px]!">{g.group}</div>
                {g.items.map((it) => (
                  <button
                    key={it}
                    onClick={() => setScenario(it)}
                    aria-pressed={it === scenario}
                    className={`flex w-full items-center justify-between rounded-sm px-2 py-1.5 text-left text-[12px] transition-colors ${it === scenario ? "bg-cyan/10 text-cyan" : "text-ink-2 hover:bg-panel-2 hover:text-ink"}`}
                  >
                    {it.replace(" (ASSUMED mapping to grid_delay)", "").replace(" (clipping demo)", "")}
                    {it === scenario && <span className="h-1.5 w-1.5 rounded-full bg-cyan shadow-[0_0_8px_#3ee6ff]" />}
                  </button>
                ))}
              </div>
            ))}
          </div>
        </Panel>
        <Panel title="When is each tier sustainable?" meta={<Badge kind="CONDITIONAL" />}>
          <div className="px-4 pb-3">
            <ReachTable scen={scen} series={s} a={a} />
          </div>
        </Panel>
        <a href={withBase("/lab/")} className="group panel flex items-center justify-between px-4 py-3 text-[13px] text-ink-2 transition-colors hover:text-cyan">
          Adjust margin, overhead and usage in the laboratory
          <ArrowRight size={14} className="transition-transform group-hover:translate-x-1" />
        </a>
      </div>
    </div>
  );
}

function Key({ c, l, dash, block }: { c: string; l: string; dash?: boolean; block?: boolean }) {
  return (
    <span className="flex items-center gap-1.5">
      {block ? <span className="h-2.5 w-3.5 rounded-[1px]" style={{ background: c, opacity: 0.4 }} /> : <span className="h-0 w-4 border-t-2" style={{ borderColor: c, borderStyle: dash ? "dashed" : "solid" }} />}
      {l}
    </span>
  );
}
