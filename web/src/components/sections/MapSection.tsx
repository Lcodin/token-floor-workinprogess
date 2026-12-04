"use client";

import { AnimatePresence, motion } from "motion/react";
import { useMemo, useState } from "react";
import { TimeChart } from "@/components/charts/TimeChart";
import { WorldMap } from "@/components/map/WorldMap";
import { Badge, Panel, ReplayButton, SectionHeader, Segmented } from "@/components/ui";
import { LAYERS, TRANSMISSION, type LayerId } from "@/content/geo";
import type { EventDef, Scenarios } from "@/lib/contract";
import { ready, useDataset } from "@/lib/data";
import { defaults, EFF_ZERO, findSeries, sustainable } from "@/lib/econ";
import { monthLabel, ymToDate } from "@/lib/format";

export function eventWindow(evs: EventDef[] | undefined, months: string[]) {
  if (!evs?.length) return null;
  const e = evs[0];
  const s = e.start_month;
  const end = s + (e.ramp_months ?? 0) + (e.duration_months ?? months.length) + (e.recovery_months ?? 0);
  return { start: months[Math.min(s, months.length - 1)], end: months[Math.min(end, months.length - 1)], open: e.duration_months === undefined };
}

export function MapSection() {
  const scen = ready(useDataset("scenarios"));
  const [layers, setLayers] = useState<Set<LayerId>>(new Set(["fabs", "supply", "datacentres", "compute", "energy", "policy", "dependencies"]));
  const [sid, setSid] = useState<string | null>("export");
  const [stage, setStage] = useState(0);
  const [replay, setReplay] = useState(0);
  const [basis, setBasis] = useState<"Owned" | "Rental">("Rental");
  const scenario = TRANSMISSION.find((t) => t.id === sid) ?? null;

  const toggle = (id: LayerId) =>
    setLayers((s) => {
      const n = new Set(s);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });

  return (
    <section id="map" className="relative mx-auto max-w-[1480px] scroll-mt-16 px-5 pt-28 md:px-8">
      <SectionHeader
        index="01"
        eyebrow="Global intelligence map"
        title={
          <>
            One event. <em className="text-cyan">Every</em> subscription.
          </>
        }
        lede="Select a shock to follow it from its origin, through chips, power and capacity, to the monthly fee a provider would need. The routes are illustrative geography; the price panel is engine output."
        right={
          <div className="flex flex-col items-start gap-1.5 md:items-end">
            <div className="flex gap-1.5">
              <Badge kind="UNVERIFIED" />
              <Badge kind="ILLUSTRATIVE" />
              <Badge kind="CONDITIONAL" />
            </div>
            <span className="text-[11px] text-mute">locations · routes · price panel</span>
          </div>
        }
      />

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_400px]">
        <Panel ticks className="overflow-hidden">
          <div className="flex flex-wrap items-center gap-1.5 border-b border-line px-3 py-2.5">
            {LAYERS.map((l) => {
              const on = layers.has(l.id);
              return (
                <button
                  key={l.id}
                  onClick={() => toggle(l.id)}
                  aria-pressed={on}
                  className={`flex items-center gap-1.5 rounded-sm border px-2 py-1 font-mono text-[10px] uppercase tracking-[0.1em] transition-all ${on ? "border-line-2 bg-panel-2 text-ink" : "border-transparent text-faint hover:text-mute"}`}
                >
                  <span className="h-1.5 w-1.5 rounded-full transition-shadow" style={{ background: on ? l.color : "#45546a", boxShadow: on ? `0 0 8px ${l.color}` : "none" }} />
                  <span className="hidden md:inline">{l.label}</span>
                  <span className="md:hidden">{l.short}</span>
                </button>
              );
            })}
          </div>
          <div className="relative h-[clamp(240px,52vw,640px)]">
            <WorldMap layers={layers} scenario={scenario} replay={replay} onStage={setStage} />
            <div className="pointer-events-none absolute left-3 top-3 hidden flex-col gap-1 md:flex font-mono text-[10px] uppercase tracking-[0.12em]">
              <span className="flex items-center gap-2 text-mute">
                <span className="h-px w-5 bg-violet" /> Qualitative dependency
              </span>
              <span className="flex items-center gap-2 text-mute">
                <span className="h-px w-5 border-t border-dashed border-amber" /> Illustrative transmission (adverse)
              </span>
              <span className="flex items-center gap-2 text-mute">
                <span className="h-px w-5 border-t border-dashed border-emerald" /> Illustrative transmission (positive)
              </span>
            </div>
          </div>
        </Panel>

        <div className="flex flex-col gap-4">
          <Panel title="Scenario" meta={<ReplayButton onClick={() => setReplay((r) => r + 1)} />}>
            <div className="grid grid-cols-2 gap-1.5 p-3">
              {TRANSMISSION.map((t) => {
                const on = t.id === sid;
                const tone = t.polarity === "adverse" ? "amber" : "emerald";
                return (
                  <button
                    key={t.id}
                    onClick={() => (setSid(t.id), setReplay((r) => r + 1))}
                    aria-pressed={on}
                    className={`group relative overflow-hidden rounded-sm border px-2.5 py-2 text-left transition-all ${
                      on ? (tone === "amber" ? "border-amber/60 bg-amber/[0.07]" : "border-emerald/60 bg-emerald/[0.07]") : "border-line hover:border-line-2 hover:bg-panel-2"
                    }`}
                  >
                    <div className={`font-mono text-[9px] uppercase tracking-[0.12em] ${tone === "amber" ? "text-amber" : "text-emerald"}`}>{t.polarity}</div>
                    <div className="mt-0.5 text-[12px] leading-tight text-ink">{t.title}</div>
                  </button>
                );
              })}
            </div>
            <button onClick={() => setSid(null)} className="w-full border-t border-line py-2 font-mono text-[10px] uppercase tracking-[0.14em] text-mute hover:text-ink-2">
              Clear · show reference network
            </button>
          </Panel>

          <AnimatePresence mode="wait">
            {scenario && (
              <motion.div key={scenario.id} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.45, ease: [0.16, 1, 0.3, 1] }}>
                <Panel title={scenario.kicker} meta={<Badge kind="ILLUSTRATIVE" />}>
                  <ol className="relative px-4 py-3">
                    <span className="absolute bottom-5 left-[22px] top-5 w-px bg-line" />
                    {scenario.chain.map((c, i) => {
                      const on = i <= stage;
                      const col = scenario.polarity === "adverse" ? "#ffb547" : "#34e0a1";
                      return (
                        <li key={c.stage} className="relative flex gap-3 py-1.5">
                          <span
                            className="relative z-10 mt-1 h-[11px] w-[11px] shrink-0 rounded-full border transition-all duration-500"
                            style={{ borderColor: on ? col : "#26374f", background: on ? col : "#060910", boxShadow: on ? `0 0 12px ${col}` : "none" }}
                          />
                          <div className={`transition-opacity duration-500 ${on ? "opacity-100" : "opacity-35"}`}>
                            <div className="font-mono text-[10px] uppercase tracking-[0.14em]" style={{ color: on ? col : "#6f7f95" }}>
                              {c.stage}
                            </div>
                            <div className="text-[12px] leading-snug text-ink-2">{c.text}</div>
                          </div>
                        </li>
                      );
                    })}
                  </ol>
                  {scenario.note && <div className="border-t border-line px-4 py-2 text-[11px] text-mute">{scenario.note}</div>}
                </Panel>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>

      {scenario && scen && <ScenarioPrice scen={scen} engine={scenario.engine} channel={scenario.channel} basis={basis} setBasis={setBasis} replay={`${scenario.id}${replay}${basis}`} />}
    </section>
  );
}

function ScenarioPrice({
  scen,
  engine,
  channel,
  basis,
  setBasis,
  replay,
}: {
  scen: Scenarios;
  engine: string;
  channel: string;
  basis: "Owned" | "Rental";
  setBasis: (b: "Owned" | "Rental") => void;
  replay: string;
}) {
  const a = defaults(scen);
  const s = findSeries(scen, basis, EFF_ZERO, engine);
  const b = findSeries(scen, basis, EFF_ZERO, "No events");
  const x = useMemo(() => scen.months.map(ymToDate), [scen.months]);
  const win = eventWindow(scen.events[engine], scen.months);
  if (!s || !b) return null;
  const fee = s.eur_per_basket.map((c) => sustainable(c, a));
  const base = b.eur_per_basket.map((c) => sustainable(c, a));
  const binds = s.capacity_baskets_per_subscriber.map((c) => (c !== null && c < a.load ? true : false));
  const firstBind = binds.indexOf(true);
  const lastBind = binds.lastIndexOf(true);
  const minCap = Math.min(...(s.capacity_baskets_per_subscriber.filter((v) => v !== null) as number[]));
  const deltas = fee.map((f, i) => (f !== null && base[i] !== null ? f - (base[i] as number) : 0));
  const peak = deltas.reduce((m, d) => (Math.abs(d) > Math.abs(m) ? d : m), 0);
  const sev = scen.events[engine]?.[0]?.severity ?? {};

  return (
    <Panel className="mt-4" title={`Engine output · ${engine}`} meta={<Badge kind="CONDITIONAL" />}>
      <div className="grid gap-0 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="p-3 pr-0">
          <TimeChart
            ariaLabel={`Sustainable monthly fee under ${engine} versus no events`}
            x={x}
            height={250}
            replay={replay}
            series={[
              { id: "base", label: "No events", color: "#6f7f95", values: base, dash: "3 3", width: 1.2 },
              { id: "scen", label: engine, color: peak > 0 ? "#ffb547" : "#34e0a1", values: fee, area: true, glow: true, width: 2 },
            ]}
            thresholds={[
              { value: 5, label: "€5", color: "#34e0a1" },
              { value: 10, label: "€10", color: "#3ee6ff" },
              { value: 20, label: "€20", color: "#e8edf4" },
            ]}
            markers={win ? [{ date: ymToDate(win.start), until: ymToDate(win.end), label: "event window (ASSUMED)", color: peak > 0 ? "#ffb547" : "#34e0a1" }] : []}
            yFormat={(v) => `€${v.toFixed(0)}`}
            yDomain={[0, Math.max(14, ...(fee.filter((v) => v !== null) as number[])) * 1.1]}
          />
          {firstBind >= 0 && (
            <div className="mx-11 -mt-1 mb-2 rounded-sm border border-red/30 bg-red/[0.06] px-3 py-1.5 text-[11px] text-red">
              Capacity binds {monthLabel(scen.months[firstBind])} – {monthLabel(scen.months[lastBind])}: {minCap.toFixed(2)} baskets per subscriber against a planned {a.load.toFixed(0)}. No fee is cost-feasible in those months.
            </div>
          )}
        </div>
        <div className="flex flex-col gap-4 border-t border-line p-4 lg:border-l lg:border-t-0">
          <Segmented label="Cost basis" value={basis} onChange={setBasis} options={[{ value: "Rental", label: "GPU rental" }, { value: "Owned", label: "Owned GPUs" }]} />
          <div>
            <div className="eyebrow mb-1 text-[10px]!">Peak change in sustainable fee</div>
            <div className={`num text-2xl ${peak > 0.005 ? "text-amber" : peak < -0.005 ? "text-emerald" : "text-ink-2"}`}>
              {peak > 0 ? "+" : peak < 0 ? "−" : "±"}€{Math.abs(peak).toFixed(2)}
            </div>
            <div className="text-[11px] text-mute">vs No events, same basis, no baseline efficiency progress</div>
          </div>
          <div>
            <div className="eyebrow mb-1.5 text-[10px]!">Engine channel · ASSUMED severity</div>
            <div className="flex flex-wrap gap-1.5">
              {Object.entries(sev).map(([k, v]) => (
                <span key={k} className="num rounded-sm border border-amber/30 bg-amber/[0.05] px-1.5 py-0.5 text-[11px] text-amber">
                  {k} = {v}
                </span>
              ))}
              {!Object.keys(sev).length && <span className="text-[11px] text-mute">{channel}</span>}
            </div>
            {win && (
              <div className="num mt-2 text-[11px] text-mute">
                Window {monthLabel(win.start)} → {win.open ? "persists" : monthLabel(win.end)}
              </div>
            )}
          </div>
          <p className="text-[11px] leading-relaxed text-mute">
            Fee = (2 baskets × cost per basket + €2 overhead) / (1 − 20% margin). A feasibility condition, not a predicted
            price.
          </p>
        </div>
      </div>
    </Panel>
  );
}
