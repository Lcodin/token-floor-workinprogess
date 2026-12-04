"use client";

/**
 * TOKEN-FLOOR motion system. Every animation on the site is driven by these primitives so that timing,
 * easing, viewport triggering and reduced-motion behaviour are consistent (see FRONTEND_DESIGN.md §Motion).
 */
import { RefObject, useCallback, useEffect, useRef, useState } from "react";

export const ease = {
  outExpo: (t: number) => (t >= 1 ? 1 : 1 - Math.pow(2, -10 * t)),
  outCubic: (t: number) => 1 - Math.pow(1 - t, 3),
  inOutQuart: (t: number) => (t < 0.5 ? 8 * t * t * t * t : 1 - Math.pow(-2 * t + 2, 4) / 2),
  outBack: (t: number) => {
    const c1 = 1.4;
    const c3 = c1 + 1;
    return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
  },
};

export const DUR = { fast: 240, base: 700, chart: 1600, count: 1400, field: 3200 } as const;

export function useReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const on = () => setReduced(mq.matches);
    on();
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);
  return reduced;
}

/** True once the element has entered the viewport (once=true) or while it is visible (once=false). */
export function useInView<T extends Element>(ref: RefObject<T | null>, { once = true, threshold = 0.2, margin = "0px" } = {}) {
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(
      ([e]) => {
        if (e.isIntersecting) {
          setSeen(true);
          if (once) io.disconnect();
        } else if (!once) setSeen(false);
      },
      { threshold, rootMargin: margin },
    );
    io.observe(el);
    return () => io.disconnect();
  }, [ref, once, threshold, margin]);
  return seen;
}

/** Page visibility: pause loops when the tab is hidden. */
export function usePageVisible(): boolean {
  const [v, setV] = useState(true);
  useEffect(() => {
    const on = () => setV(document.visibilityState === "visible");
    document.addEventListener("visibilitychange", on);
    return () => document.removeEventListener("visibilitychange", on);
  }, []);
  return v;
}

/**
 * Tween a number toward `target`. First activation counts up from `from` (default 0); later changes
 * animate from the current displayed value (never restart from zero).
 */
export function useTween(
  target: number | null,
  { active = true, duration: dur = DUR.count as number, delay = 0, from = 0 }: { active?: boolean; duration?: number; delay?: number; from?: number } = {},
) {
  const reduced = useReducedMotion();
  const [value, setValue] = useState<number | null>(active && !reduced ? from : target);
  const cur = useRef<number>(from);
  const started = useRef(false);
  useEffect(() => {
    if (target === null) {
      setValue(null);
      return;
    }
    if (!active) return;
    if (reduced) {
      cur.current = target;
      setValue(target);
      return;
    }
    const start = started.current ? cur.current : from;
    started.current = true;
    let raf = 0;
    let t0 = 0;
    const step = (now: number) => {
      if (!t0) t0 = now + delay;
      const t = Math.min(1, Math.max(0, (now - t0) / dur));
      const v = start + (target - start) * ease.outExpo(t);
      cur.current = v;
      setValue(v);
      if (t < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [target, active, reduced, dur, delay, from]);
  return value;
}

/** 0→1 progress clock for draw-on animations. Change `replay` to run again. */
export function useProgress(active: boolean, duration: number = DUR.chart, replay: unknown = 0, delay = 0) {
  const reduced = useReducedMotion();
  const [p, setP] = useState(0);
  useEffect(() => {
    if (!active) return;
    if (reduced) {
      setP(1);
      return;
    }
    setP(0);
    let raf = 0;
    let t0 = 0;
    const step = (now: number) => {
      if (!t0) t0 = now + delay;
      const t = Math.min(1, Math.max(0, (now - t0) / duration));
      setP(t);
      if (t < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [active, duration, replay, reduced, delay]);
  return p;
}

/** requestAnimationFrame loop that only runs while `active` (visible section + visible tab). */
export function useRafLoop(cb: (t: number, dt: number) => void, active: boolean) {
  const saved = useRef(cb);
  saved.current = cb;
  useEffect(() => {
    if (!active) return;
    let raf = 0;
    let last = performance.now();
    const loop = (now: number) => {
      const dt = Math.min(64, now - last);
      last = now;
      saved.current(now, dt);
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  }, [active]);
}

/** Pointer-following illumination for `.glow-follow` elements. */
export function usePointerGlow<T extends HTMLElement>() {
  return useCallback((e: React.PointerEvent<T>) => {
    const el = e.currentTarget;
    const r = el.getBoundingClientRect();
    el.style.setProperty("--mx", `${e.clientX - r.left}px`);
    el.style.setProperty("--my", `${e.clientY - r.top}px`);
  }, []);
}

/** Element size via ResizeObserver (charts are responsive and redraw on resize). */
export function useSize<T extends HTMLElement>(ref: RefObject<T | null>) {
  const [size, setSize] = useState({ width: 0, height: 0 });
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => {
      const { width, height } = e.contentRect;
      setSize((s) => (Math.abs(s.width - width) < 0.5 && Math.abs(s.height - height) < 0.5 ? s : { width, height }));
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, [ref]);
  return size;
}
