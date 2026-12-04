"use client";

/**
 * Global intelligence map. Two stacked canvases:
 *   base — ocean, graticule, countries, borders (redrawn only when the view changes)
 *   fx   — highlights, links, particles, pulses, nodes (redrawn per frame, only while visible)
 * Geometry: Natural Earth 1:50m via world-atlas (public domain), Equal Earth projection.
 * Reduced motion: a single static frame is drawn per state change; no particles, no loop.
 */
import { geoBounds, geoContains, geoEqualEarth, geoGraticule10, geoInterpolate, geoPath, type GeoProjection } from "d3-geo";
import { Minus, Plus, Scan } from "lucide-react";
import { forwardRef, useCallback, useEffect, useImperativeHandle, useMemo, useRef, useState } from "react";
import { feature } from "topojson-client";
import type { Feature, FeatureCollection, Geometry } from "geojson";
import { DEPENDENCIES, LAYERS, NODE, NODES, type GeoNode, type LayerId, type TransmissionScenario } from "@/content/geo";
import { useInView, usePageVisible, useRafLoop, useReducedMotion, useSize } from "@/lib/motion";
import { withBase } from "@/lib/paths";

type CountryF = Feature<Geometry, { name: string }>;
interface Country {
  id: string;
  name: string;
  f: CountryF;
  path: Path2D;
  bounds: [[number, number], [number, number]];
}

const HOP_DELAY = 900;
const HOP_GAP = 1150;
const DRAW_MS = 750;

const LAYER_COLOR = Object.fromEntries(LAYERS.map((l) => [l.id, l.color])) as Record<LayerId, string>;
const POL = {
  adverse: { link: "#ffb547", hot: "#ff5c6c", fill: "255,92,108" },
  positive: { link: "#34e0a1", hot: "#3ee6ff", fill: "52,224,161" },
};

function loadWorld(): Promise<FeatureCollection<Geometry, { name: string }>> {
  return fetch(withBase("/geo/countries-50m.json"))
    .then((r) => r.json())
    .then((topo) => feature(topo, topo.objects.countries) as unknown as FeatureCollection<Geometry, { name: string }>);
}

function sprite(color: string, r = 10): HTMLCanvasElement {
  const c = document.createElement("canvas");
  c.width = c.height = r * 4;
  const g = c.getContext("2d")!;
  const grd = g.createRadialGradient(r * 2, r * 2, 0, r * 2, r * 2, r * 2);
  grd.addColorStop(0, "#ffffff");
  grd.addColorStop(0.15, color);
  grd.addColorStop(0.45, color + "55");
  grd.addColorStop(1, color + "00");
  g.fillStyle = grd;
  g.fillRect(0, 0, r * 4, r * 4);
  return c;
}

/**
 * Great-circle route between two nodes, sampled and projected once per projection (map space).
 * Returns a sampler (t -> map-space point or null across the antimeridian break) and drawable segments.
 */
interface Route {
  pts: Array<[number, number]>;
  breaks: Set<number>; // index i where pts[i-1] -> pts[i] crosses the map edge
}
const N_ROUTE = 64;
function makeRoute(proj: GeoProjection, a: [number, number], b: [number, number], width: number): Route {
  const f = geoInterpolate(a, b);
  const pts: Array<[number, number]> = [];
  const breaks = new Set<number>();
  for (let i = 0; i <= N_ROUTE; i++) {
    const p = proj(f(i / N_ROUTE)) as [number, number];
    if (i > 0 && Math.abs(p[0] - pts[i - 1][0]) > width * 0.4) breaks.add(i);
    pts.push(p);
  }
  return { pts, breaks };
}
function routeAt(r: Route, t: number): [number, number] | null {
  const x = Math.min(N_ROUTE, Math.max(0, t * N_ROUTE));
  const i = Math.floor(x);
  const j = Math.min(N_ROUTE, i + 1);
  if (r.breaks.has(j) && j !== i) return null;
  const u = x - i;
  return [r.pts[i][0] + (r.pts[j][0] - r.pts[i][0]) * u, r.pts[i][1] + (r.pts[j][1] - r.pts[i][1]) * u];
}

export interface WorldMapHandle {
  resetView: () => void;
}

export interface HoverInfo {
  kind: "node" | "country";
  x: number;
  y: number;
  node?: GeoNode;
  country?: string;
}

const easeOut = (t: number) => 1 - Math.pow(1 - Math.min(1, Math.max(0, t)), 3);

export const WorldMap = forwardRef<
  WorldMapHandle,
  {
    layers: Set<LayerId>;
    scenario: TransmissionScenario | null;
    replay?: number;
    onStage?: (i: number) => void;
    className?: string;
    showControls?: boolean;
  }
>(function WorldMap({ layers, scenario, replay = 0, onStage, className = "", showControls = true }, ref) {
  const wrap = useRef<HTMLDivElement>(null);
  const baseC = useRef<HTMLCanvasElement>(null);
  const fxC = useRef<HTMLCanvasElement>(null);
  const size = useSize(wrap);
  const reduced = useReducedMotion();
  const visible = useInView(wrap, { once: false, threshold: 0.05 });
  const pageVisible = usePageVisible();

  const [countries, setCountries] = useState<Country[] | null>(null);
  const [fc, setFc] = useState<FeatureCollection<Geometry, { name: string }> | null>(null);
  const [view, setView] = useState({ k: 1, x: 0, y: 0 });
  const viewRef = useRef(view);
  viewRef.current = view;
  const [hover, setHover] = useState<HoverInfo | null>(null);
  const [cursor, setCursor] = useState<[number, number] | null>(null);
  const t0 = useRef(0);
  const stageRef = useRef(-1);
  const sprites = useRef<Record<string, HTMLCanvasElement>>({});
  const hoverCountry = useRef<Country | null>(null);

  useEffect(() => {
    let live = true;
    loadWorld().then((w) => live && setFc(w));
    return () => {
      live = false;
    };
  }, []);

  const proj: GeoProjection | null = useMemo(() => {
    if (!fc || size.width < 10) return null;
    const land = { type: "FeatureCollection", features: fc.features.filter((f) => f.id !== "010") } as FeatureCollection;
    const pad = Math.max(8, size.width * 0.012);
    return geoEqualEarth()
      .rotate([-10, 0])
      .fitExtent(
        [
          [pad, pad],
          [size.width - pad, size.height - pad],
        ],
        land,
      );
  }, [fc, size.width, size.height]);

  useEffect(() => {
    if (!proj || !fc) return;
    const gp = geoPath(proj);
    setCountries(
      fc.features
        .filter((f) => f.id !== "010")
        .map((f) => ({
          id: String(f.id),
          name: f.properties?.name ?? "",
          f: f as CountryF,
          path: new Path2D(gp(f) ?? ""),
          bounds: geoBounds(f) as [[number, number], [number, number]],
        })),
    );
  }, [proj, fc]);

  const graticule = useMemo(() => (proj ? new Path2D(geoPath(proj)(geoGraticule10()) ?? "") : null), [proj]);
  const sphere = useMemo(() => (proj ? new Path2D(geoPath(proj)({ type: "Sphere" }) ?? "") : null), [proj]);
  const routes = useMemo(() => new Map<string, Route>(), [proj]);
  const R = useCallback(
    (from: string, to: string): Route | null => {
      if (!proj) return null;
      const k = `${from}>${to}`;
      let r = routes.get(k);
      if (!r) {
        r = makeRoute(proj, NODE[from].lonlat, NODE[to].lonlat, size.width);
        routes.set(k, r);
      }
      return r;
    },
    [proj, routes, size.width],
  );
  const P = useCallback((id: string): [number, number] | null => (proj ? (proj(NODE[id].lonlat) as [number, number]) : null), [proj]);

  // restart scenario clock
  useEffect(() => {
    t0.current = performance.now();
    stageRef.current = -1;
  }, [scenario, replay]);

  /* ----------------------------------------------------------------------------- base layer */
  const drawBase = useCallback(() => {
    const c = baseC.current;
    if (!c || !countries || !sphere || !graticule) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const W = size.width;
    const H = size.height;
    if (c.width !== Math.round(W * dpr)) c.width = Math.round(W * dpr);
    if (c.height !== Math.round(H * dpr)) c.height = Math.round(H * dpr);
    const g = c.getContext("2d")!;
    const { k, x, y } = viewRef.current;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, c.width, c.height);
    g.setTransform(dpr * k, 0, 0, dpr * k, dpr * x, dpr * y);
    // ocean
    const og = g.createRadialGradient(W * 0.5, H * 0.45, 0, W * 0.5, H * 0.5, W * 0.6);
    og.addColorStop(0, "#0a1626");
    og.addColorStop(1, "#070c15");
    g.fillStyle = og;
    g.fill(sphere);
    g.lineWidth = 0.5 / k;
    g.strokeStyle = "rgba(62,230,255,0.055)";
    g.stroke(graticule);
    g.strokeStyle = "rgba(62,230,255,0.18)";
    g.lineWidth = 0.8 / k;
    g.stroke(sphere);
    // land: soft glow pass then fill
    g.lineJoin = "round";
    g.strokeStyle = "rgba(62,230,255,0.09)";
    g.lineWidth = 3.5 / k;
    for (const ct of countries) g.stroke(ct.path);
    g.fillStyle = "#16263b";
    for (const ct of countries) g.fill(ct.path);
    g.strokeStyle = "rgba(150,195,235,0.30)";
    g.lineWidth = 0.45 / k;
    for (const ct of countries) g.stroke(ct.path);
  }, [countries, sphere, graticule, size.width, size.height]);

  useEffect(() => {
    drawBase();
  }, [drawBase, view]);

  /* ----------------------------------------------------------------------------- fx layer */
  const visibleNodes = useMemo(() => NODES.filter((nd) => layers.has(nd.layer)), [layers]);

  const drawFx = useCallback(
    (now: number) => {
      const c = fxC.current;
      if (!c || !proj || !countries) return;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const W = size.width;
      const H = size.height;
      if (c.width !== Math.round(W * dpr)) c.width = Math.round(W * dpr);
      if (c.height !== Math.round(H * dpr)) c.height = Math.round(H * dpr);
      const g = c.getContext("2d")!;
      const { k, x, y } = viewRef.current;
      const S = (p: [number, number]): [number, number] => [p[0] * k + x, p[1] * k + y];
      const el = reduced ? 1e9 : now - t0.current;
      const sp = (col: string) => (sprites.current[col] ??= sprite(col));

      const strokeRoute = (r: Route, upto = 1) => {
        const last = Math.max(1, Math.round(N_ROUTE * upto));
        g.beginPath();
        for (let i = 0; i <= last; i++) {
          const q = S(r.pts[i]);
          if (i === 0 || r.breaks.has(i)) g.moveTo(q[0], q[1]);
          else g.lineTo(q[0], q[1]);
        }
        g.stroke();
      };
      const at = (r: Route, t: number) => {
        const q = routeAt(r, t);
        return q ? S(q) : null;
      };

      g.setTransform(1, 0, 0, 1, 0, 0);
      g.clearRect(0, 0, c.width, c.height);

      // --- country highlights (in map space)
      g.setTransform(dpr * k, 0, 0, dpr * k, dpr * x, dpr * y);
      if (scenario) {
        const pol = POL[scenario.polarity];
        const lastHop = HOP_DELAY + (scenario.hops.length - 1) * HOP_GAP;
        const a = easeOut((el - lastHop) / 1200);
        const originCountries = new Set(scenario.origin.map((o) => NODE[o].country));
        for (const ct of countries) {
          if (!scenario.countries.includes(ct.id)) continue;
          const isOrigin = originCountries.has(ct.id);
          const aa = isOrigin ? easeOut(el / 600) : a;
          g.fillStyle = `rgba(${pol.fill},${(isOrigin ? 0.2 : 0.11) * aa})`;
          g.fill(ct.path);
          g.strokeStyle = `rgba(${pol.fill},${0.55 * aa})`;
          g.lineWidth = 0.8 / k;
          g.stroke(ct.path);
        }
      }
      if (hoverCountry.current) {
        g.fillStyle = "rgba(62,230,255,0.06)";
        g.fill(hoverCountry.current.path);
        g.strokeStyle = "rgba(62,230,255,0.6)";
        g.lineWidth = 0.9 / k;
        g.stroke(hoverCountry.current.path);
      }

      // --- screen space from here
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      g.globalCompositeOperation = "lighter";
      const dim = scenario ? 0.28 : 1;

      // idle meridian sweep
      if (!reduced && !scenario) {
        const sx = ((now / 9000) % 1) * (W + 300) - 150;
        const grd = g.createLinearGradient(sx - 120, 0, sx + 4, 0);
        grd.addColorStop(0, "rgba(62,230,255,0)");
        grd.addColorStop(1, "rgba(62,230,255,0.045)");
        g.fillStyle = grd;
        g.fillRect(sx - 120, 0, 124, H);
      }

      // dependency links (qualitative reference; ILLUSTRATIVE weight)
      if (layers.has("dependencies")) {
        for (let i = 0; i < DEPENDENCIES.length; i++) {
          const L = DEPENDENCIES[i];
          const r = R(L.from, L.to);
          if (!r) continue;
          g.strokeStyle = `rgba(156,140,255,${(0.12 + 0.26 * L.w) * dim})`;
          g.lineWidth = 0.6 + L.w * 0.8;
          strokeRoute(r);
          if (!reduced) {
            const np = 1 + Math.round(L.w * 2);
            for (let j = 0; j < np; j++) {
              const t = (now / (5200 - L.w * 1800) + j / np + i * 0.137) % 1;
              const q = at(r, t);
              if (!q) continue;
              const s = 7 + L.w * 4;
              g.globalAlpha = 0.8 * dim * Math.sin(Math.PI * t);
              g.drawImage(sp("#9c8cff"), q[0] - s / 2, q[1] - s / 2, s, s);
            }
            g.globalAlpha = 1;
          }
        }
      }

      // scenario transmission (ILLUSTRATIVE geography, dashed)
      if (scenario) {
        const pol = POL[scenario.polarity];
        scenario.hops.forEach((hop, hi) => {
          const start = HOP_DELAY + hi * HOP_GAP;
          const prog = easeOut((el - start) / DRAW_MS);
          if (prog <= 0) return;
          hop.forEach((L, li) => {
            const r = R(L.from, L.to);
            if (!r) return;
            g.setLineDash([5, 4]);
            g.lineDashOffset = reduced ? 0 : -now / 60;
            g.strokeStyle = pol.link + "cc";
            g.lineWidth = 1.4;
            strokeRoute(r, prog);
            g.setLineDash([]);
            const head = at(r, Math.max(0.001, prog - 0.0001));
            if (head && prog < 1) g.drawImage(sp(pol.hot), head[0] - 9, head[1] - 9, 18, 18);
            if (!reduced && prog >= 1) {
              for (let j = 0; j < 4; j++) {
                const t = (now / 1700 + j / 4 + li * 0.21 + hi * 0.13) % 1;
                const q = at(r, t);
                const q2 = at(r, Math.max(0, t - 0.035));
                if (!q) continue;
                if (q2) {
                  g.strokeStyle = pol.link + "aa";
                  g.lineWidth = 2;
                  g.beginPath();
                  g.moveTo(q2[0], q2[1]);
                  g.lineTo(q[0], q[1]);
                  g.stroke();
                }
                g.drawImage(sp(pol.link), q[0] - 6, q[1] - 6, 12, 12);
              }
            }
          });
        });
        // stage callback (sync side panel)
        const stage = Math.min(scenario.chain.length - 1, Math.max(0, Math.floor((el - 200) / 1000)));
        if (stage !== stageRef.current) {
          stageRef.current = stage;
          onStage?.(stage);
        }
      }

      // nodes
      for (const nd of visibleNodes) {
        const p = P(nd.id);
        if (!p) continue;
        const [sx, sy] = S(p);
        if (sx < -20 || sy < -20 || sx > W + 20 || sy > H + 20) continue;
        const col = LAYER_COLOR[nd.layer];
        const involved = scenario && (scenario.origin.includes(nd.id) || scenario.hops.some((h) => h.some((l) => l.from === nd.id || l.to === nd.id)));
        const a = scenario ? (involved ? 1 : 0.3) : 1;
        const tw = reduced ? 1 : 0.75 + 0.25 * Math.sin(now / 700 + sx * 0.05);
        const s = (involved ? 22 : 14) * tw;
        g.globalAlpha = a;
        g.drawImage(sp(col), sx - s / 2, sy - s / 2, s, s);
        g.globalAlpha = 1;
      }

      // origin pulses
      if (scenario) {
        const pol = POL[scenario.polarity];
        for (const o of scenario.origin) {
          const p = P(o);
          if (!p) continue;
          const [sx, sy] = S(p);
          const rings = reduced ? [0.5] : [0, 0.33, 0.66].map((off) => ((el / 1800 + off) % 1));
          for (const r of rings) {
            g.strokeStyle = pol.hot;
            g.globalAlpha = (1 - r) * 0.85;
            g.lineWidth = 1.5;
            g.beginPath();
            g.arc(sx, sy, 4 + r * 38, 0, Math.PI * 2);
            g.stroke();
          }
          g.globalAlpha = 1;
          g.drawImage(sp(pol.hot), sx - 16, sy - 16, 32, 32);
        }
      }
      g.globalCompositeOperation = "source-over";

      // hovered node reticle
      if (hover?.kind === "node" && hover.node) {
        const p = P(hover.node.id);
        if (p) {
          const [sx, sy] = S(p);
          g.strokeStyle = "rgba(232,237,244,0.9)";
          g.lineWidth = 1;
          const r = 9;
          g.beginPath();
          for (const [dx, dy] of [
            [-1, -1],
            [1, -1],
            [1, 1],
            [-1, 1],
          ]) {
            g.moveTo(sx + dx * r, sy + dy * (r - 4));
            g.lineTo(sx + dx * r, sy + dy * r);
            g.lineTo(sx + dx * (r - 4), sy + dy * r);
          }
          g.stroke();
        }
      }
    },
    [proj, countries, size.width, size.height, scenario, layers, visibleNodes, P, R, reduced, hover, onStage],
  );

  useRafLoop(drawFx, !reduced && visible && pageVisible && !!countries);
  useEffect(() => {
    if (reduced && countries) drawFx(performance.now());
  }, [reduced, countries, drawFx, view]);

  /* ----------------------------------------------------------------------------- interaction */
  const clampView = useCallback(
    (v: { k: number; x: number; y: number }) => {
      const k = Math.min(8, Math.max(1, v.k));
      const W = size.width;
      const H = size.height;
      return { k, x: Math.min(0, Math.max(W - W * k, v.x)), y: Math.min(0, Math.max(H - H * k, v.y)) };
    },
    [size.width, size.height],
  );

  const animateTo = useCallback(
    (target: { k: number; x: number; y: number }) => {
      const from = viewRef.current;
      const to = clampView(target);
      if (reduced) {
        setView(to);
        return;
      }
      const t0 = performance.now();
      const step = (now: number) => {
        const t = easeOut((now - t0) / 450);
        setView({ k: from.k + (to.k - from.k) * t, x: from.x + (to.x - from.x) * t, y: from.y + (to.y - from.y) * t });
        if (t < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    },
    [clampView, reduced],
  );

  const zoomAt = useCallback(
    (px: number, py: number, factor: number, animate = true) => {
      const v = viewRef.current;
      const k = Math.min(8, Math.max(1, v.k * factor));
      const next = { k, x: px - ((px - v.x) * k) / v.k, y: py - ((py - v.y) * k) / v.k };
      if (animate) animateTo(next);
      else setView(clampView(next));
    },
    [animateTo, clampView],
  );

  useImperativeHandle(ref, () => ({ resetView: () => animateTo({ k: 1, x: 0, y: 0 }) }), [animateTo]);

  const drag = useRef<{ id: number; sx: number; sy: number; vx: number; vy: number; moved: boolean } | null>(null);
  const pinch = useRef<Map<number, [number, number]>>(new Map());
  const pinchDist = useRef(0);

  const local = (e: { clientX: number; clientY: number }) => {
    const r = wrap.current!.getBoundingClientRect();
    return [e.clientX - r.left, e.clientY - r.top] as [number, number];
  };

  const pick = useCallback(
    (px: number, py: number) => {
      if (!proj || !countries) return;
      const { k, x, y } = viewRef.current;
      // nodes first
      let best: GeoNode | null = null;
      let bd = 12;
      for (const nd of visibleNodes) {
        const p = proj(nd.lonlat)!;
        const d = Math.hypot(p[0] * k + x - px, p[1] * k + y - py);
        if (d < bd) {
          bd = d;
          best = nd;
        }
      }
      const inv = proj.invert?.([(px - x) / k, (py - y) / k]) ?? null;
      setCursor(inv && Number.isFinite(inv[0]) ? (inv as [number, number]) : null);
      if (best) {
        hoverCountry.current = null;
        setHover({ kind: "node", node: best, x: px, y: py });
        return;
      }
      let hit: Country | null = null;
      if (inv) {
        for (const ct of countries) {
          const [[w, s], [e, n]] = ct.bounds;
          const inLon = w <= e ? inv[0] >= w && inv[0] <= e : inv[0] >= w || inv[0] <= e;
          if (!inLon || inv[1] < s || inv[1] > n) continue;
          if (geoContains(ct.f, inv)) {
            hit = ct;
            break;
          }
        }
      }
      hoverCountry.current = hit;
      setHover(hit ? { kind: "country", country: hit.name, x: px, y: py } : null);
    },
    [proj, countries, visibleNodes],
  );

  const raf = useRef(0);
  const onMove = (e: React.PointerEvent) => {
    const [px, py] = local(e);
    if (pinch.current.has(e.pointerId)) {
      pinch.current.set(e.pointerId, [px, py]);
      if (pinch.current.size === 2) {
        const [a, b] = [...pinch.current.values()];
        const d = Math.hypot(a[0] - b[0], a[1] - b[1]);
        if (pinchDist.current) zoomAt((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, d / pinchDist.current, false);
        pinchDist.current = d;
        return;
      }
    }
    if (drag.current && drag.current.id === e.pointerId) {
      const dx = px - drag.current.sx;
      const dy = py - drag.current.sy;
      if (Math.abs(dx) + Math.abs(dy) > 3) drag.current.moved = true;
      setView(clampView({ k: viewRef.current.k, x: drag.current.vx + dx, y: drag.current.vy + dy }));
      return;
    }
    cancelAnimationFrame(raf.current);
    raf.current = requestAnimationFrame(() => pick(px, py));
  };

  const onDown = (e: React.PointerEvent) => {
    const [px, py] = local(e);
    pinch.current.set(e.pointerId, [px, py]);
    if (pinch.current.size === 2) {
      drag.current = null;
      pinchDist.current = 0;
      return;
    }
    if (viewRef.current.k > 1 || e.pointerType !== "touch") {
      (e.target as Element).setPointerCapture?.(e.pointerId);
      drag.current = { id: e.pointerId, sx: px, sy: py, vx: viewRef.current.x, vy: viewRef.current.y, moved: false };
    }
  };
  const onUp = (e: React.PointerEvent) => {
    pinch.current.delete(e.pointerId);
    if (pinch.current.size < 2) pinchDist.current = 0;
    drag.current = null;
  };

  useEffect(() => {
    const el = wrap.current;
    if (!el) return;
    const wheel = (e: WheelEvent) => {
      if (!(e.ctrlKey || e.metaKey)) return; // never hijack page scroll
      e.preventDefault();
      const r = el.getBoundingClientRect();
      zoomAt(e.clientX - r.left, e.clientY - r.top, Math.exp(-e.deltaY * 0.0025), false);
    };
    el.addEventListener("wheel", wheel, { passive: false });
    return () => el.removeEventListener("wheel", wheel);
  }, [zoomAt]);

  return (
    <div
      ref={wrap}
      className={`relative h-full w-full touch-pan-y select-none ${view.k > 1 ? "cursor-grab active:cursor-grabbing" : ""} ${className}`}
      onPointerMove={onMove}
      onPointerDown={onDown}
      onPointerUp={onUp}
      onPointerCancel={onUp}
      onPointerLeave={() => {
        hoverCountry.current = null;
        setHover(null);
        setCursor(null);
      }}
      onDoubleClick={(e) => {
        const [px, py] = local(e);
        zoomAt(px, py, e.shiftKey ? 0.5 : 2);
      }}
      role="img"
      aria-label={
        scenario
          ? `World map showing illustrative transmission of ${scenario.title} from ${scenario.origin.map((o) => NODE[o].place).join(", ")}`
          : "World map of semiconductor, data-centre, energy and policy reference locations"
      }
    >
      <canvas ref={baseC} className="absolute inset-0 h-full w-full" />
      <canvas ref={fxC} className="absolute inset-0 h-full w-full" />
      {!countries && <div className="absolute inset-0 flex items-center justify-center font-mono text-[11px] uppercase tracking-[0.14em] text-mute">Projecting Natural Earth 1:50m…</div>}

      {hover && (
        <div
          className="pointer-events-none absolute z-20 max-w-[260px] -translate-x-1/2 rounded-sm border border-line-2 bg-void/92 px-3 py-2 shadow-xl backdrop-blur-md"
          style={{ left: Math.min(Math.max(hover.x, 130), size.width - 130), top: hover.y + 18 }}
        >
          {hover.kind === "node" && hover.node ? (
            <>
              <div className="flex items-center gap-2">
                <span className="h-1.5 w-1.5 rounded-full" style={{ background: LAYER_COLOR[hover.node.layer], boxShadow: `0 0 8px ${LAYER_COLOR[hover.node.layer]}` }} />
                <span className="text-[12px] font-medium text-ink">{hover.node.name}</span>
              </div>
              <div className="mt-0.5 text-[11px] text-ink-2">{hover.node.place}</div>
              <div className="mt-1 text-[11px] text-mute">{hover.node.role}</div>
              <div className="mt-1.5 font-mono text-[9px] uppercase tracking-[0.12em] text-faint">Unverified city-level reference · no capacity data</div>
            </>
          ) : (
            <div className="text-[12px] text-ink">{hover.country}</div>
          )}
        </div>
      )}

      {showControls && (
        <>
          <div className="absolute bottom-3 right-3 z-10 flex flex-col overflow-hidden rounded-sm border border-line bg-void/70 backdrop-blur">
            <button aria-label="Zoom in" className="p-1.5 text-ink-2 hover:bg-panel hover:text-cyan" onClick={() => zoomAt(size.width / 2, size.height / 2, 1.8)}>
              <Plus size={14} />
            </button>
            <button aria-label="Zoom out" className="border-t border-line p-1.5 text-ink-2 hover:bg-panel hover:text-cyan" onClick={() => zoomAt(size.width / 2, size.height / 2, 1 / 1.8)}>
              <Minus size={14} />
            </button>
            <button aria-label="Reset view" className="border-t border-line p-1.5 text-ink-2 hover:bg-panel hover:text-cyan" onClick={() => animateTo({ k: 1, x: 0, y: 0 })}>
              <Scan size={14} />
            </button>
          </div>
          <div className="pointer-events-none absolute bottom-3 left-3 z-10 font-mono text-[10px] uppercase tracking-[0.12em] text-faint">
            <span className="num text-mute">
              {cursor ? `${Math.abs(cursor[1]).toFixed(2)}°${cursor[1] >= 0 ? "N" : "S"}  ${Math.abs(cursor[0]).toFixed(2)}°${cursor[0] >= 0 ? "E" : "W"}` : "—"}
            </span>
            <span className="ml-3 hidden sm:inline">· Ctrl + scroll / double-click to zoom · drag to pan</span>
            <span className="ml-3 hidden num md:inline">· ×{view.k.toFixed(1)}</span>
          </div>
        </>
      )}
    </div>
  );
});
