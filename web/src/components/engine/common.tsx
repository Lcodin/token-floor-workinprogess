"use client";

import { Fragment, ReactNode } from "react";
import type { Engine, ModuleStatus } from "@/lib/contract";
import { Disclosure } from "@/components/ui";

/** Status vocabulary of the engine manifest (QUANT_DATA_CONTRACT.md 2.1). Colours follow the design tokens. */
export const STATUS_STYLE: Record<ModuleStatus, { label: string; stroke: string; text: string; dash?: string; desc: string }> = {
  IMPLEMENTED: { label: "Implemented", stroke: "#3ee6ff", text: "text-cyan", desc: "code, data files and tests exist in the engine repository" },
  PARTIAL: { label: "Partial", stroke: "#3ee6ff", text: "text-cyan", dash: "6 4", desc: "implemented and tested; validation failed or incomplete" },
  PLANNED: { label: "Planned", stroke: "#ffb547", text: "text-amber", dash: "5 4", desc: "on the approved roadmap; no code yet, needs explicit authorization" },
  REJECTED: { label: "Rejected", stroke: "#45546a", text: "text-mute", dash: "2 3", desc: "considered and rejected, with the reason recorded" },
};

export function StatusChip({ status }: { status: ModuleStatus }) {
  const s = STATUS_STYLE[status];
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-sm border px-1.5 py-[1px] font-mono text-[10px] uppercase tracking-[0.12em] ${s.text} ${status === "REJECTED" ? "line-through decoration-1" : ""}`}
      style={{ borderColor: `${s.stroke}66`, borderStyle: s.dash ? "dashed" : "solid" }}
    >
      {s.label}
    </span>
  );
}

/** Short display titles for the 11 manifest modules (presentation only; the full manifest name is always shown too). */
const SHORT: Record<string, string> = {
  m2_engine: "M2 · cost & capacity engine",
  m2_2_simulator: "M2.2 · monthly event simulator",
  m2_3_validation: "M2.3 · life sweep & validation",
  m3_ensemble: "M3 · subscriber ensemble",
  m3_1_decomposition: "M3.1 · variance decomposition",
  m3_1_sobol: "M3.1 · Sobol frontier sweep",
  m4a_system_dynamics: "M4a · System Dynamics loop",
  threshold_regimes: "Threshold regime switching",
  m5_abm: "M5 · Agent-Based Model",
  // rejected: a short label in the box; the panel title and the aria-label keep the manifest name
  dbn: "Dynamic Bayesian Network",
};
export const shortName = (id: string, name: string) => SHORT[id] ?? name;

export const SCENARIO_SHORT: Record<string, string> = { abundance: "Abundance", balanced: "Balanced", scarcity: "Scarcity" };

export function scenarioOptions(e: Engine) {
  return e.scenarios.map((s) => ({ value: s.id, label: SCENARIO_SHORT[s.id] ?? s.id, hint: s.label }));
}

/** "Mainstream (2 baskets)": the basket count comes from the data (requested baskets per tier). */
export function tierOptions(e: Engine) {
  return e.tiers.map((t) => {
    const name = t.id.charAt(0).toUpperCase() + t.id.slice(1);
    const n = Number.isInteger(t.requested_baskets) ? t.requested_baskets.toFixed(0) : String(t.requested_baskets);
    return { value: t.id, label: `${name} (${n} baskets)`, hint: t.label };
  });
}

export const BASIS_OPTIONS = [
  { value: "Owned" as const, label: "Owned" },
  { value: "Rental" as const, label: "Rental" },
];

/**
 * The page's one percentage formatter: 1 decimal at or above 1%, 2 decimals below, "< 0.01%" for tiny positives,
 * and never a below-100% share rounded up to "100.0%".
 */
export function share(v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  if (v === 0) return "0%";
  const p = v * 100;
  if (p < 0.01) return "< 0.01%";
  if (p < 1) return `${p.toFixed(2)}%`;
  if (v < 1 && Number(p.toFixed(1)) >= 100) return "> 99.9%";
  return `${p.toFixed(1)}%`;
}

/**
 * Plain-text manifest equations, made readable without a maths library: `a^(b)` and `a^b` become superscripts,
 * ` * ` becomes ×, `>=`/`<=` become ≥/≤. The text is otherwise shown exactly as exported.
 */
export function Equation({ text }: { text: string }) {
  const out: ReactNode[] = [];
  let buf = "";
  let i = 0;
  const flush = () => {
    if (buf) out.push(buf.replace(/ \* /g, " × ").replace(/>=/g, "≥").replace(/<=/g, "≤"));
    buf = "";
  };
  while (i < text.length) {
    const c = text[i];
    if (c === "^" && i + 1 < text.length) {
      let sup = "";
      let j = i + 1;
      if (text[j] === "(") {
        let depth = 0;
        for (; j < text.length; j++) {
          if (text[j] === "(") depth++;
          if (text[j] === ")") depth--;
          if (depth === 0) break;
        }
        sup = text.slice(i + 2, j);
        j += 1;
      } else {
        const m = /^-?[\w.]+/.exec(text.slice(j));
        sup = m ? m[0] : "";
        j += sup.length;
      }
      if (sup) {
        flush();
        out.push(
          <sup key={out.length} className="text-[0.78em] text-cyan">
            {sup.replace(/ \* /g, " × ")}
          </sup>,
        );
        i = j;
        continue;
      }
    }
    buf += c;
    i++;
  }
  flush();
  return (
    <code className="block whitespace-pre-wrap break-words font-mono text-[12px] leading-relaxed text-ink">
      {out.map((n, k) => (
        <Fragment key={k}>{n}</Fragment>
      ))}
    </code>
  );
}

export function SourceLine({ e, dataset, extra }: { e: Engine; dataset: string; extra?: ReactNode }) {
  return (
    <p className="mt-3 font-mono text-[10.5px] leading-relaxed text-mute">
      Source: engine.json ← {dataset}, quantitative engine {e.source.commit ?? "—"}
      {e.source.uncommitted_changes ? " (with uncommitted changes)" : ""}, model {e.source.model_version}, quant contract {e.contract_version}
      {extra}
    </p>
  );
}

/** Inline from 640 px; behind a closed disclosure on phones, so long reading notes do not stretch the page. */
export function MobileFold({ title, children }: { title: string; children: ReactNode }) {
  return (
    <>
      <div className="hidden sm:block">{children}</div>
      <div className="sm:hidden">
        <Disclosure title={<span className="eyebrow text-[10px]!">{title}</span>}>{children}</Disclosure>
      </div>
    </>
  );
}
