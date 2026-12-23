"use client";

import { CaretRight } from "@phosphor-icons/react";
import type { ReactNode } from "react";
import { Collapsible, CollapsiblePanel, CollapsibleTrigger } from "@/components/ui/collapsible";
import { cn } from "@/lib/utils";

/** The one disclosure in the app: a quiet text row that opens in place. */
export function Fold({
  title,
  aside,
  children,
  open,
  onOpenChange,
  disabled,
  keepMounted,
  className,
}: {
  title: ReactNode;
  /** Shown at the right end of the row, open or closed. */
  aside?: ReactNode;
  children: ReactNode;
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  disabled?: boolean;
  keepMounted?: boolean;
  className?: string;
}) {
  return (
    <Collapsible
      open={open}
      onOpenChange={onOpenChange}
      disabled={disabled}
      data-fold=""
      // Folds in a row read as one list, whatever the spacing around them.
      className={cn("has-[+[data-fold]]:mb-1!", className)}
    >
      <CollapsibleTrigger className="group/fold flex min-h-8 w-full items-center gap-2 rounded-md text-left text-xs text-text-2 transition-colors outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50">
        <CaretRight
          aria-hidden
          className="size-3 shrink-0 text-text-3 transition-transform group-data-panel-open/fold:rotate-90"
        />
        <span className="min-w-0 flex-1 font-medium">{title}</span>
        {aside && <span className="shrink-0 text-muted-foreground">{aside}</span>}
      </CollapsibleTrigger>
      <CollapsiblePanel
        keepMounted={keepMounted}
        // Focus rings and select outlines need room inside the clipped panel.
        className={cn("-mx-1 px-1 data-[closed]:hidden")}
      >
        <div className="pt-2 pb-1">{children}</div>
      </CollapsiblePanel>
    </Collapsible>
  );
}

/** Model assumptions and caveats, one line until asked for. */
export function Notes({
  items,
  title = "Assumptions",
  className,
}: {
  items: readonly string[];
  title?: string;
  className?: string;
}) {
  if (items.length === 0) return null;
  return (
    <Fold title={`${title} (${items.length})`} className={className}>
      <ul className="max-w-prose space-y-1.5 text-xs leading-relaxed text-muted-foreground">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </Fold>
  );
}
