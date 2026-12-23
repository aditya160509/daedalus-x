"use client";

import { useSyncExternalStore } from "react";

/**
 * A value kept in this browser and read reactively.
 *
 * One store owns the storage key, the decode step and the change notifications, so every
 * reader sees the same value and a write reaches the other tabs and this page at once.
 * `write` returns false when storage is blocked; the value still applies until reload.
 */
export interface PersistedStore<T> {
  /** Named like a hook so React Compiler never memoises the call. */
  useValue: () => T;
  read: () => T;
  write: (value: T) => boolean;
}

export function createPersistedStore<T>({
  key,
  decode,
  encode,
  fallback,
  event = `${key}:changed`,
  legacyKeys = [],
}: {
  key: string;
  decode: (raw: string) => T;
  encode: (value: T) => string;
  fallback: T;
  event?: string;
  legacyKeys?: readonly string[];
}): PersistedStore<T> {
  let cache: { raw: string; value: T } | null = null;

  function readRaw(): string {
    try {
      for (const candidate of [key, ...legacyKeys]) {
        const raw = window.localStorage.getItem(candidate);
        if (raw !== null) return raw;
      }
    } catch {
      // Storage blocked: behave as if nothing was saved.
    }
    return "";
  }

  function read(): T {
    const raw = readRaw();
    // A value written while storage was blocked lives only in the cache.
    if (raw === "" && cache) return cache.value;
    if (cache?.raw !== raw) cache = { raw, value: raw ? decode(raw) : fallback };
    return cache.value;
  }

  function subscribe(listener: () => void): () => void {
    window.addEventListener("storage", listener);
    window.addEventListener(event, listener);
    return () => {
      window.removeEventListener("storage", listener);
      window.removeEventListener(event, listener);
    };
  }

  function write(value: T): boolean {
    const raw = encode(value);
    cache = { raw, value };
    let persisted = false;
    try {
      window.localStorage.setItem(key, raw);
      persisted = true;
    } catch {
      // Session copy stays readable through the cache.
    }
    window.dispatchEvent(new Event(event));
    return persisted;
  }

  return { useValue: () => useSyncExternalStore(subscribe, read, () => fallback), read, write };
}
