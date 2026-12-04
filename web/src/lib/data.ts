"use client";

import { useEffect, useState } from "react";
import type { Engine, EnginePoints, EngineSd, History, Life, Market, Meta, M3Ensemble, M3Paths, Scenarios, Sensitivity } from "./contract";
import { withBase } from "@/lib/paths";

interface Datasets {
  meta: Meta;
  history: History;
  scenarios: Scenarios;
  life: Life;
  market: Market;
  sensitivity: Sensitivity;
  m3_paths: M3Paths;
  /** ~2.5 MB: fetched only when a component enables it (e.g. once its section nears the viewport). */
  m3_ensemble: M3Ensemble;
  /** /engine/ only (~340 KB): manifest, grid variance decomposition, Sobol frontier sweep (quant contract 2.1). */
  engine: Engine;
  /** /engine/ §03 only (~120 KB), fetched when the frontier section nears the viewport: Sobol point replay (contract 2.2). */
  engine_points: EnginePoints;
  /** /engine/ §04 only (~36 KB), fetched when the section nears the viewport: M4a investment loop (contract 2.2, family m4a_sd). */
  engine_sd: EngineSd;
}

type Key = keyof Datasets;

export const M3_CONTRACT_MAJOR = 2;
/** "2.0.0", "2.1.0" → major 2. Minor and patch bumps are additive and never rejected. */
export function isMajor(version: unknown, major: number): boolean {
  return typeof version === "string" && Number(version.split(".")[0]) === major;
}
const cache = new Map<Key, Promise<unknown>>();

export function load<K extends Key>(key: K): Promise<Datasets[K]> {
  if (!cache.has(key)) {
    cache.set(
      key,
      (key === "meta" ? Promise.resolve(null) : (load("meta") as Promise<Meta>)).then((meta) => {
        // meta.files lists what the backend produced; a null or absent entry is "missing", not fetched.
        if (meta && key !== "meta" && !meta.files[`${key}.json`]) throw new Error(`${key}.json not yet produced (meta.json)`);
        return fetch(withBase(`/data/${key}.json`))
          .then((r) => {
            if (!r.ok) throw new Error(`${key}.json: HTTP ${r.status}`);
            return r.json();
          })
          .then((d) => {
            // M3 types follow contract major 2: any 2.x (additive minor bumps such as 2.1.0) is accepted.
            if ((key.startsWith("m3_") || key.startsWith("engine")) && !isMajor(d?.contract_version, M3_CONTRACT_MAJOR)) {
              throw new Error(`${key}.json is contract ${d?.contract_version ?? "unknown"}; this site reads ${M3_CONTRACT_MAJOR}.x`);
            }
            return d;
          });
      }),
    );
  }
  return cache.get(key) as Promise<Datasets[K]>;
}

export type State<T> = { status: "idle" } | { status: "loading" } | { status: "ready"; data: T } | { status: "missing"; error: string };

/**
 * Loads one contract file. `missing` is a first-class state (e.g. M3 not yet produced), never silently zero.
 * With `enabled = false` nothing is fetched (state `idle`), so heavy files load only when they are needed.
 */
export function useDataset<K extends Key>(key: K, enabled = true): State<Datasets[K]> {
  const [state, setState] = useState<State<Datasets[K]>>({ status: enabled ? "loading" : "idle" });
  useEffect(() => {
    if (!enabled) return;
    let live = true;
    load(key)
      .then((data) => live && setState({ status: "ready", data }))
      .catch((e: Error) => live && setState({ status: "missing", error: e.message }));
    return () => {
      live = false;
    };
  }, [key, enabled]);
  return state;
}

export function ready<T>(s: State<T>): T | null {
  return s.status === "ready" ? s.data : null;
}
