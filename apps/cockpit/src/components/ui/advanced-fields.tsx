"use client";

import { useState, type ReactNode } from "react";
import { Fold } from "@/components/ui/fold";

/** Secondary inputs behind one row; opens by itself while any of them is invalid. */
export function AdvancedFields({
  title = "More settings",
  children,
  description,
  invalidCount = 0,
  disabled = false,
}: {
  title?: string;
  children: ReactNode;
  description?: string;
  invalidCount?: number;
  disabled?: boolean;
}) {
  const [open, setOpen] = useState(false);
  return (
    <Fold
      title={title}
      aside={
        invalidCount > 0 ? (
          <span className="text-destructive">
            {invalidCount} invalid {invalidCount === 1 ? "field" : "fields"}
          </span>
        ) : undefined
      }
      open={open || invalidCount > 0}
      onOpenChange={setOpen}
      disabled={disabled}
      keepMounted
    >
      <div className="space-y-4">
        {description && (
          <p className="text-xs leading-relaxed text-muted-foreground">{description}</p>
        )}
        {children}
      </div>
    </Fold>
  );
}
