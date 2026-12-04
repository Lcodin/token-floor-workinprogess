"use client";

import { Cpu } from "lucide-react";
import { AnimatedNumber, Badge, EmptyState, Loading, SectionHeader } from "@/components/ui";
import { FrontierExplorer, NOT_PROBABILITY } from "@/components/engine/FrontierExplorer";
import { ModuleMap } from "@/components/engine/ModuleMap";
import { GRID_COPY, VarianceBars } from "@/components/engine/VarianceBars";
import { useDataset } from "@/lib/data";
import type { ModuleStatus } from "@/lib/contract";

export function EnginePage() {
  const st = useDataset("engine");
  return (
    <div className="pb-10">
      <div className="mx-auto max-w-[1480px] px-5 pt-24 md:px-8">
        <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-end">
        <div className="max-w-3xl">
          <div className="eyebrow mb-4 flex items-center gap-3">
            <Cpu size={13} className="text-cyan" /> The engine
          </div>
          <h1 className="font-display text-[clamp(2.4rem,5vw,4.4rem)] leading-[0.95] tracking-[-0.015em]">
            The models behind every <em className="text-cyan">number</em>.
          </h1>
          <p className="mt-5 text-[15px] leading-relaxed text-ink-2">
            Which models the project runs, how their outputs feed one another and the equations each implements, read from the engine&apos;s own manifest. Then what the engine finds:
            which declared assumptions drive the 2036 fee, and where in the swept assumption space a €5 or €10 plan is reached.
          </p>
        </div>
        {st.status === "ready" && <Counts statuses={st.data.manifest.modules.map((m) => m.status)} edges={st.data.manifest.edges.length} />}
        </div>
      </div>
      {st.status === "loading" || st.status === "idle" ? (
        <div className="mx-auto max-w-[1480px] px-5 md:px-8">
          <Loading label="Loading the engine manifest" />
        </div>
      ) : st.status === "missing" ? (
        <div className="mx-auto max-w-[1480px] px-5 md:px-8">
          <EmptyState title="engine.json not available">{st.error}. Run the exporter with --m3 pointing at quant contract 2.1 exports.</EmptyState>
        </div>
      ) : (
        <>
          <section id="modules" className="mx-auto max-w-[1480px] scroll-mt-16 px-5 pt-12 md:px-8">
            <SectionHeader
              index="01"
              eyebrow="Module map · engine manifest"
              title={
                <>
                  How information <em className="text-cyan">flows</em>.
                </>
              }
              lede="Each box is a module in the engine manifest. A line appears only where a module's declared inputs name another module or its files; particles mark data moving between implemented modules. The strip above is roadmap order, not data flow."
              right={<span className="hidden md:inline"><Badge kind="CONDITIONAL" /></span>}
            />
            <ModuleMap e={st.data} />
          </section>
          <section id="drivers" className="mx-auto max-w-[1480px] scroll-mt-16 px-5 pt-12 md:px-8 md:pt-28">
            <SectionHeader
              index="02"
              eyebrow="Exact grid variance decomposition · M3.1"
              title={
                <>
                  What drives the <em className="text-cyan">spread</em>.
                </>
              }
              lede={`Each bar splits one 2036 outcome's variance across the M3 grid into main effects, interactions and higher-order terms: a ${GRID_COPY}.`}
              right={
                <div className="hidden gap-1.5 md:flex">
                  <Badge kind="CONDITIONAL" />
                  <Badge kind="ASSUMED" />
                </div>
              }
            />
            <VarianceBars e={st.data} />
          </section>
          <section id="frontier" className="mx-auto max-w-[1480px] scroll-mt-16 px-5 pt-12 md:px-8 md:pt-28">
            <SectionHeader
              index="03"
              eyebrow="Sobol frontier sweep · M3.1"
              title={
                <>
                  Where the <em className="text-cyan">frontier</em> lies.
                </>
              }
              lede={`A deterministic Sobol sequence fills the box of six ASSUMED inputs evenly and runs every point through the engine. Each share is a ${NOT_PROBABILITY}.`}
              right={
                <div className="hidden gap-1.5 md:flex">
                  <Badge kind="CONDITIONAL" />
                  <Badge kind="ASSUMED" />
                </div>
              }
            />
            <FrontierExplorer e={st.data} />
          </section>
        </>
      )}
    </div>
  );
}

function Counts({ statuses, edges }: { statuses: ModuleStatus[]; edges: number }) {
  const n = (s: ModuleStatus) => statuses.filter((x) => x === s).length;
  const items: Array<[string, number, string]> = [
    ["modules in the manifest", statuses.length, "text-ink"],
    ["implemented", n("IMPLEMENTED") + n("PARTIAL"), "text-cyan"],
    ["planned", n("PLANNED"), "text-amber"],
    ["rejected", n("REJECTED"), "text-mute"],
    ["data-flow links", edges, "text-ink"],
  ];
  return (
    <div className="flex flex-wrap gap-x-5 gap-y-3 sm:gap-x-8 lg:flex-nowrap lg:pb-1">
      {items.map(([k, v, cls]) => (
        <div key={k}>
          <div className={`text-2xl sm:text-3xl ${cls}`}>
            <AnimatedNumber value={v} />
          </div>
          <div className="mt-1 font-mono text-[10px] uppercase tracking-[0.12em] text-mute">{k}</div>
        </div>
      ))}
    </div>
  );
}
