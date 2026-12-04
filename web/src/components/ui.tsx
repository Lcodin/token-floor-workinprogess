"use client";

import { motion, useReducedMotion as useMotionReduced } from "motion/react";
import { ChevronDown, Info, RotateCcw } from "lucide-react";
import { ReactNode, useId, useRef, useState } from "react";
import type { Provenance } from "@/lib/contract";
import { useInView, usePointerGlow, useTween } from "@/lib/motion";

/* ------------------------------------------------------------------------------------------ AnimatedNumber */
/**
 * Counts up on first viewport entry, then animates from the previous value on change.
 * Width is reserved with an invisible copy of the final string so animated values never shift layout.
 */
export function AnimatedNumber({
  value,
  format = (v) => v.toFixed(0),
  className = "",
  duration,
  delay = 0,
}: {
  value: number | null;
  format?: (v: number) => string;
  className?: string;
  duration?: number;
  delay?: number;
}) {
  const ref = useRef<HTMLSpanElement>(null);
  const seen = useInView(ref, { threshold: 0.4 });
  const v = useTween(value, { active: seen, duration, delay });
  const final = value === null ? "—" : format(value);
  return (
    <span ref={ref} className={`num relative inline-block whitespace-nowrap ${className}`} aria-label={final}>
      <span className="invisible" aria-hidden>
        {final}
      </span>
      <span className="absolute inset-0 text-right" aria-hidden>
        {v === null ? "—" : format(v)}
      </span>
    </span>
  );
}

/* ------------------------------------------------------------------------------------------ Reveal */
export function Reveal({
  children,
  delay = 0,
  y = 18,
  className = "",
  as = "div",
}: {
  children: ReactNode;
  delay?: number;
  y?: number;
  className?: string;
  as?: "div" | "section" | "li" | "header";
}) {
  const reduced = useMotionReduced();
  const M = motion[as];
  return (
    <M
      className={className}
      initial={reduced ? false : { opacity: 0, y, filter: "blur(6px)" }}
      whileInView={{ opacity: 1, y: 0, filter: "blur(0px)" }}
      viewport={{ once: true, amount: 0.15 }}
      transition={{ duration: 0.9, delay, ease: [0.16, 1, 0.3, 1] }}
    >
      {children}
    </M>
  );
}

/* ------------------------------------------------------------------------------------------ Provenance badge */
const PROV: Record<Provenance, { label: string; cls: string; tip: string }> = {
  OBSERVED: { label: "Observed", cls: "text-emerald border-emerald/40 bg-emerald/[0.06]", tip: "Dated primary evidence in the frozen panel." },
  ESTIMATED: { label: "Estimated", cls: "text-cyan border-cyan/40 bg-cyan/[0.06]", tip: "Derived from observed data with a documented method." },
  ASSUMED: { label: "Assumed", cls: "text-amber border-amber/40 bg-amber/[0.06]", tip: "A named scenario input chosen by the researchers, not measured." },
  CONDITIONAL: { label: "Conditional", cls: "text-[#8fb0ff] border-blue/50 bg-blue/[0.08]", tip: "Model output that holds only under its stated ASSUMED inputs. Not a forecast." },
  ILLUSTRATIVE: { label: "Illustrative", cls: "text-ink-2 border-line-2 hatch-illustrative", tip: "Explanatory visual. Not measured and not a model output." },
  SYNTHETIC: { label: "Synthetic demo", cls: "text-red border-red/50 hatch-demo", tip: "Generated in the browser to preview a pending component. Not data, not a model output." },
  INCONCLUSIVE: { label: "Inconclusive", cls: "text-amber border-amber/40 bg-transparent", tip: "The evidence does not support a verdict either way." },
  UNVERIFIED: { label: "Unverified ref.", cls: "text-ink-2 border-line-2 border-dashed", tip: "City-level public reference location awaiting source verification by the research team." },
};

export function Badge({ kind, className = "" }: { kind: Provenance; className?: string }) {
  const p = PROV[kind];
  return (
    <span
      title={p.tip}
      className={`inline-flex items-center gap-1 rounded-sm border px-1.5 py-[1px] font-mono text-[10px] uppercase tracking-[0.12em] ${p.cls} ${className}`}
    >
      <span className="h-1 w-1 rounded-full bg-current" />
      {p.label}
    </span>
  );
}

export function ProvenanceLegend({ kinds }: { kinds: Provenance[] }) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      {kinds.map((k) => (
        <span key={k} className="flex items-center gap-2 text-[11px] text-mute">
          <Badge kind={k} />
          <span className="hidden md:inline">{PROV[k].tip}</span>
        </span>
      ))}
    </div>
  );
}

/* ------------------------------------------------------------------------------------------ Section header */
export function SectionHeader({
  index,
  eyebrow,
  title,
  lede,
  right,
}: {
  index: string;
  eyebrow: string;
  title: ReactNode;
  lede?: ReactNode;
  right?: ReactNode;
}) {
  return (
    <div className="mb-10 grid gap-6 md:grid-cols-[1fr_auto] md:items-end">
      <Reveal>
        <div className="eyebrow mb-4 flex items-center gap-3">
          <span className="text-cyan">{index}</span>
          <span className="h-px w-10 bg-line-2" />
          {eyebrow}
        </div>
        <h2 className="font-display text-[clamp(2.2rem,4.6vw,3.9rem)] leading-[0.98] tracking-[-0.015em] text-ink">{title}</h2>
        {lede && <p className="mt-5 max-w-2xl text-[15px] leading-relaxed text-ink-2">{lede}</p>}
      </Reveal>
      {right && <Reveal delay={0.15}>{right}</Reveal>}
    </div>
  );
}

/* ------------------------------------------------------------------------------------------ Panel */
export function Panel({
  children,
  className = "",
  title,
  meta,
  ticks = false,
}: {
  children: ReactNode;
  className?: string;
  title?: ReactNode;
  meta?: ReactNode;
  ticks?: boolean;
}) {
  const glow = usePointerGlow<HTMLDivElement>();
  return (
    <div onPointerMove={glow} className={`panel glow-follow ${ticks ? "ticks" : ""} ${className}`}>
      {(title || meta) && (
        <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1.5 border-b border-line px-4 py-2.5">
          <div className="font-mono text-[11px] uppercase tracking-[0.14em] text-ink-2">{title}</div>
          <div className="flex flex-wrap items-center justify-end gap-2">{meta}</div>
        </div>
      )}
      {children}
    </div>
  );
}

/* ------------------------------------------------------------------------------------------ Controls */
export function Segmented<T extends string>({
  options,
  value,
  onChange,
  label,
  size = "md",
}: {
  options: Array<{ value: T; label: string; hint?: string; disabled?: boolean }>;
  value: T;
  onChange: (v: T) => void;
  label: string;
  size?: "sm" | "md";
}) {
  const id = useId();
  return (
    <div role="radiogroup" aria-label={label} className="relative inline-flex max-w-full flex-wrap rounded-sm border border-line bg-void/60 p-0.5">
      {options.map((o) => {
        const active = o.value === value;
        return (
          <button
            key={o.value}
            role="radio"
            aria-checked={active}
            disabled={o.disabled}
            title={o.hint}
            onClick={() => onChange(o.value)}
            className={`relative z-10 whitespace-nowrap rounded-[2px] font-mono uppercase tracking-[0.1em] transition-colors disabled:cursor-not-allowed disabled:opacity-35 ${
              size === "sm" ? "px-2 py-1 text-[10px]" : "px-3 py-1.5 text-[11px]"
            } ${active ? "text-void" : "text-ink-2 hover:text-ink"}`}
          >
            {active && (
              <motion.span
                layoutId={`seg-${id}`}
                className="absolute inset-0 -z-10 rounded-[2px] bg-cyan shadow-[0_0_18px_rgb(62_230_255/0.35)]"
                transition={{ type: "spring", stiffness: 500, damping: 40 }}
              />
            )}
            {o.label}
          </button>
        );
      })}
    </div>
  );
}

export function Slider({
  label,
  value,
  min,
  max,
  step,
  onChange,
  format,
  badge = "ASSUMED",
  hint,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  onChange: (v: number) => void;
  format: (v: number) => string;
  badge?: Provenance;
  hint?: string;
}) {
  const id = useId();
  const fill = ((value - min) / (max - min)) * 100;
  return (
    <div className="group">
      <div className="mb-1 flex items-baseline justify-between gap-2">
        <label htmlFor={id} className="flex items-center gap-2 text-[12px] text-ink-2">
          {label}
          {hint && (
            <span title={hint} className="text-faint hover:text-ink-2">
              <Info size={11} />
            </span>
          )}
        </label>
        <span className="num text-[13px] text-ink">{format(value)}</span>
      </div>
      <input
        id={id}
        type="range"
        className="slider"
        min={min}
        max={max}
        step={step}
        value={value}
        style={{ ["--fill" as string]: `${fill}%` }}
        onChange={(e) => onChange(Number(e.target.value))}
      />
      <div className="mt-0.5 flex justify-between">
        <span className="num text-[10px] text-faint">{format(min)}</span>
        <Badge kind={badge} className="opacity-60 transition-opacity group-hover:opacity-100" />
        <span className="num text-[10px] text-faint">{format(max)}</span>
      </div>
    </div>
  );
}

export function Switch({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <button role="switch" aria-checked={checked} onClick={() => onChange(!checked)} className="group flex items-center gap-2.5 text-[12px] text-ink-2">
      <span className={`relative h-[16px] w-[28px] rounded-full border transition-colors ${checked ? "border-cyan/70 bg-cyan/20" : "border-line-2 bg-void"}`}>
        <motion.span
          className={`absolute top-[2px] h-[10px] w-[10px] rounded-full ${checked ? "bg-cyan shadow-[0_0_10px_rgb(62_230_255/0.8)]" : "bg-mute"}`}
          animate={{ left: checked ? 14 : 2 }}
          transition={{ type: "spring", stiffness: 600, damping: 35 }}
        />
      </span>
      <span className="group-hover:text-ink">{label}</span>
    </button>
  );
}

export function ReplayButton({ onClick, label = "Replay" }: { onClick: () => void; label?: string }) {
  const [spin, setSpin] = useState(0);
  return (
    <button
      onClick={() => {
        setSpin((s) => s + 1);
        onClick();
      }}
      className="group flex items-center gap-1.5 rounded-sm border border-line px-2 py-1 font-mono text-[10px] uppercase tracking-[0.12em] text-ink-2 transition-colors hover:border-cyan/50 hover:text-cyan"
    >
      <motion.span animate={{ rotate: -360 * spin }} transition={{ duration: 0.7, ease: [0.16, 1, 0.3, 1] }}>
        <RotateCcw size={11} />
      </motion.span>
      {label}
    </button>
  );
}

export function Disclosure({ title, children, defaultOpen = false }: { title: ReactNode; children: ReactNode; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="border-t border-line">
      <button onClick={() => setOpen(!open)} aria-expanded={open} className="flex w-full items-center justify-between py-3 text-left text-[13px] text-ink-2 hover:text-ink">
        {title}
        <motion.span animate={{ rotate: open ? 180 : 0 }}>
          <ChevronDown size={14} />
        </motion.span>
      </button>
      <motion.div initial={false} animate={{ height: open ? "auto" : 0, opacity: open ? 1 : 0 }} transition={{ duration: 0.45, ease: [0.16, 1, 0.3, 1] }} className="overflow-hidden">
        <div className="pb-4 text-[13px] leading-relaxed text-ink-2">{children}</div>
      </motion.div>
    </div>
  );
}

export function Stat({
  label,
  value,
  format,
  unit,
  kind,
  note,
  delay = 0,
  tone = "ink",
}: {
  label: string;
  value: number | null;
  format: (v: number) => string;
  unit?: string;
  kind: Provenance;
  note?: string;
  delay?: number;
  tone?: "ink" | "cyan" | "emerald" | "amber";
}) {
  const toneCls = { ink: "text-ink", cyan: "text-cyan", emerald: "text-emerald", amber: "text-amber" }[tone];
  return (
    <div className="group relative">
      <div className="mb-2 flex flex-wrap-reverse items-center justify-between gap-x-2 gap-y-1">
        <span className="eyebrow text-[10px]!">{label}</span>
        <Badge kind={kind} />
      </div>
      <div className={`flex items-baseline gap-1.5 text-[clamp(1.6rem,2.6vw,2.3rem)] leading-none ${toneCls}`}>
        <AnimatedNumber value={value} format={format} delay={delay} />
        {unit && <span className="font-mono text-[11px] text-mute">{unit}</span>}
      </div>
      {note && <p className="mt-2 text-[11px] leading-snug text-mute">{note}</p>}
    </div>
  );
}

export function Loading({ label = "Loading model outputs" }: { label?: string }) {
  return (
    <div className="flex h-full min-h-40 items-center justify-center gap-3 font-mono text-[11px] uppercase tracking-[0.14em] text-mute">
      <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-cyan" />
      {label}
    </div>
  );
}

export function EmptyState({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="hatch-illustrative flex h-full min-h-48 flex-col items-center justify-center gap-2 rounded-sm border border-dashed border-line-2 p-6 text-center">
      <div className="font-mono text-[11px] uppercase tracking-[0.14em] text-ink-2">{title}</div>
      <div className="max-w-md text-[12px] leading-relaxed text-mute">{children}</div>
    </div>
  );
}
