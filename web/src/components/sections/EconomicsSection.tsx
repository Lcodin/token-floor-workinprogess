"use client";

import { scaleLinear } from "d3-scale";
import { useRef, useState } from "react";
import { Waterfall } from "@/components/charts/Small";
import { AnimatedNumber, Badge, Loading, Panel, SectionHeader, Segmented } from "@/components/ui";
import type { Market, Scenarios } from "@/lib/contract";
import { ready, useDataset } from "@/lib/data";
import { defaults, EFF_ZERO, findSeries, inferenceCost, sustainable } from "@/lib/econ";
import { ease, useInView, useProgress, useSize } from "@/lib/motion";

export function EconomicsSection() {
  const scen = ready(useDataset("scenarios"));
  const market = ready(useDataset("market"));
  return (
    <section id="economics" className="relative mx-auto max-w-[1480px] scroll-mt-16 px-5 pt-32 md:px-8">
      <SectionHeader
        index="03"
        eyebrow="The economics of inference"
        title={
          <>
            Cost is not <em className="text-cyan">price</em>.
          </>
        }
        lede="What a provider must charge to cover inference, overhead and margin is a feasibility condition. What it actually charges is set by a commercial regime. The two only meet under competition."
        right={<Badge kind="CONDITIONAL" />}
      />
      {!scen || !market ? <Loading /> : <Body scen={scen} market={market} />}
    </section>
  );
}

function Body({ scen, market }: { scen: Scenarios; market: Market }) {
  const [basis, setBasis] = useState<"Owned" | "Rental">("Rental");
  const a = defaults(scen);
  const owned = findSeries(scen, "Owned", EFF_ZERO, "No events")!;
  const rental = findSeries(scen, "Rental", EFF_ZERO, "No events")!;
  const sel = basis === "Owned" ? owned : rental;
  const c0 = sel.eur_per_basket[0];
  const inf = inferenceCost(c0, a) ?? 0;
  const fee = sustainable(c0, a) ?? 0;
  const marginAmt = fee - inf - a.overhead;

  return (
    <div className="grid gap-4 lg:grid-cols-12">
      <Panel ticks title="Cost per basket · January 2026" className="lg:col-span-4" meta={<Badge kind="CONDITIONAL" />}>
        <div className="space-y-6 p-5">
          {[
            { k: "GPU rental (on-demand list)", v: rental.eur_per_basket[0], col: "#3ee6ff" },
            { k: "Owned GPUs (amortised)", v: owned.eur_per_basket[0], col: "#34e0a1" },
          ].map((r, i) => (
            <BasketBar key={r.k} label={r.k} value={r.v} max={Math.max(rental.eur_per_basket[0] ?? 0, owned.eur_per_basket[0] ?? 0)} color={r.col} delay={i * 0.15} />
          ))}
          <div className="border-t border-line pt-4 text-[12px] leading-relaxed text-ink-2">
            A basket is the model&apos;s fixed unit of work. Rental embeds the lessor&apos;s financing, utilisation risk and margin;
            owned hardware amortises capex at an ASSUMED life and cost of capital. Both are always shown side by side.
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <div className="eyebrow text-[9px]!">Capacity / subscriber</div>
              <div className="num text-xl text-ink">
                <AnimatedNumber value={rental.capacity_baskets_per_subscriber[0]} format={(v) => v.toFixed(2)} />
              </div>
              <div className="text-[10px] text-mute">baskets / month available</div>
            </div>
            <div>
              <div className="eyebrow text-[9px]!">Planned load</div>
              <div className="num text-xl text-ink">
                <AnimatedNumber value={a.load} format={(v) => v.toFixed(2)} />
              </div>
              <div className="text-[10px] text-mute">baskets / month used</div>
            </div>
          </div>
        </div>
      </Panel>

      <Panel ticks title="What a sustainable fee is made of" className="lg:col-span-4" meta={<Segmented size="sm" label="Basis" value={basis} onChange={setBasis} options={[{ value: "Rental", label: "Rental" }, { value: "Owned", label: "Owned" }]} />}>
        <div className="p-4">
          <Waterfall
            replay={basis}
            format={(v) => `€${v.toFixed(2)}`}
            steps={[
              { label: "Inference", value: inf, color: "#3ee6ff" },
              { label: "Overhead", value: a.overhead, color: "#8fb0ff" },
              { label: "Margin", value: marginAmt, color: "#9c8cff" },
            ]}
            total={{ label: "Fee", color: "#3ee6ff" }}
            limits={[
              { value: 5, label: "€5" },
              { value: 10, label: "€10" },
            ]}
          />
          <p className="mt-2 text-[11px] leading-relaxed text-mute">
            P<sub>sust</sub> = ({a.load} × €{(c0 ?? 0).toFixed(3)} + €{a.overhead.toFixed(2)}) / (1 − {(a.margin * 100).toFixed(0)}%). Overhead and margin are ASSUMED. Net
            of tax; 30-day month.
          </p>
        </div>
      </Panel>

      <Panel ticks title="Market layer · USD per basket" className="lg:col-span-4" meta={<Badge kind="CONDITIONAL" />}>
        <Dumbbell market={market} />
      </Panel>
    </div>
  );
}

function BasketBar({ label, value, max, color, delay }: { label: string; value: number | null; max: number; color: string; delay: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const seen = useInView(ref);
  const p = useProgress(seen, 1400, 0, delay * 1000);
  const w = value === null ? 0 : (value / max) * 100 * ease.outExpo(p);
  return (
    <div ref={ref}>
      <div className="mb-1.5 flex items-baseline justify-between">
        <span className="text-[12px] text-ink-2">{label}</span>
        <span className="text-xl" style={{ color }}>
          <AnimatedNumber value={value} format={(v) => `€${v.toFixed(3)}`} delay={delay * 1000} />
        </span>
      </div>
      <div className="h-2 w-full overflow-hidden rounded-[1px] bg-line/60">
        <div className="h-full" style={{ width: `${w}%`, background: `linear-gradient(90deg, ${color}55, ${color})`, boxShadow: `0 0 14px ${color}66` }} />
      </div>
    </div>
  );
}

/** P = max(C_sustainable, P_clearing): one row per M2 scenario, the equilibrium marked. */
function Dumbbell({ market }: { market: Market }) {
  const ref = useRef<HTMLDivElement>(null);
  const { width } = useSize(ref);
  const seen = useInView(ref);
  const p = useProgress(seen, 1600);
  const rows = market.rows;
  const max = Math.max(...rows.flatMap((r) => [r.sustainable ?? 0, r.clearing ?? 0])) * 1.08;
  const L = 128;
  const x = scaleLinear().domain([0, max]).range([L, Math.max(L + 40, width - 14)]);
  const rh = 24;
  return (
    <div ref={ref} className="p-4">
      {width > 0 && (
        <svg width={width - 32} height={rows.length * rh + 22} role="img" aria-label="Sustainable cost versus market-clearing price by scenario">
          {rows.map((r, i) => {
            const k = ease.outExpo(Math.min(1, Math.max(0, (p - i * 0.06) / 0.5)));
            const y = i * rh + 10;
            const s = r.sustainable ?? 0;
            const c = r.clearing ?? 0;
            const eq = r.equilibrium ?? 0;
            const scarce = c > s;
            return (
              <g key={r.scenario} style={{ opacity: k }}>
                <text x={L - 8} y={y} dy="0.32em" textAnchor="end" className="fill-ink-2 text-[10px]">
                  {r.scenario.length > 22 ? r.scenario.slice(0, 21) + "…" : r.scenario}
                </text>
                <line x1={x(Math.min(s, c))} x2={x(Math.min(s, c) + (Math.max(s, c) - Math.min(s, c)) * k)} y1={y} y2={y} stroke={scarce ? "#ffb547" : "#26374f"} strokeWidth={2} />
                <circle cx={x(s * k)} cy={y} r={3.5} fill="#3ee6ff" />
                <circle cx={x(c * k)} cy={y} r={3.5} fill="#060910" stroke="#ffb547" strokeWidth={1.5} />
                <circle cx={x(eq * k)} cy={y} r={7} fill="none" stroke={scarce ? "#ffb547" : "#3ee6ff"} strokeOpacity={0.55} />
              </g>
            );
          })}
          <g transform={`translate(0,${rows.length * rh + 14})`}>
            <circle cx={L} cy={0} r={3} fill="#3ee6ff" />
            <text x={L + 7} y={0} dy="0.32em" className="fill-mute text-[9px]">
              sustainable cost
            </text>
            <circle cx={L + 100} cy={0} r={3} fill="#060910" stroke="#ffb547" />
            <text x={L + 107} y={0} dy="0.32em" className="fill-mute text-[9px]">
              market-clearing
            </text>
            <circle cx={L + 196} cy={0} r={5} fill="none" stroke="#e8edf4" strokeOpacity={0.5} />
            <text x={L + 205} y={0} dy="0.32em" className="fill-mute text-[9px]">
              P = max
            </text>
          </g>
        </svg>
      )}
      <p className="mt-2 text-[11px] leading-relaxed text-mute">Where clearing exceeds cost (amber), scarcity, not cost, sets the price. M2 static comparative statics (data/processed/m2/scenarios.csv), ASSUMED severities.</p>
    </div>
  );
}
