"use client";

import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";

export interface TabDef<T extends string> {
  id: T;
  label: string;
}

/** Tab state mirrored in the URL hash (#tab) so a view survives reload and can be shared. */
export function useTab<T extends string>(tabs: readonly TabDef<T>[]): [T, (t: T) => void] {
  const [tab, setTab] = useState<T>(tabs[0].id);
  useEffect(() => {
    const read = () => {
      const h = window.location.hash.slice(1);
      const hit = tabs.find((t) => t.id === h);
      if (hit) setTab(hit.id);
    };
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, [tabs]);
  const select = (t: T) => {
    setTab(t);
    history.replaceState(null, "", `#${t}`);
  };
  return [tab, select];
}

/**
 * The one bar a page has: its name, its views and its actions. It sticks while the page scrolls.
 */
export function PageBar({
  title,
  children,
  right,
}: {
  title: string;
  children?: React.ReactNode;
  right?: React.ReactNode;
}) {
  return (
    <header className="sticky top-0 z-30 flex h-(--bar) shrink-0 items-center gap-4 rounded-t-xl bg-sheet px-4">
      <h1 className="figure shrink-0 text-[0.9375rem] font-semibold">{title}</h1>
      {children}
      {right && <div className="ml-auto flex shrink-0 items-center gap-2">{right}</div>}
    </header>
  );
}

/** Page views as quiet pills: one job per tab, keyboard left and right between tabs. */
export function WorkspaceTabs<T extends string>({
  title,
  tabs,
  value,
  onChange,
  right,
}: {
  title: string;
  tabs: readonly TabDef<T>[];
  value: T;
  onChange: (t: T) => void;
  right?: React.ReactNode;
}) {
  return (
    <PageBar title={title} right={right}>
      <div
        role="tablist"
        aria-label={`${title} views`}
        className="flex min-w-0 items-center gap-0.5 overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
      >
        {tabs.map((t, i) => {
          const on = t.id === value;
          return (
            <button
              key={t.id}
              role="tab"
              type="button"
              aria-selected={on}
              tabIndex={on ? 0 : -1}
              onClick={() => onChange(t.id)}
              onKeyDown={(e) => {
                const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
                if (!d) return;
                const next = tabs[(i + d + tabs.length) % tabs.length];
                onChange(next.id);
                (
                  e.currentTarget.parentElement?.children[(i + d + tabs.length) % tabs.length] as
                    | HTMLElement
                    | undefined
                )?.focus();
              }}
              className={cn(
                "h-8 shrink-0 rounded-lg px-3 text-sm transition-colors duration-150 outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset",
                on
                  ? "bg-accent font-medium text-foreground"
                  : "text-muted-foreground hover:text-foreground",
              )}
            >
              {t.label}
            </button>
          );
        })}
      </div>
    </PageBar>
  );
}

/** Key numbers of the page, pinned to the foot of the window. */
export function StatusBar({
  items,
}: {
  items: {
    label: string;
    value: React.ReactNode;
    tone?: "risk" | "ok" | "muted";
    title?: string;
  }[];
}) {
  return (
    <div
      role="group"
      aria-label="Key figures"
      className="sticky bottom-0 z-20 flex h-9 shrink-0 items-center gap-6 overflow-x-auto rounded-b-xl bg-sheet px-4 text-xs whitespace-nowrap text-muted-foreground [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
    >
      {items.map((it) => (
        <span key={it.label} className="flex shrink-0 items-baseline gap-1.5" title={it.title}>
          {it.label}
          <span
            className={cn(
              "tabular font-mono text-foreground",
              it.tone === "risk" && "text-risk",
              it.tone === "ok" && "text-ok",
              it.tone === "muted" && "text-muted-foreground/60",
            )}
          >
            {it.value}
          </span>
        </span>
      ))}
    </div>
  );
}
