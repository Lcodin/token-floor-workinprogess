"use client";

import { useDataset } from "@/lib/data";
import { Logo } from "./Nav";
import { withBase } from "@/lib/paths";

export function Footer() {
  const meta = useDataset("meta");
  const m = meta.status === "ready" ? meta.data : null;
  return (
    <footer className="relative mt-24 border-t border-line bg-deep/60">
      <div className="mx-auto grid max-w-[1480px] gap-10 px-5 py-14 md:grid-cols-[1.4fr_1fr_1fr] md:px-8">
        <div>
          <div className="flex items-center gap-2.5">
            <Logo />
            <span className="font-mono text-[12px] tracking-[0.28em]">TOKEN·FLOOR</span>
          </div>
          <p className="mt-4 max-w-md text-[13px] leading-relaxed text-ink-2">
            Open research on the economics of consumer AI. Every figure on this site is either observed with dated evidence or
            conditional on named assumptions. Nothing here is a forecast or a probability, and nothing here is financial,
            investment or purchasing advice.
          </p>
          <p className="mt-3 text-[12px] text-mute">
            <a href="https://github.com/Lcodin/token-floor-workinprogess" className="hover:text-cyan">Source on GitHub</a>
            {" · "}Code MIT · Data and reports CC BY 4.0
          </p>
        </div>
        <div className="space-y-2 text-[13px]">
          <div className="eyebrow mb-3">Explore</div>
          <a href={withBase("/#map")} className="block text-ink-2 hover:text-cyan">Global intelligence map</a>
          <a href={withBase("/lab/")} className="block text-ink-2 hover:text-cyan">Scenario laboratory</a>
          <a href={withBase("/#causal")} className="block text-ink-2 hover:text-cyan">Causal explorer</a>
          <a href={withBase("/engine/")} className="block text-ink-2 hover:text-cyan">The engine</a>
          <a href={withBase("/research/")} className="block text-ink-2 hover:text-cyan">Methodology & data</a>
        </div>
        <div className="space-y-1.5 font-mono text-[11px] text-mute">
          <div className="eyebrow mb-3">Build</div>
          <div>Data contract v{m?.contract_version ?? "—"}</div>
          <div>Backend commit {m?.source_commit ?? "—"}</div>
          <div>Exported {m ? new Date(m.generated_at).toISOString().slice(0, 16).replace("T", " ") + " UTC" : "—"}</div>
          <div>M3 ensemble: {m?.milestones?.M3 ?? "—"}</div>
          <div className="pt-2 text-faint">Map geometry: Natural Earth via world-atlas</div>
        </div>
      </div>
    </footer>
  );
}
