"use client";

import { CaretDown, X } from "@phosphor-icons/react";
import {
  type KeyboardEvent as ReactKeyboardEvent,
  type PointerEvent as ReactPointerEvent,
  type ReactNode,
  useEffect,
  useRef,
  useState,
} from "react";
import { createPersistedStore, type PersistedStore } from "@/lib/persistedStore";
import { cn } from "@/lib/utils";
import { IconButton } from "./primitives";

interface PanelState {
  open: boolean;
  folded: boolean;
  /** Pixels moved from where the panel starts */
  x: number;
  y: number;
  width: number | null;
  height: number | null;
}

const START: PanelState = { open: true, folded: false, x: 0, y: 0, width: null, height: null };
const stores = new Map<string, PersistedStore<PanelState>>();

function storeFor(id: string, open: boolean): PersistedStore<PanelState> {
  const existing = stores.get(id);
  if (existing) return existing;
  const fallback = { ...START, open };
  const made = createPersistedStore<PanelState>({
    key: `daedalus:panel:${id}`,
    decode: (raw) => {
      try {
        return { ...fallback, ...(JSON.parse(raw) as Partial<PanelState>) };
      } catch {
        return fallback;
      }
    },
    encode: (value) => JSON.stringify(value),
    fallback,
  });
  stores.set(id, made);
  return made;
}

/** Whether a floating panel is open, kept in this browser, for the button that shows it. */
export function useFloatingPanel(id: string, openAtFirst = true) {
  const store = storeFor(id, openAtFirst);
  const { open } = store.useValue();
  const setOpen = (next: boolean) => store.write({ ...store.read(), open: next });
  return { open, setOpen, toggle: () => setOpen(!store.read().open) };
}

const MIN_WIDTH = 200;
const MIN_HEIGHT = 120;
const KEY_STEP = 16;

/**
 * A panel over a 3D view. Drag it by its title, pull its corner to resize, fold it to its title or
 * close it. It stays inside the view and is where you left it next time. Double-click the title to
 * put it back.
 */
export function FloatingPanel({
  id,
  title,
  actions,
  className,
  resizable = false,
  openAtFirst = true,
  onClose,
  children,
}: {
  id: string;
  title: string;
  actions?: ReactNode;
  /** Where it starts and how wide it is, e.g. "top-3 right-4 w-64" */
  className?: string;
  resizable?: boolean;
  openAtFirst?: boolean;
  /** For a panel that belongs to a tool: closing it also switches the tool off. */
  onClose?: () => void;
  children: ReactNode;
}) {
  const store = storeFor(id, openAtFirst);
  const saved = store.useValue();
  const panel = useRef<HTMLElement>(null);
  const [live, setLive] = useState<Partial<PanelState> | null>(null);
  const at = { ...saved, ...live };

  /** The nearest allowed offset that keeps the whole panel inside its view. */
  const inside = (x: number, y: number) => {
    const el = panel.current;
    const view = el?.offsetParent;
    if (!el || !(view instanceof HTMLElement)) return { x, y };
    const clamp = (v: number, low: number, high: number) =>
      Math.min(Math.max(v, low), Math.max(low, high));
    return {
      x: clamp(x, 8 - el.offsetLeft, view.clientWidth - el.offsetWidth - el.offsetLeft - 8),
      y: clamp(y, 8 - el.offsetTop, view.clientHeight - el.offsetHeight - el.offsetTop - 8),
    };
  };
  const settle = useRef(() => {});
  useEffect(() => {
    settle.current = () => {
      const now = store.read();
      const next = inside(now.x, now.y);
      if (next.x !== now.x || next.y !== now.y) store.write({ ...now, ...next });
    };
  });
  const shown = onClose !== undefined || saved.open;
  // A smaller window must not leave the panel out of reach.
  useEffect(() => {
    const view = panel.current?.offsetParent;
    if (!shown || !view) return undefined;
    const watch = new ResizeObserver(() => settle.current());
    watch.observe(view);
    return () => watch.disconnect();
  }, [shown]);

  const track = (
    event: ReactPointerEvent<HTMLElement>,
    change: (dx: number, dy: number) => Partial<PanelState>,
  ) => {
    if (event.button !== 0) return;
    const grip = event.currentTarget;
    const from = [event.clientX, event.clientY];
    let latest: Partial<PanelState> | null = null;
    grip.setPointerCapture(event.pointerId);
    const move = (next: PointerEvent) => {
      latest = change(next.clientX - from[0], next.clientY - from[1]);
      setLive(latest);
    };
    const stop = () => {
      grip.removeEventListener("pointermove", move);
      grip.removeEventListener("pointerup", stop);
      grip.removeEventListener("pointercancel", stop);
      if (latest) store.write({ ...store.read(), ...latest });
      setLive(null);
    };
    grip.addEventListener("pointermove", move);
    grip.addEventListener("pointerup", stop);
    grip.addEventListener("pointercancel", stop);
  };

  const onKeyDown = (event: ReactKeyboardEvent) => {
    const move = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[
      event.key
    ];
    if (!move || event.target !== event.currentTarget) return;
    event.preventDefault();
    const now = store.read();
    store.write({ ...now, ...inside(now.x + KEY_STEP * move[0], now.y + KEY_STEP * move[1]) });
  };

  if (!shown) return null;
  return (
    <section
      ref={panel}
      aria-label={title}
      className={cn(
        "pointer-events-auto absolute z-10 flex max-h-[calc(100%-9.5rem)] flex-col rounded-panel bg-popover/95 text-sm shadow-float",
        className,
      )}
      style={{
        transform: `translate(${at.x}px, ${at.y}px)`,
        ...(at.width !== null && { width: at.width }),
        ...(at.height !== null && !at.folded && { height: at.height }),
      }}
    >
      <header
        className="flex h-10 shrink-0 cursor-grab touch-none items-center gap-0.5 rounded-panel pr-1.5 pl-4 outline-none select-none focus-visible:ring-2 focus-visible:ring-ring active:cursor-grabbing"
        // oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex
        tabIndex={0}
        title="Drag to move, double-click to put back"
        onKeyDown={onKeyDown}
        onDoubleClick={() => store.write({ ...START, open: true })}
        onPointerDown={(event) => {
          if ((event.target as HTMLElement).closest("button")) return;
          const { x, y } = store.read();
          track(event, (dx, dy) => inside(x + dx, y + dy));
        }}
      >
        <h2 className="min-w-0 flex-1 truncate font-medium">{title}</h2>
        {actions}
        <IconButton
          aria-label={at.folded ? `Unfold ${title}` : `Fold ${title}`}
          aria-expanded={!at.folded}
          onClick={() => store.write({ ...store.read(), folded: !at.folded })}
        >
          <CaretDown className={cn("transition-transform", at.folded && "-rotate-90")} />
        </IconButton>
        <IconButton
          aria-label={`Close ${title}`}
          onClick={onClose ?? (() => store.write({ ...store.read(), open: false }))}
        >
          <X />
        </IconButton>
      </header>
      {!at.folded && children}
      {resizable && !at.folded && (
        <div
          aria-hidden
          className="absolute right-0 bottom-0 size-4 cursor-nwse-resize touch-none"
          onPointerDown={(event) => {
            const box = panel.current;
            const view = box?.offsetParent;
            if (!box || !view) return;
            const [w, h] = [box.offsetWidth, box.offsetHeight];
            const { x, y } = store.read();
            const room = [
              view.clientWidth - box.offsetLeft - x - 8,
              view.clientHeight - box.offsetTop - y - 8,
            ];
            track(event, (dx, dy) => ({
              width: Math.max(MIN_WIDTH, Math.min(room[0], w + dx)),
              height: Math.max(MIN_HEIGHT, Math.min(room[1], h + dy)),
            }));
          }}
        />
      )}
    </section>
  );
}
