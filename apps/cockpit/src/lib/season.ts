"use client";

import { createPersistedStore } from "./persistedStore";

export const SEASONS = [
  { value: "india-nf-2025-26", label: "India 2025-26" },
  { value: "stem-racing-2026-27", label: "2026-27" },
  { value: "world-finals-2026", label: "World Finals 2026" },
] as const;
export type Season = (typeof SEASONS)[number]["value"];

const store = createPersistedStore<Season>({
  key: "daedalus:season",
  decode: (raw) => SEASONS.find((s) => s.value === raw)?.value ?? SEASONS[0].value,
  encode: (value) => value,
  fallback: SEASONS[0].value,
});

/** The rulebook every rules page checks against, kept in this browser. */
export const useSeason = () => [store.useValue(), store.write] as const;
