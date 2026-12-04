"use client";

import { motion, useReducedMotion, useScroll, useTransform } from "motion/react";
import { ArrowDown, ArrowRight } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { WorldMap } from "@/components/map/WorldMap";
import { LAYERS, type LayerId } from "@/content/geo";
import { ready, useDataset } from "@/lib/data";
import { defaults, EFF_ZERO, findSeries, sustainable } from "@/lib/econ";
import { Badge, Stat } from "@/components/ui";
import { useReducedMotion as useSiteReducedMotion } from "@/lib/motion";
import { withBase } from "@/lib/paths";

const CHAIN = [
  { k: "Political event", c: "export_loss · gpu_tariff" },
  { k: "Semiconductor supply", c: "accelerators · HBM" },
  { k: "Infrastructure capacity", c: "grid_delay · power_loss" },
  { k: "Inference cost", c: "EUR / basket" },
  { k: "Subscription price", c: "P_sust ≤ fee ?" },
];

/** True below the `sm` breakpoint (640 px). False during static render; resolves on mount. */
function useIsMobile() {
  const [m, setM] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia("(max-width: 639px)");
    const on = () => setM(mq.matches);
    on();
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);
  return m;
}

export function Hero() {
  const mobile = useIsMobile();
  const scen = ready(useDataset("scenarios"));
  const hist = ready(useDataset("history"));
  const [layers] = useState<Set<LayerId>>(new Set(["fabs", "supply", "datacentres", "compute", "energy", "policy", "dependencies"]));
  const ref = useRef<HTMLElement>(null);
  const reduced = useReducedMotion();
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start start", "end start"] });
  const mapY = useTransform(scrollYProgress, [0, 1], [0, reduced ? 0 : 120]);
  const mapO = useTransform(scrollYProgress, [0, 0.9], [1, 0.25]);

  const m = useMemo(() => {
    if (!scen || !hist) return null;
    const a = defaults(scen);
    const rental = findSeries(scen, "Rental", EFF_ZERO, "No events");
    const owned = findSeries(scen, "Owned", EFF_ZERO, "No events");
    const flagship = hist.prices.filter((p) => p.currency === "USD" && p.amount !== null && p.amount >= 19.99 && p.amount <= 20);
    const firstYear = flagship.length ? flagship[0].date.slice(0, 4) : null;
    return {
      rentalFee: sustainable(rental?.eur_per_basket[0] ?? null, a),
      ownedFee: sustainable(owned?.eur_per_basket[0] ?? null, a),
      changes: hist.validation.by_currency.USD?.observed_changes ?? null,
      flagshipN: flagship.length,
      firstYear,
      paths: scen.series.length,
      months: scen.months.length,
    };
  }, [scen, hist]);

  return (
    <section ref={ref} id="top" className="relative min-h-[100svh] overflow-hidden pt-14">
      {/* atmosphere */}
      <div className="bg-grid pointer-events-none absolute inset-0 opacity-60 [mask-image:radial-gradient(ellipse_at_60%_40%,black,transparent_75%)]" />
      <div className="pointer-events-none absolute -top-40 right-[10%] h-[620px] w-[820px] rounded-full bg-blue/20 blur-[140px]" />

      {/* map: background layer from 640 px up; on phones it is an in-flow block below the headline */}
      {!mobile && (
        <motion.div style={{ y: mapY, opacity: mapO }} className="absolute inset-x-0 top-14 bottom-[150px] md:left-[18%] lg:bottom-[118px]">
          <WorldMap layers={layers} scenario={null} showControls={false} />
        </motion.div>
      )}
      <div className="pointer-events-none absolute inset-0 bg-[linear-gradient(90deg,#060910_0%,rgba(6,9,16,.92)_22%,rgba(6,9,16,.25)_52%,transparent_70%)] max-md:bg-[linear-gradient(180deg,rgba(6,9,16,.95)_0%,rgba(6,9,16,.4)_45%,rgba(6,9,16,.9)_100%)]" />
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-64 bg-gradient-to-t from-void to-transparent" />

      <div className="relative mx-auto flex min-h-[calc(100svh-56px)] max-w-[1480px] flex-col justify-between gap-8 px-5 pb-8 pt-8 md:px-8 md:pt-12">
        <div className="pointer-events-none max-w-[640px]">
          <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.8 }} className="eyebrow mb-6 flex items-center gap-3">
            <span className="live-dot h-1.5 w-1.5 rounded-full bg-cyan shadow-[0_0_8px_#3ee6ff]" />
            Open research · 2026 → 2036
          </motion.div>
          <h1 className="font-display text-[clamp(2.9rem,6.2vw,5.7rem)] leading-[0.92] tracking-[-0.02em] text-ink">
            {["The Future", "Price of", "Intelligence."].map((w, i) => (
              <motion.span
                key={w}
                className="block"
                initial={{ opacity: 0, y: 40, filter: "blur(10px)" }}
                animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
                transition={{ duration: 1.1, delay: 0.15 + i * 0.12, ease: [0.16, 1, 0.3, 1] }}
              >
                {i === 2 ? (
                  <>
                    <em className="text-cyan [text-shadow:0_0_40px_rgb(62_230_255/0.35)]">Intelligence</em>.
                  </>
                ) : (
                  w
                )}
              </motion.span>
            ))}
          </h1>
          <motion.p initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.7, duration: 1 }} className="mt-6 max-w-[30rem] text-[16px] leading-relaxed text-ink-2">
            <span className="sm:hidden">How geopolitics, chips and power shape what AI will cost, 2026–2036.</span>
            <span className="hidden sm:inline">
              Exploring how geopolitics, infrastructure and technology will shape the cost of AI over the next decade, and when a capable assistant could cost what a music subscription does.
            </span>
          </motion.p>
          {mobile && (
            <div className="relative -mx-5 mt-5 h-[300px] border-y border-line/60" aria-label="World map of the compute supply network (illustrative)">
              <WorldMap layers={layers} scenario={null} showControls={false} />
            </div>
          )}
          <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.9, duration: 0.8 }} className="pointer-events-auto mt-5 flex flex-wrap items-center gap-3 sm:mt-8">
            <a href="#map" className="group flex items-center gap-2 rounded-sm bg-cyan px-4 py-2.5 font-mono text-[11px] uppercase tracking-[0.14em] text-void shadow-[0_0_30px_rgb(62_230_255/0.35)] transition-shadow hover:shadow-[0_0_44px_rgb(62_230_255/0.6)]">
              Run a transmission scenario <ArrowDown size={13} className="transition-transform group-hover:translate-y-0.5" />
            </a>
            <a href={withBase("/lab/")} className="group flex items-center gap-2 rounded-sm border border-line-2 px-4 py-2.5 font-mono text-[11px] uppercase tracking-[0.14em] text-ink-2 transition-colors hover:border-cyan/60 hover:text-ink">
              Open the laboratory <ArrowRight size={13} className="transition-transform group-hover:translate-x-0.5" />
            </a>
          </motion.div>
        </div>

        <div>
          {/* transmission strip */}
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 1.1, duration: 1 }} className="mb-5 hidden md:block">
            <TransmissionStrip />
          </motion.div>
          {/* metrics */}
          <div className="panel ticks grid grid-cols-1 gap-x-6 sm:grid-cols-2 gap-y-6 px-5 py-5 lg:grid-cols-4 lg:px-6">
            <Stat label="Flagship consumer tier" value={20} format={(v) => `$${v.toFixed(0)}`} unit="/ month" kind="OBSERVED" note={m ? `${m.flagshipN} dated USD 19.99–20 quotes since ${m.firstYear}; ${m.changes} list-price changes observed.` : undefined} delay={0} />
            <Stat label="Sustainable fee · Owned" value={m?.ownedFee ?? null} format={(v) => `€${v.toFixed(2)}`} unit="/ month" kind="CONDITIONAL" tone="emerald" note="Jan 2026, owned hardware: 4-year accounting life, 0% cost of capital (both ASSUMED), 2 baskets/month, €2 overhead, 20% margin." delay={150} />
            <Stat label="Sustainable fee · Rental" value={m?.rentalFee ?? null} format={(v) => `€${v.toFixed(2)}`} unit="/ month" kind="CONDITIONAL" tone="cyan" note="Same workload at the on-demand list rental price." delay={300} />
            <Stat label="Deterministic paths" value={m?.paths ?? null} format={(v) => v.toFixed(0)} unit={m ? `× ${m.months} months` : ""} kind="ASSUMED" note="12 named event scenarios × 2 efficiency cases × 2 cost bases. No probabilities attached." delay={450} />
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-2 text-[11px] text-mute">
            <Badge kind="UNVERIFIED" /> Map locations are city-level public references pending source verification.
            <span className="hidden md:inline">·</span>
            <span className="hidden md:inline">Layers: {LAYERS.map((l) => l.short).join(" · ")}</span>
          </div>
        </div>
      </div>
    </section>
  );
}

function TransmissionStrip() {
  // Effect-based hook: false during hydration, so server and client markup match under reduced motion.
  const reduced = useSiteReducedMotion();
  return (
    <div className="relative flex items-stretch gap-0">
      {CHAIN.map((c, i) => (
        <div key={c.k} className="relative flex flex-1 items-center">
          <div className="relative z-10 min-w-0 flex-1 rounded-sm border border-line bg-void/70 px-3 py-2 backdrop-blur">
            <div className="flex items-center gap-2">
              <span className="num text-[10px] text-cyan">0{i + 1}</span>
              <span className="truncate text-[12px] text-ink">{c.k}</span>
            </div>
            <div className="num mt-0.5 truncate text-[10px] text-mute">{c.c}</div>
          </div>
          {i < CHAIN.length - 1 && (
            <div className="relative h-px w-8 shrink-0 bg-line-2 lg:w-12">
              {!reduced && (
                <motion.span
                  className="absolute -top-[2px] h-[5px] w-[5px] rounded-full bg-cyan shadow-[0_0_10px_#3ee6ff]"
                  animate={{ left: ["-10%", "100%"], opacity: [0, 1, 0] }}
                  transition={{ duration: 1.4, repeat: Infinity, delay: i * 0.35, ease: "easeInOut", repeatDelay: 0.9 }}
                />
              )}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
