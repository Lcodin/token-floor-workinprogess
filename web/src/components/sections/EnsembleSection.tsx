"use client";

import { Badge, SectionHeader } from "@/components/ui";
import { ENSEMBLE_EYEBROW, EnsembleBlock, EnsembleTeaser } from "@/components/m3/Ensemble";

/** 05 · ensemble. Grammar as §04: eyebrow → statement (+ badges) → panel (title, controls, visual, takeaway, source). */
export function EnsembleSection() {
  return (
    <section id="ensemble" className="relative mx-auto max-w-[1480px] scroll-mt-16 px-5 pt-32 md:px-8">
      <SectionHeader
        index="05"
        eyebrow={ENSEMBLE_EYEBROW}
        title={
          <>
            Every combination, <em className="text-cyan">enumerated</em>.
          </>
        }
        lede="Each faint line is a real engine trajectory: a declared setting (pricing rule, resale value, overhead) replayed through a historical electricity analogue. It looks like a Monte Carlo cloud, but nothing is drawn at random. Every combination is enumerated once, so the shares shown are shares of that grid, not probabilities."
        right={
          <div className="flex gap-1.5">
            <Badge kind="CONDITIONAL" />
            <Badge kind="ASSUMED" />
          </div>
        }
      />
      <EnsembleBlock fallbackTitle="Monte Carlo-style ensemble">{(ens) => <EnsembleTeaser ens={ens} />}</EnsembleBlock>
    </section>
  );
}
