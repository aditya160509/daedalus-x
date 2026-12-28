"use client";

import { createContext, useContext, useSyncExternalStore } from "react";

/**
 * Moving between pages without asking the server. Every page stays mounted once opened (see
 * components/shell/Pages), so moving is one address change and one repaint.
 */
interface Place {
  /** The page on screen; null until the browser has an address. */
  path: string | null;
  /** What follows the path (?query#hash), remembered for every page visited. */
  rest: Readonly<Record<string, string>>;
}

const NOWHERE: Place = { path: null, rest: {} };
let place = NOWHERE;
const listeners = new Set<() => void>();

/** "/race/day/" and "/race/day" are the same page. */
export const pagePath = (pathname: string) => pathname.replace(/\/+$/, "") || "/";

/** Take the address bar as the truth and tell the pages. */
export function syncPlace(): void {
  const path = pagePath(window.location.pathname);
  const rest = window.location.search + window.location.hash;
  if (place.path === path && place.rest[path] === rest) return;
  place = { path, rest: { ...place.rest, [path]: rest } };
  for (const listener of listeners) listener();
}

/** Go to a page. Without a query or hash it opens the way it was left. */
export function goTo(href: string): void {
  const url = new URL(href, window.location.href);
  const path = pagePath(url.pathname);
  const rest = url.search + url.hash || (place.rest[path] ?? "");
  const next = `${path === "/" ? "/" : `${path}/`}${rest}`;
  const now = window.location;
  if (next !== `${now.pathname}${now.search}${now.hash}`) window.history.pushState(null, "", next);
  syncPlace();
}

/** Record the open view in the address, so a reload or a shared link comes back to it. */
export function setHash(hash: string): void {
  window.history.replaceState(null, "", `#${hash}`);
  syncPlace();
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  window.addEventListener("popstate", syncPlace);
  window.addEventListener("hashchange", syncPlace);
  syncPlace();
  return () => {
    listeners.delete(listener);
    if (listeners.size) return;
    window.removeEventListener("popstate", syncPlace);
    window.removeEventListener("hashchange", syncPlace);
  };
}

export const usePlace = (): Place =>
  useSyncExternalStore(
    subscribe,
    () => place,
    () => NOWHERE,
  );

/** What a page may know about itself: whether it is on screen, and its own query and hash. */
export const PageContext = createContext<{ active: boolean; rest: string }>({
  active: true,
  rest: "",
});

export function usePage(): { active: boolean; query: string; hash: string } {
  const { active, rest } = useContext(PageContext);
  const at = rest.indexOf("#");
  return {
    active,
    query: at < 0 ? rest : rest.slice(0, at),
    hash: at < 0 ? "" : rest.slice(at + 1),
  };
}
