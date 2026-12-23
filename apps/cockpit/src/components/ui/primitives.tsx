"use client";

import { Button as ShadButton } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { type Provenance } from "@/lib/api/client";
import { useBoardItem } from "@/components/board/context";
import { cn } from "@/lib/utils";
import {
  ArrowsHorizontal,
  ArrowsInSimple,
  ArrowsOutSimple,
  DotsSixVertical,
  EyeSlash,
  Info,
} from "@phosphor-icons/react";

/** Quiet square button for panel and viewport chrome. */
export function IconButton({ className, ...props }: React.ComponentProps<"button">) {
  return (
    <button
      type="button"
      className={cn(
        "inline-flex size-7 shrink-0 items-center justify-center rounded-md text-muted-foreground transition-colors outline-none hover:bg-accent hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-40 aria-pressed:bg-accent aria-pressed:text-foreground [&_svg]:size-4",
        className,
      )}
      {...props}
    />
  );
}

/**
 * A filled panel. The description waits behind an info mark, so the page shows data, not prose.
 * On a Board the header is also the drag handle and carries the expand and hide controls.
 */
export function Panel({
  title,
  description,
  actions,
  children,
  className,
  bodyClassName,
}: {
  title: React.ReactNode;
  description?: React.ReactNode;
  actions?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
  bodyClassName?: string;
}) {
  const item = useBoardItem();
  return (
    <section
      className={cn(
        "group/panel flex min-h-0 min-w-0 flex-col overflow-hidden rounded-panel bg-card",
        className,
      )}
    >
      <header className="flex min-h-11 shrink-0 flex-wrap items-center gap-x-2 gap-y-1 py-1.5 pr-2 pl-4">
        <div
          className={cn(
            "flex min-w-0 flex-1 items-center gap-1.5 self-stretch",
            item && !item.expanded && "cursor-grab touch-none active:cursor-grabbing",
          )}
          {...(item && !item.expanded ? { ...item.handle.listeners } : {})}
        >
          <h2 className="truncate text-sm font-medium tracking-[-0.01em] text-foreground">
            {title}
          </h2>
          {description && (
            <Tooltip>
              <TooltipTrigger asChild>
                <button
                  type="button"
                  aria-label={typeof title === "string" ? `About ${title}` : "About this panel"}
                  onPointerDown={(event) => event.stopPropagation()}
                  className="shrink-0 rounded text-text-3 outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <Info className="size-3.5" />
                </button>
              </TooltipTrigger>
              <TooltipContent side="bottom" className="max-w-72">
                {description}
              </TooltipContent>
            </Tooltip>
          )}
        </div>
        <div className="flex shrink-0 flex-wrap items-center justify-end gap-1.5">
          {actions}
          {item && (
            <div className="flex w-0 items-center overflow-hidden opacity-0 transition-opacity group-focus-within/panel:w-auto group-focus-within/panel:opacity-100 group-hover/panel:w-auto group-hover/panel:opacity-100">
              {!item.expanded && (
                <>
                  <IconButton
                    aria-label={`Move ${item.title}`}
                    className="cursor-grab touch-none"
                    {...item.handle.attributes}
                    {...item.handle.listeners}
                  >
                    <DotsSixVertical />
                  </IconButton>
                  <IconButton
                    aria-label={`Change width of ${item.title}`}
                    title="Width: half, full"
                    onClick={() => item.onSpan(item.span >= 12 ? 6 : 12)}
                  >
                    <ArrowsHorizontal />
                  </IconButton>
                  <IconButton aria-label={`Hide ${item.title}`} title="Hide" onClick={item.onHide}>
                    <EyeSlash />
                  </IconButton>
                </>
              )}
              <IconButton
                aria-label={item.expanded ? "Close full view" : `Expand ${item.title}`}
                title={item.expanded ? "Close (Esc)" : "Expand"}
                onClick={item.onExpand}
              >
                {item.expanded ? <ArrowsInSimple /> : <ArrowsOutSimple />}
              </IconButton>
            </div>
          )}
        </div>
      </header>
      <div className={cn("min-h-0 flex-1", item?.expanded && "overflow-y-auto", bodyClassName)}>
        {children}
      </div>
    </section>
  );
}

const PROV_DOT: Record<Provenance, string> = {
  measured: "bg-prov-measured",
  simulated: "bg-prov-simulated",
  predicted: "bg-prov-predicted",
  estimated: "bg-prov-estimated",
  synthetic: "bg-prov-synthetic",
};

const PROV_HELP: Record<Provenance, string> = {
  measured: "From a calibrated instrument on a physical car",
  simulated: "Computed by a CFD solver run",
  predicted: "Output of a model (surrogate or race physics)",
  estimated: "An assumption or approximation entered by the team",
  synthetic: "Generated test data, never a real result",
};

/** Provenance label: always text plus a coloured dot, never colour alone. */
export function ProvenanceBadge({ value, title }: { value: Provenance; title?: string }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          tabIndex={0}
          className="inline-flex h-6 items-center gap-1.5 rounded-md px-1.5 text-xs text-muted-foreground capitalize outline-none focus-visible:ring-2 focus-visible:ring-ring/50"
        >
          <span className={cn("size-1.5 rounded-full", PROV_DOT[value])} aria-hidden />
          {/* Narrow metric cards keep the dot and move the word to screen readers. */}
          <span className="@max-[230px]:sr-only">{value}</span>
        </span>
      </TooltipTrigger>
      <TooltipContent side="bottom">{title ?? PROV_HELP[value]}</TooltipContent>
    </Tooltip>
  );
}

export function Metric({
  label,
  value,
  unit,
  provenance,
  tone,
  hint,
  icon,
}: {
  label: string;
  value: string;
  unit?: string;
  provenance?: Provenance;
  tone?: "default" | "ok" | "risk" | "danger";
  hint?: string;
  icon?: React.ReactNode;
}) {
  return (
    <div className="@container flex min-w-0 flex-col gap-2 rounded-panel bg-card p-4">
      <div className="flex items-center justify-between gap-2">
        <span className="flex min-w-0 items-center gap-2 text-xs text-muted-foreground">
          {icon && <span className="text-muted-foreground [&_svg]:size-3.5">{icon}</span>}
          <span className="truncate">{label}</span>
        </span>
        {provenance && <ProvenanceBadge value={provenance} />}
      </div>
      <div className="flex items-baseline gap-1.5">
        <span
          className={cn(
            "figure text-[1.75rem] leading-none font-semibold @max-[190px]:text-2xl",
            tone === "ok" && "text-ok",
            tone === "risk" && "text-risk",
            tone === "danger" && "text-destructive",
          )}
        >
          {value}
        </span>
        {unit && <span className="font-mono text-xs text-muted-foreground">{unit}</span>}
      </div>
      <span className="truncate text-xs text-text-3" title={hint}>
        {hint ?? "\u00a0"}
      </span>
    </div>
  );
}

export function NumberField({
  label,
  unit,
  value,
  onChange,
  onCommit,
  min,
  max,
  step,
  id,
}: {
  label: string;
  unit: string;
  value: number;
  onChange: (v: number) => void;
  /** Fires on blur, so a sweep can run once the user has finished typing. */
  onCommit?: () => void;
  min: number;
  max: number;
  step: number;
  id: string;
}) {
  const invalid = !Number.isFinite(value) || value < min || value > max;
  return (
    <div className="grid grid-cols-[1fr_120px] items-center gap-3">
      <label htmlFor={id} className="text-sm text-text-2">
        {label}
      </label>
      <div className="relative">
        <Input
          id={id}
          type="number"
          inputMode="decimal"
          value={Number.isFinite(value) ? value : ""}
          min={min}
          max={max}
          step={step}
          aria-invalid={invalid}
          aria-describedby={invalid ? `${id}-err` : undefined}
          onChange={(e) => onChange(e.target.valueAsNumber)}
          onBlur={onCommit}
          className="tabular h-8 pr-11 text-right font-mono text-sm"
        />
        <span className="pointer-events-none absolute top-1/2 right-2.5 -translate-y-1/2 font-mono text-xs text-muted-foreground">
          {unit}
        </span>
      </div>
      {invalid && (
        <p id={`${id}-err`} className="col-span-2 -mt-1 text-right text-xs text-destructive">
          Must be between {min} and {max} {unit}
        </p>
      )}
    </div>
  );
}

type ButtonVariant = "primary" | "secondary" | "ghost";
const VARIANT_MAP = { primary: "default", secondary: "outline", ghost: "ghost" } as const;

export function Button({
  variant = "secondary",
  className,
  ...props
}: React.ComponentProps<"button"> & { variant?: ButtonVariant }) {
  return (
    <ShadButton
      type="button"
      size="sm"
      variant={VARIANT_MAP[variant]}
      className={cn("h-8 text-sm", className)}
      {...props}
    />
  );
}

export function SegmentedControl<T extends string>({
  options,
  value,
  onChange,
  label,
}: {
  options: ReadonlyArray<{ value: T; label: string }>;
  value: T;
  onChange: (v: T) => void;
  label: string;
}) {
  return (
    <ToggleGroup
      aria-label={label}
      value={[value]}
      onValueChange={(next) => {
        // A single-choice group: clicking the pressed segment keeps it selected.
        const picked = next.find((v) => v !== value);
        if (picked) onChange(picked as T);
      }}
      className="rounded-lg bg-secondary p-0.5"
    >
      {options.map((o) => (
        <ToggleGroupItem
          key={o.value}
          value={o.value}
          className="h-7 rounded-md px-3 text-xs text-muted-foreground data-[pressed]:bg-accent data-[pressed]:text-foreground data-[pressed]:shadow-sm"
        >
          {o.label}
        </ToggleGroupItem>
      ))}
    </ToggleGroup>
  );
}

export function EmptyState({
  icon,
  title,
  children,
  action,
}: {
  icon: React.ReactNode;
  title: string;
  children: React.ReactNode;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-3 p-10 text-center">
      <div className="text-text-3 [&_svg]:size-5">{icon}</div>
      <div className="space-y-1.5">
        <h3 className="text-sm font-medium tracking-[-0.01em]">{title}</h3>
        <div className="max-w-sm text-xs leading-relaxed text-muted-foreground">{children}</div>
      </div>
      {action}
    </div>
  );
}

/** Keyboard hint: a small key cap, shown next to the control it triggers. */
export function Kbd({ children }: { children: React.ReactNode }) {
  return (
    <kbd className="inline-flex h-5 min-w-5 items-center justify-center rounded border bg-secondary px-1 font-mono text-xs text-text-2">
      {children}
    </kbd>
  );
}

/** Placeholder block shaped like the content it stands in for. */
export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={cn("animate-pulse rounded-md bg-surface-2", className)} />;
}

/** `loading` fallback for dynamically imported 3D viewers. */
export function ViewerFallback() {
  return <Skeleton className="h-full" />;
}
