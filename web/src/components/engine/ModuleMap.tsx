"use client";

import { AnimatePresence, motion } from "motion/react";
import { useMemo, useRef, useState } from "react";
import { Badge, Disclosure, Panel } from "@/components/ui";
import type { Engine, EngineEdge, EngineModule } from "@/lib/contract";
import { useInView, useReducedMotion, useSize } from "@/lib/motion";
import { Equation, MobileFold, STATUS_STYLE, SourceLine, StatusChip, shortName } from "./common";

type Placed = { m: EngineModule; layer: number; slot: number; lane: "main" | "rejected" };
type Box = { x: number; y: number; w: number; h: number };

/**
 * Layers come from the data: implemented modules sit at their longest data-flow distance from a source module;
 * planned modules continue the roadmap order (one layer per stage after the last implemented stage); rejected
 * modules sit in their own lane. Positions are presentation; edges are exactly manifest.edges.
 */
/** Edges that close a data-flow cycle (depth-first in manifest order): drawn as return arcs, ignored for layering. */
export function backEdges(e: Engine): Set<string> {
  const out = new Set<string>();
  const state: Record<string, 1 | 2> = {};
  const visit = (id: string) => {
    state[id] = 1;
    for (const ed of e.manifest.edges.filter((x) => x.from === id)) {
      if (state[ed.to] === 1) out.add(`${ed.from}>${ed.to}`);
      else if (!state[ed.to]) visit(ed.to);
    }
    state[id] = 2;
  };
  e.manifest.modules.forEach((m) => !state[m.id] && visit(m.id));
  return out;
}

function layout(e: Engine): { placed: Placed[]; layers: number } {
  const mods = e.manifest.modules;
  const back = backEdges(e);
  const edges = e.manifest.edges.filter((x) => !back.has(`${x.from}>${x.to}`));
  const layer: Record<string, number> = {};
  const live = mods.filter((m) => m.status === "IMPLEMENTED" || m.status === "PARTIAL");
  const depth = (id: string, guard: Set<string>): number => {
    if (id in layer) return layer[id];
    if (guard.has(id)) return 0;
    guard.add(id);
    const preds = edges.filter((x) => x.to === id).map((x) => x.from);
    layer[id] = preds.length ? Math.max(...preds.map((p) => depth(p, guard))) + 1 : 0;
    return layer[id];
  };
  live.forEach((m) => depth(m.id, new Set()));
  const stageOf: Record<string, number> = {};
  e.manifest.roadmap.forEach((s, i) => s.modules.forEach((id) => (stageOf[id] = i)));
  let anchorStage = -1;
  let anchorLayer = Math.max(0, ...Object.values(layer));
  e.manifest.roadmap.forEach((s, i) => {
    const ls = s.modules.filter((id) => id in layer).map((id) => layer[id]);
    if (ls.length) {
      anchorStage = i;
      anchorLayer = Math.max(...ls);
    }
  });
  let maxLayer = Math.max(0, ...Object.values(layer));
  for (const m of mods) {
    if (m.status !== "PLANNED" || m.id in layer) continue;
    layer[m.id] = m.id in stageOf && anchorStage >= 0 ? anchorLayer + (stageOf[m.id] - anchorStage) : maxLayer + 1;
  }
  maxLayer = Math.max(0, ...Object.values(layer));
  const rejected = mods.filter((m) => m.status === "REJECTED");
  const placed: Placed[] = [];
  const slots: Record<number, number> = {};
  for (const m of mods) {
    if (m.status === "REJECTED") continue;
    const l = layer[m.id];
    placed.push({ m, layer: l, slot: (slots[l] = (slots[l] ?? -1) + 1), lane: "main" });
  }
  rejected.forEach((m, k) => placed.push({ m, layer: Math.max(0, maxLayer - (rejected.length - 1) + k), slot: 0, lane: "rejected" }));
  return { placed, layers: maxLayer + 1 };
}

export function ModuleMap({ e }: { e: Engine }) {
  const wrap = useRef<HTMLDivElement>(null);
  const { width } = useSize(wrap);
  const seen = useInView(wrap, { threshold: 0.2 });
  const onScreen = useInView(wrap, { once: false, threshold: 0.05 });
  const reduced = useReducedMotion();
  const [sel, setSelRaw] = useState("m3_ensemble");
  // on phones the detail panel opens only once a module is picked (it is ~1,000 px tall)
  const [picked, setPicked] = useState(false);
  const setSel = (id: string) => (setSelRaw(id), setPicked(true));
  const [hover, setHover] = useState<string | null>(null);
  const focus = hover ?? sel;

  const { placed, layers } = useMemo(() => layout(e), [e]);
  const back = useMemo(() => backEdges(e), [e]);
  const byId = useMemo(() => Object.fromEntries(e.manifest.modules.map((m) => [m.id, m])), [e]);
  const vertical = width > 0 && width < 760;

  // ---- geometry
  const pad = 14;
  const perLayer: Record<number, number> = {};
  placed.filter((p) => p.lane === "main").forEach((p) => (perLayer[p.layer] = Math.max(perLayer[p.layer] ?? 0, p.slot + 1)));
  const maxSlots = Math.max(1, ...Object.values(perLayer));
  const boxes: Record<string, Box> = {};
  let H = 0;
  let laneY = 0;
  if (width > 0 && !vertical) {
    const nw = Math.min(200, Math.max(150, (width - 2 * pad) / layers - 34));
    const nh = 66;
    const colPitch = layers > 1 ? (width - 2 * pad - nw) / (layers - 1) : 0;
    const rowPitch = 96;
    const mainTop = 18;
    const mainH = maxSlots * rowPitch;
    laneY = mainTop + mainH + 6;
    for (const p of placed) {
      const x = pad + p.layer * colPitch;
      if (p.lane === "rejected") {
        // compact lane under the planned columns
        boxes[p.m.id] = { x, y: laneY + 10, w: nw, h: 56 };
        continue;
      }
      const n = perLayer[p.layer];
      const y = mainTop + (mainH - n * rowPitch) / 2 + p.slot * rowPitch + (rowPitch - nh) / 2;
      boxes[p.m.id] = { x, y, w: nw, h: nh };
    }
    H = laneY + 10 + 56 + 14;
  } else if (width > 0) {
    // at most two boxes per row on phones: a layer with more modules continues on the next row
    const gap = 12;
    const cols = Math.min(2, maxSlots);
    const nw = (width - 2 * pad - gap * (cols - 1)) / cols;
    const nh = 60;
    const rowPitch = 88;
    const firstRow: number[] = [];
    let rows = 0;
    for (let l = 0; l < layers; l++) {
      firstRow[l] = rows;
      rows += Math.max(1, Math.ceil((perLayer[l] ?? 0) / cols));
    }
    for (const p of placed) {
      if (p.lane === "rejected") continue;
      const n = perLayer[p.layer];
      const row = Math.floor(p.slot / cols);
      const inRow = Math.min(cols, n - row * cols);
      const rowW = inRow * nw + (inRow - 1) * gap;
      boxes[p.m.id] = { x: (width - rowW) / 2 + (p.slot % cols) * (nw + gap), y: 14 + (firstRow[p.layer] + row) * rowPitch, w: nw, h: nh };
    }
    laneY = 14 + rows * rowPitch;
    const rej = placed.filter((p) => p.lane === "rejected");
    const rowW = rej.length * nw + (rej.length - 1) * gap;
    rej.forEach((p, k) => (boxes[p.m.id] = { x: (width - rowW) / 2 + k * (nw + gap), y: laneY + 26, w: nw, h: 60 }));
    H = laneY + 26 + 60 + 14;
  }

  const centre = (b: Box) => ({ x: b.x + b.w / 2, y: b.y + b.h / 2 });
  const edgePath = (ed: EngineEdge) => {
    const a = boxes[ed.from];
    const b = boxes[ed.to];
    if (!a || !b) return "";
    if (back.has(`${ed.from}>${ed.to}`)) {
      // return arc of a cycle: leaves and re-enters on the outside (below on desktop, left margin on phones)
      if (vertical) {
        // run up the margin on the target's side and enter it from that side, so no other box is crossed
        const right = centre(b).x > width / 2;
        const xm = right ? width - 4 : 4;
        const ax = right ? a.x + a.w : a.x;
        const bx = right ? b.x + b.w : b.x;
        const k = right ? -10 : 10;
        return `M${ax},${centre(a).y + 8} C${xm + k},${centre(a).y + 8} ${xm},${centre(a).y} ${xm},${centre(a).y - 20} L${xm},${centre(b).y + 20} C${xm},${centre(b).y} ${xm + k},${centre(b).y + 8} ${bx},${centre(b).y + 8}`;
      }
      const ax = centre(a).x - a.w * 0.2;
      const bx = centre(b).x + b.w * 0.2;
      const ya = a.y + a.h;
      const yb = b.y + b.h;
      const dip = Math.max(ya, yb) + 16;
      return `M${ax},${ya} C${ax},${dip} ${bx},${dip} ${bx},${yb}`;
    }
    if (vertical) {
      const x1 = centre(a).x;
      const y1 = a.y + a.h;
      const x2 = centre(b).x;
      const y2 = b.y;
      const skip = placed.some((p) => p.lane === "main" && boxes[p.m.id] && boxes[p.m.id].y > y1 && boxes[p.m.id].y + boxes[p.m.id].h < y2);
      if (skip) {
        // route past the intermediate layers: down into the row gap, across it to the right margin (outside every box),
        // down the margin, then back across the gap above the target. Straight runs with small rounded corners, so no
        // curve can bulge into a box in the right column.
        const xr = width - 5;
        const sx = x1 + a.w * 0.3;
        const tx = x2 + b.w * 0.3;
        const g1 = y1 + 14;
        const g2 = y2 - 14;
        return `M${sx},${y1} L${sx},${g1 - 4} Q${sx},${g1} ${sx + 4},${g1} L${xr - 4},${g1} Q${xr},${g1} ${xr},${g1 + 4} L${xr},${g2 - 4} Q${xr},${g2} ${xr - 4},${g2} L${tx + 4},${g2} Q${tx},${g2} ${tx},${g2 + 4} L${tx},${y2}`;
      }
      const dy = (y2 - y1) / 2;
      return `M${x1},${y1} C${x1},${y1 + dy} ${x2},${y2 - dy} ${x2},${y2}`;
    }
    const x1 = a.x + a.w;
    const y1 = centre(a).y;
    const x2 = b.x;
    const y2 = centre(b).y;
    // boxes strictly between the two columns that the straight curve would cross
    const between = placed
      .filter((p) => p.lane === "main" && boxes[p.m.id] && boxes[p.m.id].x > x1 && boxes[p.m.id].x + boxes[p.m.id].w < x2)
      .map((p) => boxes[p.m.id]);
    if (between.length) {
      const below = y2 >= y1;
      const wy = below ? Math.max(...between.map((q) => q.y + q.h)) + 12 : Math.min(...between.map((q) => q.y)) - 12;
      const bx0 = Math.min(...between.map((q) => q.x)) - 10;
      const bx1 = Math.max(...between.map((q) => q.x + q.w)) + 10;
      const dA = Math.max(8, (bx0 - x1) * 0.6);
      const dB = Math.max(8, (x2 - bx1) * 0.6);
      return `M${x1},${y1} C${x1 + dA},${y1} ${bx0 - dA},${wy} ${bx0},${wy} L${bx1},${wy} C${bx1 + dB},${wy} ${x2 - dB},${y2} ${x2},${y2}`;
    }
    const dx = Math.max(30, (x2 - x1) * 0.5);
    return `M${x1},${y1} C${x1 + dx},${y1} ${x2 - dx},${y2} ${x2},${y2}`;
  };

  const live = (id: string) => byId[id]?.status === "IMPLEMENTED" || byId[id]?.status === "PARTIAL";
  const lit = (ed: EngineEdge) => ed.from === focus || ed.to === focus;
  const m = byId[sel];

  return (
    <div className="space-y-4">
      <Panel
        ticks
        title={`Engine modules · ${e.manifest.modules.length} in the manifest · ${e.manifest.edges.length} data-flow links`}
        meta={
          <div className="flex flex-wrap items-center gap-3 font-mono text-[10px] uppercase tracking-[0.12em] text-mute">
            {(["IMPLEMENTED", "PARTIAL", "PLANNED", "REJECTED"] as const).filter((s) => s !== "PARTIAL" || e.manifest.modules.some((x) => x.status === s)).map((s) => (
              <span key={s} className="flex items-center gap-1.5">
                <svg width="22" height="10" aria-hidden>
                  <rect x="1" y="1" width="20" height="8" rx="1.5" fill="none" stroke={STATUS_STYLE[s].stroke} strokeDasharray={STATUS_STYLE[s].dash} />
                </svg>
                <span className={s === "REJECTED" ? "line-through" : ""}>{STATUS_STYLE[s].label}</span>
              </span>
            ))}
          </div>
        }
      >
        <RoadmapStrip e={e} onPick={setSel} sel={sel} />
        <div ref={wrap} className="relative" style={{ height: H || 380 }}>
          {width > 0 && (
            <>
              <svg width={width} height={H} className="absolute inset-0 block" aria-hidden>
                <defs>
                  <marker id="eng-arr" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
                    <path d="M0,0 L8,4 L0,8 z" fill="#3ee6ff" />
                  </marker>
                </defs>
                {/* rejected lane: label to the left of the rejected boxes (desktop) or above them (mobile) */}
                {(() => {
                  const rb = placed.filter((p) => p.lane === "rejected").map((p) => boxes[p.m.id]).filter(Boolean);
                  if (!rb.length) return null;
                  const x0 = Math.min(...rb.map((b) => b.x));
                  const label = `Rejected · ${byId[placed.find((p) => p.lane === "rejected")!.m.id]?.specified_in ?? "DECISIONS.md"}`;
                  return vertical ? (
                    <text x={pad} y={laneY + 14} className="fill-mute font-mono text-[9.5px] uppercase tracking-[0.14em]">
                      {label}
                    </text>
                  ) : (
                    <>
                      <text x={x0 - 14} y={rb[0].y + rb[0].h / 2 + 3} textAnchor="end" className="fill-mute font-mono text-[9.5px] uppercase tracking-[0.14em]">
                        {label}
                      </text>
                    </>
                  );
                })()}
                {e.manifest.edges.map((ed, i) => {
                  const d = edgePath(ed);
                  const on = lit(ed);
                  const flows = live(ed.from) && live(ed.to);
                  return (
                    <g key={`${ed.from}-${ed.to}`}>
                      <motion.path
                        d={d}
                        fill="none"
                        stroke="#3ee6ff"
                        strokeWidth={on ? 1.8 : 1.1}
                        markerEnd="url(#eng-arr)"
                        initial={{ pathLength: reduced ? 1 : 0, opacity: 0 }}
                        animate={seen ? { pathLength: 1, opacity: on ? 0.95 : 0.35 } : {}}
                        transition={{ pathLength: { duration: 1.1, delay: 0.2 + i * 0.12, ease: [0.16, 1, 0.3, 1] }, opacity: { duration: 0.35 } }}
                      />
                      {flows && seen && onScreen && !reduced &&
                        [0, 1 / 3, 2 / 3].map((off) => (
                          <circle
                            key={off}
                            r={on ? 2.8 : 2}
                            fill="#3ee6ff"
                            style={{
                              offsetPath: `path("${d}")`,
                              animation: `travel 2.6s linear ${(off * 2.6 + i * 0.37).toFixed(2)}s infinite`,
                              filter: "drop-shadow(0 0 4px #3ee6ff)",
                              opacity: on ? 1 : 0.55,
                            }}
                          />
                        ))}
                    </g>
                  );
                })}
              </svg>
              {placed.map((p, i) => {
                const b = boxes[p.m.id];
                if (!b) return null;
                const st = STATUS_STYLE[p.m.status];
                const isSel = p.m.id === sel;
                const near = p.m.id === focus || e.manifest.edges.some((ed) => (ed.from === focus && ed.to === p.m.id) || (ed.to === focus && ed.from === p.m.id));
                const rejected = p.m.status === "REJECTED";
                return (
                  <motion.button
                    key={p.m.id}
                    type="button"
                    onClick={() => setSel(p.m.id)}
                    onPointerEnter={() => setHover(p.m.id)}
                    onPointerLeave={() => setHover(null)}
                    onFocus={() => setHover(p.m.id)}
                    onBlur={() => setHover(null)}
                    aria-pressed={isSel}
                    aria-label={`${p.m.name} · ${st.label}${rejected && p.m.rejection_reason ? ` · reason: ${p.m.rejection_reason}` : ""}`}
                    title={rejected ? `Rejected: ${p.m.rejection_reason ?? "—"}` : `${p.m.name} · ${st.label}`}
                    initial={{ opacity: 0, y: reduced ? 0 : 8 }}
                    animate={seen ? { opacity: rejected ? 0.6 : near || !hover ? 1 : 0.5, y: 0 } : {}}
                    transition={{ duration: 0.5, delay: reduced ? 0 : 0.05 * i }}
                    className="absolute flex flex-col justify-between rounded-[4px] px-2.5 py-2 text-left outline-none focus-visible:ring-2 focus-visible:ring-cyan"
                    style={{
                      left: b.x,
                      top: b.y,
                      width: b.w,
                      height: b.h,
                      background: isSel ? "#10283a" : rejected ? "#0b111c" : "#101927",
                      border: `${isSel ? 1.5 : 1}px ${st.dash ? "dashed" : "solid"} ${isSel ? st.stroke : `${st.stroke}${rejected ? "88" : "aa"}`}`,
                      boxShadow: isSel ? `0 0 18px ${st.stroke}55` : undefined,
                    }}
                  >
                    <span className={`text-[11.5px] leading-tight ${rejected ? "text-mute line-through decoration-faint" : "text-ink"}`}>{shortName(p.m.id, p.m.name)}</span>
                    <span className={`flex items-center gap-1.5 font-mono text-[9px] uppercase tracking-[0.12em] ${st.text}`}>
                      <span className="h-1 w-1 rounded-full bg-current" />
                      {st.label}
                      {p.m.equations && !vertical && <span className="text-mute">· {p.m.equations.length} eq.</span>}
                    </span>
                  </motion.button>
                );
              })}
            </>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-line px-4 py-2 font-mono text-[10px] uppercase tracking-[0.12em] text-mute">
          <span className="flex items-center gap-1.5">
            <span className="h-1.5 w-1.5 rounded-full bg-cyan shadow-[0_0_6px_#3ee6ff]" /> particles: data flowing between implemented modules
          </span>
          <span className="hidden normal-case tracking-normal sm:inline">Click a module for its equations, inputs, outputs and source · keyboard: Tab + Enter</span>
        </div>
      </Panel>

      <AnimatePresence mode="wait">
        <motion.div key={sel} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}>
          {m && (!vertical || picked) ? (
            <ModuleDetail e={e} m={m} onPick={setSel} />
          ) : m ? (
            <p className="rounded-sm border border-dashed border-line-2 px-3 py-2.5 text-[12px] text-ink-2">Tap a module for its summary, equations, inputs, outputs and source files.</p>
          ) : null}
        </motion.div>
      </AnimatePresence>
      <SourceLine e={e} dataset="engine_manifest.json" />
      <MobileFold title="How links are derived">
        <p className="font-mono text-[10.5px] leading-relaxed text-mute">
          {e.manifest.edge_rule}
          {e.manifest.unresolved_references.length > 0 ? ` Unresolved references (no edge drawn): ${e.manifest.unresolved_references.join("; ")}.` : " Unresolved references: none."}
        </p>
      </MobileFold>
    </div>
  );
}

function RoadmapStrip({ e, onPick, sel }: { e: Engine; onPick: (id: string) => void; sel: string }) {
  const byId = Object.fromEntries(e.manifest.modules.map((m) => [m.id, m]));
  const stages = e.manifest.roadmap;
  return (
    <div className="border-b border-line px-4 py-3">
      <div className="eyebrow mb-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[10px]!">
        Roadmap <span className="normal-case tracking-normal text-faint">{e.manifest.roadmap_source}</span>
      </div>
      <ol className="grid grid-cols-2 gap-2 lg:flex lg:flex-nowrap lg:items-stretch lg:gap-x-0 lg:overflow-x-auto lg:pb-1 [scrollbar-width:thin]" aria-label="Roadmap stages in order">
        {stages.map((s, i) => {
          const mods = s.modules.map((id) => byId[id]).filter(Boolean);
          const done = mods.length > 0 && mods.every((m) => m.status === "IMPLEMENTED");
          const started = !done && mods.some((m) => m.status === "IMPLEMENTED" || m.status === "PARTIAL");
          const last = i === stages.length - 1;
          const cyan = done || started;
          return (
            <li key={s.stage} className="flex shrink-0 items-center">
              <div className={`rounded-sm border px-2.5 py-1.5 lg:whitespace-nowrap ${done ? "border-cyan/50 bg-cyan/[0.05]" : started ? "border-dashed border-cyan/50" : "border-dashed border-amber/60"} ${last ? "shadow-[0_0_18px_rgb(255_181_71/0.18)]" : ""}`}>
                <div className={`flex items-center gap-2 font-mono text-[11px] ${cyan ? "text-cyan" : "text-amber"}`}>
                  {s.stage}
                  <span className="text-[9px] uppercase tracking-[0.12em] text-mute">{done ? "implemented" : started ? "partly implemented" : last ? "planned · destination" : "planned"}</span>
                </div>
                <div className="mt-0.5 flex flex-wrap gap-x-2 text-[11px] lg:flex-col lg:items-start xl:flex-row xl:items-center">
                  {mods.map((m) => (
                    <button key={m.id} type="button" onClick={() => onPick(m.id)} className={`underline-offset-2 hover:underline ${m.id === sel ? "text-ink" : "text-ink-2"}`}>
                      {shortName(m.id, m.name).replace(/^M[\d.a-z]+ · /i, "")}
                    </button>
                  ))}
                </div>
              </div>
              {!last && (
                <svg width="28" height="10" className="mx-0.5 hidden shrink-0 lg:block xl:mx-1" aria-hidden>
                  <line x1="2" x2="22" y1="5" y2="5" stroke={cyan ? "#3ee6ff" : "#ffb547"} strokeWidth="1.4" strokeDasharray={done ? undefined : "1 4"} strokeLinecap="round" />
                  <path d="M21,1.5 L26,5 L21,8.5" fill="none" stroke={cyan ? "#3ee6ff" : "#ffb547"} strokeWidth="1.2" />
                </svg>
              )}
            </li>
          );
        })}
      </ol>
    </div>
  );
}

function ModuleDetail({ e, m, onPick }: { e: Engine; m: EngineModule; onPick: (id: string) => void }) {
  const byId = Object.fromEntries(e.manifest.modules.map((x) => [x.id, x]));
  const incoming = e.manifest.edges.filter((ed) => ed.to === m.id);
  const outgoing = e.manifest.edges.filter((ed) => ed.from === m.id);
  const [allEq, setAllEq] = useState(false);
  const empty =
    (m.status === "PLANNED" || m.status === "REJECTED") &&
    !m.inputs?.length && !m.outputs?.length && !m.equations?.length && !m.source_files.length && !m.data_files.length && !m.tests.length && !m.commits.length;
  const provenance = (
    <>
          <Field label="Source files">{m.source_files.length ? <Code items={m.source_files} /> : <span className="text-mute">—</span>}</Field>
          <Field label="Commits">
            {m.commits.length ? <Code items={m.commits} inline /> : <span className="text-mute">—</span>}
            {m.commit_note && <p className="mt-1 text-[11.5px] leading-snug text-mute">{m.commit_note}</p>}
          </Field>
          <Field label="Data files">{m.data_files.length ? <Code items={m.data_files} /> : <span className="text-mute">—</span>}</Field>
          <Field label="Tests">{m.tests.length ? <Code items={m.tests} /> : <span className="text-mute">—</span>}</Field>
    </>
  );
  const fromFor = (input: string) => incoming.filter((ed) => ed.evidence.includes(input)).map((ed) => ed.from);
  return (
    <Panel
      title={
        <span className="flex flex-wrap items-center gap-2 normal-case tracking-normal">
          <span className="text-[13px] text-ink">{m.name}</span>
        </span>
      }
      meta={
        <>
          <StatusChip status={m.status} />
          {m.status === "IMPLEMENTED" && <Badge kind="CONDITIONAL" />}
        </>
      }
    >
      <div className="grid gap-6 p-4 lg:grid-cols-[1.25fr_1fr]">
        <div className="space-y-4">
          <p className="text-[13.5px] leading-relaxed text-ink-2">{m.summary}</p>
          {m.status === "REJECTED" && (
            <div className="rounded-sm border border-line-2 bg-void/50 p-3">
              <div className="eyebrow mb-1 text-[9.5px]!">Why it was rejected</div>
              <p className="text-[13px] leading-relaxed text-ink">{m.rejection_reason ?? "—"}</p>
            </div>
          )}
          {!empty && (
          <div>
            <div className="eyebrow mb-2 text-[9.5px]!">Equations · as implemented (plain text from the manifest)</div>
            {m.equations && m.equations.length > 0 ? (
              <>
                <ol className="space-y-1.5">
                  {m.equations.map((q, i) => (
                    // phones show the first two until expanded; wider screens always show all
                    <li key={i} className={`gap-3 rounded-sm border border-line bg-void/50 px-3 py-2 ${i >= 2 && !allEq ? "hidden sm:flex" : "flex"}`}>
                      <span className="num pt-[1px] text-[10px] text-faint">{String(i + 1).padStart(2, "0")}</span>
                      <Equation text={q} />
                    </li>
                  ))}
                </ol>
                {m.equations.length > 2 && !allEq && (
                  <button type="button" onClick={() => setAllEq(true)} className="mt-2 rounded-sm border border-line-2 px-2 py-1 font-mono text-[10px] uppercase tracking-[0.12em] text-cyan sm:hidden">
                    Show all {m.equations.length} equations
                  </button>
                )}
              </>
            ) : (
              <p className="text-[12.5px] text-mute">—</p>
            )}
          </div>
          )}
          {m.limitations.length > 0 && (
            <MobileFold title={`Limitations · ${m.limitations.length}`}>
            <div>
              <div className="eyebrow mb-1.5 text-[9.5px]!">Limitations</div>
              <ul className="space-y-1 text-[12.5px] leading-relaxed text-ink-2">
                {m.limitations.map((l) => (
                  <li key={l} className="flex gap-2">
                    <span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-amber" />
                    {l}
                  </li>
                ))}
              </ul>
            </div>
            </MobileFold>
          )}
        </div>
        <div className="space-y-4 text-[12.5px]">
          {empty ? (
            <p className="text-mute">
              {m.status === "REJECTED" ? "Never built: no code, inputs, outputs, equations or data files (rejected)." : "No code, inputs, outputs or equations yet (planned)."}
              {m.commit_note && <span className="mt-1 block text-[11.5px] leading-snug">{m.commit_note}</span>}
            </p>
          ) : (
            <>
          <Field label="Inputs">
            {m.inputs ? (
              <ul className="space-y-1">
                {m.inputs.map((inp) => (
                  <li key={inp} className="text-ink-2">
                    {inp}
                    {fromFor(inp).map((id) => (
                      <button key={id} type="button" onClick={() => onPick(id)} className="ml-2 rounded-sm border border-cyan/40 px-1 font-mono text-[10px] text-cyan hover:bg-cyan/10">
                        ← {shortName(id, byId[id]?.name ?? id)}
                      </button>
                    ))}
                  </li>
                ))}
              </ul>
            ) : (
              <span className="text-mute">—</span>
            )}
          </Field>
          <Field label="Outputs">
            {m.outputs ? <List items={m.outputs} /> : <span className="text-mute">—</span>}
            {outgoing.length > 0 && (
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {outgoing.map((ed) => (
                  <button key={ed.to} type="button" onClick={() => onPick(ed.to)} className="rounded-sm border border-cyan/40 px-1 font-mono text-[10px] text-cyan hover:bg-cyan/10" title={`Evidence: ${ed.evidence.join(" · ")}`}>
                    feeds → {shortName(ed.to, byId[ed.to]?.name ?? ed.to)}
                  </button>
                ))}
              </div>
            )}
          </Field>
              {/* provenance: inline from 760 px; behind a disclosure on phones */}
              <div className="hidden space-y-4 min-[760px]:block">{provenance}</div>
              <div className="min-[760px]:hidden">
                <Disclosure title={<span className="eyebrow text-[9.5px]!">Provenance · source files, commits, data files, tests</span>}>
                  <div className="space-y-4">{provenance}</div>
                </Disclosure>
              </div>
            </>
          )}
          <Field label="Specified in">
            <span className="text-ink-2">{m.specified_in ?? "—"}</span>
          </Field>
        </div>
      </div>
    </Panel>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <div className="eyebrow mb-1 text-[9.5px]!">{label}</div>
      {children}
    </div>
  );
}

function List({ items }: { items: string[] }) {
  return (
    <ul className="space-y-1">
      {items.map((t) => (
        <li key={t} className="text-ink-2">
          {t}
        </li>
      ))}
    </ul>
  );
}

function Code({ items, inline = false }: { items: string[]; inline?: boolean }) {
  return (
    <div className={inline ? "flex flex-wrap gap-1.5" : "flex flex-col items-start gap-1"}>
      {items.map((t) => (
        <code key={t} className="break-all rounded-sm border border-line bg-void/60 px-1.5 py-[1px] font-mono text-[11px] text-ink-2">
          {t}
        </code>
      ))}
    </div>
  );
}
