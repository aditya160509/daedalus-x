"use client";

import { CornersOut, Eye, EyeSlash } from "@phosphor-icons/react";
import { Button, IconButton } from "@/components/ui/primitives";
import { matchCadPart, notWatertight } from "@/components/viewer/design/designMath";
import type { DesignGeometry } from "@/lib/api/design";
import type { LoadedModel } from "@/lib/gltf";
import { partName } from "@/lib/names";
import { cn } from "@/lib/utils";

const GROUPS = [
  ["body", "Body"],
  ["front_wing", "Front wing"],
  ["rear_wing", "Rear wing"],
  ["wheels", "Wheels"],
  ["cartridge", "Cartridge"],
] as const;

/** The parts of the car, and what is known about the selected one. */
export function DesignSidebar({
  model,
  geometry,
  selected,
  onSelect,
  hidden,
  onHiddenChange,
}: {
  model: LoadedModel;
  geometry: DesignGeometry | null;
  selected: string | null;
  onSelect: (uuid: string | null) => void;
  hidden: ReadonlySet<string>;
  onHiddenChange: (next: ReadonlySet<string>) => void;
}) {
  const source = geometry?.source_file ?? model.fileName;
  const toggle = (uuid: string) => {
    const next = new Set(hidden);
    if (next.has(uuid)) next.delete(uuid);
    else next.add(uuid);
    onHiddenChange(next);
  };
  const isolate = (uuid: string) =>
    onHiddenChange(
      new Set(model.parts.filter((p) => p.depth === 0 && p.uuid !== uuid).map((p) => p.uuid)),
    );
  const known: ReadonlySet<string> = new Set(GROUPS.map(([id]) => id));
  const groups = [...GROUPS, ["other", "Other"] as const]
    .map(([id, title]) => ({
      id,
      title,
      parts: model.parts.filter((p) => (known.has(p.group) ? p.group : "other") === id),
    }))
    .filter((g) => g.parts.length > 0);
  const part = model.parts.find((p) => p.uuid === selected) ?? null;
  const cad = part && geometry ? matchCadPart(part.label, part.centroid, geometry.parts) : null;
  const closed = part && geometry ? !notWatertight(part.label, geometry.warnings) : null;

  return (
    <div className="flex max-h-full min-h-0 flex-col rounded-panel bg-popover/95 text-sm shadow-float">
      <div className="flex h-11 shrink-0 items-center justify-between pr-2 pl-4">
        <h2 className="font-medium">Parts</h2>
        {hidden.size > 0 && (
          <Button variant="ghost" onClick={() => onHiddenChange(new Set())}>
            Show all
          </Button>
        )}
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain pb-2">
        {groups.map((group) => (
          <section key={group.id} aria-label={group.title}>
            {group.parts.length > 1 && (
              <h3 className="px-4 pt-2 pb-1 text-xs text-text-3">{group.title}</h3>
            )}
            <ul>
              {group.parts.map((p) => {
                const off = hidden.has(p.uuid);
                const name = partName(p.label, source);
                const on = p.uuid === selected;
                return (
                  <li
                    key={p.uuid}
                    className={cn(
                      "group/part mx-2 flex items-center rounded-lg pr-1",
                      on ? "bg-accent" : "hover:bg-secondary",
                    )}
                  >
                    <button
                      type="button"
                      aria-pressed={on}
                      title={p.label}
                      onClick={() => onSelect(on ? null : p.uuid)}
                      className={cn(
                        "h-8 min-w-0 flex-1 truncate rounded-lg px-2 text-left outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset",
                        on ? "text-foreground" : "text-text-2",
                        off && "text-text-3 line-through",
                      )}
                    >
                      {name}
                    </button>
                    {p.depth === 0 && (
                      <IconButton
                        className="size-6 opacity-0 group-hover/part:opacity-100 focus-visible:opacity-100"
                        aria-label={`Show only ${name}`}
                        title="Show only this"
                        onClick={() => isolate(p.uuid)}
                      >
                        <CornersOut />
                      </IconButton>
                    )}
                    <IconButton
                      className={cn(
                        "size-6",
                        !off && "opacity-0 group-hover/part:opacity-100 focus-visible:opacity-100",
                      )}
                      aria-label={`${off ? "Show" : "Hide"} ${name}`}
                      title={off ? "Show" : "Hide"}
                      onClick={() => toggle(p.uuid)}
                    >
                      {off ? <EyeSlash /> : <Eye />}
                    </IconButton>
                  </li>
                );
              })}
            </ul>
          </section>
        ))}
      </div>
      {part && (
        <dl
          aria-label="Selected part"
          className="grid shrink-0 grid-cols-[auto_1fr] gap-y-1.5 rounded-b-panel bg-secondary px-4 py-3 text-text-2 [&_dd]:text-right [&_dd]:text-foreground [&_dd]:tabular-nums"
        >
          <dt>Size</dt>
          <dd>
            {[0, 2, 1]
              .map((i) => ((part.bboxMax[i] - part.bboxMin[i]) * 1000).toFixed(1))
              .join(" × ")}{" "}
            <span className="text-text-3">mm</span>
          </dd>
          <dt>Volume</dt>
          <dd className={cn(closed === false && "text-danger!")}>
            {!cad ? (
              "Not in the CAD record"
            ) : closed ? (
              <>
                {(cad.volume_m3 * 1e6).toFixed(2)} <span className="text-text-3">cm³</span>
              </>
            ) : (
              "Mesh has a hole"
            )}
          </dd>
        </dl>
      )}
    </div>
  );
}
