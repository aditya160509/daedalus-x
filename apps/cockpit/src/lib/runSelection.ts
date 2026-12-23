"use client";

import { createPersistedStore } from "./persistedStore";

/** The CFD run chosen in the header picker, shared by every workspace. Stored in this browser. */
const store = createPersistedStore<string>({
  key: "daedalus:cfd-run",
  decode: (raw) => raw,
  encode: (runId) => runId,
  fallback: "",
});

export function useSelectedRun(): [string | null, (runId: string) => void] {
  const runId = store.useValue();
  return [runId || null, (next) => void store.write(next)];
}
