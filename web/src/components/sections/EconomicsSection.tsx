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
            { k: "Owned GPUs (amortised)", v: owned.eur_per_basket[0], col: "#34e0a1" },
            { k: "Rental (on-demand list)", v: rental.eur_per_basket[0], col: "#3ee6ff" },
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

      <Panel ticks title="What a sustainable fee is made of" className="lg:col-span-4" meta={<Segmented size="sm" label="Economics cost basis" value={basis} onChange={setBasis} options={[{ value: "Owned", label: "Owned" }, { value: "Rental", label: "Rental" }]} />}>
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

      <Panel
        ticks
        title="Market layer · USD per basket"
        className="lg:col-span-4"
        meta={<Badge kind="CONDITIONAL" />}
      >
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

/** Split a label into at most two lines near the middle word boundary. */
function twoLines(label: string, max = 24): [string, string?] {
  if (label.length <= max) return [label];
  const words = label.split(" ");
  let best: [string, string] = [label, ""];
  let bestDiff = Infinity;
  for (let i = 1; i < words.length; i++) {
    const a = words.slice(0, i).join(" ");
    const b = words.slice(i).join(" ");
    const d = Math.max(a.length, b.length);
    if (d < bestDiff) {
      bestDiff = d;
      best = [a, b];
    }
  }
  return best;
}

/** P = max(C_sustainable, P_clearing): one row per M2 scenario, the equilibrium marked. USD, never converted. */
function Dumbbell({ market }: { market: Market }) {
  const ref = useRef<HTMLDivElement>(null);
  const { width } = useSize(ref);
  const seen = useInView(ref);
  const p = useProgress(seen, 1600);
  const [hov, setHov] = useState<{ i: number; k: "sustainable" | "clearing" | "equilibrium" } | null>(null);
  const rows = market.rows;
  const max = Math.max(...rows.flatMap((r) => [r.sustainable ?? 0, r.clearing ?? 0])) * 1.08;
  const L = 160;
  const svgW = Math.max(L + 80, width - 32);
  const x = scaleLinear().domain([0, max]).range([L, svgW - 10]).nice();
  const ticks = x.ticks(4);
  const rh = 30;
  const top = 8;
  const axisY = rows.length * rh + top + 2;
  const usd = (v: number) => `$${v.toFixed(2)}`;
  const tip = hov ? rows[hov.i] : null;
  const tipV = tip && hov ? tip[hov.k] : null;
  return (
    <div ref={ref} className="relative p-4">
      <div className="mb-2 inline-flex items-center rounded-sm border border-amber/40 bg-amber/[0.06] px-1.5 py-0.5 font-mono text-[9.5px] uppercase tracking-[0.1em] text-amber">USD · Rental basis · not converted</div>
      {width > 0 && (
        <svg width={svgW} height={axisY + 44} role="img" aria-label="Sustainable cost versus market-clearing price by scenario, USD per basket">
          {ticks.map((t) => (
            <g key={t}>
              <line x1={x(t)} x2={x(t)} y1={top - 4} y2={axisY} stroke="#1c2a3f" strokeDasharray="2 4" />
              <text x={x(t)} y={axisY + 12} textAnchor="middle" className="num fill-mute text-[10px]">
                ${t.toFixed(t < 1 && t > 0 ? 1 : 0)}
              </text>
            </g>
          ))}
          <line x1={L} x2={svgW - 10} y1={axisY} y2={axisY} stroke="#26374f" />
          {rows.map((r, i) => {
            const k = ease.outExpo(Math.min(1, Math.max(0, (p - i * 0.06) / 0.5)));
            const y = i * rh + top + rh / 2 - 4;
            const s = r.sustainable;
            const c = r.clearing;
            const eq = r.equilibrium;
            const scarce = s !== null && c !== null && c > s;
            const [l1, l2] = twoLines(r.scenario);
            const dot = (v: number | null, kind: "sustainable" | "clearing" | "equilibrium", el: React.ReactNode) =>
              v === null ? null : (
                <g onPointerEnter={() => setHov({ i, k: kind })} onPointerLeave={() => setHov(null)} className="cursor-default">
                  <circle cx={x(v * k)} cy={y} r={9} fill="transparent" />
                  {el}
                </g>
              );
            return (
              <g key={r.scenario} style={{ opacity: k }}>
                <text x={L - 10} y={y} textAnchor="end" className="fill-ink-2 text-[10px]">
                  {l2 ? (
                    <>
                      <tspan x={L - 10} dy="-0.25em">
                        {l1}
                      </tspan>
                      <tspan x={L - 10} dy="1.15em">
                        {l2}
                      </tspan>
                    </>
                  ) : (
                    <tspan dy="0.32em">{l1}</tspan>
                  )}
                </text>
                {s !== null && c !== null && (
                  <line x1={x(Math.min(s, c))} x2={x(Math.min(s, c) + (Math.max(s, c) - Math.min(s, c)) * k)} y1={y} y2={y} stroke={scarce ? "#ffb547" : "#26374f"} strokeWidth={2} />
                )}
                {dot(eq, "equilibrium", <circle cx={x((eq ?? 0) * k)} cy={y} r={7} fill="none" stroke={scarce ? "#ffb547" : "#3ee6ff"} strokeOpacity={0.55} />)}
                {dot(s, "sustainable", <circle cx={x((s ?? 0) * k)} cy={y} r={hov?.i === i && hov.k === "sustainable" ? 5 : 3.5} fill="#3ee6ff" />)}
                {dot(c, "clearing", <circle cx={x((c ?? 0) * k)} cy={y} r={hov?.i === i && hov.k === "clearing" ? 5 : 3.5} fill="#060910" stroke="#ffb547" strokeWidth={1.5} />)}
              </g>
            );
          })}
          <g transform={`translate(${Math.max(4, svgW - 250)},${axisY + 32})`}>
            <circle cx={4} cy={0} r={3} fill="#3ee6ff" />
            <text x={11} y={0} dy="0.32em" className="fill-mute text-[9px]">
              sustainable cost
            </text>
            <circle cx={104} cy={0} r={3} fill="#060910" stroke="#ffb547" />
            <text x={111} y={0} dy="0.32em" className="fill-mute text-[9px]">
              market-clearing
            </text>
            <circle cx={200} cy={0} r={5} fill="none" stroke="#e8edf4" strokeOpacity={0.5} />
            <text x={209} y={0} dy="0.32em" className="fill-mute text-[9px]">
              P = max
            </text>
          </g>
        </svg>
      )}
      {tip && hov && tipV !== null && (
        <div
          className="pointer-events-none absolute z-10 rounded-sm border border-line-2 bg-void/92 px-3 py-2 shadow-xl backdrop-blur-md"
          style={{ left: Math.min(16 + x(tipV) + 12, width - 190), top: 44 + hov.i * rh + top - 6 }}
        >
          <div className="text-[11.5px] text-ink">{tip.scenario}</div>
          <div className="num mt-0.5 text-[11px] text-ink-2">
            {hov.k === "sustainable" ? "Sustainable cost" : hov.k === "clearing" ? "Market-clearing" : "P = max"}: <span className="text-ink">{usd(tipV)}</span> / basket
          </div>
          <div className="num text-[10px] text-mute">USD, not converted · {tip.regime}</div>
        </div>
      )}
      <p className="mt-2 text-[11px] leading-relaxed text-mute">Where clearing exceeds cost (amber), scarcity, not cost, sets the price. M2 static comparative statics (data/processed/m2/scenarios.csv), ASSUMED severities. Hover a dot for its value.</p>
    </div>
  );
}
