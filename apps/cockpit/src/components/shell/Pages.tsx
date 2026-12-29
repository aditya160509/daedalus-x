"use client";

import dynamic from "next/dynamic";
import { usePathname } from "next/navigation";
import {
  Component,
  type ComponentType,
  type ReactNode,
  startTransition,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import ErrorPage from "@/app/error";
import { goTo, PageContext, pagePath, syncPlace, usePlace } from "@/lib/navigation";
import { PageBar } from "./WorkspaceTabs";

interface Page {
  title: string;
  load: () => Promise<ComponentType>;
  View: ComponentType;
}

function page(title: string, load: () => Promise<ComponentType>): Page {
  return { title, load, View: dynamic(load, { loading: () => <PageBar title={title} /> }) };
}

const PAGES: Record<string, Page> = {
  "/": page("Pit Wall", () => import("@/app/PitWall").then((m) => m.PitWall)),
  "/simulate": page("Wind Tunnel", () =>
    import("@/app/simulate/SimulateWorkspace").then((m) => m.SimulateWorkspace),
  ),
  "/design": page("Design Studio", () =>
    import("@/app/design/DesignStudio").then((m) => m.DesignStudio),
  ),
  "/race": page("Race", () => import("@/app/race/RaceWorkspace").then((m) => m.RaceWorkspace)),
  "/f1": page("F1 analysis", () => import("@/app/f1/F1Workspace").then((m) => m.F1Workspace)),
  "/race/day": page("Race day", () => import("@/app/race/day/RaceDay").then((m) => m.RaceDay)),
  "/lab": page("Test Lab", () => import("@/app/lab/LabWorkspace").then((m) => m.LabWorkspace)),
  "/settings": page("Settings", () =>
    import("@/app/settings/SettingsPanel").then((m) => m.SettingsPanel),
  ),
  "/drive": page("Drive", () => import("@/app/drive/DriveWorkspace").then((m) => m.DriveWorkspace)),
};
/** Pages with megabytes of 3D: they open when a link to them is pointed at, never unasked. */
const HEAVY = new Set(["/simulate", "/design", "/race", "/drive"]);
/** Opened in the background, in the order people use them. */
const AHEAD = Object.keys(PAGES).filter((path) => !HEAVY.has(path));

/** Data saver or little memory: fetch the code ahead, but open pages only when asked. */
function light(): boolean {
  const device = navigator as Navigator & {
    connection?: { saveData?: boolean };
    deviceMemory?: number;
  };
  return device.connection?.saveData === true || (device.deviceMemory ?? 8) < 4;
}

const whenIdle = (run: () => void): (() => void) => {
  if (typeof window.requestIdleCallback === "function") {
    const id = window.requestIdleCallback(run, { timeout: 2000 });
    return () => window.cancelIdleCallback(id);
  }
  const id = setTimeout(run, 200);
  return () => clearTimeout(id);
};

/**
 * Every page of the app, each kept mounted after it first opens. Moving shows one and hides the
 * rest, so nothing is fetched, rebuilt or blanked. Hidden 3D views stop drawing by themselves.
 * Addresses without a page here (the frozen demo) come from the router as `children`.
 */
export function Pages({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const place = usePlace();
  const path = place.path ?? pagePath(pathname);
  const known = path in PAGES;
  const [opened, setOpened] = useState<readonly string[]>(() => (known ? [path] : []));
  if (known && !opened.includes(path)) setOpened([...opened, path]);

  // The router moved by itself, for a link to a page that is not kept here.
  useEffect(syncPlace, [pathname]);

  // Every link to a page, wherever it is written, moves without the router.
  useEffect(() => {
    const onClick = (event: MouseEvent) => {
      if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      const link = event.target instanceof Element ? event.target.closest("a") : null;
      if (!link || link.target || link.hasAttribute("download")) return;
      if (link.origin !== window.location.origin || !(pagePath(link.pathname) in PAGES)) return;
      event.preventDefault();
      goTo(link.href);
    };
    document.addEventListener("click", onClick, true);
    return () => document.removeEventListener("click", onClick, true);
  }, []);

  // Pointing at a link, or reaching it by keyboard, opens its page a moment before the press.
  useEffect(() => {
    const onPoint = (event: Event) => {
      const link = event.target instanceof Element ? event.target.closest("a") : null;
      if (!link || link.target || link.origin !== window.location.origin) return;
      const to = pagePath(link.pathname);
      if (!(to in PAGES) || to === "/drive") return;
      startTransition(() => setOpened((now) => (now.includes(to) ? now : [...now, to])));
    };
    document.addEventListener("pointerover", onPoint, { passive: true });
    document.addEventListener("focusin", onPoint);
    return () => {
      document.removeEventListener("pointerover", onPoint);
      document.removeEventListener("focusin", onPoint);
    };
  }, []);

  // One page at a time, in quiet moments after the first page has settled.
  const next = AHEAD.find((ahead) => !opened.includes(ahead));
  useEffect(() => {
    let cancel = () => {};
    const start = () => {
      cancel = whenIdle(() => {
        for (const heavy of HEAVY) void PAGES[heavy]?.load();
        if (light()) for (const ahead of AHEAD) void PAGES[ahead]?.load();
        else if (next)
          startTransition(() => setOpened((now) => (now.includes(next) ? now : [...now, next])));
      });
    };
    const wait = setTimeout(start, 400);
    return () => {
      clearTimeout(wait);
      cancel();
    };
  }, [next]);

  // The window scrolls, not the page, so each page's place is kept here.
  const scrolled = useRef<Record<string, number>>({});
  useLayoutEffect(() => {
    const kept = scrolled.current;
    window.scrollTo(0, kept[path] ?? 0);
    const remember = () => {
      kept[path] = window.scrollY;
    };
    window.addEventListener("scroll", remember, { passive: true });
    return () => window.removeEventListener("scroll", remember);
  }, [path]);

  const title = PAGES[path]?.title;
  useEffect(() => {
    if (title) document.title = `${title} · Garuda`;
  }, [title]);

  return (
    <>
      {opened.map((key) => {
        const View = PAGES[key]?.View;
        return (
          View && (
            <div
              key={key}
              hidden={key !== path}
              className="flex min-w-0 flex-1 flex-col [&[hidden]]:hidden"
            >
              <PageContext value={{ active: key === path, rest: place.rest[key] ?? "" }}>
                <Guard>
                  <View />
                </Guard>
              </PageContext>
            </div>
          )
        );
      })}
      {!known && children}
    </>
  );
}

/** One broken page must not take the others with it. */
class Guard extends Component<{ children: ReactNode }, { error: Error | null }> {
  override state: { error: Error | null } = { error: null };
  static getDerivedStateFromError(error: Error) {
    return { error };
  }
  override render() {
    const { error } = this.state;
    if (!error) return this.props.children;
    return <ErrorPage error={error} reset={() => this.setState({ error: null })} />;
  }
}
