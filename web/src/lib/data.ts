"use client";

import { useEffect, useState } from "react";
import type { History, Life, Market, Meta, M3Paths, Scenarios, Sensitivity } from "./contract";

interface Datasets {
  meta: Meta;
  history: History;
  scenarios: Scenarios;
  life: Life;
  market: Market;
  sensitivity: Sensitivity;
  m3_paths: M3Paths;
}

type Key = keyof Datasets;
const cache = new Map<Key, Promise<unknown>>();

export function load<K extends Key>(key: K): Promise<Datasets[K]> {
  if (!cache.has(key)) {
    cache.set(
      key,
      (key === "meta" ? Promise.resolve(null) : (load("meta") as Promise<Meta>)).then((meta) => {
        // meta.files lists what the backend produced; a null entry (e.g. M3 pending) is "missing", not fetched.
        if (meta && key !== "meta" && meta.files[`${key}.json`] === null) throw new Error(`${key}.json not yet produced (meta.json)`);
        return fetch(`/data/${key}.json`).then((r) => {
          if (!r.ok) throw new Error(`${key}.json: HTTP ${r.status}`);
          return r.json();
        });
      }),
    );
  }
  return cache.get(key) as Promise<Datasets[K]>;
}

export type State<T> = { status: "loading" } | { status: "ready"; data: T } | { status: "missing"; error: string };

/** Loads one contract file. `missing` is a first-class state (e.g. M3 not yet produced), never silently zero. */
export function useDataset<K extends Key>(key: K): State<Datasets[K]> {
  const [state, setState] = useState<State<Datasets[K]>>({ status: "loading" });
  useEffect(() => {
    let live = true;
    load(key)
      .then((data) => live && setState({ status: "ready", data }))
      .catch((e: Error) => live && setState({ status: "missing", error: e.message }));
    return () => {
      live = false;
    };
  }, [key]);
  return state;
}

export function ready<T>(s: State<T>): T | null {
  return s.status === "ready" ? s.data : null;
}
