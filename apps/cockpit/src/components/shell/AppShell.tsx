"use client";

import { useQuery } from "@tanstack/react-query";
import {
  ChartLine,
  Cube as Box,
  Flask,
  Files as FileStack,
  Gauge,
  GearSix as Settings,
  type Icon as LucideIcon,
  Keyboard,
  MagnifyingGlass as Search,
  SidebarSimple,
  SteeringWheel,
  SquaresFour as LayoutDashboard,
  Timer,
  Wind,
} from "@phosphor-icons/react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Toaster } from "sonner";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";
import { CommandPalette, OPEN_EVENT } from "./CommandPalette";
import { OPEN_SHORTCUTS, ShortcutsDialog } from "./ShortcutsDialog";
import { EvidenceDrawer, OPEN_EVIDENCE } from "@/components/evidence/EvidenceDrawer";
import { IconButton } from "@/components/ui/primitives";
import { getHealth } from "@/lib/api/client";
import { createPersistedStore } from "@/lib/persistedStore";
import { useMediaQuery } from "@/lib/useMediaQuery";
import { cn } from "@/lib/utils";
import { StatusBadge } from "./StatusBadge";
import { pollMs } from "@/lib/hosted";

interface Workspace {
  href: string;
  label: string;
  icon: LucideIcon;
}

const ALL: Workspace[] = [
  { href: "/", label: "Pit Wall", icon: LayoutDashboard },
  { href: "/simulate", label: "Wind Tunnel", icon: Wind },
  { href: "/design", label: "Design Studio", icon: Box },
  { href: "/race", label: "Race", icon: Gauge },
  { href: "/drive", label: "Drive", icon: SteeringWheel },
  { href: "/f1", label: "F1 analysis", icon: ChartLine },
  { href: "/race/day", label: "Race day", icon: Timer },
  { href: "/lab", label: "Test Lab", icon: Flask },
];

/** Remembered sidebar state; storage can be blocked, so reads and writes never throw. */
const collapseStore = createPersistedStore<boolean>({
  key: "daedalus:sidebar-collapsed",
  decode: (raw) => raw === "1",
  encode: (collapsed) => (collapsed ? "1" : "0"),
  fallback: false,
});

function isTyping(target: EventTarget | null): boolean {
  return (
    target instanceof HTMLElement &&
    (target.isContentEditable || ["INPUT", "SELECT", "TEXTAREA"].includes(target.tagName))
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  // Longest match wins, so /race/day selects Race day rather than its parent Race.
  const active = ALL.filter((w) =>
    w.href === "/" ? pathname === "/" : pathname === w.href || pathname.startsWith(`${w.href}/`),
  ).toSorted((a, b) => b.href.length - a.href.length)[0];
  const storedCollapsed = collapseStore.useValue();
  const narrow = useMediaQuery("(max-width: 1023px)");
  const collapsed = narrow || storedCollapsed;
  const toggleCollapsed = () => collapseStore.write(!collapsed);
  const [shortcutsOpen, setShortcutsOpen] = useState(false);

  // Keys 1-4 jump to a workspace (04-UI-QUALITY-BAR).
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.metaKey || event.ctrlKey || event.altKey || isTyping(event.target)) return;
      const target = ALL[Number(event.key) - 1];
      if (target) router.push(target.href);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [router]);

  // ? opens the shortcut sheet; never while typing in a field.
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "?" || event.metaKey || event.ctrlKey || event.altKey) return;
      if (isTyping(event.target)) return;
      event.preventDefault();
      setShortcutsOpen(true);
    };
    const open = () => setShortcutsOpen(true);
    window.addEventListener("keydown", onKey);
    window.addEventListener(OPEN_SHORTCUTS, open);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener(OPEN_SHORTCUTS, open);
    };
  }, []);

  return (
    <TooltipProvider delayDuration={250}>
      <a
        href="#workspace"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-[60] focus:rounded-md focus:border focus:bg-card focus:px-3 focus:py-2 focus:text-sm focus:shadow-float"
      >
        Skip to workspace
      </a>
      <div className="flex min-h-dvh bg-background">
        <aside
          className={cn(
            "sticky top-0 flex h-dvh shrink-0 flex-col px-2 pt-3 pb-2 transition-[width] duration-200 ease-snappy",
            collapsed ? "w-14" : "w-[13.25rem]",
          )}
          aria-label="Sidebar"
          data-collapsed={collapsed || undefined}
        >
          <div
            className={cn(
              "mb-3 flex h-8 items-center",
              collapsed ? "justify-center" : "justify-between pr-1 pl-2",
            )}
          >
            {!collapsed && (
              <Link href="/" className="flex items-center gap-2.5 rounded-md" aria-label="Pit Wall">
                <Logo />
                <span className="figure text-sm font-semibold">Garuda</span>
              </Link>
            )}
            {!narrow && (
              <IconButton
                onClick={toggleCollapsed}
                aria-expanded={!collapsed}
                aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
                title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              >
                <SidebarSimple />
              </IconButton>
            )}
          </div>

          <NavRow
            icon={Search}
            label="Search"
            collapsed={collapsed}
            hint="⌘K"
            onClick={() => window.dispatchEvent(new Event(OPEN_EVENT))}
          />
          <nav aria-label="Workspaces" className="mt-4 flex-1 overflow-y-auto">
            <ul className="space-y-px">
              {ALL.map((w, index) => (
                <li key={w.href}>
                  <NavRow
                    icon={w.icon}
                    label={w.label}
                    href={w.href}
                    active={active?.href === w.href}
                    collapsed={collapsed}
                    shortcut={String(index + 1)}
                  />
                </li>
              ))}
            </ul>
          </nav>

          <div className="space-y-px">
            <NavRow
              icon={FileStack}
              label="Evidence"
              collapsed={collapsed}
              hint="E"
              onClick={() => window.dispatchEvent(new Event(OPEN_EVIDENCE))}
            />
            <NavRow
              icon={Keyboard}
              label="Shortcuts"
              collapsed={collapsed}
              hint="?"
              onClick={() => setShortcutsOpen(true)}
            />
            <NavRow
              icon={Settings}
              label="Settings"
              href="/settings"
              active={pathname.startsWith("/settings")}
              collapsed={collapsed}
            />
            <StatusBadge collapsed={collapsed} />
            <ApiStatus compact={collapsed} />
          </div>
        </aside>

        <main
          id="workspace"
          tabIndex={-1}
          className="my-2 mr-2 flex min-w-0 flex-1 flex-col rounded-xl bg-sheet outline-none"
        >
          {children}
        </main>
      </div>
      <CommandPalette items={ALL} />
      <EvidenceDrawer />
      <ShortcutsDialog open={shortcutsOpen} onOpenChange={setShortcutsOpen} />
      <Toaster
        theme="dark"
        position="bottom-right"
        toastOptions={{
          className: "!bg-popover !border-line-strong !text-foreground !shadow-float",
        }}
      />
    </TooltipProvider>
  );
}

/** One sidebar row: a link or a button, 32px tall, icon only when the sidebar is folded. */
function NavRow({
  icon: Icon,
  label,
  collapsed,
  href,
  active = false,
  hint,
  shortcut,
  onClick,
}: {
  icon: LucideIcon;
  label: string;
  collapsed: boolean;
  href?: string;
  active?: boolean;
  hint?: string;
  shortcut?: string;
  onClick?: () => void;
}) {
  const router = useRouter();
  const className = cn(
    "group flex h-8 w-full items-center rounded-lg text-sm transition-colors duration-150 outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset",
    collapsed ? "justify-center" : "gap-2.5 px-2",
    active
      ? "bg-accent text-foreground"
      : "text-muted-foreground hover:bg-secondary hover:text-foreground",
  );
  const content = (
    <>
      <Icon className="size-[1.125rem] shrink-0" weight={active ? "fill" : "regular"} aria-hidden />
      {!collapsed && <span className="truncate">{label}</span>}
      {!collapsed && hint && (
        <span className="ml-auto text-xs text-text-3 opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100">
          {hint}
        </span>
      )}
    </>
  );
  const row = href ? (
    <Link
      href={href}
      // Fetched when pointed at or focused, so a page does not load the other eight first.
      prefetch={false}
      onPointerEnter={() => router.prefetch(href)}
      onFocus={() => router.prefetch(href)}
      className={className}
      aria-current={active ? "page" : undefined}
      aria-keyshortcuts={shortcut}
      aria-label={collapsed ? label : undefined}
    >
      {content}
    </Link>
  ) : (
    <button
      type="button"
      onClick={onClick}
      className={className}
      aria-label={collapsed ? label : undefined}
    >
      {content}
    </button>
  );
  if (!collapsed) return row;
  return (
    <Tooltip>
      <TooltipTrigger asChild>{row}</TooltipTrigger>
      <TooltipContent side="right">{label}</TooltipContent>
    </Tooltip>
  );
}

/** Silent while the engine answers; speaks up only when it does not. */
function ApiStatus({ compact = false }: { compact?: boolean }) {
  const { isError } = useQuery({
    queryKey: ["health"],
    queryFn: getHealth,
    refetchInterval: pollMs(15_000),
  });
  return (
    <div role="status" aria-live="polite">
      {isError && (
        <p
          className="flex items-center gap-2 px-2.5 py-2 text-xs text-destructive"
          title="Start it with: uv run daedalus-api"
        >
          <span aria-hidden className="size-1.5 shrink-0 rounded-full bg-destructive" />
          <span className={cn(compact && "sr-only")}>Engine offline</span>
        </p>
      )}
    </div>
  );
}

function Logo() {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M3 19 L12 4 L21 19"
        fill="none"
        stroke="var(--brand)"
        strokeWidth="2.2"
        strokeLinejoin="round"
      />
      <path
        d="M8 19 L12 12 L16 19"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinejoin="round"
      />
    </svg>
  );
}
