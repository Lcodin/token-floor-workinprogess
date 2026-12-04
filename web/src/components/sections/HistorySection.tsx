"use client";

import { scaleLog } from "d3-scale";
import { useMemo, useRef } from "react";
import { TimeChart } from "@/components/charts/TimeChart";
import { AnimatedNumber, Badge, Loading, Panel, Reveal, SectionHeader } from "@/components/ui";
import type { History } from "@/lib/contract";
import { ready, useDataset } from "@/lib/data";
import { ymToDate } from "@/lib/format";
import { ease, useInView, useProgress, useSize } from "@/lib/motion";

export const PROVIDER_COLOR: Record<string, string> = {
  OpenAI: "#3ee6ff",
  Anthropic: "#ffb547",
  Google: "#8fb0ff",
  Microsoft: "#34e0a1",
  xAI: "#9c8cff",
  Perplexity: "#e8edf4",
};

export function HistorySection() {
  const hist = ready(useDataset("history"));
  return (
    <section id="history" className="relative mx-auto max-w-[1480px] scroll-mt-16 px-5 pt-32 md:px-8">
      <SectionHeader
        index="02"
        eyebrow="Observed subscription prices"
        title={
          <>
            Twenty dollars, <em className="text-cyan">frozen</em>.
          </>
        }
        lede="Every dot is a dated list price witnessed on a provider page or archive snapshot. The flagship tier has not moved; providers changed what it buys and added rungs above and below it."
        right={<Badge kind="OBSERVED" />}
      />
      {!hist ? <Loading /> : <HistoryBody hist={hist} />}
    </section>
  );
}

function HistoryBody({ hist }: { hist: History }) {
  const usd = hist.prices.filter((p) => p.currency === "USD" && p.amount !== null);
  const eur = hist.prices.filter((p) => p.currency === "EUR" && p.amount !== null);
  const providers = [...new Set(usd.map((p) => p.provider))];
  const points = usd.map((p) => ({
    date: ymToDate(p.date),
    value: p.amount as number,
    color: PROVIDER_COLOR[p.provider] ?? "#aab6c6",
    r: 4,
    label: `${p.provider} ${p.tier} · $${(p.amount as number).toFixed(2)}`,
    sub: `${p.date} · ${p.region} · tax ${p.tax ?? "unstated"}`,
  }));
  const x = [ymToDate("2023-01-01"), ymToDate("2027-01-01")];
  const v = hist.validation;
  const usdV = v.by_currency.USD;

  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_380px]">
      <Panel ticks title="Consumer list prices · USD · log scale" meta={<span className="num text-[10px] text-mute">{usd.length} quotes</span>}>
        <div className="p-3">
          <TimeChart
            ariaLabel="Scatter of observed USD consumer AI subscription list prices 2023 to 2026, log scale"
            x={x}
            xDomain={[x[0], x[1]]}
            points={points}
            yLog
            yDomain={[5, 700]}
            yTicks={[5, 10, 20, 50, 100, 200, 500]}
            yFormat={(v) => `$${v}`}
            thresholds={[{ value: 20, label: "$20", color: "#3ee6ff" }]}
            height={360}
            duration={2200}
          />
          <div className="flex flex-wrap gap-x-4 gap-y-1 px-11 pb-1 pt-2">
            {providers.map((p) => (
              <span key={p} className="flex items-center gap-1.5 text-[11px] text-ink-2">
                <span className="h-2 w-2 rounded-full" style={{ background: PROVIDER_COLOR[p] ?? "#aab6c6" }} />
                {p}
              </span>
            ))}
          </div>
        </div>
      </Panel>

      <div className="flex flex-col gap-4">
        <Panel title="Price ladder by year · USD">
          <Ladder hist={hist} />
        </Panel>
        <Panel title="Historical validation" meta={<Badge kind="INCONCLUSIVE" />}>
          <div className="grid grid-cols-3 gap-3 px-4 pt-4">
            <Mini label="USD targets" v={usdV?.persistence.targets ?? null} />
            <Mini label="price changes" v={usdV?.observed_changes ?? null} />
            <Mini label="EUR targets" v={v.by_currency.EUR?.persistence.targets ?? null} />
          </div>
          <p className="px-4 pb-4 pt-3 text-[12px] leading-relaxed text-ink-2">
            A constant-price forecast scores zero error on {usdV?.persistence.targets ?? "—"} USD targets because no list price
            changed. That proves stickiness in the sample, not predictive skill. EUR has {eur.length} list rows and no repeat
            target. Currencies are never converted.
          </p>
        </Panel>
      </div>
    </div>
  );
}

function Mini({ label, v }: { label: string; v: number | null }) {
  return (
    <div>
      <div className="text-2xl text-ink">
        <AnimatedNumber value={v} />
      </div>
      <div className="mt-0.5 font-mono text-[9px] uppercase tracking-[0.12em] text-mute">{label}</div>
    </div>
  );
}

/** Year columns with one rung per distinct witnessed USD price: the ladder grows outward, the $20 rung stays. */
function Ladder({ hist }: { hist: History }) {
  const ref = useRef<HTMLDivElement>(null);
  const { width } = useSize(ref);
  const seen = useInView(ref, { threshold: 0.3 });
  const p = useProgress(seen, 1800);
  const byYear = useMemo(() => {
    const m = new Map<string, Map<number, Set<string>>>();
    for (const r of hist.prices) {
      if (r.currency !== "USD" || r.amount === null) continue;
      const y = r.date.slice(0, 4);
      if (!m.has(y)) m.set(y, new Map());
      const amt = Math.round(r.amount);
      const s = m.get(y)!.get(amt) ?? new Set<string>();
      s.add(r.provider);
      m.get(y)!.set(amt, s);
    }
    return [...m.entries()].sort();
  }, [hist]);
  const H = 210;
  const y = scaleLog().domain([6, 650]).range([H - 18, 8]);
  const cw = width / Math.max(1, byYear.length);
  return (
    <div ref={ref} className="px-3 py-3">
      {width > 0 && (
        <svg width={width - 24} height={H} role="img" aria-label="Distinct USD price points per year">
          {[8, 20, 100, 200, 500].map((t) => (
            <g key={t}>
              <line x1={30} x2={width - 24} y1={y(t)} y2={y(t)} stroke="#1c2a3f" strokeDasharray="2 4" />
              <text x={24} y={y(t)} dy="0.32em" textAnchor="end" className="num fill-mute text-[9px]">
                ${t}
              </text>
            </g>
          ))}
          {byYear.map(([yr, rungs], i) => {
            const cx = 30 + i * ((width - 54) / byYear.length) + cw * 0.12;
            const k = ease.outExpo(Math.min(1, Math.max(0, (p - i * 0.15) / 0.5)));
            return (
              <g key={yr}>
                <line x1={cx} x2={cx} y1={8} y2={H - 18} stroke="#26374f" />
                <line x1={cx + cw * 0.5} x2={cx + cw * 0.5} y1={8} y2={H - 18} stroke="#26374f" />
                {[...rungs.entries()].map(([amt, provs]) => (
                  <g key={amt} style={{ opacity: k }}>
                    <line x1={cx} x2={cx + cw * 0.5 * k} y1={y(amt)} y2={y(amt)} stroke={amt === 20 ? "#3ee6ff" : "#aab6c6"} strokeWidth={amt === 20 ? 2.4 : 1.4} />
                    <title>{`${yr}: $${amt} (${[...provs].join(", ")})`}</title>
                  </g>
                ))}
                <text x={cx + cw * 0.25} y={H - 3} textAnchor="middle" className="num fill-ink-2 text-[10px]">
                  {yr}
                </text>
              </g>
            );
          })}
        </svg>
      )}
      <Reveal>
        <p className="px-1 pt-1 text-[11px] leading-relaxed text-mute">Only years with witnessed quotes. A rung means at least one provider listed that price in that year.</p>
      </Reveal>
    </div>
  );
}
