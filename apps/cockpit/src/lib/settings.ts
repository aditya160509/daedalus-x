"use client";

import { createPersistedStore } from "./persistedStore";

/** Per-browser settings. Nothing here leaves the machine. */
export interface Settings {
  /** Upper limit for the MPI ranks field in New run (the worker reserves two cores). */
  maxRanks: number;
}

const DEFAULTS: Settings = { maxRanks: 8 };

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function parse(raw: string): Settings {
  try {
    const value: unknown = JSON.parse(raw);
    const maxRanks = isRecord(value) ? Number(value.maxRanks) : Number.NaN;
    return Number.isInteger(maxRanks) && maxRanks >= 1 && maxRanks <= 8
      ? { ...DEFAULTS, maxRanks }
      : DEFAULTS;
  } catch {
    return DEFAULTS;
  }
}

const store = createPersistedStore<Settings>({
  key: "daedalus:settings",
  decode: parse,
  encode: (settings) => JSON.stringify(settings),
  fallback: DEFAULTS,
});

export function updateSettings(patch: Partial<Settings>) {
  store.write({ ...store.read(), ...patch });
}

export function useSettings(): Settings {
  return store.useValue();
}
