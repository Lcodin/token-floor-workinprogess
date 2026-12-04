"use client";

import { scaleLinear } from "d3-scale";
import { useMemo, useRef, useState } from "react";
import { Heatmap, Matrix } from "@/components/charts/Small";
import { AnimatedNumber, Badge, Loading, Panel, SectionHeader, Segmented } from "@/components/ui";
import { FEE_COLOR } from "@/components/trajectory";
import type { Life, Scenarios } from "@/lib/contract";
import { ready, useDataset } from "@/lib/data";
import { type Assumptions, defaults, EFF_30, EFF_ZERO, findSeries, reach, type Reach, sustainable } from "@/lib/econ";
import { monthLabel } from "@/lib/format";

const monthFromIndex = (i: number) => monthLabel(`${2026 + Math.floor(i / 12)}-${String((i % 12) + 1).padStart(2, "0")}`);
import { ease, useInView, useProgress, useSize } from "@/lib/motion";

const TIERS = [100, 20, 10, 5];
const RING_YEARS = [2026, 2030, 2036];

export function CommoditySection() {
  const scen = ready(useDataset("scenarios"));
  const life = ready(useDataset("life"));
  return (
    <section id="commodity" className="relative mx-auto max-w-[1480px] scroll-mt-16 px-5 pt-32 md:px-8">
      <SectionHeader
        index="07"
        eyebrow="When does AI become a commodity?"
        title={
          <>
            Four thresholds. <em className="text-cyan">No</em> index.
          </>
        }
        lede="There is no validated composite commodity index, so we do not compute one. Instead, each condition for a cheap, sustainable subscription is shown on its own: the tier, the cost it allows, the hardware economics behind it."
        right={
          <div className="flex gap-1.5">
            <Badge kind="CONDITIONAL" />
            <Badge kind="ASSUMED" />
          </div>
        }
      />
      {!scen || !life ? <Loading /> : <Body scen={scen} life={life} />}
    </section>
  );
}

function Body({ scen, life }: { scen: Scenarios; life: Life }) {
  const [basis, setBasis] = useState<"Owned" | "Rental">("Rental");
  const [eff, setEff] = useState(EFF_30);
  const a = defaults(scen);
  const names = useMemo(() => [...new Set(scen.series.map((s) => s.scenario))], [scen]);

  // Share of named scenarios that have reached each tier by Dec 2026, Dec 2030 and Dec 2036 (first reached ≤ that month).
  const checkpoints = RING_YEARS.map((y) => scen.months.indexOf(`${y}-12`));
  const tierStats = TIERS.map((f) => {
    let n = 0;
    let total = 0;
    const by = RING_YEARS.map(() => 0);
    let noEvents: Reach | null = null;
    for (const nm of names) {
      const s = findSeries(scen, basis, eff, nm);
      if (!s) continue;
      total++;
      const r = reach(s, f, a);
      if (r.first !== null) n++;
      checkpoints.forEach((ci, k) => {
        if (r.first !== null && ci >= 0 && r.first <= ci) by[k]++;
      });
      if (nm === "No events") noEvents = r;
    }
    return { f, n, total, by, noEvents: noEvents as Reach | null };
  });
  const reachText = (r: Reach | null) => {
    if (!r || r.first === null) return "not reached by Dec 2036";
    const first = `first reached ${monthLabel(scen.months[r.first])}`;
    if (!r.spells.length) return `${first} · no later infeasible spell`;
    return `${first} · infeasible again ${r.spells.map(([i0, i1]) => `${monthLabel(scen.months[i0])}–${monthLabel(scen.months[i1])}`).join(", ")}`;
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <Segmented label="Commodity cost basis" value={basis} onChange={setBasis} options={[{ value: "Owned", label: "Owned" }, { value: "Rental", label: "Rental" }]} />
        <Segmented label="Commodity efficiency" value={eff} onChange={setEff} options={[{ value: EFF_ZERO, label: "0%/yr" }, { value: EFF_30, label: "30%/yr" }]} />
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {tierStats.map((t, i) => (
          <Panel key={t.f} ticks className="p-5">
            <div className="flex items-start justify-between">
              <div className="font-display text-5xl leading-none" style={{ color: FEE_COLOR[t.f] }}>
                €{t.f}
              </div>
              <TierRings by={t.by} total={t.total} color={FEE_COLOR[t.f]} delay={i * 120} />
            </div>
            <div className="mt-4 text-[12px] text-ink-2">
              <span className="num text-ink">
                <AnimatedNumber value={t.n} delay={i * 120} />/{t.total}
              </span>{" "}
              named scenarios make this net monthly fee cost-sustainable at some month by Dec 2036.
            </div>
            <div className="mt-2 grid grid-cols-3 gap-1 border-t border-line/70 pt-2">
              {RING_YEARS.map((y, k) => (
                <div key={y} className="num text-[10.5px]">
                  <div className="text-mute">by Dec {y}</div>
                  <div className="text-ink-2" style={{ opacity: 0.55 + 0.15 * k }}>
                    {t.by[k]}/{t.total}
                  </div>
                </div>
              ))}
            </div>
            <div className="num mt-2 text-[11px] text-mute">No events: {reachText(t.noEvents)}</div>
          </Panel>
        ))}
      </div>
      <p className="-mt-2 text-[10.5px] text-mute">
        Rings: share of the {names.length} named engine scenarios that have reached the tier by Dec 2026 (inner), Dec 2030 (middle) and Dec 2036 (outer), on the selected basis and efficiency case. Reached once does not mean feasible in every later month.
      </p>

      <div className="grid items-stretch gap-4 lg:grid-cols-12">
        <Panel ticks title="Sustainability curve" className="lg:col-span-5" meta={<Badge kind="ASSUMED" />}>
          <Curve scen={scen} a={a} basis={basis} eff={eff} />
        </Panel>
        <Panel ticks title="Feasibility matrix · first-reached month, cost-sustainable" className="lg:col-span-7" meta={<Badge kind="CONDITIONAL" />}>
          <div className="p-3">
            <Matrix
              replay={`${basis}${eff}`}
              rows={names}
              cols={["€5", "€10", "€20"]}
              cell={(r, c) => {
                const s = findSeries(scen, basis, eff, r)!;
                const f = Number(c.slice(1));
                const rr = reach(s, f, a);
                if (rr.first === null) return { text: "never", tone: "never", title: "Not reached by Dec 2036" };
                const txt = rr.first === 0 ? "Jan 2026" : monthLabel(scen.months[rr.first]);
                if (rr.spells.length) return { text: `${txt} *`, tone: "spell", title: `Infeasible again: ${rr.spells.map(([a1, b1]) => `${monthLabel(scen.months[a1])}–${monthLabel(scen.months[b1])}`).join(", ")}` };
                return { text: txt, tone: rr.first === 0 ? "ok" : "late" };
              }}
            />
            <p className="mt-2 px-1 text-[10.5px] text-mute">* becomes infeasible again later (hover for spells). Scenario names are ASSUMED presets; none carries a probability.</p>
          </div>
        </Panel>
      </div>

      <LifePanel life={life} eff={eff} setEff={setEff} />
    </div>
  );
}

/** Three concentric arcs: outer = share reached by Dec 2036, middle = by Dec 2030, inner = by Dec 2026. */
function TierRings({ by, total, color, delay }: { by: number[]; total: number; color: string; delay: number }) {
  const ref = useRef<SVGSVGElement>(null);
  const seen = useInView(ref as unknown as React.RefObject<Element>);
  const p = ease.outExpo(useProgress(seen, 1400, by.join(","), delay));
  const radii = [10, 16, 22]; // inner → outer, aligned with RING_YEARS
  return (
    <svg ref={ref} width="54" height="54" viewBox="0 0 54 54" role="img" aria-label={RING_YEARS.map((y, k) => `${by[k]} of ${total} by Dec ${y}`).join(", ")}>
      {radii.map((r, k) => {
        const c = 2 * Math.PI * r;
        const share = total ? by[k] / total : 0;
        return (
          <g key={r}>
            <circle cx="27" cy="27" r={r} fill="none" stroke="#1c2a3f" strokeWidth="3.5" />
            <circle
              cx="27"
              cy="27"
              r={r}
              fill="none"
              stroke={color}
              strokeOpacity={0.45 + 0.27 * k}
              strokeWidth="3.5"
              strokeDasharray={`${c * share * p} ${c}`}
              transform="rotate(-90 27 27)"
              style={{ filter: k === 2 ? `drop-shadow(0 0 4px ${color})` : undefined }}
            />
          </g>
        );
      })}
    </svg>
  );
}

/** Fee required as a function of EUR/basket, with the basis' starting and 2036 unit costs marked. */
function Curve({ scen, a, basis, eff }: { scen: Scenarios; a: Assumptions; basis: string; eff: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const { width } = useSize(ref);
  const seen = useInView(ref);
  const p = useProgress(seen, 1600, `${basis}${eff}`);
  const s = findSeries(scen, basis, eff, "No events")!;
  const c0 = s.eur_per_basket[0] ?? 0;
  const c1 = s.eur_per_basket[s.eur_per_basket.length - 1] ?? 0;
  const H = 240;
  const M = { l: 40, r: 16, t: 14, b: 34 };
  const iw = Math.max(50, width - M.l - M.r);
  const xmax = 4;
  const x = scaleLinear().domain([0, xmax]).range([M.l, M.l + iw]);
  const y = scaleLinear().domain([0, 25]).range([H - M.b, M.t]);
  const fee = (c: number) => sustainable(c, a) as number;
  const pts = Array.from({ length: 41 }, (_, i) => (i / 40) * xmax * ease.inOutQuart(p));
  const path = pts.map((c, i) => `${i ? "L" : "M"}${x(c)},${y(fee(c))}`).join("");
  return (
    <div ref={ref} className="p-4">
      {width > 0 && (
        <svg width={width - 32} height={H} role="img" aria-label="Sustainable fee as a function of cost per basket">
          {[0, 5, 10, 15, 20, 25].map((t) => (
            <g key={t}>
              <line x1={M.l} x2={M.l + iw} y1={y(t)} y2={y(t)} stroke="#1c2a3f" strokeDasharray="2 4" />
              <text x={M.l - 6} y={y(t)} dy="0.32em" textAnchor="end" className="num fill-mute text-[10px]">
                €{t}
              </text>
            </g>
          ))}
          {[0, 1, 2, 3, 4].map((t) => (
            <text key={t} x={x(t)} y={H - M.b + 16} textAnchor="middle" className="num fill-mute text-[10px]">
              €{t}
            </text>
          ))}
          <text x={M.l + iw - 4} y={H - 2} textAnchor="end" className="fill-mute text-[10px]">
            inference cost per basket →
          </text>
          {[5, 10, 20].map((f) => {
            const ceil = (f * (1 - a.margin) - a.overhead) / a.load;
            return (
              <g key={f} style={{ opacity: p }}>
                <line x1={M.l} x2={x(Math.min(xmax, ceil))} y1={y(f)} y2={y(f)} stroke={FEE_COLOR[f]} strokeOpacity={0.5} strokeDasharray="1 3" />
                {ceil <= xmax && <line x1={x(ceil)} x2={x(ceil)} y1={y(f)} y2={H - M.b} stroke={FEE_COLOR[f]} strokeOpacity={0.5} strokeDasharray="1 3" />}
                {ceil <= xmax && (
                  <text x={x(ceil) + 4} y={H - M.b - 6} className="num text-[9.5px]" fill={FEE_COLOR[f]}>
                    ≤€{ceil.toFixed(2)}
                  </text>
                )}
              </g>
            );
          })}
          <path d={path} fill="none" stroke="#3ee6ff" strokeWidth={2} style={{ filter: "drop-shadow(0 0 6px rgb(62 230 255 / .6))" }} />
          {[
            { c: c0, l: "Jan 2026", col: "#e8edf4" },
            { c: c1, l: "Dec 2036", col: "#34e0a1" },
          ].map((m) => (
            <g key={m.l} style={{ opacity: ease.outCubic(Math.max(0, (p - 0.6) / 0.4)) }}>
              <circle cx={x(Math.min(m.c, xmax))} cy={y(fee(m.c))} r={5} fill="#060910" stroke={m.col} strokeWidth={2} />
              <text x={x(Math.min(m.c, xmax)) + (m.c > xmax * 0.55 ? -8 : 8)} y={y(fee(m.c)) + (m.c > xmax * 0.55 ? 18 : -8)} textAnchor={m.c > xmax * 0.55 ? "end" : "start"} className="num text-[10px]" fill={m.col}>
                {m.l} · €{m.c.toFixed(2)} → €{fee(m.c).toFixed(2)}
              </text>
            </g>
          ))}
        </svg>
      )}
      <p className="mt-1 text-[11px] leading-relaxed text-mute">
        Each tier allows at most (fee × (1 − margin) − overhead) / load per basket. Markers: No-events unit cost on the selected basis at the start and end of the horizon.
      </p>
      <table className="mt-3 w-full text-[11.5px]">
        <caption className="eyebrow mb-1.5 text-left text-[9px]!">Cost ceiling per basket vs No-events unit cost · {basis}</caption>
        <thead>
          <tr className="text-left font-mono text-[9.5px] uppercase tracking-[0.1em] text-mute">
            <th className="py-1 pr-2 font-normal">Tier</th>
            <th className="py-1 pr-2 text-right font-normal">Ceiling</th>
            <th className="py-1 pr-2 text-right font-normal">Headroom Jan 2026</th>
            <th className="py-1 text-right font-normal">Headroom Dec 2036</th>
          </tr>
        </thead>
        <tbody>
          {[5, 10, 20, 100].map((f) => {
            const ceil = (f * (1 - a.margin) - a.overhead) / a.load;
            const h0 = s.eur_per_basket[0] === null ? null : ceil - (s.eur_per_basket[0] as number);
            const h1 = s.eur_per_basket[s.eur_per_basket.length - 1] === null ? null : ceil - (s.eur_per_basket[s.eur_per_basket.length - 1] as number);
            const cell = (h: number | null) => (h === null ? "—" : `${h >= 0 ? "+" : "−"}€${Math.abs(h).toFixed(2)}`);
            return (
              <tr key={f} className="num border-t border-line/70">
                <td className="py-1 pr-2" style={{ color: FEE_COLOR[f] }}>
                  €{f}
                </td>
                <td className="py-1 pr-2 text-right text-ink-2">€{ceil.toFixed(2)}</td>
                <td className={`py-1 pr-2 text-right ${h0 !== null && h0 < 0 ? "text-amber" : "text-ink-2"}`}>{cell(h0)}</td>
                <td className={`py-1 text-right ${h1 !== null && h1 < 0 ? "text-amber" : "text-ink-2"}`}>{cell(h1)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="mt-1.5 text-[10.5px] text-mute">Headroom = ceiling − unit cost; amber means the tier is not cost-sustainable at that month. Capacity is checked separately in the matrix.</p>
    </div>
  );
}

// The life-sweep efficiency follows the section toggle (shared state): one efficiency case per section.
function LifePanel({ life, eff: effCase, setEff: setEffCase }: { life: Life; eff: string; setEff: (v: string) => void }) {
  const eff = effCase === EFF_30 ? 0.3 : 0;
  const [sel, setSel] = useState<[number, number]>([4, 0]);
  const lives = [...new Set(life.rows.map((r) => r.life_years))].sort();
  const rates = [...new Set(life.rows.map((r) => r.capital_rate_per_year))].sort((x, y) => x - y);
  const row = (l: number, r: number) => life.rows.find((x) => x.basis === "Owned" && x.life_years === l && x.capital_rate_per_year === r && x.annual_speed_gain === eff);
  const rental = life.rows.find((x) => x.basis === "Rental" && x.annual_speed_gain === eff);
  const s = row(sel[0], sel[1]);
  const color = (v: number) => {
    const t = Math.max(0, Math.min(1, (v - 3.5) / 1.6));
    // emerald → cyan → amber across the observed range; €5 is the reference tier
    const stops = [
      [52, 224, 161],
      [62, 230, 255],
      [255, 181, 71],
    ];
    const i = t < 0.5 ? 0 : 1;
    const k = t < 0.5 ? t * 2 : (t - 0.5) * 2;
    const c = stops[i].map((v0, j) => Math.round(v0 + (stops[i + 1][j] - v0) * k));
    return `rgba(${c[0]},${c[1]},${c[2]},${v > 5 ? 0.95 : 0.75})`;
  };
  return (
    <Panel ticks title="Owned hardware · accounting life × cost of capital (M2.3 sweep)" meta={<Segmented size="sm" label="Life-sweep efficiency" value={effCase} onChange={setEffCase} options={[{ value: EFF_ZERO, label: "0%/yr" }, { value: EFF_30, label: "30%/yr" }]} />}>
      <div className="grid gap-6 p-4 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div>
          <div className="mb-2 flex items-center justify-between text-[11px] text-mute">
            <span>Sustainable fee at Jan 2026 (EUR / month) · rows: life · columns: nominal cost of capital</span>
          </div>
          <Heatmap
            replay={eff}
            rows={lives}
            cols={rates}
            value={(l, r) => row(l, r)?.initial_required_eur_per_subscriber_month ?? null}
            format={(v) => `€${v.toFixed(2)}`}
            colorFor={color}
            rowLabel={(l) => `${l} yr`}
            colLabel={(r) => `${(r * 100).toFixed(0)}%`}
            selected={sel}
            onSelect={(l, r) => setSel([l, r])}
          />
        </div>
        <div className="space-y-4 border-line lg:border-l lg:pl-6">
          <div className="eyebrow">Selected · {sel[0]}-year life · {(sel[1] * 100).toFixed(0)}% rate</div>
          <div className="grid grid-cols-2 gap-4">
            <KV k="Fee Jan 2026" v={s?.initial_required_eur_per_subscriber_month ?? null} />
            <KV k="Fee Dec 2036" v={s?.final_required_eur_per_subscriber_month ?? null} />
            <KV k="Cost / basket" v={s?.initial_eur_per_basket ?? null} digits={3} />
            <KV k="Rental, same month" v={rental?.initial_required_eur_per_subscriber_month ?? null} tone="text-amber" />
          </div>
          <div className="num text-[11px] text-ink-2">
            €5 first reached:{" "}
            {s?.cost_feasible_by_fee_eur["5"]?.first_reached === null || s?.cost_feasible_by_fee_eur["5"]?.first_reached === undefined
              ? "not in horizon"
              : s.cost_feasible_by_fee_eur["5"].first_reached === 0
                ? "Jan 2026"
                : monthFromIndex(s.cost_feasible_by_fee_eur["5"].first_reached as number)}
          </div>
          <p className="text-[11px] leading-relaxed text-mute">
            Accounting life is not economic life. Rates are ASSUMED scenario labels (hyperscaler 6–8%, neocloud 10–13%), not anyone&apos;s cost of capital. In January 2026,
            every owned cell clears €5; renting at list price does not.
          </p>
        </div>
      </div>
    </Panel>
  );
}

function KV({ k, v, digits = 2, tone = "text-ink" }: { k: string; v: number | null; digits?: number; tone?: string }) {
  return (
    <div>
      <div className="eyebrow text-[9px]!">{k}</div>
      <div className={`text-xl ${tone}`}>
        <AnimatedNumber value={v} format={(x) => `€${x.toFixed(digits)}`} />
      </div>
    </div>
  );
}
