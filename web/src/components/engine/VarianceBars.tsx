"use client";

import { motion } from "motion/react";
import { useMemo, useRef, useState } from "react";
import { Badge, Panel, Segmented } from "@/components/ui";
import type { DecompRow, DecompScope, Engine } from "@/lib/contract";
import { money } from "@/lib/format";
import { useInView, useReducedMotion } from "@/lib/motion";
import { BASIS_OPTIONS, MobileFold, SourceLine, scenarioOptions, share, tierOptions } from "./common";

/**
 * Factor colours: the ASSUMED design factors share one cool family (cyan / violet / blue); the OBSERVED electricity
 * history is a neutral grey-blue. Amber (= ASSUMED badge colour) is never used as a fill here.
 */
const FACTOR: Record<string, { label: string; color: string }> = {
  overhead: { label: "Overhead", color: "#3ee6ff" },
  pricing: { label: "Pricing rule", color: "#9c8cff" },
  anchor_path_variant: { label: "Sticky anchor path", color: "#9c8cff" },
  contestable_markup: { label: "Entrant markup", color: "#9c8cff" },
  resale: { label: "Resale value", color: "#5b8cff" },
  window: { label: "Electricity history (14 analogues)", color: "#8a9bb4" },
};
const PAIRS_COLOR = "#aab6c6";
const HIGHER_COLOR = "#45546a";

const SCOPES: Array<{ value: DecompScope; label: string; hint: string }> = [
  { value: "sticky", label: "Sticky anchor", hint: "Only the five sticky-anchor pricing rules" },
  { value: "contestable", label: "Contestable entrant", hint: "Only the three contestable-entrant rules" },
  { value: "pooled", label: "Pooled (mixes regimes 5:3)", hint: "All eight rules; the sticky and contestable regimes enter 5:3 by their declared variant counts" },
];

export const GRID_COPY = "share of the variance of the declared grid; describes the grid design, not uncertainty in the world";

function outcomeLabel(r: DecompRow): { title: string; sub: string } {
  if (r.outcome.startsWith("sustainable_fee")) return { title: "Sustainable fee · Dec 2036", sub: "what the subscription must charge to cover its costs" };
  if (r.outcome.startsWith("commercial_fee")) return { title: "Posted fee (real) · Dec 2036", sub: "what the pricing rule posts" };
  const fee = r.fee_eur === null ? "—" : `€${r.fee_eur.toFixed(0)}`;
  if (r.measure === "cost_feasible") return { title: `${fee} reached by Dec 2036 (cost-feasible at least once)`, sub: "yes / no per grid point: capacity ≥ basket and sustainable fee ≤ plan in some month" };
  return { title: `${fee} reached by Dec 2036 (posted ≤ plan at least once)`, sub: "yes / no per grid point: posted ≤ plan with the full basket served in some month" };
}

function meanText(r: DecompRow): string {
  if (r.mean === null) return "—";
  if (isIndicator(r)) return `reached at ${share(r.mean)} of grid points`;
  return `mean ${money(r.mean)}`;
}

const isIndicator = (r: DecompRow) => r.kind !== "numeric";

type Seg = { key: string; label: string; color: string; v: number; hatch?: boolean; detail?: string };

function segments(r: DecompRow, factors: Array<[string, string[]]>): Seg[] {
  const segs: Seg[] = [];
  r.main.forEach((v, i) => {
    const f = factors[i][0];
    if (v !== null && v > 0) segs.push({ key: f, label: FACTOR[f]?.label ?? f, color: FACTOR[f]?.color ?? "#aab6c6", v });
  });
  const pairs = r.pairs.filter((p) => p[2] !== null && p[2] > 0);
  const pv = pairs.reduce((t, p) => t + (p[2] ?? 0), 0);
  if (pv > 0)
    segs.push({
      key: "pairs",
      label: "Two-way interactions",
      color: PAIRS_COLOR,
      v: pv,
      hatch: true,
      detail: pairs
        .sort((a, b) => (b[2] ?? 0) - (a[2] ?? 0))
        .map((p) => `${FACTOR[factors[p[0]][0]]?.label ?? factors[p[0]][0]} × ${FACTOR[factors[p[1]][0]]?.label ?? factors[p[1]][0]} ${share(p[2])}`)
        .join(" · "),
    });
  if (r.higher_order !== null && r.higher_order > 0) segs.push({ key: "higher", label: "Three- and four-way", color: HIGHER_COLOR, v: r.higher_order });
  return segs;
}

export function VarianceBars({ e }: { e: Engine }) {
  const [scen, setScen] = useState("balanced");
  const [basis, setBasis] = useState<"Owned" | "Rental">("Owned");
  const [tier, setTier] = useState("mainstream");
  const [scope, setScope] = useState<DecompScope>("sticky");
  const [hover, setHover] = useState<{ row: string; seg: Seg } | null>(null);
  const ref = useRef<HTMLDivElement>(null);
  const seen = useInView(ref, { threshold: 0.25 });
  const reduced = useReducedMotion();
  const d = e.decomposition;
  const factors = d.factors[scope];

  const rows = useMemo(() => {
    const order = d.outcomes ?? [];
    return d.rows
      .filter((r) => r.scenario_id === scen && r.basis === basis && r.tier_id === tier && r.scope === scope)
      .sort((a, b) => order.indexOf(a.outcome) - order.indexOf(b.outcome));
  }, [d, scen, basis, tier, scope]);

  const tierOverhead = e.tiers.find((t) => t.id === tier)?.overhead_eur ?? null;
  const levelName = (f: string, lv: string) => {
    const m = d.overhead_levels?.[lv];
    return f === "overhead" && m !== undefined && tierOverhead !== null ? `€${+(m * tierOverhead).toFixed(2)}` : lv;
  };
  const takeaway = useMemo(() => buildTakeaway(rows, factors, levelName), [rows, factors, tierOverhead]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="space-y-3">
      <Panel
        ticks
        title={`What drives the spread · ${rows[0]?.n_points.toLocaleString("en-US") ?? "—"} grid points`}
        meta={
          <>
            <Badge kind="CONDITIONAL" />
            <Badge kind="ASSUMED" />
          </>
        }
      >
        <div className="flex flex-wrap items-center gap-2 border-b border-line px-4 py-3">
          <Segmented label="Drivers scenario" size="sm" options={scenarioOptions(e)} value={scen} onChange={setScen} />
          <Segmented label="Drivers cost basis" size="sm" options={BASIS_OPTIONS} value={basis} onChange={setBasis} />
          <Segmented label="Drivers usage basket" size="sm" options={tierOptions(e)} value={tier} onChange={setTier} />
          <Segmented label="Drivers pricing scope" size="sm" options={SCOPES} value={scope} onChange={setScope} />
        </div>
        {scope === "pooled" && (
          <div className="border-b border-line bg-void/40 px-4 py-2 text-[12px] leading-snug text-ink-2">
            Pooled mixes the two pricing regimes in the ratio of their declared variants: 5 sticky-anchor rules to 3 contestable-entrant rules. The regime split therefore
            depends on how many variants were declared, so read the Sticky anchor and Contestable entrant views first.{" "}
            <span className="text-mute">Engine label: {d.labels.pooled}</span>
          </div>
        )}
        <div ref={ref} className="space-y-4 p-4">
          {rows.map((r, ri) => {
            const lab = outcomeLabel(r);
            const segs = segments(r, factors);
            const total = segs.reduce((t, s) => t + s.v, 0) || 1;
            return (
              <div key={r.outcome} className="grid gap-x-5 gap-y-1.5 md:grid-cols-[260px_1fr] md:items-center">
                <div>
                  <div className="text-[13px] text-ink">{lab.title}</div>
                  <div className="text-[11px] leading-snug text-mute">
                    <span className="hidden sm:inline">{lab.sub} · </span><span className="num">{meanText(r)}</span>
                  </div>
                </div>
                <div>
                  {r.status === "decomposed" ? (
                    <div className="flex h-6 w-full overflow-hidden rounded-[2px] bg-void/70 ring-1 ring-line" role="img" aria-label={`${lab.title}: ${segs.map((s) => `${s.label} ${share(s.v)}`).join(", ")}`}>
                      {segs.map((s, si) => (
                        <motion.div
                          key={s.key}
                          className="relative h-full cursor-default border-r border-void/80 last:border-r-0"
                          style={{
                            background: s.hatch ? `repeating-linear-gradient(135deg, ${s.color}aa 0 3px, ${s.color}33 3px 7px)` : s.color,
                            opacity: hover && hover.row === r.outcome && hover.seg.key !== s.key ? 0.45 : 0.92,
                            boxShadow: s.hatch ? undefined : `0 0 12px ${s.color}44`,
                          }}
                          initial={{ width: reduced ? `${(s.v / total) * 100}%` : "0%" }}
                          animate={seen ? { width: `${(s.v / total) * 100}%` } : {}}
                          transition={{ duration: reduced ? 0 : 1.1, delay: reduced ? 0 : 0.15 + ri * 0.09 + si * 0.05, ease: [0.16, 1, 0.3, 1] }}
                          onPointerEnter={() => setHover({ row: r.outcome, seg: s })}
                          onPointerLeave={() => setHover(null)}
                          title={`${s.label}: ${share(s.v)} of the grid variance${s.detail ? ` (${s.detail})` : ""}`}
                        />
                      ))}
                    </div>
                  ) : (
                    <div className="flex h-6 items-center rounded-[2px] border border-dashed border-line-2 px-2 text-[11px] text-mute">
                      {r.status === "zero_variance"
                        ? `No variance: ${isIndicator(r) ? (r.mean === 1 ? "reached at every grid point" : r.mean === 0 ? "reached at no grid point" : meanText(r)) : `${money(r.mean)} at every grid point`}`
                        : "Undefined: missing values (nothing imputed)"}
                    </div>
                  )}
                  <div className="num mt-1 flex min-h-[16px] flex-wrap gap-x-3 text-[10.5px] text-ink-2">
                    {r.status === "decomposed" &&
                      (hover && hover.row === r.outcome ? (
                        <span>
                          <span style={{ color: hover.seg.color }}>■</span> {hover.seg.label} · {share(hover.seg.v)}
                          {hover.seg.detail ? ` · ${hover.seg.detail}` : ""}
                        </span>
                      ) : (
                        segs
                          .slice()
                          .sort((a, b) => b.v - a.v)
                          .slice(0, 3)
                          .map((s, k) => (
                            <span key={s.key} className={`whitespace-nowrap ${k > 0 ? "hidden sm:inline" : ""}`}>
                              <span style={{ color: s.color }}>■</span> {s.label} {share(s.v)}
                            </span>
                          ))
                      ))}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 border-t border-line px-4 py-2 text-[10.5px] text-mute">
          {factors.map(([f]) => (
            <span key={f} className="flex items-center gap-1.5">
              <span className="h-2 w-3 rounded-[1px]" style={{ background: FACTOR[f]?.color ?? "#aab6c6" }} />
              {FACTOR[f]?.label ?? f}
              <span className="font-mono text-[9px] uppercase text-faint">{f === "window" ? "observed history" : "assumed"}</span>
            </span>
          ))}
          <span className="flex items-center gap-1.5">
            <span className="h-2 w-3 rounded-[1px]" style={{ background: `repeating-linear-gradient(135deg, ${PAIRS_COLOR}aa 0 3px, ${PAIRS_COLOR}33 3px 7px)` }} />
            two-way interactions
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-2 w-3 rounded-[1px]" style={{ background: HIGHER_COLOR }} />
            three- and four-way
          </span>
        </div>
      </Panel>
      {takeaway && <p className="max-w-4xl text-[14px] leading-relaxed text-ink">{takeaway}</p>}
      <MobileFold title="How the decomposition works">
      <p className="max-w-4xl text-[12px] leading-relaxed text-mute">
        Bars are an exact ANOVA of the declared, equally weighted grid: each bar is a {GRID_COPY}; not a probability. Levels per factor:{" "}
        {factors.map(([f, lv]) => `${FACTOR[f]?.label ?? f} ${lv.length}`).join(" × ")}. A yes / no outcome that never happens stays its own category; nothing is imputed.
      </p>
      </MobileFold>
      <SourceLine e={e} dataset="variance_decomposition.json" extra={`; shares sum to 1 per row (checked by the bridge)`} />
    </div>
  );
}

function buildTakeaway(rows: DecompRow[], factors: Array<[string, string[]]>, levelName: (f: string, lv: string) => string): string | null {
  const sus = rows.find((r) => r.outcome.startsWith("sustainable_fee"));
  const post = rows.find((r) => r.outcome.startsWith("commercial_fee"));
  const parts: string[] = [];
  const wIdx = factors.findIndex(([f]) => f === "window");
  const top = (r: DecompRow) => {
    let best = -1;
    r.main.forEach((v, i) => {
      if (v !== null && (best < 0 || v > (r.main[best] ?? 0))) best = i;
    });
    return best;
  };
  if (sus && sus.status === "decomposed") {
    const t = top(sus);
    const f = factors[t][0];
    let s = `${FACTOR[f]?.label ?? f} explains ${share(sus.main[t])} of the spread of the Dec 2036 sustainable fee across this grid`;
    const lm = sus.level_means?.[t];
    if (lm && lm.length > 1) s += ` (level means ${lm.map((v) => money(v)).join(" / ")} for ${factors[t][1].map((lv) => levelName(f, lv)).join(" / ")}${f === "overhead" ? " overhead" : ""})`;
    if (wIdx >= 0 && t !== wIdx) s += `; the electricity history explains ${share(sus.main[wIdx])}`;
    parts.push(s + ".");
  } else if (sus && sus.status === "zero_variance") {
    parts.push(`The Dec 2036 sustainable fee is ${money(sus.mean)} at every grid point: nothing in this grid moves it.`);
  }
  if (post && post.status === "decomposed") {
    const t = top(post);
    const f = factors[t][0];
    parts.push(`The posted fee is driven by ${(FACTOR[f]?.label ?? f).toLowerCase()} (${share(post.main[t])}).`);
  } else if (post && post.status === "zero_variance") {
    parts.push(`The posted fee is ${money(post.mean)} at every grid point in this scope.`);
  }
  return parts.length ? parts.join(" ") : null;
}
