import { ArrowRight } from "lucide-react";
import { CausalSection } from "@/components/sections/CausalSection";
import { CommoditySection } from "@/components/sections/CommoditySection";
import { EconomicsSection } from "@/components/sections/EconomicsSection";
import { Hero } from "@/components/sections/Hero";
import { HistorySection } from "@/components/sections/HistorySection";
import { MapSection } from "@/components/sections/MapSection";
import { EnsembleSection } from "@/components/sections/EnsembleSection";
import { TrajectoriesSection } from "@/components/sections/TrajectoriesSection";
import { withBase } from "@/lib/paths";

export default function Home() {
  return (
    <>
      <Hero />
      <MapSection />
      <HistorySection />
      <EconomicsSection />
      <TrajectoriesSection />
      <EnsembleSection />
      <CausalSection />
      <CommoditySection />
      <section id="method" className="mx-auto max-w-[1480px] scroll-mt-16 px-5 pt-32 md:px-8">
        <div className="panel ticks grid gap-8 p-8 md:grid-cols-[1.3fr_1fr] md:p-12">
          <div>
            <div className="eyebrow mb-4">
              <span className="text-cyan">08</span> · Method
            </div>
            <h2 className="font-display text-[clamp(2rem,4vw,3.4rem)] leading-[0.98]">
              Beautiful charts must never <em className="text-cyan">outrun</em> the evidence.
            </h2>
            <p className="mt-4 max-w-xl text-[14px] leading-relaxed text-ink-2">
              Missing data stays missing. Every parameter is tagged observed, estimated or assumed. No event probabilities, no composite index, no random sampling over arbitrary inputs: the M3 ensemble enumerates a declared grid. Read the methodology, validation and limitations behind each figure.
            </p>
          </div>
          <div className="flex flex-col justify-end gap-2">
            <a href={withBase("/research/")} className="group flex items-center justify-between rounded-sm border border-line-2 px-4 py-3 text-[13px] text-ink transition-colors hover:border-cyan/60 hover:text-cyan">
              Methodology, data & validation <ArrowRight size={14} className="transition-transform group-hover:translate-x-1" />
            </a>
            <a href={withBase("/engine/")} className="group flex items-center justify-between rounded-sm border border-line-2 px-4 py-3 text-[13px] text-ink transition-colors hover:border-cyan/60 hover:text-cyan">
              The engine: models, data flow & maths <ArrowRight size={14} className="transition-transform group-hover:translate-x-1" />
            </a>
            <a href={withBase("/lab/")} className="group flex items-center justify-between rounded-sm border border-line-2 px-4 py-3 text-[13px] text-ink transition-colors hover:border-cyan/60 hover:text-cyan">
              Scenario laboratory <ArrowRight size={14} className="transition-transform group-hover:translate-x-1" />
            </a>
          </div>
        </div>
      </section>
    </>
  );
}
