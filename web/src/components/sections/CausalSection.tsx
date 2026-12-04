"use client";

import { AnimatePresence, motion } from "motion/react";
import { useMemo, useRef, useState } from "react";
import { Badge, Panel, SectionHeader } from "@/components/ui";
import { CEDGES, CNODES, EDGE_STYLE, type CEdge, type CNode } from "@/content/causal";
import { LAYERS } from "@/content/geo";
import { useInView, useReducedMotion, useSize } from "@/lib/motion";

const NODE_W = 168;
const NODE_H = 40;

function closure(start: string, dir: "up" | "down") {
  const seen = new Set<string>();
  const edges = new Set<CEdge>();
  const stack = [start];
  while (stack.length) {
    const cur = stack.pop()!;
    for (const e of CEDGES) {
      const nxt = dir === "down" ? (e.from === cur ? e.to : null) : e.to === cur ? e.from : null;
      if (!nxt) continue;
      // do not traverse the hypothetical feedback loop back into the selection
      if (e.kind === "hypothetical" && e.from === "price" && dir === "down" && start !== "price") continue;
      edges.add(e);
      if (!seen.has(nxt) && nxt !== start) {
        seen.add(nxt);
        stack.push(nxt);
      }
    }
  }
  return { nodes: seen, edges };
}

export function CausalSection() {
  return (
    <section id="causal" className="relative mx-auto max-w-[1480px] scroll-mt-16 px-5 pt-32 md:px-8">
      <SectionHeader
        index="06"
        eyebrow="Causal explorer"
        title={
          <>
            What moves <em className="text-cyan">what</em>.
          </>
        }
        lede="Select any driver to light up everything upstream and downstream of it. Line style tells you how much we actually know about each link."
        right={
          <div className="flex flex-col gap-1.5 text-[11px] text-mute">
            {Object.values(EDGE_STYLE).map((s) => (
              <span key={s.label} className="flex items-center gap-2">
                <svg width="26" height="6">
                  <line x1="1" x2="25" y1="3" y2="3" stroke={s.color} strokeWidth="2" strokeDasharray={s.dash} strokeLinecap={s.dash ? "round" : undefined} />
                </svg>
                <span className="text-ink-2">{s.label}</span> — {s.desc}
              </span>
            ))}
          </div>
        }
      />
      <CausalExplorer />
    </section>
  );
}

export function CausalExplorer() {
  const wrap = useRef<HTMLDivElement>(null);
  const { width } = useSize(wrap);
  const seen = useInView(wrap, { threshold: 0.25 });
  const reduced = useReducedMotion();
  const [sel, setSel] = useState<string>("energy");
  const [hover, setHover] = useState<string | null>(null);
  const focus = hover ?? sel;

  const W = Math.max(900, width);
  const H = 470;
  const pos = (n: CNode) => ({ x: 12 + n.x * (W - NODE_W - 24), y: 24 + n.y * (H - NODE_H - 48) });
  const byId = useMemo(() => Object.fromEntries(CNODES.map((n) => [n.id, n])), []);

  const up = useMemo(() => closure(focus, "up"), [focus]);
  const down = useMemo(() => closure(focus, "down"), [focus]);

  const edgePath = (e: CEdge) => {
    const a = pos(byId[e.from]);
    const b = pos(byId[e.to]);
    if (Math.abs(b.x - a.x) < 4) {
      // same column: short vertical hop on the left side
      const down = b.y > a.y;
      const ya = down ? a.y + NODE_H : a.y;
      const yb = down ? b.y : b.y + NODE_H;
      const xx = a.x + 22;
      return `M${xx},${ya} C${xx - 30},${ya + (yb - ya) * 0.3} ${xx - 30},${ya + (yb - ya) * 0.7} ${xx},${yb}`;
    }
    const back = b.x < a.x;
    const x1 = back ? a.x : a.x + NODE_W;
    const y1 = a.y + NODE_H / 2;
    const x2 = back ? b.x + NODE_W : b.x;
    const y2 = b.y + NODE_H / 2;
    if (back) {
      // feedback loop: route underneath
      const yb = H - 6;
      return `M${x1 + 20},${a.y + NODE_H} C${x1 + 20},${yb} ${x2 - 20},${yb} ${x2 - 20},${b.y + NODE_H}`;
    }
    const dx = Math.max(40, (x2 - x1) * 0.5);
    // Route around any node box the default curve would cross: run along the box's top or bottom edge.
    const blocker = blockingNode(e, [x1, y1], [x1 + dx, y1], [x2 - dx, y2], [x2, y2]);
    if (blocker) {
      const bx0 = blocker.x - 8;
      const bx1 = blocker.x + NODE_W + 8;
      const above = (y1 + y2) / 2 < blocker.y + NODE_H / 2;
      const wy = above ? blocker.y - 9 : blocker.y + NODE_H + 9;
      const dA = Math.max(4, (bx0 - x1) * 0.5);
      const dB = Math.max(4, (x2 - bx1) * 0.5);
      return `M${x1},${y1} C${x1 + dA},${y1} ${bx0 - dA},${wy} ${bx0},${wy} L${bx1},${wy} C${bx1 + dB},${wy} ${x2 - dB},${y2} ${x2},${y2}`;
    }
    return `M${x1},${y1} C${x1 + dx},${y1} ${x2 - dx},${y2} ${x2},${y2}`;
  };

  function blockingNode(e: CEdge, p0: number[], p1: number[], p2: number[], p3: number[]) {
    for (let k = 1; k < 40; k++) {
      const t = k / 40;
      const u = 1 - t;
      const bx = u * u * u * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t * t * t * p3[0];
      const by = u * u * u * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t * t * t * p3[1];
      for (const n of CNODES) {
        if (n.id === e.from || n.id === e.to) continue;
        const q = pos(n);
        if (bx > q.x - 4 && bx < q.x + NODE_W + 4 && by > q.y - 4 && by < q.y + NODE_H + 4) return q;
      }
    }
    return null;
  }

  const node = byId[sel];

  return (
    <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_360px]">
      <Panel ticks className="overflow-hidden">
        <div ref={wrap} className="overflow-x-auto">
          {width > 0 && (
            <svg width={W} height={H} className="block" role="group" aria-label="Causal network of drivers of consumer AI subscription prices">
              <defs>
                {Object.entries(EDGE_STYLE).map(([k, s]) => (
                  <marker key={k} id={`arr-${k}`} viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
                    <path d="M0,0 L8,4 L0,8 z" fill={s.color} />
                  </marker>
                ))}
              </defs>
              {CEDGES.map((e, i) => {
                const st = EDGE_STYLE[e.kind];
                const inUp = up.edges.has(e);
                const inDown = down.edges.has(e);
                const lit = inUp || inDown;
                const d = edgePath(e);
                return (
                  <g key={i}>
                    <motion.path
                      d={d}
                      fill="none"
                      stroke={st.color}
                      strokeWidth={lit ? 1.8 : 1}
                      strokeDasharray={st.dash}
                      strokeLinecap={st.dash ? "round" : undefined}
                      markerEnd={`url(#arr-${e.kind})`}
                      // pathLength drives stroke-dasharray, so dashed/dotted edges fade in instead of drawing on
                      initial={st.dash ? { opacity: 0 } : { pathLength: reduced ? 1 : 0, opacity: 0 }}
                      animate={seen ? (st.dash ? { opacity: lit ? 0.95 : 0.2 } : { pathLength: 1, opacity: lit ? 0.95 : 0.13 }) : {}}
                      transition={{ pathLength: { duration: 1.2, delay: 0.3 + i * 0.05, ease: [0.16, 1, 0.3, 1] }, opacity: { duration: 0.4, delay: st.dash && !reduced ? 0.3 + i * 0.05 : 0 } }}
                    >
                      <title>{`${byId[e.from].label} → ${byId[e.to].label}: ${e.label} (${st.label})`}</title>
                    </motion.path>
                    {lit && !reduced && seen && (
                      <>
                        {[0, 0.5].map((off) => (
                          <circle
                            key={off}
                            r={2.6}
                            fill={inDown ? "#3ee6ff" : "#8fb0ff"}
                            style={{
                              offsetPath: `path("${d}")`,
                              animation: `travel ${e.kind === "hypothetical" ? 3.2 : 2}s linear ${off * (e.kind === "hypothetical" ? 3.2 : 2)}s infinite`,
                              filter: "drop-shadow(0 0 4px #3ee6ff)",
                            }}
                          />
                        ))}
                      </>
                    )}
                  </g>
                );
              })}
              {CNODES.map((n) => {
                const p = pos(n);
                return <rect key={`u${n.id}`} x={p.x} y={p.y} width={NODE_W} height={NODE_H} rx={3} fill="#0b111c" aria-hidden />;
              })}
              {CNODES.map((n, i) => {
                const p = pos(n);
                const isSel = n.id === focus;
                const lit = isSel || up.nodes.has(n.id) || down.nodes.has(n.id);
                const tone = isSel ? "#3ee6ff" : down.nodes.has(n.id) ? "#3ee6ff" : up.nodes.has(n.id) ? "#8fb0ff" : "#26374f";
                return (
                  <motion.g
                    key={n.id}
                    initial={{ opacity: 0, y: reduced ? 0 : 8 }}
                    animate={seen ? { opacity: lit ? 1 : 0.35, y: 0 } : {}}
                    transition={{ duration: 0.6, delay: i * 0.04 }}
                    onPointerEnter={() => setHover(n.id)}
                    onPointerLeave={() => setHover(null)}
                    onClick={() => setSel(n.id)}
                    onKeyDown={(ev) => (ev.key === "Enter" || ev.key === " ") && (ev.preventDefault(), setSel(n.id))}
                    tabIndex={0}
                    role="button"
                    aria-pressed={n.id === sel}
                    aria-label={n.label}
                    className="cursor-pointer outline-none"
                    style={{ transformBox: "fill-box" }}
                  >
                    <rect
                      x={p.x}
                      y={p.y}
                      width={NODE_W}
                      height={NODE_H}
                      rx={3}
                      fill={isSel ? "rgba(62,230,255,0.12)" : "rgba(16,25,39,0.95)"}
                      stroke={tone}
                      strokeWidth={isSel ? 1.5 : 1}
                      style={{ filter: isSel ? "drop-shadow(0 0 12px rgb(62 230 255 / .45))" : undefined, transition: "all 300ms" }}
                    />
                    <text x={p.x + 10} y={p.y + 16} className="fill-ink text-[11.5px]">
                      {n.label}
                    </text>
                    <text x={p.x + 10} y={p.y + 30} className="fill-mute font-mono text-[9px] uppercase tracking-wider">
                      {n.uncertainty === "unidentified" ? "unidentified" : `${n.uncertainty} uncertainty`}
                    </text>
                    {isSel && <circle cx={p.x + NODE_W - 10} cy={p.y + 10} r={3} fill="#3ee6ff" className="live-dot" />}
                  </motion.g>
                );
              })}
            </svg>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-4 border-t border-line px-4 py-2 font-mono text-[10px] uppercase tracking-[0.12em] text-mute">
          <span className="flex items-center gap-1.5">
            <span className="h-1.5 w-1.5 rounded-full bg-[#8fb0ff]" /> upstream drivers
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-1.5 w-1.5 rounded-full bg-cyan" /> downstream consequences
          </span>
          <span className="ml-auto normal-case tracking-normal">Click a node · keyboard: Tab + Enter</span>
        </div>
      </Panel>

      <AnimatePresence mode="wait">
        <motion.div key={sel} initial={{ opacity: 0, x: 12 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -8 }} transition={{ duration: 0.4, ease: [0.16, 1, 0.3, 1] }}>
          <Panel title={node.label} meta={<span className="num text-[10px] text-mute">{node.uncertainty}</span>}>
            <div className="space-y-4 p-4 text-[12.5px] leading-relaxed">
              <p className="text-ink">{node.what}</p>
              <Field k="Upstream" v={[...closure(sel, "up").nodes].map((id) => byId[id].label).join(" · ") || "— (exogenous driver)"} />
              <Field k="Downstream" v={[...closure(sel, "down").nodes].map((id) => byId[id].label).join(" · ") || "—"} />
              <div>
                <div className="eyebrow mb-1.5 text-[9px]!">Direct links</div>
                <ul className="space-y-1">
                  {CEDGES.filter((e) => e.from === sel || e.to === sel).map((e, i) => (
                    <li key={i} className="flex items-start gap-2 text-[11.5px] text-ink-2">
                      <svg width="18" height="10" className="mt-1 shrink-0">
                        <line x1="1" x2="17" y1="5" y2="5" stroke={EDGE_STYLE[e.kind].color} strokeWidth="2" strokeDasharray={EDGE_STYLE[e.kind].dash} strokeLinecap={EDGE_STYLE[e.kind].dash ? "round" : undefined} />
                      </svg>
                      <span>
                        <span className="text-ink">{e.from === sel ? `→ ${byId[e.to].label}` : `← ${byId[e.from].label}`}</span> · {e.label}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
              <Field k="Evidence" v={node.evidence} />
              <Field k="Model assumptions" v={node.assumptions} badge={<Badge kind="ASSUMED" />} />
              {node.geography.length > 0 && (
                <div>
                  <div className="eyebrow mb-1.5 text-[9px]!">Geographic layers</div>
                  <div className="flex flex-wrap gap-1.5">
                    {node.geography.map((g) => {
                      const l = LAYERS.find((x) => x.id === g)!;
                      return (
                        <a key={g} href="#map" className="flex items-center gap-1.5 rounded-sm border border-line px-1.5 py-0.5 text-[11px] text-ink-2 hover:border-cyan/50">
                          <span className="h-1.5 w-1.5 rounded-full" style={{ background: l.color }} />
                          {l.label}
                        </a>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          </Panel>
        </motion.div>
      </AnimatePresence>
    </div>
  );
}

function Field({ k, v, badge }: { k: string; v: string; badge?: React.ReactNode }) {
  return (
    <div>
      <div className="eyebrow mb-1 flex items-center justify-between text-[9px]!">
        {k}
        {badge}
      </div>
      <div className="text-ink-2">{v}</div>
    </div>
  );
}
