"use client";

import { usePage } from "@/lib/navigation";
import {
  closestCenter,
  DndContext,
  type DragEndEvent,
  KeyboardSensor,
  PointerSensor,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import {
  arrayMove,
  rectSortingStrategy,
  SortableContext,
  sortableKeyboardCoordinates,
  useSortable,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { ArrowCounterClockwise, Plus } from "@phosphor-icons/react";
import { type ReactNode, useEffect, useMemo, useRef, useState } from "react";
import { createPersistedStore, type PersistedStore } from "@/lib/persistedStore";
import { cn } from "@/lib/utils";
import {
  clampHeight,
  clampSpan,
  COLUMNS,
  mergeLayout,
  type PanelDefault,
  type PanelLayout,
} from "./boardLayout";
import { BoardItemContext } from "./context";

export interface BoardItem extends PanelDefault {
  title: string;
  node: ReactNode;
}

const stores = new Map<string, PersistedStore<string>>();
function storeFor(id: string): PersistedStore<string> {
  const existing = stores.get(id);
  if (existing) return existing;
  const created = createPersistedStore<string>({
    key: `daedalus:board:${id}`,
    decode: (raw) => raw,
    encode: (raw) => raw,
    fallback: "",
  });
  stores.set(id, created);
  return created;
}

/**
 * A page of panels the user can rearrange: drag by the title, pull the right or bottom edge,
 * expand to the whole window, hide. The arrangement is kept in this browser per board id.
 */
export function Board({ id, items }: { id: string; items: readonly BoardItem[] }) {
  const store = storeFor(id);
  const raw = store.useValue();
  const layout = useMemo(() => mergeLayout(items, raw), [items, raw]);
  const { active } = usePage();
  const [expanded, setExpanded] = useState<string | null>(null);
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );
  const save = (next: PanelLayout[]) => store.write(JSON.stringify(next));
  const patch = (panel: string, change: Partial<PanelLayout>) =>
    save(layout.map((entry) => (entry.id === panel ? { ...entry, ...change } : entry)));
  const shown = layout.filter((entry) => !entry.hidden);
  const hidden = layout.filter((entry) => entry.hidden);
  const titleOf = (panel: string) => items.find((item) => item.id === panel)?.title ?? panel;

  useEffect(() => {
    if (!expanded || !active) return undefined;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !event.defaultPrevented) setExpanded(null);
    };
    window.addEventListener("keydown", onKey);
    document.documentElement.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.documentElement.style.overflow = "";
    };
  }, [active, expanded]);

  const onDragEnd = ({ active, over }: DragEndEvent) => {
    if (!over || active.id === over.id) return;
    const from = layout.findIndex((entry) => entry.id === active.id);
    const to = layout.findIndex((entry) => entry.id === over.id);
    save(arrayMove(layout, from, to));
  };

  return (
    <div className="@container">
      <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={onDragEnd}>
        <SortableContext items={shown.map((entry) => entry.id)} strategy={rectSortingStrategy}>
          <div className="grid grid-cols-12 gap-3">
            {shown.map((entry) => {
              const item = items.find((candidate) => candidate.id === entry.id);
              if (!item) return null;
              return (
                <BoardCell
                  key={entry.id}
                  entry={entry}
                  title={item.title}
                  expanded={expanded === entry.id}
                  onExpand={() => setExpanded((now) => (now === entry.id ? null : entry.id))}
                  onChange={(change) => patch(entry.id, change)}
                >
                  {item.node}
                </BoardCell>
              );
            })}
          </div>
        </SortableContext>
      </DndContext>
      {(hidden.length > 0 || raw !== "") && (
        <div className="mt-3 flex flex-wrap items-center gap-1.5 text-xs">
          {hidden.map((entry) => (
            <button
              key={entry.id}
              type="button"
              onClick={() => patch(entry.id, { hidden: false })}
              className="inline-flex h-7 items-center gap-1.5 rounded-md bg-secondary px-2.5 text-text-2 transition-colors hover:bg-accent hover:text-foreground"
            >
              <Plus className="size-3" aria-hidden /> {titleOf(entry.id)}
            </button>
          ))}
          <button
            type="button"
            onClick={() => store.write("")}
            className="ml-auto inline-flex h-7 items-center gap-1.5 rounded-md px-2.5 text-text-3 transition-colors hover:bg-accent hover:text-foreground"
          >
            <ArrowCounterClockwise className="size-3" aria-hidden /> Reset layout
          </button>
        </div>
      )}
    </div>
  );
}

const SPAN_CLASS: Record<number, string> = {
  3: "@4xl:col-span-3",
  4: "@4xl:col-span-4",
  5: "@4xl:col-span-5",
  6: "@4xl:col-span-6",
  7: "@4xl:col-span-7",
  8: "@4xl:col-span-8",
  9: "@4xl:col-span-9",
  10: "@4xl:col-span-10",
  11: "@4xl:col-span-11",
  12: "@4xl:col-span-12",
};

function BoardCell({
  entry,
  title,
  expanded,
  onExpand,
  onChange,
  children,
}: {
  entry: PanelLayout;
  title: string;
  expanded: boolean;
  onExpand: () => void;
  onChange: (change: Partial<PanelLayout>) => void;
  children: ReactNode;
}) {
  const cell = useRef<HTMLDivElement | null>(null);
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({
    id: entry.id,
    disabled: expanded,
  });
  // The size while an edge is being pulled; saved once on release.
  const [pull, setPull] = useState<{ span?: number; height?: number } | null>(null);
  const span = pull?.span ?? entry.span;
  const height = pull?.height ?? entry.height;

  const startPull = (axis: "x" | "y") => (event: React.PointerEvent<HTMLDivElement>) => {
    const box = cell.current?.getBoundingClientRect();
    const grid = cell.current?.parentElement?.getBoundingClientRect();
    if (!box || !grid) return;
    event.preventDefault();
    const edge = event.currentTarget;
    edge.setPointerCapture(event.pointerId);
    let latest: { span?: number; height?: number } = {};
    const move = (next: PointerEvent) => {
      latest =
        axis === "x"
          ? { span: clampSpan(((next.clientX - box.left) / grid.width) * COLUMNS) }
          : { height: clampHeight(next.clientY - box.top) };
      setPull(latest);
    };
    const stop = () => {
      edge.removeEventListener("pointermove", move);
      edge.removeEventListener("pointerup", stop);
      edge.removeEventListener("pointercancel", stop);
      if (latest.span != null || latest.height != null) onChange(latest);
      setPull(null);
    };
    edge.addEventListener("pointermove", move);
    edge.addEventListener("pointerup", stop);
    edge.addEventListener("pointercancel", stop);
  };

  return (
    <div
      ref={(node) => {
        cell.current = node;
        setNodeRef(node);
      }}
      style={
        expanded
          ? undefined
          : {
              transform: CSS.Translate.toString(transform),
              transition,
              height: height ?? undefined,
            }
      }
      className={cn(
        "group/cell relative col-span-12 min-w-0 [&>section]:h-full",
        SPAN_CLASS[span],
        isDragging && "z-20 opacity-90 [&>section]:shadow-float",
        expanded && "fixed inset-2 z-50 [&>section]:shadow-float",
      )}
    >
      <BoardItemContext.Provider
        value={{
          title,
          span: entry.span,
          expanded,
          handle: { attributes, listeners },
          onExpand,
          onSpan: (next) => onChange({ span: next }),
          onHide: () => onChange({ hidden: true }),
        }}
      >
        {children}
      </BoardItemContext.Provider>
      {!expanded && (
        <>
          <div
            onPointerDown={startPull("x")}
            title="Drag to change the width"
            className="absolute inset-y-3 -right-2.5 z-10 hidden w-2 cursor-col-resize touch-none rounded-full transition-colors hover:bg-brand/50 active:bg-brand @4xl:block"
          />
          {entry.height != null && (
            <div
              onPointerDown={startPull("y")}
              title="Drag to change the height"
              className="absolute inset-x-3 -bottom-2.5 z-10 h-2 cursor-row-resize touch-none rounded-full transition-colors hover:bg-brand/50 active:bg-brand"
            />
          )}
        </>
      )}
    </div>
  );
}
